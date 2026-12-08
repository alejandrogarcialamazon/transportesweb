<?php
declare(strict_types=1);
ini_set('display_errors', '0');
date_default_timezone_set('America/Argentina/Buenos_Aires');
function env(string $key, string $default=''): string { $value=getenv($key); return $value===false || $value==='' ? $default : (string)$value; }
function db(): PDO {
    static $db;
    if (!$db) {
        $db = new PDO('mysql:host='.env('DB_HOST','mysql').';port='.env('DB_PORT','3306').';dbname='.env('DB_NAME','fletes').';charset=utf8mb4',env('DB_USER','fletes_web'),env('DB_PASSWORD'),[PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION,PDO::ATTR_DEFAULT_FETCH_MODE=>PDO::FETCH_ASSOC,PDO::ATTR_EMULATE_PREPARES=>false]);
        $db->exec("SET SESSION sql_mode='STRICT_ALL_TABLES,NO_ZERO_DATE,NO_ZERO_IN_DATE,ERROR_FOR_DIVISION_BY_ZERO'");
    }
    return $db;
}
function query(string $sql,array $args=[]): PDOStatement { $s=db()->prepare($sql);$s->execute($args);return $s; }
function e(mixed $v): string { return htmlspecialchars((string)$v,ENT_QUOTES|ENT_SUBSTITUTE,'UTF-8'); }
function url(array $args=[]): string { return 'index.php?'.http_build_query($args); }
function redirect(array $args=[]): never { header('Location: '.url($args),true,303);exit; }
function tables(): array { static $t; return $t ??= json_decode(file_get_contents(__DIR__.'/tables.json'),true,512,JSON_THROW_ON_ERROR); }
function audit(string $event,?string $lote=null): void { query('INSERT INTO auditoria(usuario_id,lote_id,evento) VALUES(?,?,?)',[$_SESSION['uid']??null,$lote,$event]); }
function sessionStart(): void {
    session_name('fraga_session');
    session_set_cookie_params(['httponly'=>true,'secure'=>env('COOKIE_SECURE','1')==='1','samesite'=>'Strict','path'=>env('BASE_PATH','/')]);
    ini_set('session.use_strict_mode','1');session_start();
    if (isset($_SESSION['last']) && time()-$_SESSION['last']>1800) { $_SESSION=[];session_regenerate_id(true); }
    $_SESSION['last']=time(); $_SESSION['csrf']??=bin2hex(random_bytes(32));
}
function csrf(): string { return '<input type="hidden" name="csrf" value="'.e($_SESSION['csrf']).'">'; }
function checkCsrf(): void { if (!hash_equals($_SESSION['csrf'],(string)($_POST['csrf']??''))) { http_response_code(403);exit('La sesión del formulario venció. Volvé a abrirlo.'); } }
function user(): ?array {
    if(!isset($_SESSION['uid']))return null;
    $u=query('SELECT id,nombre,email,rol,perfil_id,auth_version,requiere_cambio,tema,usuario,acceso_hasta FROM usuarios WHERE id=? AND activo=1 AND (acceso_hasta IS NULL OR acceso_hasta>UTC_TIMESTAMP(4))',[$_SESSION['uid']])->fetch();
    if(!$u||(int)($_SESSION['auth_version']??0)!==(int)$u['auth_version']){$_SESSION=['csrf'=>bin2hex(random_bytes(32))];session_regenerate_id(true);return null;}
    $u['permisos']=effectivePermissions($u);return $u;
}
function admin(array $u): void {requirePermission($u,'importar');}
function selectedLote(): ?array {
    $id=$_GET['lote']??'';
    return $id ? (query("SELECT * FROM lotes WHERE id=? AND estado='aplicado'",[$id])->fetch() ?: null) : (query("SELECT * FROM lotes WHERE estado='aplicado' ORDER BY actualizado DESC LIMIT 1")->fetch() ?: null);
}
function resolutionInfo(string $lote): ?array {
    static $cache=[];
    if(!array_key_exists($lote,$cache)){$r=query('SELECT resumen FROM lotes_resoluciones WHERE lote_id=?',[$lote])->fetchColumn();$cache[$lote]=$r?json_decode($r,true):null;}
    return $cache[$lote];
}
function exceptionSql(string $table,string $alias,string $pk): string {
    return "(SELECT GROUP_CONCAT(CONCAT(h.campo, ': ',h.valor_original,' [',hr.accion,']') ORDER BY h.campo SEPARATOR '; ') FROM hallazgos h JOIN hallazgos_resoluciones hr ON hr.hallazgo_id=h.id WHERE h.lote_id=$alias.lote_id AND h.tabla='$table' AND h.id_legado=$alias.$pk)";
}
function reportQuery(string $lote,array $filters): array {
    $where=['i.lote_id=?'];$args=[$lote];
    foreach(['cuenta'=>'i.CLIENTE_CUENTA_ID','area'=>'i.AREA_ID','prestador'=>'r.PRESTADOR_ID','chofer'=>'r.CHOFER_ID','cliente'=>'c.CLIENTE_ID'] as $key=>$col) {
        if(($filters[$key]??'')!=='') { if(!ctype_digit((string)$filters[$key])) throw new InvalidArgumentException('Filtro inválido.'); $where[]="$col=?";$args[]=$filters[$key]; }
    }
    foreach(['desde'=>'>=','hasta'=>'<'] as $key=>$op) {
        if(($filters[$key]??'')!=='') {
            $date=DateTimeImmutable::createFromFormat('!Y-m-d',(string)$filters[$key]);
            if(!$date || $date->format('Y-m-d')!==$filters[$key]) throw new InvalidArgumentException('Fecha inválida.');
            $where[]="i.FECHA_HORA $op ?";$args[]=$key==='hasta'?$date->modify('+1 day')->format('Y-m-d'):$date->format('Y-m-d');
        }
    }
    if(($filters['desde']??'') && ($filters['hasta']??'') && $filters['desde']>$filters['hasta']) throw new InvalidArgumentException('El período está invertido.');
    $sql='SELECT i.INFORME_SERVICIO_ID, i.PEDIDO_SERVICIO_ID, i.FECHA_HORA, c.CLIENTE_ID, c.NOMBRE CLIENTE, q.CLIENTE_CUENTA_ID, q.NOMBRE CUENTA, a.NOMBRE AREA, i.PEDIDO_POR, r.IS_SERVICIO_ID, r.PRESTADOR_ID, p.NOMBRE PRESTADOR, r.CHOFER_ID, ch.NOMBRE CHOFER, s.NOMBRE SERVICIO, r.FECHA FECHA_SERVICIO, r.INICIO, r.FIN, r.DESCRIPCION, r.TOTAL, r.TOTAL_A_FACTURAR, r.TOTAL_COMISION, r.IVA, r.PRESTADOR_A_COBRAR, r.PRESTADOR_COBRADO FROM op_INFORMES_SERVICIOS i JOIN op_CLIENTES_CUENTAS q ON q.lote_id=i.lote_id AND q.CLIENTE_CUENTA_ID=i.CLIENTE_CUENTA_ID LEFT JOIN op_CLIENTES c ON c.lote_id=q.lote_id AND c.CLIENTE_ID=q.CLIENTE_ID LEFT JOIN op_AREAS a ON a.lote_id=i.lote_id AND a.AREA_ID=i.AREA_ID LEFT JOIN op_IS_SERVICIOS r ON r.lote_id=i.lote_id AND r.INFORME_SERVICIO_ID=i.INFORME_SERVICIO_ID LEFT JOIN op_PRESTADORES p ON p.lote_id=r.lote_id AND p.PRESTADOR_ID=r.PRESTADOR_ID LEFT JOIN op_CHOFERES ch ON ch.lote_id=r.lote_id AND ch.CHOFER_ID=r.CHOFER_ID LEFT JOIN op_SERVICIOS s ON s.lote_id=r.lote_id AND s.SERVICIO_ID=r.SERVICIO_ID WHERE '.implode(' AND ',$where).' ORDER BY i.FECHA_HORA,i.INFORME_SERVICIO_ID,r.IS_SERVICIO_ID';
    if(resolutionInfo($lote))$sql=str_replace(' FROM op_INFORMES_SERVICIOS i', ', '.exceptionSql('INFORMES_SERVICIOS','i','INFORME_SERVICIO_ID').' EXCEPCIONES_INFORME, '.exceptionSql('IS_SERVICIOS','r','IS_SERVICIO_ID').' EXCEPCIONES_RENGLON FROM op_INFORMES_SERVICIOS i',$sql);
    return [$sql,$args];
}

require_once __DIR__.'/seguridad.php';
require_once __DIR__.'/mi_perfil.php';
require_once __DIR__.'/movil_api.php';
require_once __DIR__.'/movil_admin.php';

require_once __DIR__.'/movil_comprobantes.php';

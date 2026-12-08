<?php
declare(strict_types=1);
final class MobileError extends RuntimeException {public function __construct(public int $status,public string $safeCode,string $message){parent::__construct($message);}}
function mobileAudit(string $event,array $detail=[],?int $uid=null,?int $device=null,?int $actor=null): void {
 query('INSERT INTO movil_auditoria(actor_id,usuario_id,dispositivo_id,evento,detalle,ejecucion) VALUES(?,?,?,?,?,?)',[$actor,$uid,$device,$event,json_encode($detail,JSON_UNESCAPED_UNICODE),$GLOBALS['execution']??bin2hex(random_bytes(16))]);
}
function mobileFail(int $status,string $code,string $message): never {throw new MobileError($status,$code,$message);}
function mobileInput(array $data,string $field,int $max,bool $required=true): string {
 $v=$data[$field]??'';if(!is_string($v)||preg_match('//u',$v)!==1||preg_match_all('/./us',$v)>$max||preg_match('/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/',$v)||($required&&trim($v)===''))mobileFail(422,'DATOS_INVALIDOS','Revisá el campo '.$field.'.');return trim($v);
}
function mobileUuid(string $uuid): bool {return (bool)preg_match('/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/',$uuid);}
function mobileConfig(): array {return query('SELECT * FROM movil_config WHERE id=1')->fetch();}
function mobileLogin(array $data,array $config): array {
 $login=strtolower(mobileInput($data,'usuario',190));$pw=$data['password']??'';if(!is_string($pw)||strlen($pw)>72)mobileFail(401,'CREDENCIALES_INVALIDAS','Usuario o contraseña incorrectos.');
 $key=hash('sha256','movil|'.$login.'|'.($_SERVER['REMOTE_ADDR']??''));
 $limit=query('SELECT fallos,hasta>UTC_TIMESTAMP() bloqueado FROM login_intentos WHERE clave=?',[$key])->fetch();if($limit&&$limit['fallos']>=5&&$limit['bloqueado'])mobileFail(429,'INTENTOS_AGOTADOS','Esperá 15 minutos antes de volver a intentar.');
 $u=query('SELECT * FROM usuarios WHERE (email=? OR usuario=?) AND activo=1 AND (acceso_hasta IS NULL OR acceso_hasta>UTC_TIMESTAMP(4))',[$login,$login])->fetch();
 if(!$u||!password_verify($pw,$u['password_hash'])){
  query('INSERT INTO login_intentos(clave,fallos,hasta) VALUES(?,1,DATE_ADD(UTC_TIMESTAMP(),INTERVAL 15 MINUTE)) ON DUPLICATE KEY UPDATE fallos=IF(hasta<UTC_TIMESTAMP(),1,fallos+1),hasta=DATE_ADD(UTC_TIMESTAMP(),INTERVAL 15 MINUTE)',[$key]);mobileAudit('login_fallido');mobileFail(401,'CREDENCIALES_INVALIDAS','Usuario o contraseña incorrectos.');
 }
 unset($pw);query('DELETE FROM login_intentos WHERE clave=?',[$key]);
 if($u['requiere_cambio'])mobileFail(428,'CAMBIO_PASSWORD','Cambiá primero tu contraseña desde Mi cuenta en la web.');
 if(!in_array('movil',effectivePermissions($u),true))mobileFail(403,'SIN_PERMISO_MOVIL','La cuenta no tiene acceso Android.');
 if(($data['perfil']??'chofer')!=='chofer')mobileFail(422,'PERFIL_NO_IMPLEMENTADO','Este piloto sólo habilita el perfil chofer.');
 $binding=query("SELECT v.* FROM movil_vinculos v JOIN lotes l ON l.id=v.lote_id AND l.estado='aplicado' WHERE v.usuario_id=? AND v.perfil='chofer' AND v.activo=1",[$u['id']])->fetch();if(!$binding){mobileAudit('acceso_sin_vinculo',[],(int)$u['id']);mobileFail(403,'SIN_VINCULO','Tus credenciales son correctas. Administración debe vincular tu cuenta con un chofer y un lote antes del primer ingreso.');}
 $version=$data['version_codigo']??0;if(!is_int($version)||$version<$config['version_minima'])mobileFail(426,'ACTUALIZAR_APP','Descargá una versión vigente desde la web.');
 $install=mobileInput($data,'instalacion',36);if(!mobileUuid($install))mobileFail(422,'INSTALACION_INVALIDA','Identificador de instalación inválido.');
 $name=mobileInput($data,'dispositivo',100);$os=mobileInput($data,'plataforma',40);
 db()->beginTransaction();try{
  query('SELECT id FROM usuarios WHERE id=? FOR UPDATE',[$u['id']])->fetchColumn();
  $device=query('SELECT * FROM movil_dispositivos WHERE usuario_id=? AND instalacion=? FOR UPDATE',[$u['id'],$install])->fetch();
  if(!$device){
   if((int)query('SELECT COUNT(*) FROM movil_dispositivos WHERE usuario_id=?',[$u['id']])->fetchColumn()>=10)mobileFail(429,'LIMITE_DISPOSITIVOS','Administración debe revisar tus dispositivos registrados.');
   query('INSERT INTO movil_dispositivos(usuario_id,instalacion,nombre,plataforma,version_codigo) VALUES(?,?,?,?,?)',[$u['id'],$install,$name,$os,$version]);$id=(int)db()->lastInsertId();$device=query('SELECT * FROM movil_dispositivos WHERE id=?',[$id])->fetch();mobileAudit('dispositivo_registrado',[],(int)$u['id'],$id);
  }else query('UPDATE movil_dispositivos SET nombre=?,plataforma=?,version_codigo=?,ultimo_acceso=UTC_TIMESTAMP(4) WHERE id=?',[$name,$os,$version,$device['id']]);
  if($device['estado']!=='autorizado'){
   db()->commit();if($device['estado']==='bloqueado')mobileFail(403,'DISPOSITIVO_BLOQUEADO','El dispositivo fue bloqueado por administración.');
   return ['pendiente'=>true,'dispositivo_id'=>(int)$device['id'],'mensaje'=>'Dispositivo pendiente de autorización. Informá el ID #'.$device['id'].' a administración.'];
  }
  query('UPDATE movil_sesiones SET revocada=UTC_TIMESTAMP(4) WHERE dispositivo_id=? AND revocada IS NULL',[$device['id']]);
  $id=bin2hex(random_bytes(16));$secret=bin2hex(random_bytes(32));$until=new DateTimeImmutable('+12 hours',new DateTimeZone('UTC'));if($u['acceso_hasta']&&new DateTimeImmutable($u['acceso_hasta'],new DateTimeZone('UTC'))<$until)$until=new DateTimeImmutable($u['acceso_hasta'],new DateTimeZone('UTC'));
  query('INSERT INTO movil_sesiones(id,usuario_id,dispositivo_id,vinculo_id,token_hash,auth_version,version_codigo,vence) VALUES(?,?,?,?,?,?,?,?)',[$id,$u['id'],$device['id'],$binding['id'],hash('sha256',$secret),$u['auth_version'],$version,$until->format('Y-m-d H:i:s')]);
  mobileAudit('login_correcto',['sesion'=>$id],(int)$u['id'],(int)$device['id']);db()->commit();return ['token'=>$id.'.'.$secret,'vence_utc'=>$until->format('Y-m-d\TH:i:s\Z'),'perfil'=>'chofer','api_version'=>1];
 }catch(Throwable $e){if(db()->inTransaction())db()->rollBack();throw $e;}
}
function mobileSession(array $config): array {
 $header=$_SERVER['HTTP_AUTHORIZATION']??'';if(!preg_match('/^Bearer ([a-f0-9]{32})\.([a-f0-9]{64})$/',$header,$m))mobileFail(401,'SESION_REQUERIDA','Ingresá nuevamente.');
 $s=query("SELECT s.*,u.nombre,u.email,u.tema,u.rol,u.perfil_id,u.auth_version version_actual,u.activo usuario_activo,u.acceso_hasta,u.requiere_cambio,d.estado dispositivo_estado,v.perfil,v.lote_id,v.chofer_id,v.activo vinculo_activo,l.estado lote_estado,c.NOMBRE chofer_nombre FROM movil_sesiones s JOIN usuarios u ON u.id=s.usuario_id JOIN movil_dispositivos d ON d.id=s.dispositivo_id JOIN movil_vinculos v ON v.id=s.vinculo_id JOIN lotes l ON l.id=v.lote_id JOIN op_CHOFERES c ON c.lote_id=v.lote_id AND c.CHOFER_ID=v.chofer_id WHERE s.id=?",[$m[1]])->fetch();
 if(!$s||!hash_equals($s['token_hash'],hash('sha256',$m[2])))mobileFail(401,'SESION_INVALIDA','Ingresá nuevamente.');
 $expiry=query('SELECT vence>UTC_TIMESTAMP(4) vigente FROM movil_sesiones WHERE id=?',[$s['id']])->fetchColumn();
 $accountExpiry=!$s['acceso_hasta']||new DateTimeImmutable($s['acceso_hasta'],new DateTimeZone('UTC'))>new DateTimeImmutable('now',new DateTimeZone('UTC'));
 $perms=effectivePermissions(['id'=>$s['usuario_id'],'perfil_id'=>$s['perfil_id'],'rol'=>$s['rol']]);
 if(!$expiry||$s['revocada']||!$accountExpiry||!$s['usuario_activo']||$s['requiere_cambio']||$s['version_actual']!=$s['auth_version']||$s['dispositivo_estado']!=='autorizado'||!$s['vinculo_activo']||$s['lote_estado']!=='aplicado'||!in_array('movil',$perms,true)){
  if(!$s['revocada']){query('UPDATE movil_sesiones SET revocada=UTC_TIMESTAMP(4) WHERE id=?',[$s['id']]);mobileAudit('sesion_invalidada',[],(int)$s['usuario_id'],(int)$s['dispositivo_id']);}
  mobileFail(401,'SESION_REVOCADA','El acceso venció o fue revocado. Ingresá nuevamente.');
 }
 if($s['version_codigo']<$config['version_minima'])mobileFail(426,'ACTUALIZAR_APP','Descargá la versión vigente desde la web.');
 if($s['perfil']!=='chofer')mobileFail(403,'PERFIL_NO_IMPLEMENTADO','Perfil no habilitado en este piloto.');
 query('UPDATE movil_sesiones SET ultimo_acceso=UTC_TIMESTAMP(4) WHERE id=?',[$s['id']]);return $s;
}
function mobileServices(array $s,string $type,int $id=0): array {
 if(!in_array($type,['pedido','renglon'],true))mobileFail(422,'TIPO_INVALIDO','Referencia inválida.');
 if($type==='pedido'){$sql="SELECT p.PEDIDO_SERVICIO_ID id,'pedido' tipo,p.FECHA_HORA fecha,p.DESCRIPCION descripcion,p.PERIODO_APROXIMADO periodo,p.PEDIDO_POR solicitado_por,p.TELEFONOS contacto,q.NOMBRE cuenta,c.NOMBRE cliente,p.AREA_ID FROM op_PEDIDOS_SERVICIOS p JOIN op_CLIENTES_CUENTAS q ON q.lote_id=p.lote_id AND q.CLIENTE_CUENTA_ID=p.CLIENTE_CUENTA_ID LEFT JOIN op_CLIENTES c ON c.lote_id=q.lote_id AND c.CLIENTE_ID=q.CLIENTE_ID WHERE p.lote_id=? AND p.CHOFER_ID=?";$key='p.PEDIDO_SERVICIO_ID';$order='p.FECHA_HORA';}
 else{$sql="SELECT r.IS_SERVICIO_ID id,'renglon' tipo,r.FECHA fecha,r.DESCRIPCION descripcion,r.INICIO inicio_historico,r.FIN fin_historico,i.PEDIDO_POR solicitado_por,i.TELEFONOS contacto,q.NOMBRE cuenta,c.NOMBRE cliente,r.INFORME_SERVICIO_ID FROM op_IS_SERVICIOS r LEFT JOIN op_INFORMES_SERVICIOS i ON i.lote_id=r.lote_id AND i.INFORME_SERVICIO_ID=r.INFORME_SERVICIO_ID LEFT JOIN op_CLIENTES_CUENTAS q ON q.lote_id=i.lote_id AND q.CLIENTE_CUENTA_ID=i.CLIENTE_CUENTA_ID LEFT JOIN op_CLIENTES c ON c.lote_id=q.lote_id AND c.CLIENTE_ID=q.CLIENTE_ID WHERE r.lote_id=? AND r.CHOFER_ID=?";$key='r.IS_SERVICIO_ID';$order='r.FECHA';}
 $args=[$s['lote_id'],$s['chofer_id']];if($id){$sql.=' AND '.$key.'=?';$args[]=$id;}
 $after=$_GET['antes_id']??'';if(!$id&&$after!==''){if(!ctype_digit((string)$after))mobileFail(422,'PAGINA_INVALIDA','Página inválida.');$sql.=' AND '.$key.'<?';$args[]=$after;}
 $rows=query($sql.' ORDER BY '.$key.' DESC LIMIT '.($id?'1':'51'),$args)->fetchAll();
 if($id&&!$rows)mobileFail(404,'SERVICIO_NO_ASIGNADO','No existe un servicio asignado con esa referencia.');
 foreach($rows as &$row){$row['id']=(string)$row['id'];if($id){$table=$type==='pedido'?'PEDIDOS_SERVICIOS':'IS_SERVICIOS';$row['excepciones']=query('SELECT h.campo,h.valor_original,hr.accion FROM hallazgos h JOIN hallazgos_resoluciones hr ON hr.hallazgo_id=h.id WHERE h.lote_id=? AND h.tabla=? AND h.id_legado=?',[$s['lote_id'],$table,$id])->fetchAll();}}unset($row);
 return $rows;
}
function mobileEvent(array $s,array $data,array $images=[]): array {
 if(mobileInput($data,'lote_id',32)!==$s['lote_id'])mobileFail(409,'LOTE_CAMBIO','La novedad pertenece a otro respaldo. Revisala con operaciones.');
 $key=mobileInput($data,'clave_cliente',36);if(!mobileUuid($key))mobileFail(422,'CLAVE_INVALIDA','Clave de reintento inválida.');
 $type=mobileInput($data,'referencia_tipo',10);$ref=$data['referencia_id']??'';if(!is_scalar($ref)||!ctype_digit((string)$ref)||(int)$ref<1)mobileFail(422,'REFERENCIA_INVALIDA','Referencia inválida.');mobileServices($s,$type,(int)$ref);
 $event=mobileInput($data,'tipo',20);if(!in_array($event,($images?['comprobante']:['inicio','fin','incidencia']),true))mobileFail(422,'EVENTO_INVALIDO','Tipo de novedad inválido.');
 $text=mobileInput($data,'texto',1000,$event==='incidencia');$time=mobileInput($data,'ocurrido_en',40);$parsed=DateTimeImmutable::createFromFormat('!Y-m-d\TH:i:sP',str_replace('Z','+00:00',$time));$errors=DateTimeImmutable::getLastErrors();if(!$parsed||($errors&&($errors['warning_count']||$errors['error_count'])))mobileFail(422,'FECHA_INVALIDA','Fecha de dispositivo inválida.');
 $hashData=[$type,(string)$ref,$event,$text,$time];if($images)$hashData[]=array_column($images,'sha256');$hash=hash('sha256',json_encode($hashData,JSON_UNESCAPED_UNICODE));
 db()->beginTransaction();try{
  $deviceState=query('SELECT estado FROM movil_dispositivos WHERE id=? FOR UPDATE',[$s['dispositivo_id']])->fetchColumn();
  $sessionState=query('SELECT revocada,vence>UTC_TIMESTAMP(4) vigente FROM movil_sesiones WHERE id=? FOR UPDATE',[$s['id']])->fetch();
  if($deviceState!=='autorizado'||!$sessionState||$sessionState['revocada']||!$sessionState['vigente'])mobileFail(401,'SESION_REVOCADA','El acceso venció o fue revocado.');
  $prior=query('SELECT id,payload_hash,estado FROM movil_eventos WHERE dispositivo_id=? AND clave_cliente=?',[$s['dispositivo_id'],$key])->fetch();
  if($prior){if(!hash_equals($prior['payload_hash'],$hash))mobileFail(409,'CLAVE_REUTILIZADA','La clave de reintento corresponde a otra novedad.');db()->commit();return ['id'=>$prior['id'],'estado'=>$prior['estado'],'reintento'=>true];}
  $id=bin2hex(random_bytes(16));query('INSERT INTO movil_eventos(id,usuario_id,dispositivo_id,lote_id,chofer_id,clave_cliente,referencia_tipo,referencia_id,tipo,texto,ocurrido_cliente,payload_hash) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',[$id,$s['usuario_id'],$s['dispositivo_id'],$s['lote_id'],$s['chofer_id'],$key,$type,$ref,$event,$text,$time,$hash]);
  foreach($images as $i=>$image){query('INSERT INTO movil_comprobantes(id,evento_id,orden,mime,ancho,alto,bytes,sha256,contenido) VALUES(?,?,?,?,?,?,?,?,?)',[bin2hex(random_bytes(16)),$id,$i+1,$image['mime'],$image['ancho'],$image['alto'],$image['bytes'],$image['sha256'],$image['contenido']]);}if($images)mobileAudit('comprobante_recibido',['id'=>$id,'imagenes'=>count($images),'huellas'=>array_column($images,'sha256')],(int)$s['usuario_id'],(int)$s['dispositivo_id']);
  mobileAudit('novedad_recibida',['id'=>$id,'tipo'=>$event,'referencia_tipo'=>$type,'referencia_id'=>(string)$ref],(int)$s['usuario_id'],(int)$s['dispositivo_id']);db()->commit();return ['id'=>$id,'estado'=>'pendiente','reintento'=>false];
 }catch(Throwable $e){if(db()->inTransaction())db()->rollBack();throw $e;}
}
function mobileApi(): never {
 header('Content-Type: application/json; charset=utf-8');header('Cache-Control: no-store');header('X-Request-ID: '.$GLOBALS['execution']);
 try{
  $action=$_GET['accion']??'';if(!is_string($action))mobileFail(422,'ACCION_INVALIDA','Acción inválida.');
  $mutating=in_array($action,['login','novedad','comprobante','logout'],true);if($_SERVER['REQUEST_METHOD']!==($mutating?'POST':'GET'))mobileFail(405,'METODO_INVALIDO','Método no permitido.');
  $bodyLimit=$action==='comprobante'?11534336:16384;$data=[];if($mutating){if((int)($_SERVER['CONTENT_LENGTH']??0)>$bodyLimit)mobileFail(413,'CUERPO_GRANDE','La solicitud es demasiado grande.');$raw=file_get_contents('php://input',false,null,0,$bodyLimit+1);if(strlen($raw)>$bodyLimit)mobileFail(413,'CUERPO_GRANDE','La solicitud es demasiado grande.');$data=json_decode($raw,true);if(!is_array($data))mobileFail(422,'JSON_INVALIDO','Solicitud JSON inválida.');}
  $config=mobileConfig();if(!$config['habilitado']&&$action!=='logout')mobileFail(503,'MOVIL_SUSPENDIDO','El acceso móvil está suspendido por administración.');
  if($action==='login'){$result=mobileLogin($data,$config);http_response_code(isset($result['pendiente'])?202:200);}
  else{
   $s=mobileSession($config);if($action==='imagen')mobileImage((string)($_GET['id']??''),$s);
   $result=match($action){
    'me'=>['api_version'=>1,'usuario'=>['id'=>(string)$s['usuario_id'],'nombre'=>$s['nombre'],'tema'=>$s['tema']],'perfil'=>$s['perfil'],'chofer'=>['id'=>(string)$s['chofer_id'],'nombre'=>$s['chofer_nombre']],'lote'=>$s['lote_id'],'capacidades'=>['servicios.consultar','novedades.enviar','novedades.consultar','comprobantes.enviar','comprobantes.consultar'],'aviso'=>$config['aviso']],
    'servicios'=>(function()use($s){$type=$_GET['tipo']??'renglon';$rows=mobileServices($s,(string)$type);$more=count($rows)>50;if($more)array_pop($rows);mobileAudit('servicios_consultados',['tipo'=>$type,'cantidad'=>count($rows)],(int)$s['usuario_id'],(int)$s['dispositivo_id']);return ['items'=>$rows,'siguiente'=>$more?end($rows)['id']:null];})(),
    'detalle'=>(function()use($s){$id=$_GET['id']??'';if(!is_scalar($id)||!ctype_digit((string)$id)||(int)$id<1)mobileFail(422,'ID_INVALIDO','Identificador inválido.');return ['item'=>mobileServices($s,(string)($_GET['tipo']??''),(int)$id)[0]];})(),
    'novedad'=>mobileEvent($s,$data),
    'comprobante'=>mobileEvent($s,array_replace($data,['tipo'=>'comprobante']),mobileReceiptImages($data)),
    'novedades'=>['items'=>array_map(function($r){$r['imagenes']=mobileReceiptMeta($r['id']);return $r;},query('SELECT id,referencia_tipo,referencia_id,tipo,texto,ocurrido_cliente,recibido,estado,nota_revision FROM movil_eventos WHERE usuario_id=? AND lote_id=? AND chofer_id=? ORDER BY recibido DESC LIMIT 50',[$s['usuario_id'],$s['lote_id'],$s['chofer_id']])->fetchAll())],
    'logout'=>(function()use($s){query('UPDATE movil_sesiones SET revocada=UTC_TIMESTAMP(4) WHERE id=?',[$s['id']]);mobileAudit('logout',[],(int)$s['usuario_id'],(int)$s['dispositivo_id']);return ['cerrada'=>true];})(),
    default=>throw new MobileError(404,'ACCION_INEXISTENTE','Acción no disponible en esta versión.')
   };
  }
  echo json_encode(['ok'=>true,'datos'=>$result,'ejecucion'=>$GLOBALS['execution']],JSON_UNESCAPED_UNICODE|JSON_INVALID_UTF8_SUBSTITUTE);
 }catch(MobileError $e){http_response_code($e->status);echo json_encode(['ok'=>false,'codigo'=>$e->safeCode,'mensaje'=>$e->getMessage(),'ejecucion'=>$GLOBALS['execution']],JSON_UNESCAPED_UNICODE);}
 catch(Throwable $e){error_log('FRAGA-MOVIL '.$GLOBALS['execution'].' '.get_class($e));http_response_code(500);echo json_encode(['ok'=>false,'codigo'=>'ERROR_INTERNO','mensaje'=>'No se pudo completar la solicitud. Informá el ID de ejecución.','ejecucion'=>$GLOBALS['execution']]);}exit;
}

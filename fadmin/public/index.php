<?php
declare(strict_types=1);
require __DIR__.'/../src/bootstrap.php';require __DIR__.'/../src/xlsx.php';require __DIR__.'/../src/consultas.php';require __DIR__.'/../src/recepcion.php';
header('Cache-Control: no-store');header('X-Content-Type-Options: nosniff');header('Referrer-Policy: same-origin');
header("Content-Security-Policy: default-src 'self'; style-src 'self'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'self' http://192.168.89.245");
$execution=bin2hex(random_bytes(16));
try {
 if(in_array($_GET['p']??'',['logo','texture'],true)){
  if(!in_array($_SERVER['REQUEST_METHOD'],['GET','HEAD'],true)){http_response_code(405);exit;}
  $isLogo=($_GET['p']==='logo');$logo=__DIR__.'/assets/'.($isLogo?'fraga-logo.png':'gema-grain.svg');header('Content-Type: '.($isLogo?'image/png':'image/svg+xml'));header('Cache-Control: public, max-age=86400');header('X-Content-Type-Options: nosniff');header('Content-Length: '.filesize($logo));if($_SERVER['REQUEST_METHOD']!=='HEAD')readfile($logo);exit;
 }
 if(($_GET['p']??'')==='api_movil')mobileApi();
 sessionStart();$u=user();$page=(string)($_GET['p']??'inicio');$notice='';$securityError=null;
 if($u&&$u['requiere_cambio']&&($_GET['p']??'')!=='mi_clave'&&!in_array($_POST['action']??'', ['logout','mi_password'],true))redirect(['p'=>'mi_clave']);
 if($u&&$_SERVER['REQUEST_METHOD']==='GET'&&!isset($_GET['p'])&&accessHome($u['permisos'])!=='inicio')redirect(['p'=>accessHome($u['permisos'])]);
 if($_SERVER['REQUEST_METHOD']==='POST') {
  checkCsrf();$action=$_POST['action']??'';
  if($action==='login') {
   $email=strtolower(trim((string)($_POST['email']??'')));$key=hash('sha256',$email.'|'.($_SERVER['REMOTE_ADDR']??''));
   $limited=query('SELECT fallos,hasta>UTC_TIMESTAMP() bloqueado FROM login_intentos WHERE clave=?',[$key])->fetch();
   if($limited && $limited['fallos']>=5 && $limited['bloqueado']) { $notice='Demasiados intentos. Esperá 15 minutos.'; }
   else {
    $found=query('SELECT * FROM usuarios WHERE (email=? OR usuario=?) AND activo=1 AND (acceso_hasta IS NULL OR acceso_hasta>UTC_TIMESTAMP(4))',[$email,$email])->fetch();
    $valid=password_verify((string)($_POST['password']??''),$found['password_hash']??'$2y$10$92IXUNpkjO0rOQ5byMi.Ye4oKoEa3Ro9llC/.og/at2uheWG/igi');
    if($found && $valid && effectivePermissions($found)) { session_regenerate_id(true);$_SESSION['uid']=$found['id'];$_SESSION['auth_version']=(int)$found['auth_version'];$_SESSION['csrf']=bin2hex(random_bytes(32));query('DELETE FROM login_intentos WHERE clave=?',[$key]);query('UPDATE usuarios SET ultimo_acceso=UTC_TIMESTAMP(4) WHERE id=?',[$found['id']]);audit('login');redirect(['p'=>$found['requiere_cambio']?'mi_clave':accessHome(effectivePermissions($found))]); }
    query('INSERT INTO login_intentos(clave,fallos,hasta) VALUES(?,1,DATE_ADD(UTC_TIMESTAMP(),INTERVAL 15 MINUTE)) ON DUPLICATE KEY UPDATE fallos=IF(hasta<UTC_TIMESTAMP(),1,fallos+1),hasta=DATE_ADD(UTC_TIMESTAMP(),INTERVAL 15 MINUTE)',[$key]);$notice='Usuario o contraseña incorrectos.';
   }
  } else {
   if(!$u) {http_response_code(401);exit('Ingresá nuevamente.');}
   if($action==='logout') {audit('logout');$_SESSION=[];session_regenerate_id(true);redirect();}
   if($action==='mobile_admin'){
    try{mobileAdminPost($u);}catch(InvalidArgumentException $ex){$securityError=$ex->getMessage();http_response_code(422);$page='movil_admin';}
   }elseif(is_string($action)&&str_starts_with($action,'seguridad_')){
    try{accessPost($u);}catch(InvalidArgumentException $ex){$securityError=$ex->getMessage();http_response_code(422);$page=in_array($_POST['entidad']??'', ['usuarios','grupos','perfiles'],true)?$_POST['entidad']:'usuarios';}
   }elseif($action==='mi_perfil_guardar'){
    try{ownProfilePost($u);}catch(InvalidArgumentException $ex){$securityError=$ex->getMessage();http_response_code(422);$page='mi_perfil';}
   }elseif($action==='mi_password'){
    try{ownPasswordPost($u);}catch(InvalidArgumentException $ex){$securityError=$ex->getMessage();http_response_code(422);$page='mi_clave';}
   }else{
   admin($u);
   if($action==='upload') {
    $file=$_FILES['fdb']??[];$limit=(int)env('MAX_UPLOAD_BYTES','67108864');
    if(($file['error']??UPLOAD_ERR_NO_FILE)!==UPLOAD_ERR_OK || !is_uploaded_file($file['tmp_name']??'') || ($file['size']??0)<1024 || $file['size']>$limit || strtolower(pathinfo($file['name']??'',PATHINFO_EXTENSION))!=='fdb') throw new InvalidArgumentException('Cargá un archivo .fdb entre 1 KB y '.($limit/1048576).' MB.');
    $hash=hash_file('sha256',$file['tmp_name']);$existing=query('SELECT id,estado,vence<UTC_TIMESTAMP() vencido FROM lotes WHERE sha256=?',[$hash])->fetch();
    if($existing) {
     if($existing['estado']!=='aplicado' && $existing['vencido']) {
      $dest=env('UPLOAD_DIR','/work/uploads').'/'.$existing['id'].'.fdb';
      if(!move_uploaded_file($file['tmp_name'],$dest)) throw new RuntimeException('Upload');chmod($dest,0600);
      query("UPDATE lotes SET estado='recepcion',tarea='diagnosticar',progreso=0,error_codigo=NULL,diagnostico=NULL,conciliacion=NULL,vence=DATE_ADD(UTC_TIMESTAMP(),INTERVAL 24 HOUR),actualizado=UTC_TIMESTAMP(4) WHERE id=? AND estado<>'aplicado'",[$existing['id']]);audit('recepcion_renovada',$existing['id']);
     }
     redirect(['p'=>'importacion','id'=>$existing['id']]);
    }
    $id=bin2hex(random_bytes(16));$dir=env('UPLOAD_DIR','/work/uploads');
    if(!is_dir($dir)||!is_writable($dir)) throw new RuntimeException('Storage');
    $dest=$dir.'/'.$id.'.fdb';
    if(!move_uploaded_file($file['tmp_name'],$dest)) throw new RuntimeException('Upload');chmod($dest,0600);
    try { query("INSERT INTO lotes(id,sha256,operador_id,operador_perfil,estado,vence) VALUES(?,?,?,?,'recepcion',DATE_ADD(UTC_TIMESTAMP(),INTERVAL 24 HOUR))",[$id,$hash,$u['id'],$u['rol']]);query('UPDATE lotes SET archivo_nombre=? WHERE id=?',[substr(basename($file['name']),0,255),$id]);audit('recepcion',$id); }
    catch(Throwable $ex) {unlink($dest);throw $ex;}redirect(['p'=>'importacion','id'=>$id]);
   }
   $id=(string)($_POST['id']??'');
   if($action==='apply') {
    $s=query("UPDATE lotes SET estado='carga',tarea='aplicar',progreso=0,actualizado=UTC_TIMESTAMP(4) WHERE id=? AND estado='listo' AND recepcion_completa=1 AND calidad_bloqueos=0 AND mapeo_version='relevamiento-2-v4' AND vence>UTC_TIMESTAMP() AND JSON_UNQUOTE(JSON_EXTRACT(diagnostico,'$.estado'))='diagnostico'",[$id]);
    if($s->rowCount()!==1) throw new InvalidArgumentException('El lote no está listo o venció.');audit('carga_confirmada',$id);
   } elseif($action==='rediagnose') {
    $s=query("UPDATE lotes SET estado='recepcion',tarea='diagnosticar',error_codigo=NULL,progreso=0,actualizado=UTC_TIMESTAMP(4) WHERE id=? AND estado IN ('listo','revision','error') AND vence>UTC_TIMESTAMP()",[$id]);
    if($s->rowCount()!==1)throw new InvalidArgumentException('No se puede diagnosticar este lote o su archivo venció.');audit('rediagnostico_solicitado',$id);
   } elseif($action==='retry') {
    $s=query("UPDATE lotes SET estado=IF(tarea='aplicar','carga','recepcion'),error_codigo=NULL,actualizado=UTC_TIMESTAMP(4) WHERE id=? AND estado='error' AND vence>UTC_TIMESTAMP()",[$id]);
    if($s->rowCount()!==1) throw new InvalidArgumentException('El lote no se puede reintentar.');audit('reintento',$id);
   } else throw new InvalidArgumentException('Acción inválida.');
   redirect(['p'=>'importacion','id'=>$id]);
   }
  }
 }
 if(!$u) { ?>
 <!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Ingresar · Fletes Fraga</title><link rel="stylesheet" href="style.css?v=10"><body><div class="login"><div class="brand loginbrand"><img class="brand-logo" src="index.php?p=logo&amp;v=1" alt="FRAGA TRANSPORTES" width="144" height="104"><small>TRANSPORTES · FLETES WEB</small></div><section class="card"><div class="eyebrow">Espacio de trabajo</div><h1>Bienvenido</h1><p class="muted">Ingresá para consultar la operación de Transportes Fraga.</p><?php if($notice):?><p class="card error"><?=e($notice)?></p><?php endif?><form method="post"><?=csrf()?><input type="hidden" name="action" value="login"><label>Usuario o correo electrónico<input type="text" name="email" required autocomplete="username"></label><label>Contraseña<input type="password" name="password" required autocomplete="current-password"></label><button>Ingresar</button></form></section><p class="muted">Aplicación interna · Acceso autorizado</p></div></body></html>
 <?php exit; }
 $labels=['inicio'=>'Resumen','CLIENTES'=>'Clientes','CLIENTES_CUENTAS'=>'Cuentas','PEDIDOS_SERVICIOS'=>'Pedidos','informes'=>'Informes de servicios','AREAS'=>'Áreas','PRESTADORES'=>'Prestadores','PRESTACIONES'=>'Prestaciones','SERVICIOS'=>'Servicios','TARIFAS'=>'Tarifas','TARIFAS_PRECIOS'=>'Precios','CHOFERES'=>'Choferes','TIPOS_CONTRIBUYENTES'=>'Tipos de contribuyentes','PROVINCIAS'=>'Provincias','ALICUOTAS_IVA'=>'Alícuotas de IVA','EMPRESAS'=>'Empresas','ITEMS'=>'Ítems','GASTOS'=>'Gastos','LIQUIDACIONES'=>'Liquidaciones históricas','IS_SERVICIOS'=>'Renglones de servicios','INFORMES_SERVICIOS'=>'Cabeceras de informes','resumen_cliente'=>'Resumen por cliente','resumen_prestador'=>'Resumen por prestador','resumen_chofer'=>'Resumen por chofer','recepcion'=>'Recepción y hallazgos','recibido'=>'Registro recibido','FACTURAS'=>'Facturas históricas','FACTURAS_ITEMS'=>'Ítems de facturas','FACTURAS_IVA'=>'IVA de facturas','PUNTOS_DE_VENTA'=>'Puntos de venta','COMPROBANTES_NUMERACION'=>'Numeración histórica','importacion'=>'Importación FDB','usuarios'=>'Usuarios del sistema','grupos'=>'Grupos de usuarios','perfiles'=>'Perfiles de acceso','accesos_auditoria'=>'Auditoría de accesos','mi_clave'=>'Mi contraseña','mi_perfil'=>'Mi perfil','android'=>'App Android','movil_admin'=>'Administración Android'];
 if(!isset($labels[$page]) && $page!=='detalle') {http_response_code(404);exit('Página no encontrada.');}
 $accessPage=in_array($page,['usuarios','grupos','perfiles','accesos_auditoria','mi_clave','mi_perfil','android','movil_admin'],true);
 if($page==='movil_admin')requirePermission($u,'gestionar_movil');
 elseif($accessPage&&!in_array($page,['mi_clave','mi_perfil','android'],true))requirePermission($u,'seguridad');
 elseif(!$accessPage&&!in_array($page,['importacion','recepcion','recibido'],true))requirePermission($u,'consultar');
 if(isset($_GET['xlsx']))requirePermission($u,'exportar');
 if($page==='android'&&isset($_GET['descargar']))mobileDownload($u);
 if($page==='movil_admin'&&isset($_GET['imagen']))mobileImage((string)$_GET['imagen'],null,$u);
 $lote=selectedLote();$lid=$lote['id']??'';
 if(in_array($page,['importacion','recepcion','recibido'],true)) admin($u);
 if($page==='recepcion' && isset($_GET['hallazgos_json']))receptionDownloads($u,(string)($_GET['id']??''));
 if($page==='importacion' && isset($_GET['download'])) {
  $batch=query('SELECT id,sha256,perfil,estado,ejecucion,mapeo_version,recepcion_completa,calidad_bloqueos,calidad_observaciones,diagnostico,conciliacion FROM lotes WHERE id=?',[$_GET['id']??''])->fetch();
  if(!$batch) {http_response_code(404);exit('Lote inexistente.');}
  foreach(['diagnostico','conciliacion'] as $key) $batch[$key]=$batch[$key]?json_decode($batch[$key]):null;
  header('Content-Type: application/json; charset=utf-8');header('Content-Disposition: attachment; filename="conciliacion-'.$batch['id'].'.json"');echo json_encode($batch,JSON_PRETTY_PRINT|JSON_UNESCAPED_UNICODE);exit;
 }
 $reportRows=[];$reportCount=0;$reportPage=max(1,(int)($_GET['pagina']??1));
 if($page==='informes' && $lid) {
  [$sql,$args]=reportQuery($lid,$_GET);
  if(isset($_GET['xlsx'])) {
   audit('exportacion_informes',$lid);
   db()->setAttribute(PDO::MYSQL_ATTR_USE_BUFFERED_QUERY,false);
   downloadXlsx(query($sql,$args));
  }
  $reportCount=(int)query('SELECT COUNT(*) FROM ('.$sql.') reporte_contado',$args)->fetchColumn();
  $reportPage=min($reportPage,max(1,(int)ceil($reportCount/100)));
  $reportRows=query($sql.' LIMIT 100 OFFSET '.(($reportPage-1)*100),$args)->fetchAll();
 }

 $summary=in_array($page,['resumen_cliente','resumen_prestador','resumen_chofer'],true);
 $isHistory=$lid && (($summary)||isset(tables()[$page]));
 $historyRows=[];$historyCount=0;$historyPage=1;
 if($isHistory){[$hs,$ha]=$summary?summaryQuery($page,$lid,$_GET):historyQuery($page,$lid,$_GET);if(isset($_GET['xlsx'])){audit('exportacion_consulta',$lid);db()->setAttribute(PDO::MYSQL_ATTR_USE_BUFFERED_QUERY,false);downloadXlsx(query($hs,$ha));}[$historyRows,$historyCount,$historyPage]=queryPage($hs,$ha);}

 function tableView(array $rows,string $lid,?string $table=null): void {
  if(!$rows){echo '<div class="empty">No hay registros para esta consulta.</div>';return;}
  echo '<div class="tablewrap"><table><thead><tr>';foreach(array_keys($rows[0]) as $key) echo '<th>'.e(str_replace('_',' ',$key)).'</th>';echo '</tr></thead><tbody>';
  $refs=['CLIENTE_ID'=>'CLIENTES','CLIENTE_CUENTA_ID'=>'CLIENTES_CUENTAS','PEDIDO_SERVICIO_ID'=>'PEDIDOS_SERVICIOS','INFORME_SERVICIO_ID'=>'INFORMES_SERVICIOS','IS_SERVICIO_ID'=>'IS_SERVICIOS','TARIFA_ID'=>'TARIFAS','PRESTADOR_ID'=>'PRESTADORES','PRESTACION_ID'=>'PRESTACIONES','AREA_ID'=>'AREAS','SERVICIO_ID'=>'SERVICIOS','TARIFA_PRECIO_ID'=>'TARIFAS_PRECIOS'];
  foreach(tables() as $entity=>$definition) if($entity!=='REPORTES')$refs[$definition['pk']]=$entity;
  foreach($rows as $row){echo '<tr>';foreach($row as $key=>$v){echo '<td>';if($key==='FACTURA_ID' && ($row['CABECERA']??'')==='Cabecera inexistente')echo '#'.e($v).' · cabecera inexistente';elseif($v!==null && isset($refs[$key])) echo '<a href="'.e(url(['p'=>'detalle','tabla'=>$refs[$key],'id'=>$v,'lote'=>$lid])).'">#'.e($v).'</a>';else echo $v===null?'<span class="muted">NULL</span>':e($v);echo '</td>';}echo '</tr>';}
  echo '</tbody></table></div>';
 }
 ?>
 <!doctype html><html lang="es" data-theme="<?=e($u['tema'])?>"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title><?=e($labels[$page]??'Detalle')?> · Fraga</title><link rel="stylesheet" href="style.css?v=10"></head><body>
 <aside><div class="brand"><img class="brand-logo" src="index.php?p=logo&amp;v=1" alt="FRAGA TRANSPORTES" width="144" height="104"><small>TRANSPORTES · FLETES WEB</small></div><nav><?php renderNav($labels,$page,$lid,$u);?></nav></aside>
 <main><header><span>Gestión de fletes <b> / <?=e($labels[$page]??'Detalle')?></b></span><div><span><?=e($u['nombre'])?> · <?=e($u['rol'])?></span> <form method="post" class="inline"><?=csrf()?><input type="hidden" name="action" value="logout"><button class="secondary">Salir</button></form></div></header>
 <div class="intro"><div><div class="eyebrow">Transportes Fraga</div><h1><?=e($labels[$page]??'Detalle del registro')?></h1><p class="muted"><?=$accessPage?'Administración de accesos y seguridad de la cuenta':'Consulta histórica · Importes originales, sin recálculo'?></p></div><span class="badge">Relevamiento actualizado · Laboratorio</span></div>
 <?php if(!$accessPage&&!in_array($page,['importacion','recepcion','recibido'],true)):?><form method="get" class="card"><input type="hidden" name="p" value="<?=e($page==='detalle'?'inicio':$page)?>"><label>Lote de consulta<select name="lote"><?php foreach(query("SELECT id,perfil,creado,sha256 FROM lotes WHERE estado='aplicado' ORDER BY actualizado DESC")->fetchAll() as $b):?><option value="<?=e($b['id'])?>" <?=$b['id']===$lid?'selected':''?>><?=e($b['creado'].' · '.$b['perfil'].' · '.substr($b['sha256'],0,10))?></option><?php endforeach?></select></label><p><button class="secondary">Cambiar lote</button></p></form><?php endif?>
 <?php if(!$accessPage && $lid && !in_array($page,['importacion','recepcion','recibido'],true) && ($resolution=resolutionInfo($lid))):?><section class="card warning"><h2>Respaldo cargado con excepciones de origen</h2><p><?=e($resolution['fechas_null_con_original'])?> valores de fecha no representables se muestran vacíos (NULL); su fecha original se conserva en la recepción y en las columnas de excepciones del XLSX. <?=e($resolution['referencias_sin_cabecera'])?> registros de IVA conservan una referencia a una cabecera inexistente en el respaldo. Importes e IDs conservados.</p><?php if(can($u,'importar')):?><a href="<?=e(url(['p'=>'recepcion','id'=>$lid]))?>">Ver originales y tratamiento</a><?php endif?></section><?php endif?>
 <?php if($page==='android'):mobileDownloadView($u);
 elseif($page==='movil_admin'):mobileAdminView($u,$securityError);
 elseif($page==='mi_perfil'):ownProfileView($u,$securityError);
 elseif($accessPage):accessView($page,$u,$securityError);
 elseif($page==='inicio'):
 $metrics=['CLIENTES'=>'Clientes','CLIENTES_CUENTAS'=>'Cuentas','PEDIDOS_SERVICIOS'=>'Pedidos','INFORMES_SERVICIOS'=>'Informes'];?><div class="metrics"><?php foreach($metrics as $t=>$label):?><a class="card metric" href="<?=e(url(['p'=>$t==='INFORMES_SERVICIOS'?'informes':$t,'lote'=>$lid]))?>"><span class="muted"><?=e($label)?></span><strong><?=$lid?e(query("SELECT COUNT(*) FROM op_$t WHERE lote_id=?",[$lid])->fetchColumn()):'0'?></strong></a><?php endforeach?></div>
 <section class="card journey-card"><h2>Una consulta, todo el recorrido</h2><p>Buscá un cliente, abrí su cuenta y recorré pedidos, informes y renglones. Los valores conservan el respaldo del que provienen.</p><a class="button" href="<?=e(url(['p'=>'CLIENTES','lote'=>$lid]))?>">Consultar clientes</a> <a class="button secondary" href="<?=e(url(['p'=>'android']))?>">Descargar Android piloto</a> <a class="button secondary" href="<?=e(url(['p'=>'informes','lote'=>$lid]))?>">Ver informes</a></section>
 <section class="card warning"><h2>Pendientes de validación con operadores</h2><p>Las relaciones históricas documentadas ya se consultan. Siguen pendientes significado de códigos, cálculos, altas, liquidación operativa y emisión fiscal. «Sin informe» describe un vínculo ausente; su estado operativo todavía debe confirmarse.</p></section>
 <?php elseif($page==='importacion'):?>
 <div class="steps"><span>Recepción</span><span>Diagnóstico</span><span>Listo</span><span>Carga confirmada</span><span>Aplicado</span></div>
 <section class="card"><h2>Recibir un respaldo FDB</h2><p class="muted">Usá un respaldo cerrado. El diagnóstico no modifica el modelo de consulta. Máximo <?=e((int)env('MAX_UPLOAD_BYTES','67108864')/1048576)?> MB · El archivo vence en 24 horas.</p><form method="post" enctype="multipart/form-data"><?=csrf()?><input type="hidden" name="action" value="upload"><label>Archivo Firebird<input type="file" name="fdb" accept=".fdb" required></label><p><button>Subir y diagnosticar</button></p></form></section>
 <?php $batch=isset($_GET['id'])?query('SELECT * FROM lotes WHERE id=?',[$_GET['id']])->fetch():null;if($batch):$diag=json_decode($batch['diagnostico']??'null',true);?>
 <section class="card"><div class="tabletitle"><h2>Lote <?=e(substr($batch['id'],0,10))?></h2><span class="badge"><?=e($batch['estado'])?></span></div><progress value="<?=e($batch['progreso'])?>" max="100"></progress><p class="muted">Ejecución: <?=e($batch['ejecucion']??'En cola')?> · Intentos: <?=e($batch['intento'])?> · Perfil: <?=e($batch['perfil']??'Por diagnosticar')?></p><p class="muted">SHA-256: <?=e($batch['sha256'])?></p>
 <?php if($batch['error_codigo']):?><p class="card error">El lote no se aplicó. Código: <?=e($batch['error_codigo'])?>. Informá el ID de ejecución a administración.</p><?php endif?>
 <?php if(($diag['estado']??'')==='requiere_mapeo'):?><p class="card warning">Esquema no reconocido. Se requiere un perfil de mapeo explícito, revisado y probado antes de aplicar. No puede confirmarse desde esta pantalla.</p><?php endif?>
 <?php if($diag):?><h2>Diagnóstico y diferencias</h2>
 <?php if(isset($diag['tablas'])):?><p><?=count($diag['tablas'])?> tablas reconocidas · <?=array_sum(array_column($diag['tablas'],'filas'))?> registros. Revisá los controles antes de confirmar.</p><div class="tablewrap"><table><thead><tr><th>Tabla</th><th>Registros</th><th>Importes de control</th></tr></thead><tbody><?php foreach($diag['tablas'] as $table=>$control):?><tr><td><?=e($table)?></td><td><?=e($control['filas'])?></td><td><?php foreach($control['sumas'] as $field=>$value):?><?=e($field)?>: <?=e($value??'NULL')?> <br><?php endforeach?></td></tr><?php endforeach?></tbody></table></div><?php endif?>
 <?php if(!empty($diag['columnas_completadas_null'])):?><p class="card warning">Perfil temprano: estas columnas no existen en el respaldo y se completan con NULL.</p><ul><?php foreach($diag['columnas_completadas_null'] as $table=>$fields):?><li><?=e($table)?>: <?=e(implode(', ',$fields))?></li><?php endforeach?></ul><?php endif?>
 <?php if(!empty($diag['calidad']['indicadores'])):?><details><summary>Indicadores de vínculos y documentos</summary><pre><?=e(json_encode($diag['calidad']['indicadores'],JSON_PRETTY_PRINT|JSON_UNESCAPED_UNICODE))?></pre></details><?php endif?>
 <p class="muted">La carga verifica tipos, vínculos, conteos, importes y huellas de filas. No recalcula valores históricos.</p><details><summary>Ver diagnóstico completo y diferencias de estructura</summary><pre><?=e(json_encode(json_decode($batch['diagnostico']),JSON_PRETTY_PRINT|JSON_UNESCAPED_UNICODE))?></pre></details><?php endif?>
 <?php if($batch['recepcion_completa']):?><section class="card <?=$batch['calidad_bloqueos']?'warning':''?>"><h2>Recepción íntegra y calidad</h2><p><?=e($batch['calidad_bloqueos'])?> bloqueos · <?=e($batch['calidad_observaciones'])?> observaciones · Mapeo <?=e($batch['mapeo_version'])?></p><?php if($batch['calidad_bloqueos']):?><p>La aplicación operativa está cerrada. Los originales se conservaron completos; no se inventaron cabeceras ni se corrigieron fechas. Se requiere una decisión documentada del responsable.</p><?php endif?><a class="button secondary" href="<?=e(url(['p'=>'recepcion','id'=>$batch['id']]))?>">Revisar recepción y hallazgos</a></section><?php elseif($batch['estado']==='listo'):?><p class="card warning">El diagnóstico corresponde al mapeo anterior. Administración debe actualizarlo antes de confirmar.</p><?php endif?>
 <?php if($batch['estado']==='aplicado'):?><p><a class="button" href="<?=e(url(['p'=>'inicio','lote'=>$batch['id']]))?>">Consultar este lote</a></p><?php endif?>
 <?php if($batch['estado']==='listo' && $batch['recepcion_completa'] && !$batch['calidad_bloqueos'] && $batch['mapeo_version']==='relevamiento-2-v4'):?><form method="post"><?=csrf()?><input type="hidden" name="action" value="apply"><input type="hidden" name="id" value="<?=e($batch['id'])?>"><p>Se cargará este respaldo en un lote independiente. Confirmá después de revisar el diagnóstico.</p><button>Confirmar carga del lote</button></form><?php endif?>
 <?php if(in_array($batch['estado'],['listo','revision','error'],true)):?><form method="post"><?=csrf()?><input type="hidden" name="action" value="rediagnose"><input type="hidden" name="id" value="<?=e($batch['id'])?>"><p><button class="secondary">Volver a diagnosticar</button></p></form><?php endif?>
 <?php if($batch['estado']==='error'):?><form method="post"><?=csrf()?><input type="hidden" name="action" value="retry"><input type="hidden" name="id" value="<?=e($batch['id'])?>"><button>Reintentar trabajo</button></form><?php endif?>
 <p><a class="button secondary" href="<?=e(url(['p'=>'importacion','id'=>$batch['id']]))?>">Actualizar estado</a> <a class="button secondary" href="<?=e(url(['p'=>'importacion','id'=>$batch['id'],'download'=>1]))?>">Descargar conciliación</a></p></section><?php endif?>
 <section class="card tablecard"><div class="tabletitle"><h2>Historial de recepción</h2></div><div class="tablewrap"><table><tr><th>Lote</th><th>Recibido</th><th>Estado</th><th>Perfil</th><th>Progreso</th></tr><?php foreach(query('SELECT id,creado,estado,perfil,progreso FROM lotes ORDER BY creado DESC LIMIT 100')->fetchAll() as $b):?><tr><td><a href="<?=e(url(['p'=>'importacion','id'=>$b['id']]))?>"><?=e(substr($b['id'],0,12))?></a></td><td><?=e($b['creado'])?></td><td><?=e($b['estado'])?></td><td><?=e($b['perfil'])?></td><td><?=e($b['progreso'])?>%</td></tr><?php endforeach?></table></div></section>
 <?php elseif(in_array($page,['recepcion','recibido'],true)): receptionView($u,(string)($_GET['id']??''),$page==='recibido');?>
 <?php elseif(!$lid):?><section class="card empty"><h2>Todavía no hay un lote aplicado</h2><p>Administración debe recibir, diagnosticar y confirmar un respaldo para comenzar las consultas.</p></section>
 <?php elseif($page==='informes'):?>
 <form class="card filters" method="get"><input type="hidden" name="p" value="informes"><input type="hidden" name="lote" value="<?=e($lid)?>"><?php foreach(['cuenta'=>['CLIENTES_CUENTAS','CLIENTE_CUENTA_ID','Cuenta'],'prestador'=>['PRESTADORES','PRESTADOR_ID','Prestador'],'area'=>['AREAS','AREA_ID','Área']] as $key=>[$t,$pk,$label]):?><label><?=e($label)?><select name="<?=e($key)?>"><option value="">Todos</option><?php foreach(query("SELECT $pk,NOMBRE FROM op_$t WHERE lote_id=? ORDER BY NOMBRE",[$lid])->fetchAll() as $opt):?><option value="<?=e($opt[$pk])?>" <?=(string)($opt[$pk])===($_GET[$key]??'')?'selected':''?>><?=e($opt['NOMBRE'])?></option><?php endforeach?></select></label><?php endforeach?>
 <?php lookupFilter('chofer','Chofer','CHOFERES',$lid);lookupFilter('cliente','Cliente','CLIENTES',$lid);?>
 <label>Desde · fecha del informe<input type="date" name="desde" value="<?=e($_GET['desde']??'')?>"></label><label>Hasta · inclusive<input type="date" name="hasta" value="<?=e($_GET['hasta']??'')?>"></label><div class="actions"><button>Aplicar filtros</button><?php if(can($u,'exportar')):?><button name="xlsx" value="1" class="secondary">Exportar XLSX</button><?php endif?><a class="button secondary" href="<?=e(url(['p'=>'informes','lote'=>$lid]))?>">Limpiar</a></div></form>
 <section class="card tablecard"><div class="tabletitle"><h2>Informes y renglones</h2><span class="muted"><?=$reportCount?> filas · <?=count($reportRows)?> en esta página</span></div><?php tableView($reportRows,$lid)?></section>
 <?php if($reportCount>100):?><div class="card"><p>Página <?=$reportPage?> de <?=(int)ceil($reportCount/100)?>. La exportación incluye todos los resultados filtrados.</p><?php if($reportPage>1):?><a class="button secondary" href="<?=e(url(array_merge($_GET,['pagina'=>$reportPage-1])))?>">Anterior</a><?php endif?> <?php if($reportPage<(int)ceil($reportCount/100)):?><a class="button secondary" href="<?=e(url(array_merge($_GET,['pagina'=>$reportPage+1])))?>">Siguiente</a><?php endif?></div><?php endif?>
 <?php elseif($page==='detalle'):
 $t=(string)($_GET['tabla']??'');$meta=tables()[$t]??null;if(!$meta || $t==='REPORTES')throw new InvalidArgumentException('Entidad inválida.');
 $row=query("SELECT * FROM op_$t WHERE lote_id=? AND {$meta['pk']}=?",[$lid,$_GET['id']??''])->fetch();if(!$row)throw new InvalidArgumentException('Registro inexistente.');unset($row['lote_id']);?>
 <?php if(resolutionInfo($lid)):$exceptions=query('SELECT h.campo,h.valor_original,hr.accion FROM hallazgos h JOIN hallazgos_resoluciones hr ON hr.hallazgo_id=h.id WHERE h.lote_id=? AND h.tabla=? AND h.id_legado=?',[$lid,$t,$row[$meta['pk']]])->fetchAll();if($exceptions):?><section class="card warning"><h2>Excepciones de este registro</h2><?php tableView($exceptions,$lid);?></section><?php endif;endif?>
 <section class="card"><div class="eyebrow"><?=e(str_replace('_',' ',$t))?> · #<?=e($row[$meta['pk']])?></div><dl class="detail"><?php foreach($row as $k=>$v):?><div><dt><?=e(str_replace('_',' ',$k))?></dt><dd><?=e($v??'NULL')?></dd></div><?php endforeach?></dl></section>
 <?php
 // Relations supported by the source foreign keys, scoped to the selected batch.
 $related=match($t){'CLIENTES'=>[['CLIENTES_CUENTAS','CLIENTE_ID',$row['CLIENTE_ID'],'Cuentas del cliente']], 'CLIENTES_CUENTAS'=>[['CLIENTES','CLIENTE_ID',$row['CLIENTE_ID'],'Cliente'],['TARIFAS','TARIFA_ID',$row['TARIFA_ID'],'Tarifa de referencia'],['PEDIDOS_SERVICIOS','CLIENTE_CUENTA_ID',$row['CLIENTE_CUENTA_ID'],'Pedidos de la cuenta'],['INFORMES_SERVICIOS','CLIENTE_CUENTA_ID',$row['CLIENTE_CUENTA_ID'],'Informes de la cuenta']], 'PEDIDOS_SERVICIOS'=>[['CLIENTES_CUENTAS','CLIENTE_CUENTA_ID',$row['CLIENTE_CUENTA_ID'],'Cuenta'],['INFORMES_SERVICIOS','PEDIDO_SERVICIO_ID',$row['PEDIDO_SERVICIO_ID'],'Informes asociados']], 'INFORMES_SERVICIOS'=>[['CLIENTES_CUENTAS','CLIENTE_CUENTA_ID',$row['CLIENTE_CUENTA_ID'],'Cuenta'],['PEDIDOS_SERVICIOS','PEDIDO_SERVICIO_ID',$row['PEDIDO_SERVICIO_ID'],'Pedido vinculado'],['IS_SERVICIOS','INFORME_SERVICIO_ID',$row['INFORME_SERVICIO_ID'],'Renglones originales']], 'IS_SERVICIOS'=>[['INFORMES_SERVICIOS','INFORME_SERVICIO_ID',$row['INFORME_SERVICIO_ID'],'Informe'],['PRESTADORES','PRESTADOR_ID',$row['PRESTADOR_ID'],'Prestador'],['FACTURAS_ITEMS','IS_SERVICIO_ID',$row['IS_SERVICIO_ID'],'Ítems de factura vinculados'],['LIQUIDACIONES','LIQUIDACION_ID',$row['LIQUIDACION_ID'],'Liquidación']], 'FACTURAS'=>[['FACTURAS_ITEMS','FACTURA_ID',$row['FACTURA_ID'],'Renglones de la factura'],['FACTURAS_IVA','FACTURA_ID',$row['FACTURA_ID'],'Desglose de IVA (vínculo sin FK)'],['CLIENTES_CUENTAS','CLIENTE_CUENTA_ID',$row['CLIENTE_CUENTA_ID'],'Cuenta de la factura']], 'LIQUIDACIONES'=>[['IS_SERVICIOS','LIQUIDACION_ID',$row['LIQUIDACION_ID'],'Renglones de la liquidación'],['GASTOS','LIQUIDACION_ID',$row['LIQUIDACION_ID'],'Gastos de la liquidación'],['PRESTADORES','PRESTADOR_ID',$row['PRESTADOR_ID'],'Prestador']], 'GASTOS'=>[['LIQUIDACIONES','LIQUIDACION_ID',$row['LIQUIDACION_ID'],'Liquidación vinculada'],['PRESTADORES','PRESTADOR_ID',$row['PRESTADOR_ID'],'Prestador']], 'FACTURAS_ITEMS'=>[['FACTURAS','FACTURA_ID',$row['FACTURA_ID'],'Factura de origen'],['IS_SERVICIOS','IS_SERVICIO_ID',$row['IS_SERVICIO_ID'],'Renglón de servicio vinculado']], 'FACTURAS_IVA'=>[['FACTURAS','FACTURA_ID',$row['FACTURA_ID'],'Cabecera referenciada (sin FK)']], 'CHOFERES'=>[['IS_SERVICIOS','CHOFER_ID',$row['CHOFER_ID'],'Renglones vinculados al chofer'],['PEDIDOS_SERVICIOS','CHOFER_ID',$row['CHOFER_ID'],'Pedidos vinculados al chofer']], 'TARIFAS'=>[['TARIFAS_PRECIOS','TARIFA_ID',$row['TARIFA_ID'],'Precios por prestación']], default=>[]};
 foreach(['CHOFER_ID'=>['CHOFERES','Chofer vinculado'],'PROVINCIA_ID'=>['PROVINCIAS','Provincia'],'TIPO_CONTRIBUYENTE_ID'=>['TIPOS_CONTRIBUYENTES','Tipo de contribuyente'],'ITEM_ID'=>['ITEMS','Ítem vinculado'],'EMPRESA_ID'=>['EMPRESAS','Empresa'],'PRESTADOR_ID'=>['PRESTADORES','Prestador del registro'],'ALICUOTA_IVA_ID'=>['ALICUOTAS_IVA','Alícuota de origen']] as $field=>[$target,$title]) if(array_key_exists($field,$row) && $t!==$target)$related[]=[$target,$field,$row[$field],$title];
 foreach($related as [$rt,$fk,$id,$title]) {
  $count=$id===null?0:(int)query("SELECT COUNT(*) FROM op_$rt WHERE lote_id=? AND $fk=?",[$lid,$id])->fetchColumn();
  $rs=$id===null?[]:query("SELECT * FROM op_$rt WHERE lote_id=? AND $fk=? LIMIT 100",[$lid,$id])->fetchAll();foreach($rs as &$rr)unset($rr['lote_id']);unset($rr);
  echo '<section class="card tablecard"><div class="tabletitle"><h2>'.e($title).'</h2><span>'.$count.' registros</span></div>';tableView($rs,$lid,$rt);
  $filter=['CLIENTE_ID'=>'cliente','CLIENTE_CUENTA_ID'=>'cuenta','PEDIDO_SERVICIO_ID'=>'pedido','INFORME_SERVICIO_ID'=>'informe','IS_SERVICIO_ID'=>'renglon','FACTURA_ID'=>'factura','LIQUIDACION_ID'=>'liquidacion','CHOFER_ID'=>'chofer','TARIFA_ID'=>'tarifa'][$fk]??null;
  if($filter&&$count>100)echo '<p class="tabletitle"><a href="'.e(url(['p'=>$rt,'lote'=>$lid,$filter=>$id])).'">Consultar todos y exportar</a></p>';echo '</section>';
 }

 ?>
 <?php else:
 historyFilters($page,$lid,$u);
 if($summary)echo '<p class="card warning">Sumas de importes históricos. No equivalen a un saldo ni a una liquidación calculada.</p>';
 ?><section class="card tablecard"><div class="tabletitle"><h2>Registros</h2><span class="muted"><?=$historyCount?> resultados · <?=count($historyRows)?> en esta página</span></div><?php tableView($historyRows,$lid,$page)?></section><?php pager($historyCount,$historyPage);?>

 <?php endif?>
 <footer>Fletes Web · Transportes Fraga · <?=$accessPage?'Acceso interno · Los cambios de administración quedan registrados.':'Importes históricos preservados · Las excepciones distinguen datos ausentes de fechas no representables.'?></footer></main></body></html>
 <?php
} catch(MobileError $ex) { http_response_code($ex->status);header('Content-Type: text/html; charset=utf-8');echo '<p>'.e($ex->getMessage()).'</p>'; } catch(InvalidArgumentException $ex) { http_response_code(422);echo '<!doctype html><html lang="es"><meta charset="utf-8"><title>Revisar datos</title><p>'.e($ex->getMessage()).'</p><p><a href="index.php">Volver al inicio</a></p></html>'; }
catch(Throwable $ex) { error_log('FRAGA '.$execution.' '.get_class($ex));http_response_code(500);echo '<!doctype html><html lang="es"><meta charset="utf-8"><title>Trabajo no completado</title><p>No se pudo completar la solicitud. ID de ejecución: '.e($execution).'</p></html>'; }

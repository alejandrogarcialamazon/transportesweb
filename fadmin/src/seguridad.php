<?php
declare(strict_types=1);
const ACCESS_PERMISSIONS=['consultar'=>'Consultar datos históricos','exportar'=>'Exportar resultados XLSX','importar'=>'Importar FDB y revisar recepción','seguridad'=>'Administrar usuarios, grupos y perfiles','movil'=>'Usar Android con vínculo de chofer','gestionar_movil'=>'Administrar y auditar Android'];
function effectivePermissions(array $u): array {
 $direct=$u['perfil_id'];
 // Compatibility for accounts provisioned by the existing maintenance CLI.
 if($direct===null)$direct=query('SELECT id FROM perfiles WHERE sistema=1 AND nombre=?',[$u['rol']==='administracion'?'Administración':'Operación'])->fetchColumn();
 return query('SELECT DISTINCT pp.permiso FROM perfil_permisos pp JOIN perfiles p ON p.id=pp.perfil_id AND p.activo=1 WHERE p.id=? OR p.id IN (SELECT gp.perfil_id FROM usuario_grupos ug JOIN grupos g ON g.id=ug.grupo_id AND g.activo=1 JOIN grupo_perfiles gp ON gp.grupo_id=g.id WHERE ug.usuario_id=?)',[$direct,$u['id']])->fetchAll(PDO::FETCH_COLUMN);
}
function accessHome(array $permissions): string {return in_array('consultar',$permissions,true)?'inicio':(in_array('seguridad',$permissions,true)?'usuarios':(in_array('importar',$permissions,true)?'importacion':(in_array('gestionar_movil',$permissions,true)?'movil_admin':(in_array('movil',$permissions,true)?'android':'mi_clave'))));}
function can(array $u,string $permission): bool {return in_array($permission,$u['permisos']??[],true);}
function requirePermission(array $u,string $permission): void {if(!can($u,$permission)){http_response_code(403);exit('No tenés permiso para esta acción.');}}
function accessInt(mixed $value,bool $zero=false): int {
 if(!is_scalar($value)||!ctype_digit((string)$value)||(int)$value<($zero?0:1))throw new InvalidArgumentException('Identificador inválido.');return (int)$value;
}
function accessText(string $key,int $max,bool $required=false): string {
 $v=$_POST[$key]??'';if(!is_string($v))throw new InvalidArgumentException('Campo inválido.');$v=trim($v);
 if(($required&&$v==='')||preg_match('//u',$v)!==1||preg_match('/[\x00-\x1f\x7f]/u',$v)||preg_match_all('/./us',$v)>$max)throw new InvalidArgumentException('Revisá el campo '.str_replace('_',' ',$key).'.');return $v;
}
function accessIds(string $key,string $table): array {
 $values=$_POST[$key]??[];if(!is_array($values)||count($values)>1000)throw new InvalidArgumentException('Selección inválida.');
 $ids=array_values(array_unique(array_map(fn($v)=>accessInt($v),$values)));sort($ids);
 if($ids){$n=(int)query('SELECT COUNT(*) FROM '.$table.' WHERE id IN ('.implode(',',array_fill(0,count($ids),'?')).')',$ids)->fetchColumn();if($n!==count($ids))throw new InvalidArgumentException('La selección contiene registros inexistentes.');}
 return $ids;
}
function accessPassword(): string {
 $p=$_POST['password']??'';$confirm=$_POST['password_confirm']??'';
 if(!is_string($p)||!is_string($confirm)||preg_match('//u',$p)!==1||preg_match_all('/./us',$p)<12||strlen($p)>72||str_contains($p,"\0"))throw new InvalidArgumentException('La contraseña debe tener al menos 12 caracteres y hasta 72 bytes.');
 if($p!==$confirm)throw new InvalidArgumentException('Las contraseñas no coinciden.');return password_hash($p,PASSWORD_DEFAULT);
}
function accessSnapshot(string $entity,int $id): ?array {
 if(!$id)return null;
 $columns=$entity==='usuarios'?'id,nombre,email,activo,perfil_id,requiere_cambio,ultimo_acceso,creado,tema,usuario,acceso_hasta': 'id,nombre,descripcion,activo'.($entity==='perfiles'?',sistema':'');
 $r=query("SELECT $columns FROM $entity WHERE id=?",[$id])->fetch();if(!$r)return null;
 if($entity==='usuarios')$r['grupos']=query('SELECT grupo_id FROM usuario_grupos WHERE usuario_id=? ORDER BY grupo_id',[$id])->fetchAll(PDO::FETCH_COLUMN);
 if($entity==='grupos'){$r['perfiles']=query('SELECT perfil_id FROM grupo_perfiles WHERE grupo_id=? ORDER BY perfil_id',[$id])->fetchAll(PDO::FETCH_COLUMN);$r['usuarios']=query('SELECT usuario_id FROM usuario_grupos WHERE grupo_id=? ORDER BY usuario_id',[$id])->fetchAll(PDO::FETCH_COLUMN);}
 if($entity==='perfiles')$r['permisos']=query('SELECT permiso FROM perfil_permisos WHERE perfil_id=? ORDER BY permiso',[$id])->fetchAll(PDO::FETCH_COLUMN);
 return $r;
}
function accessLog(string $entity,int $id,string $event,?array $before,?array $after): void {
 query('INSERT INTO seguridad_auditoria(actor_id,entidad,entidad_id,evento,antes,despues) VALUES(?,?,?,?,?,?)',[$_SESSION['uid'],$entity,$id,$event,$before?json_encode($before,JSON_UNESCAPED_UNICODE):null,$after?json_encode($after,JSON_UNESCAPED_UNICODE):null]);
}
function accessGuard(): void {
 $revision=query('SELECT revision FROM seguridad_candado WHERE id=1 FOR UPDATE')->fetchColumn();
 if(accessInt($_POST['revision']??'')!==(int)$revision)throw new InvalidArgumentException('La administración cambió mientras editabas. Recargá la pantalla antes de guardar.');
 $fresh=user();if(!$fresh||!can($fresh,'seguridad'))throw new InvalidArgumentException('La sesión o sus permisos cambiaron. Volvé a ingresar.');
}
function accessHasAdmin(): bool {
 foreach(query('SELECT id,rol,perfil_id FROM usuarios WHERE activo=1 AND (acceso_hasta IS NULL OR acceso_hasta>UTC_TIMESTAMP(4))')->fetchAll() as $u)if(in_array('seguridad',effectivePermissions($u),true))return true;
 return false;
}
function accessRevoke(array $ids): void {
 $ids=array_values(array_unique($ids));if($ids)query('UPDATE usuarios SET auth_version=auth_version+1 WHERE id IN ('.implode(',',array_fill(0,count($ids),'?')).')',$ids);
}
function accessPost(array $actor): never {
 requirePermission($actor,'seguridad');$entity=(string)($_POST['entidad']??'');if(!in_array($entity,['usuarios','grupos','perfiles'],true))throw new InvalidArgumentException('Entidad inválida.');
 $id=accessInt($_POST['id']??'0',true);$action=$_POST['action']??'';$affected=[];$selfPassword=false;
 db()->beginTransaction();
 try {
  accessGuard();query("UPDATE usuarios u JOIN perfiles p ON p.sistema=1 AND p.nombre=IF(u.rol='administracion','Administración','Operación') SET u.perfil_id=p.id WHERE u.perfil_id IS NULL");$before=accessSnapshot($entity,$id);if($id&&!$before)throw new InvalidArgumentException('Registro inexistente.');
  if($entity==='perfiles'&&($before['sistema']??false))throw new InvalidArgumentException('Los perfiles del sistema están protegidos. Creá un perfil propio para personalizar permisos.');
  if($entity==='usuarios')$affected=[$id];
  elseif($entity==='grupos')$affected=$before['usuarios']??[];
  else $affected=query('SELECT DISTINCT u.id FROM usuarios u LEFT JOIN usuario_grupos ug ON ug.usuario_id=u.id LEFT JOIN grupo_perfiles gp ON gp.grupo_id=ug.grupo_id WHERE u.perfil_id=? OR gp.perfil_id=?',[$id,$id])->fetchAll(PDO::FETCH_COLUMN);
  if($action==='seguridad_estado'){
   if(!$id)throw new InvalidArgumentException('Registro inexistente.');
   $active=($_POST['activo']??'')==='1';
   if($entity==='usuarios'&&$id===(int)$actor['id']&&!$active)throw new InvalidArgumentException('No podés dar de baja tu propia cuenta.');
   if($entity==='perfiles'&&$active&&!(int)query('SELECT COUNT(*) FROM perfil_permisos WHERE perfil_id=?',[$id])->fetchColumn())throw new InvalidArgumentException('Asigná permisos antes de activar el perfil.');
   if($entity==='usuarios'&&$active&&!effectivePermissions(query('SELECT id,rol,perfil_id FROM usuarios WHERE id=?',[$id])->fetch()))throw new InvalidArgumentException('Asigná un perfil o grupo con permisos activos antes de reactivar.');
   query("UPDATE $entity SET activo=? WHERE id=?",[(int)$active,$id]);$event=$active?'reactivacion':'baja';
  } elseif($action==='seguridad_password') {
   if($entity!=='usuarios'||!$id)throw new InvalidArgumentException('Usuario inválido.');
   query('UPDATE usuarios SET password_hash=?,requiere_cambio=? WHERE id=?',[accessPassword(),isset($_POST['requiere_cambio'])?1:0,$id]);$selfPassword=$id===(int)$actor['id'];$event='cambio_password';
  } elseif($action==='seguridad_guardar') {
   $name=accessText('nombre',120,true);$active=isset($_POST['activo']);
   if($entity==='usuarios') {
    $email=strtolower(accessText('email',190,true));if(!filter_var($email,FILTER_VALIDATE_EMAIL))throw new InvalidArgumentException('El correo electrónico no es válido.');
    $alias=array_key_exists('usuario',$_POST)?strtolower(accessText('usuario',50)):($before['usuario']??null);$alias=$alias===''?null:$alias;
    if($alias!==null&&!preg_match('/^[a-z0-9][a-z0-9._-]{2,49}$/',$alias))throw new InvalidArgumentException('El usuario de ingreso debe tener entre 3 y 50 letras, números, puntos, guiones o guiones bajos, sin espacios ni @.');
    if($alias!==null&&query('SELECT id FROM usuarios WHERE usuario=? AND id<>?',[$alias,$id])->fetchColumn())throw new InvalidArgumentException('Ese usuario de ingreso ya está asignado a otra cuenta.');
    $profile=accessInt($_POST['perfil_id']??'');$selected=query('SELECT id FROM perfiles WHERE id=? AND activo=1',[$profile])->fetchColumn();if(!$selected)throw new InvalidArgumentException('Seleccioná un perfil activo.');
    $groups=accessIds('grupos','grupos');
    if($id===(int)$actor['id']&&!$active)throw new InvalidArgumentException('No podés dar de baja tu propia cuenta.');
    if($id)query('UPDATE usuarios SET nombre=?,email=?,usuario=?,activo=?,perfil_id=? WHERE id=?',[$name,$email,$alias,(int)$active,$profile,$id]);
    else{query("INSERT INTO usuarios(nombre,email,usuario,password_hash,rol,activo,perfil_id,requiere_cambio) VALUES(?,?,?,?,'operacion',?,?,?)",[$name,$email,$alias,accessPassword(),(int)$active,$profile,isset($_POST['requiere_cambio'])?1:0]);$id=(int)db()->lastInsertId();$affected=[$id];}
    query('DELETE FROM usuario_grupos WHERE usuario_id=?',[$id]);foreach($groups as $g)query('INSERT INTO usuario_grupos VALUES(?,?)',[$id,$g]);
   } else {
    $description=accessText('descripcion',500);
    if($id)query("UPDATE $entity SET nombre=?,descripcion=?,activo=? WHERE id=?",[$name,$description,(int)$active,$id]);
    else{query("INSERT INTO $entity(nombre,descripcion,activo) VALUES(?,?,?)",[$name,$description,(int)$active]);$id=(int)db()->lastInsertId();}
    if($entity==='grupos'){
     $profiles=accessIds('perfiles','perfiles');$users=accessIds('usuarios','usuarios');$affected=array_merge($affected,$users);
     query('DELETE FROM grupo_perfiles WHERE grupo_id=?',[$id]);foreach($profiles as $p)query('INSERT INTO grupo_perfiles VALUES(?,?)',[$id,$p]);
     query('DELETE FROM usuario_grupos WHERE grupo_id=?',[$id]);foreach($users as $u)query('INSERT INTO usuario_grupos VALUES(?,?)',[$u,$id]);
    }else{
     $perms=$_POST['permisos']??[];if(!is_array($perms)||array_diff($perms,array_keys(ACCESS_PERMISSIONS)))throw new InvalidArgumentException('Permisos inválidos.');
     if(in_array('exportar',$perms,true)&&!in_array('consultar',$perms,true))throw new InvalidArgumentException('Para exportar, el perfil también debe permitir consultar.');
     if($active&&!$perms)throw new InvalidArgumentException('Un perfil activo debe tener al menos un permiso.');
     query('DELETE FROM perfil_permisos WHERE perfil_id=?',[$id]);foreach(array_unique($perms) as $p)query('INSERT INTO perfil_permisos VALUES(?,?)',[$id,$p]);
    }
   }
   $event=$before?'modificacion':'alta';
  } else throw new InvalidArgumentException('Acción inválida.');
  if(!accessHasAdmin())throw new InvalidArgumentException('Debe quedar al menos un administrador de accesos activo.');
  accessRevoke($affected);
  // Compatibility summary only; HTTP authorization always uses effective permissions.
  foreach(query('SELECT id,rol,perfil_id FROM usuarios')->fetchAll() as $u){$ps=effectivePermissions($u);$role=(in_array('seguridad',$ps,true)||in_array('importar',$ps,true))?'administracion':'operacion';if($u['rol']!==$role)query('UPDATE usuarios SET rol=? WHERE id=?',[$role,$u['id']]);}
  accessLog($entity,$id,$event,$before,accessSnapshot($entity,$id));query('UPDATE seguridad_candado SET revision=revision+1 WHERE id=1');db()->commit();
  if($selfPassword){$_SESSION=[];session_regenerate_id(true);redirect();}
  // Keep the administrator's current request session valid after their own authorized edit.
  $_SESSION['auth_version']=(int)query('SELECT auth_version FROM usuarios WHERE id=?',[$actor['id']])->fetchColumn();
  $remaining=effectivePermissions(query('SELECT id,rol,perfil_id FROM usuarios WHERE id=?',[$actor['id']])->fetch());if(!$remaining){$_SESSION=[];session_regenerate_id(true);redirect();}if(!in_array('seguridad',$remaining,true))redirect(['p'=>accessHome($remaining)]);
  $_SESSION['access_notice']='Cambios guardados. Las bajas conservan el historial y se pueden reactivar.';redirect(['p'=>$entity,'editar'=>$id]);
 } catch(Throwable $ex){if(db()->inTransaction())db()->rollBack();if($ex instanceof PDOException&&$ex->getCode()==='23000')throw new InvalidArgumentException('El nombre o correo ya está registrado, o la selección cambió.');throw $ex;}
}
function ownPasswordPost(array $u): never {
 $old=$_POST['actual']??'';$saved=query('SELECT password_hash,auth_version FROM usuarios WHERE id=? AND activo=1',[$u['id']])->fetch();
 if(!is_string($old)||!$saved||(int)$saved['auth_version']!==(int)$u['auth_version']||!password_verify($old,$saved['password_hash']))throw new InvalidArgumentException('La contraseña actual no es correcta.');
 $hash=accessPassword();if(password_verify((string)$_POST['password'],$saved['password_hash']))throw new InvalidArgumentException('Usá una contraseña diferente de la actual.');
 db()->beginTransaction();try{
  $s=query('UPDATE usuarios SET password_hash=?,auth_version=auth_version+1,requiere_cambio=0 WHERE id=? AND auth_version=?',[$hash,$u['id'],$saved['auth_version']]);if($s->rowCount()!==1)throw new InvalidArgumentException('La cuenta cambió. Volvé a ingresar.');
  accessLog('usuarios',(int)$u['id'],'cambio_password_propio',null,null);db()->commit();
 }catch(Throwable $e){if(db()->inTransaction())db()->rollBack();throw $e;}
 $_SESSION=[];session_regenerate_id(true);redirect();
}
function accessOptions(string $table,array $selected): void {
 foreach(query("SELECT id,nombre,activo FROM $table ORDER BY nombre")->fetchAll() as $r)echo '<label class="check"><input type="checkbox" name="'.e($table).'[]" value="'.e($r['id']).'" '.(in_array($r['id'],$selected)?'checked':'').'>'.e($r['nombre']).($r['activo']?'':' · inactivo').'</label>';
}
function accessFormHead(string $entity,int $id,string $action,int $revision): void {
 echo '<form method="post" class="access-form">'.csrf().'<input type="hidden" name="action" value="'.$action.'"><input type="hidden" name="entidad" value="'.$entity.'"><input type="hidden" name="id" value="'.$id.'"><input type="hidden" name="revision" value="'.e($revision).'">';
}
function passwordFields(bool $own=false): void {
 if($own)echo '<label>Contraseña actual<input type="password" name="actual" autocomplete="current-password" required></label>';
 echo '<label>Nueva contraseña<input type="password" name="password" minlength="12" maxlength="72" autocomplete="new-password" required></label><label>Confirmar contraseña<input type="password" name="password_confirm" minlength="12" maxlength="72" autocomplete="new-password" required></label><p class="muted">Al menos 12 caracteres y hasta 72 bytes. La contraseña no se muestra ni se guarda en la auditoría.</p>';
}
function accessView(string $entity,array $u,?string $error=null): void {
 if($entity==='mi_clave'){
  echo '<section class="card"><h2>Cambiar mi contraseña</h2><p>Al guardar se cerrarán tus sesiones. Ingresá nuevamente con la contraseña nueva.</p>';if($error)echo '<p class="error card">'.e($error).'</p>';
  echo '<form method="post" class="access-form">'.csrf().'<input type="hidden" name="action" value="mi_password">';passwordFields(true);echo '<button>Guardar nueva contraseña</button></form></section>';return;
 }
 requirePermission($u,'seguridad');
 $viewRevision=(int)query('SELECT revision FROM seguridad_candado WHERE id=1')->fetchColumn();
 if($error)echo '<p class="card error" role="alert">'.e($error).'</p>';
 if(isset($_SESSION['access_notice'])){echo '<p class="card badge" role="status">'.e($_SESSION['access_notice']).'</p>';unset($_SESSION['access_notice']);}
 echo '<div class="access-tabs">';foreach(['usuarios'=>'Usuarios','grupos'=>'Grupos','perfiles'=>'Perfiles','accesos_auditoria'=>'Auditoría'] as $p=>$label)echo '<a class="button '.($p===$entity?'':'secondary').'" href="'.e(url(['p'=>$p])).'">'.$label.'</a>';echo '</div>';
 if($entity==='accesos_auditoria'){
  if(isset($_GET['evento'])){
   $event=query('SELECT a.*,u.nombre responsable FROM seguridad_auditoria a LEFT JOIN usuarios u ON u.id=a.actor_id WHERE a.id=?',[accessInt($_GET['evento'])])->fetch();if(!$event)throw new InvalidArgumentException('Evento inexistente.');
   echo '<section class="card"><h2>Evento #'.e($event['id']).' · '.e($event['evento']).'</h2><p>'.e($event['creado']).' · '.e($event['responsable']).' · '.e($event['entidad']).' #'.e($event['entidad_id']).'</p><h3>Antes</h3><pre>'.e(json_encode(json_decode($event['antes']??'null'),JSON_PRETTY_PRINT|JSON_UNESCAPED_UNICODE)).'</pre><h3>Después</h3><pre>'.e(json_encode(json_decode($event['despues']??'null'),JSON_PRETTY_PRINT|JSON_UNESCAPED_UNICODE)).'</pre><a href="'.e(url(['p'=>$entity])).'">Volver a auditoría</a></section>';return;
  }
  echo '<section class="card"><p>Historial de altas, cambios, bajas, reactivaciones y contraseñas. Nunca incluye contraseñas ni sus hashes.</p></section>';
  [$rows,$count,$page]=queryPage('SELECT a.id,a.creado,a.entidad,a.entidad_id,a.evento,u.nombre RESPONSABLE FROM seguridad_auditoria a LEFT JOIN usuarios u ON u.id=a.actor_id ORDER BY a.id DESC',[]);
  echo '<section class="card tablecard"><div class="tabletitle"><h2>Eventos</h2><span>'.$count.' registros</span></div><div class="tablewrap"><table><thead><tr><th>Fecha</th><th>Entidad</th><th>Evento</th><th>Responsable</th><th>Detalle</th></tr></thead><tbody>';
  foreach($rows as $r)echo '<tr><td>'.e($r['creado']).'</td><td>'.e($r['entidad']).' #'.e($r['entidad_id']).'</td><td>'.e($r['evento']).'</td><td>'.e($r['RESPONSABLE']).'</td><td><a href="'.e(url(['p'=>$entity,'evento'=>$r['id']])).'">Ver cambios</a></td></tr>';
  echo '</tbody></table></div></section>';pager($count,$page);return;
 }
 $id=isset($_GET['editar'])?accessInt($_GET['editar'],true):null;
 if($error)$id=accessInt($_POST['id']??'0',true);
 if($id!==null){
  $r=$id?accessSnapshot($entity,$id):null;if($id&&!$r)throw new InvalidArgumentException('Registro inexistente.');
  if(!$r)$r=['id'=>0,'nombre'=>'','descripcion'=>'','email'=>'','activo'=>1,'perfil_id'=>null,'grupos'=>[],'perfiles'=>[],'usuarios'=>[],'permisos'=>[],'sistema'=>0];
  if($error&&!str_contains($error,'mientras editabas')&&($_POST['action']??'')==='seguridad_guardar')foreach(['nombre','email','usuario','descripcion','perfil_id','grupos','perfiles','usuarios','permisos'] as $key)if(isset($_POST[$key])&&((is_array($r[$key]??null)&&is_array($_POST[$key]))||is_string($_POST[$key])))$r[$key]=$_POST[$key];
  echo '<section class="card"><div class="tabletitle"><h2>'.($id?'Editar':'Alta de').' '.e(['usuarios'=>'usuario','grupos'=>'grupo','perfiles'=>'perfil'][$entity]).'</h2><a href="'.e(url(['p'=>$entity])).'">Volver al listado</a></div>';
  if($r['sistema']??false){echo '<p>Perfil protegido del sistema. Sus permisos garantizan la compatibilidad y recuperación de accesos.</p>';foreach($r['permisos'] as $p)echo '<p>'.e(ACCESS_PERMISSIONS[$p]).'</p>';}
  else{
   accessFormHead($entity,$id,'seguridad_guardar',$viewRevision);echo '<label>Nombre<input name="nombre" maxlength="120" required value="'.e($r['nombre']).'"></label>';
   if($entity==='usuarios'){
    echo '<label>Usuario de ingreso (opcional)<input name="usuario" maxlength="50" pattern="[a-zA-Z0-9][a-zA-Z0-9._-]{2,49}" autocomplete="off" value="'.e($r['usuario']??'').'"></label><p class="muted">Se ingresa con este usuario o con el correo. El nombre visible y el perfil no son identificadores de acceso. Si se deja vacío, usar el correo completo.</p>';
    echo '<label>Correo electrónico<input type="email" name="email" maxlength="190" required autocomplete="off" value="'.e($r['email']).'"></label><label>Perfil directo<select name="perfil_id" required><option value="">Seleccionar</option>';
    foreach(query('SELECT id,nombre,activo FROM perfiles ORDER BY nombre')->fetchAll() as $p)echo '<option value="'.e($p['id']).'" '.($r['perfil_id']==$p['id']?'selected':'').' '.($p['activo']?'':'disabled').'>'.e($p['nombre']).($p['activo']?'':' · inactivo').'</option>';echo '</select></label><fieldset><legend>Grupos</legend>';accessOptions('grupos',$r['grupos']);echo '</fieldset>';
    if(!$id){passwordFields();echo '<label class="check"><input type="checkbox" name="requiere_cambio" checked>Exigir cambio de contraseña al ingresar</label>';}
   } else {
    echo '<label>Descripción<textarea name="descripcion" maxlength="500" rows="3">'.e($r['descripcion']).'</textarea></label>';
    if($entity==='grupos'){echo '<fieldset><legend>Perfiles del grupo</legend>';accessOptions('perfiles',$r['perfiles']);echo '</fieldset><fieldset><legend>Usuarios del grupo</legend>';accessOptions('usuarios',$r['usuarios']);echo '</fieldset>';}
    else{echo '<fieldset><legend>Permisos</legend>';foreach(ACCESS_PERMISSIONS as $p=>$label)echo '<label class="check"><input type="checkbox" name="permisos[]" value="'.$p.'" '.(in_array($p,$r['permisos'])?'checked':'').'>'.$label.'</label>';echo '</fieldset>';}
   }
   echo '<label class="check"><input type="checkbox" name="activo" '.($r['activo']?'checked':'').'>Activo</label><button>Guardar cambios</button></form>';
  }
  echo '</section>';
  if($id&&$entity==='usuarios'){
   $effective=effectivePermissions(query('SELECT id,rol,perfil_id FROM usuarios WHERE id=?',[$id])->fetch());echo '<section class="card"><h2>Permisos efectivos</h2><p>Último ingreso: '.e($r['ultimo_acceso']??'Sin ingresos registrados').'</p><p>Cambio de contraseña obligatorio: '.($r['requiere_cambio']?'Sí':'No').'</p><p>'.e(implode(' · ',array_map(fn($p)=>ACCESS_PERMISSIONS[$p],$effective))?:'Sin permisos activos').'</p><p class="muted">Se suman el perfil directo y los perfiles de grupos activos. La baja del usuario impide ingresar aunque conserve asignaciones.</p></section><section class="card"><h2>Restablecer contraseña</h2>';accessFormHead($entity,$id,'seguridad_password',$viewRevision);passwordFields();echo '<label class="check"><input type="checkbox" name="requiere_cambio" checked>Exigir cambio al ingresar</label><button>Restablecer contraseña y cerrar sesiones</button></form></section>';
  }
  if($id&&!($r['sistema']??false)){
   echo '<section class="card"><h2>'.($r['activo']?'Baja':'Reactivación').'</h2><p>La baja es lógica y conserva asignaciones e historial. Los cambios de permisos cierran las sesiones afectadas.</p>';accessFormHead($entity,$id,'seguridad_estado',$viewRevision);echo '<input type="hidden" name="activo" value="'.($r['activo']?'0':'1').'"><button class="secondary">'.($r['activo']?'Dar de baja':'Reactivar').'</button></form></section>';
  }
  if($id&&$entity==='perfiles'){
   echo '<section class="card"><h2>Asignaciones directas y de grupos</h2>';
   foreach(query('SELECT id,nombre FROM usuarios WHERE perfil_id=? ORDER BY nombre',[$id])->fetchAll() as $row)echo '<p><a href="'.e(url(['p'=>'usuarios','editar'=>$row['id']])).'">Usuario: '.e($row['nombre']).'</a></p>';
   foreach(query('SELECT g.id,g.nombre FROM grupos g JOIN grupo_perfiles gp ON gp.grupo_id=g.id WHERE gp.perfil_id=? ORDER BY g.nombre',[$id])->fetchAll() as $row)echo '<p><a href="'.e(url(['p'=>'grupos','editar'=>$row['id']])).'">Grupo: '.e($row['nombre']).'</a></p>';echo '</section>';
  }
  return;
 }
 echo '<section class="card"><p>Las bajas se pueden revertir. Los permisos se suman entre perfil directo y grupos activos.</p><a class="button" href="'.e(url(['p'=>$entity,'editar'=>0])).'">Nuevo '.e(['usuarios'=>'usuario','grupos'=>'grupo','perfiles'=>'perfil'][$entity]).'</a></section>';
 $q=filterValue($_GET,'q');$state=filterValue($_GET,'estado');$args=[];$where=['1=1'];if($q!==''){$where[]='(t.nombre LIKE ?'.($entity==='usuarios'?' OR t.email LIKE ? OR t.usuario LIKE ?':'').')';$args[]='%'.$q.'%';if($entity==='usuarios'){$args[]='%'.$q.'%';$args[]='%'.$q.'%';}}if(in_array($state,['0','1'],true)){$where[]='t.activo=?';$args[]=(int)$state;}
 echo '<form class="card filters"><input type="hidden" name="p" value="'.$entity.'"><label>Buscar<input name="q" value="'.e($q).'" placeholder="Nombre'.($entity==='usuarios'?', usuario o correo':'').'"></label><label>Estado<select name="estado"><option value="">Todos</option><option value="1" '.($state==='1'?'selected':'').'>Activos</option><option value="0" '.($state==='0'?'selected':'').'>Inactivos</option></select></label><div class="actions"><button>Buscar</button><a class="button secondary" href="'.e(url(['p'=>$entity])).'">Limpiar</a></div></form>';
 $columns=$entity==='usuarios'?'t.id,t.nombre,t.usuario,t.email,t.activo,p.nombre perfil,t.ultimo_acceso': 't.id,t.nombre,t.descripcion,t.activo';
 $join=$entity==='usuarios'?' LEFT JOIN perfiles p ON p.id=t.perfil_id':'';
 [$rows,$count,$page]=queryPage("SELECT $columns FROM $entity t$join WHERE ".implode(' AND ',$where).' ORDER BY t.nombre,t.id',$args);
 echo '<section class="card tablecard"><div class="tabletitle"><h2>'.e(ucfirst($entity)).'</h2><span>'.$count.' registros</span></div><div class="tablewrap"><table><thead><tr><th>Nombre</th><th>'.($entity==='usuarios'?'Correo / perfil':'Descripción').'</th><th>Estado</th><th>Gestión</th></tr></thead><tbody>';
 foreach($rows as $r)echo '<tr><td>'.e($r['nombre']).'</td><td>'.e($entity==='usuarios'?($r['usuario']?'Usuario: '.$r['usuario'].' · ':'').$r['email'].' · '.($r['perfil']??'Perfil compatible anterior'):$r['descripcion']).'</td><td>'.($r['activo']?'Activo':'Inactivo').'</td><td><a href="'.e(url(['p'=>$entity,'editar'=>$r['id']])).'">Gestionar</a></td></tr>';
 echo '</tbody></table></div></section>';pager($count,$page);
}

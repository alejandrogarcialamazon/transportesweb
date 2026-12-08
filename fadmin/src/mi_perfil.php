<?php
declare(strict_types=1);
function ownProfilePost(array $u): never {
 foreach(['id','usuario_id','rol','perfil_id','grupos','permisos','activo','requiere_cambio','auth_version','usuario','acceso_hasta'] as $field)if(array_key_exists($field,$_POST))throw new InvalidArgumentException('Desde Mi perfil sólo podés modificar tus datos personales y apariencia.');
 $name=accessText('nombre',120,true);$email=strtolower(accessText('email',190,true));$theme=$_POST['tema']??'';
 if(!filter_var($email,FILTER_VALIDATE_EMAIL))throw new InvalidArgumentException('El correo electrónico no es válido.');
 if(!is_string($theme)||!in_array($theme,['claro','oscuro','gema'],true))throw new InvalidArgumentException('Elegí el tema Claro, Oscuro o Gema.');
 db()->beginTransaction();
 try {
  $rev=(int)query('SELECT revision FROM seguridad_candado WHERE id=1 FOR UPDATE')->fetchColumn();
  if(accessInt($_POST['revision']??'')!==$rev)throw new InvalidArgumentException('La cuenta o la administración cambió mientras editabas. Recargá Mi perfil antes de guardar.');
  query('SELECT id FROM usuarios WHERE id=? FOR UPDATE',[$u['id']])->fetchColumn();
  $fresh=user();if(!$fresh||(int)$fresh['id']!==(int)$u['id'])throw new InvalidArgumentException('La sesión cambió. Volvé a ingresar.');
  $before=accessSnapshot('usuarios',(int)$u['id']);
  if($email!==$fresh['email']){
   $password=$_POST['actual']??'';$hash=query('SELECT password_hash FROM usuarios WHERE id=?',[$u['id']])->fetchColumn();
   if(!is_string($password)||!password_verify($password,$hash))throw new InvalidArgumentException('Para cambiar tu correo, ingresá tu contraseña actual.');
  }
  $identityChanged=$name!==$fresh['nombre']||$email!==$fresh['email'];
  query('UPDATE usuarios SET nombre=?,email=?,tema=?,auth_version=auth_version+? WHERE id=?',[$name,$email,$theme,(int)$identityChanged,$u['id']]);
  accessLog('usuarios',(int)$u['id'],'perfil_propio',$before,accessSnapshot('usuarios',(int)$u['id']));
  query('UPDATE seguridad_candado SET revision=revision+1 WHERE id=1');db()->commit();
  $_SESSION['auth_version']=(int)$fresh['auth_version']+(int)$identityChanged;
  if($identityChanged)session_regenerate_id(true);
  $_SESSION['profile_notice']='Tu perfil y tu preferencia de apariencia se guardaron.';redirect(['p'=>'mi_perfil']);
 }catch(Throwable $ex){if(db()->inTransaction())db()->rollBack();if($ex instanceof PDOException&&$ex->getCode()==='23000')throw new InvalidArgumentException('El correo electrónico ya está registrado.');throw $ex;}
}
function ownProfileView(array $u,?string $error=null): void {
 $revision=(int)query('SELECT revision FROM seguridad_candado WHERE id=1')->fetchColumn();
 $current=user();if(!$current)throw new InvalidArgumentException('Volvé a ingresar.');
 $data=$current;
 if($current['usuario'])echo '<section class="card"><p>Usuario de acceso: <b>'.e($current['usuario']).'</b></p>'.($current['acceso_hasta']?'<p>Acceso temporal hasta '.e((new DateTimeImmutable($current['acceso_hasta'],new DateTimeZone('UTC')))->setTimezone(new DateTimeZone('America/Argentina/Buenos_Aires'))->format('d/m/Y H:i:s')).' (Argentina).</p>':'').'</section>';
 if($error&&!str_contains($error,'mientras editabas'))foreach(['nombre','email','tema'] as $field)if(isset($_POST[$field])&&is_string($_POST[$field]))$data[$field]=$_POST[$field];
 if($error)echo '<p class="card error" role="alert">'.e($error).'</p>';
 if(isset($_SESSION['profile_notice'])){echo '<p class="card" role="status">'.e($_SESSION['profile_notice']).'</p>';unset($_SESSION['profile_notice']);}
 echo '<section class="card"><h2>Mis datos y apariencia</h2><p>Actualizá tu nombre y correo. El tema elegido se aplica a todas tus pantallas y se conserva al volver a ingresar.</p><form method="post" class="access-form">'.csrf().'<input type="hidden" name="action" value="mi_perfil_guardar"><input type="hidden" name="revision" value="'.e($revision).'">';
 echo '<label>Nombre<input name="nombre" maxlength="120" autocomplete="name" required value="'.e($data['nombre']).'"></label><label>Correo electrónico<input type="email" name="email" maxlength="190" autocomplete="username" required value="'.e($data['email']).'"></label><label>Contraseña actual · sólo si cambiás el correo<input type="password" name="actual" autocomplete="current-password"></label>';
 echo '<fieldset><legend>Apariencia</legend><div class="theme-picks">';
 foreach(['claro'=>['Claro','El diseño actual, con superficies claras.'],'oscuro'=>['Oscuro','Superficies oscuras y texto de alto contraste.'],'gema'=>['Gema','Carbón mate, acero y naranja de seguridad. Controles de campo y cifras técnicas.']] as $value=>[$label,$desc])echo '<label class="theme-choice"><span class="theme-sample sample-'.$value.'" aria-hidden="true">Fraga <span>Mi cuenta</span></span><span class="theme-title"><input type="radio" name="tema" value="'.$value.'" '.($data['tema']===$value?'checked':'').' required>'.$label.'</span><span class="muted">'.$desc.'</span></label>';
 echo '</div></fieldset><button>Guardar mi perfil</button></form></section><section class="card"><h2>Acceso de mi cuenta</h2><p>Tus perfiles y grupos se administran desde Administración. Permisos actuales:</p><ul>';
 foreach($u['permisos'] as $p)echo '<li>'.e(ACCESS_PERMISSIONS[$p]).'</li>';
 echo '</ul><a class="button secondary" href="'.e(url(['p'=>'mi_clave'])).'">Cambiar mi contraseña</a></section>';
}

<?php
declare(strict_types=1);
require __DIR__.'/../src/bootstrap.php';
$r=json_decode(file_get_contents(__DIR__.'/../mobile-release/release.json'),true,512,JSON_THROW_ON_ERROR);
foreach(['sha256','firma_sha256'] as $f)if(!preg_match('/^[a-f0-9]{64}$/',$r[$f]))throw new RuntimeException('Huella inválida.');
if($r['paquete']!=='ar.com.transportesfraga.mobile'||$r['api_version']!==1||$r['sdk_minimo']<26)throw new RuntimeException('Metadatos no permitidos.');
mobileApkPath($r);$GLOBALS['execution']=bin2hex(random_bytes(16));
db()->beginTransaction();try{
 $old=query('SELECT * FROM movil_versiones WHERE version_codigo=?',[$r['version_codigo']])->fetch();
 if($old){if($old['sha256']!==$r['sha256'])throw new RuntimeException('No se reemplaza un código de versión ya registrado.');db()->commit();echo "Versión existente verificada.\n";exit;}
 query('INSERT INTO movil_versiones(version_codigo,version_nombre,paquete,api_version,sdk_minimo,sdk_objetivo,sha256,firma_sha256,archivo,notas,publicada) VALUES(?,?,?,?,?,?,?,?,?,?,1)',[$r['version_codigo'],$r['version_nombre'],$r['paquete'],$r['api_version'],$r['sdk_minimo'],$r['sdk_objetivo'],$r['sha256'],$r['firma_sha256'],$r['archivo'],$r['notas']]);
 mobileAudit('version_registrada',['version_codigo'=>$r['version_codigo'],'sha256'=>$r['sha256'],'firma'=>$r['firma_sha256']]);db()->commit();echo "APK verificado registrado y publicado.\n";
}catch(Throwable $e){if(db()->inTransaction())db()->rollBack();throw $e;}

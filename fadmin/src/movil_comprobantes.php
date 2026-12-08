<?php
declare(strict_types=1);
function mobileReceiptImages(array $data): array {
 $items=$data['imagenes']??null;if(!is_array($items)||!array_is_list($items)||count($items)<1||count($items)>5)mobileFail(422,'IMAGENES_INVALIDAS','Adjuntá entre 1 y 5 imágenes.');
 $result=[];$total=0;
 foreach($items as $item){
  if(!is_string($item)||strlen($item)>2796204)mobileFail(413,'IMAGEN_GRANDE','Cada imagen admite hasta 2 MB.');
  $bytes=base64_decode($item,true);if($bytes===false||$bytes==='')mobileFail(422,'IMAGEN_INVALIDA','La imagen no es válida.');
  $n=strlen($bytes);$total+=$n;if($n>2097152||$total>8388608)mobileFail(413,'IMAGEN_GRANDE','Máximo 2 MB por imagen y 8 MB por comprobante.');
  $info=@getimagesizefromstring($bytes);$mime=(new finfo(FILEINFO_MIME_TYPE))->buffer($bytes);
  if(!$info||!in_array($info[2],[IMAGETYPE_JPEG,IMAGETYPE_PNG],true)||!in_array($mime,['image/jpeg','image/png'],true)||($info['mime']??'')!==$mime||$info[0]<1||$info[1]<1||$info[0]>4096||$info[1]>4096||$info[0]*$info[1]>16777216)mobileFail(422,'IMAGEN_INVALIDA','Usá una foto JPEG o PNG de hasta 4096 × 4096 píxeles.');
  if(($mime==='image/jpeg'&&(!str_starts_with($bytes,"\xff\xd8")||!str_ends_with($bytes,"\xff\xd9")))||($mime==='image/png'&&!str_ends_with($bytes,"\x00\x00\x00\x00IEND\xaeB\x60\x82")))mobileFail(422,'IMAGEN_INCOMPLETA','La imagen está incompleta. Volvé a seleccionarla.');
  $result[]=['contenido'=>$bytes,'mime'=>$mime,'ancho'=>$info[0],'alto'=>$info[1],'bytes'=>$n,'sha256'=>hash('sha256',$bytes)];
 }
 return $result;
}
function mobileReceiptMeta(string $event): array {return query('SELECT id,orden,mime,ancho,alto,bytes,sha256 FROM movil_comprobantes WHERE evento_id=? ORDER BY orden',[$event])->fetchAll();}
function mobileImage(string $id,?array $session=null,?array $actor=null): never {
 if(!preg_match('/^[a-f0-9]{32}$/',$id))mobileFail(404,'IMAGEN_INEXISTENTE','Imagen no disponible.');
 $sql='SELECT c.*,e.usuario_id,e.dispositivo_id FROM movil_comprobantes c JOIN movil_eventos e ON e.id=c.evento_id WHERE c.id=?';$args=[$id];
 if($session){$sql.=' AND e.usuario_id=? AND e.lote_id=? AND e.chofer_id=?';array_push($args,$session['usuario_id'],$session['lote_id'],$session['chofer_id']);}
 elseif(!$actor||!can($actor,'gestionar_movil'))mobileFail(403,'SIN_PERMISO','No tenés acceso a esta imagen.');
 $r=query($sql,$args)->fetch();if(!$r)mobileFail(404,'IMAGEN_INEXISTENTE','Imagen no disponible.');
 mobileAudit('comprobante_consultado',['id'=>$id,'sha256'=>$r['sha256']],(int)$r['usuario_id'],(int)$r['dispositivo_id'],$actor?(int)$actor['id']:null);
 header('Content-Type: '.$r['mime']);header('Content-Length: '.$r['bytes']);header('Cache-Control: private, no-store');header('X-Content-Type-Options: nosniff');header('X-Checksum-SHA256: '.$r['sha256']);
 header('Content-Disposition: '.(isset($_GET['descargar'])?'attachment':'inline').'; filename="comprobante-'.$id.($r['mime']==='image/png'?'.png':'.jpg').'"');echo $r['contenido'];exit;
}
function mobileReceiptAdminImages(string $id): void {
 $images=mobileReceiptMeta($id);if(!$images)return;
 echo '<div class="receipt-images">';foreach($images as $image){$link=url(['p'=>'movil_admin','imagen'=>$image['id']]);echo '<figure><a target="_blank" rel="noopener" href="'.e($link).'"><img loading="lazy" src="'.e($link).'" alt="Comprobante, imagen '.e($image['orden']).'"></a><figcaption>Imagen '.e($image['orden']).' · '.e($image['ancho']).' × '.e($image['alto']).' · '.e($image['bytes']).' bytes<br><a href="'.e(url(['p'=>'movil_admin','imagen'=>$image['id'],'descargar'=>1])).'">Descargar imagen</a><details><summary>Huella SHA-256</summary><code>'.e($image['sha256']).'</code></details></figcaption></figure>';}
 echo '</div>';
}

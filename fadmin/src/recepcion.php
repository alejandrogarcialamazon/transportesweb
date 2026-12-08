<?php
function rawValue(array $value): string {
 if($value[0]==='null')return 'NULL (origen)';
 if($value[0]==='blob')return 'BLOB · '.(strlen($value[1])/2).' bytes · vista hexadecimal '.substr($value[1],0,64);
 return (string)$value[1];
}
function receptionBatch(string $id): array {
 $batch=query('SELECT * FROM lotes WHERE id=?',[$id])->fetch();if(!$batch)throw new InvalidArgumentException('Lote inexistente.');return $batch;
}
function receptionDownloads(array $u,string $id): void {
 admin($u);receptionBatch($id);
 $findings=query('SELECT h.tabla,h.ordinal,h.id_legado,h.campo,h.codigo,h.severidad,h.valor_original,hr.accion resolucion FROM hallazgos h LEFT JOIN hallazgos_resoluciones hr ON hr.hallazgo_id=h.id WHERE h.lote_id=? ORDER BY h.tabla,h.ordinal,h.campo',[$id])->fetchAll();
 header('Content-Type: application/json; charset=utf-8');header('Content-Disposition: attachment; filename="hallazgos-'.$id.'.json"');echo json_encode(['lote'=>$id,'hallazgos'=>$findings],JSON_PRETTY_PRINT|JSON_UNESCAPED_UNICODE);exit;
}
function receptionView(array $u,string $id,bool $detail=false): void {
 admin($u);$b=receptionBatch($id);$resolution=resolutionInfo($id);
 echo '<section class="card"><h2>Recepción del lote '.e(substr($id,0,12)).'</h2><p>Estado: <b>'.e($b['estado']).'</b> · Mapeo: '.e($b['mapeo_version']).' · Recepción íntegra: '.($b['recepcion_completa']?'Sí':'Pendiente').'</p><p>'.e($b['calidad_bloqueos']).' bloqueos y '.e($b['calidad_observaciones']).' observaciones.</p><p class="muted">El origen se conserva por separado. NULL genuino, columna ausente y fecha no proyectable tienen significados diferentes. No se corrigen datos desde esta pantalla.</p><a class="button secondary" href="'.e(url(['p'=>'importacion','id'=>$id])).'">Volver al diagnóstico</a> <a class="button secondary" href="'.e(url(['p'=>'recepcion','id'=>$id,'hallazgos_json'=>1])).'">Descargar hallazgos JSON</a></section>';
 if($resolution)echo '<section class="card warning"><h2>Resolución conservadora aplicada</h2><p>'.e($resolution['fechas_null_con_original']).' fechas no representables se consultan como NULL, con el ISO original conservado; '.e($resolution['referencias_sin_cabecera']).' referencias IVA permanecen sin cabecera. No se inventaron fechas ni facturas.</p><p>Versión: '.e($resolution['version']).'. Los hallazgos originales permanecen auditables.</p></section>';
 $table=filterValue($_GET,'tabla');$available=query('SELECT tabla,filas,campos,columnas_ausentes FROM recepcion_tablas WHERE lote_id=? ORDER BY tabla',[$id])->fetchAll();
 if(!$available){echo '<section class="card empty">No hay recepción completa para esta versión. Volvé a diagnosticar el respaldo autorizado.</section>';return;}
 $catalog=array_column($available,null,'tabla');if($table==='')$table=$available[0]['tabla'];if(!isset($catalog[$table]))throw new InvalidArgumentException('Tabla de recepción inválida.');
 if($detail){
  $row=query('SELECT * FROM recepcion_filas WHERE lote_id=? AND tabla=? AND ordinal=?',[$id,$table,filterValue($_GET,'ordinal')])->fetch();if(!$row)throw new InvalidArgumentException('Registro recibido inexistente.');
  $fields=json_decode($catalog[$table]['campos'],true);$absent=json_decode($catalog[$table]['columnas_ausentes'],true);$values=json_decode($row['valores'],true);$dates=json_decode($row['proyeccion_fechas'],true);
  echo '<section class="card"><h2>'.e($table).' · ID original #'.e($row['id_legado']).'</h2><p class="muted">Ordinal '.e($row['ordinal']).' · Huella '.e($row['huella']).'</p><dl class="detail">';
  foreach($fields as $i=>$field){$text=in_array($field,$absent,true)?'NULL (columna ausente en origen)':rawValue($values[$i]);echo '<div><dt>'.e($field).'</dt><dd>'.e($text);if(array_key_exists($field,$dates)&&$dates[$field]===null&&$values[$i][0]!=='null')echo '<p class="badge error">Proyección tipada: NULL · Original conservado</p>';echo '</dd></div>';}
  echo '</dl></section><p><a class="button secondary" href="'.e(url(['p'=>'recepcion','id'=>$id,'tabla'=>$table])).'">Ver tabla recibida</a></p>';return;
 }
 echo '<section class="card tablecard"><div class="tabletitle"><h2>Impacto de los hallazgos</h2></div>';
 tableView(query('SELECT h.tabla TABLA,h.campo CAMPO,h.codigo CODIGO,h.severidad SEVERIDAD,hr.accion TRATAMIENTO,COUNT(*) CASOS FROM hallazgos h LEFT JOIN hallazgos_resoluciones hr ON hr.hallazgo_id=h.id WHERE h.lote_id=? GROUP BY h.tabla,h.campo,h.codigo,h.severidad,hr.accion ORDER BY h.severidad,h.tabla,h.campo',[$id])->fetchAll(),'',null);echo '</section>';
 echo '<form class="card filters"><input type="hidden" name="p" value="recepcion"><input type="hidden" name="id" value="'.e($id).'"><label>Tabla recibida<select name="tabla">';foreach($available as $option)echo '<option value="'.e($option['tabla']).'" '.($option['tabla']===$table?'selected':'').'>'.e($option['tabla']).' · '.e($option['filas']).' filas</option>';echo '</select></label><label>Registros<select name="solo_hallazgos"><option value="">Todos</option><option value="1" '.(filterValue($_GET,'solo_hallazgos')?'selected':'').'>Con hallazgos</option></select></label><div class="actions"><button>Consultar recepción</button></div></form>';
 $where='lote_id=? AND tabla=?';$args=[$id,$table];if(filterValue($_GET,'solo_hallazgos'))$where.=' AND EXISTS(SELECT 1 FROM hallazgos h WHERE h.lote_id=recepcion_filas.lote_id AND h.tabla=recepcion_filas.tabla AND h.ordinal=recepcion_filas.ordinal)';
 [$rows,$count,$page]=queryPage('SELECT ordinal,id_legado,huella FROM recepcion_filas WHERE '.$where.' ORDER BY ordinal',$args);
 echo '<section class="card tablecard"><div class="tabletitle"><h2>'.e($table).'</h2><span>'.e($count).' filas conservadas</span></div><div class="tablewrap"><table><tr><th>Ordinal</th><th>ID original</th><th>Huella</th><th>Consulta</th></tr>';
 foreach($rows as $row)echo '<tr><td>'.e($row['ordinal']).'</td><td>'.e($row['id_legado']).'</td><td>'.e($row['huella']).'</td><td><a href="'.e(url(['p'=>'recibido','id'=>$id,'tabla'=>$table,'ordinal'=>$row['ordinal']])).'">Ver original y proyección</a></td></tr>';
 echo '</table></div></section>';pager($count,$page);
}

<?php
/** Queries shared by HTML pagination and XLSX; identifiers come only from source metadata. */
function filterValue(array $f,string $name): string { $v=$f[$name]??'';if(!is_scalar($v))throw new InvalidArgumentException('Filtro inválido.');return trim((string)$v); }
function addFilters(array &$where,array &$args,array $f,array $mapping,?string $date=null): void {
 foreach($mapping as $key=>$column){$value=filterValue($f,$key);if($value!==''){$where[]="$column=?";$args[]=$value;}}
 if($date)foreach(['desde'=>'>=','hasta'=>'<'] as $key=>$op){$v=filterValue($f,$key);if($v==='')continue;$d=DateTimeImmutable::createFromFormat('!Y-m-d',$v);if(!$d||$d->format('Y-m-d')!==$v)throw new InvalidArgumentException('Fecha inválida.');$where[]="$date $op ?";$args[]=$key==='hasta'?$d->modify('+1 day')->format('Y-m-d'):$v;}
 if(filterValue($f,'desde') && filterValue($f,'hasta') && $f['desde']>$f['hasta'])throw new InvalidArgumentException('El período está invertido.');
}
function historyQuery(string $table,string $lote,array $f): array {
 $meta=tables()[$table]??null;if(!$meta||$table==='REPORTES')throw new InvalidArgumentException('Entidad inválida.');
 $fields=array_map(fn($c)=>'t.'.$c,$meta['fields']);$joins='';$where=['t.lote_id=?'];$args=[$lote];$map=[];$date=null;
 switch($table){
 case 'CLIENTES':$map=['cliente'=>'t.CLIENTE_ID','tipo_fiscal'=>'t.TIPO_CONTRIBUYENTE_ID'];break;
 case 'CLIENTES_CUENTAS':$joins=' LEFT JOIN op_CLIENTES c ON c.lote_id=t.lote_id AND c.CLIENTE_ID=t.CLIENTE_ID';$fields[]='c.NOMBRE CLIENTE';$map=['cliente'=>'t.CLIENTE_ID','cuenta'=>'t.CLIENTE_CUENTA_ID'];break;
 case 'PEDIDOS_SERVICIOS':
  $joins=' LEFT JOIN op_CLIENTES_CUENTAS q ON q.lote_id=t.lote_id AND q.CLIENTE_CUENTA_ID=t.CLIENTE_CUENTA_ID LEFT JOIN op_CLIENTES c ON c.lote_id=q.lote_id AND c.CLIENTE_ID=q.CLIENTE_ID LEFT JOIN op_CHOFERES ch ON ch.lote_id=t.lote_id AND ch.CHOFER_ID=t.CHOFER_ID LEFT JOIN op_PRESTADORES pr ON pr.lote_id=t.lote_id AND pr.PRESTADOR_ID=t.PRESTADOR_ID';
  array_push($fields,'c.CLIENTE_ID','c.NOMBRE CLIENTE','q.NOMBRE CUENTA','ch.NOMBRE CHOFER_DEL_PEDIDO','pr.NOMBRE PRESTADOR_DEL_PEDIDO');
  $map=['cliente'=>'c.CLIENTE_ID','cuenta'=>'t.CLIENTE_CUENTA_ID','area'=>'t.AREA_ID','chofer'=>'t.CHOFER_ID','prestador'=>'t.PRESTADOR_ID'];$date='t.FECHA_HORA';
  if(filterValue($f,'sin_informe'))$where[]='NOT EXISTS(SELECT 1 FROM op_INFORMES_SERVICIOS i WHERE i.lote_id=t.lote_id AND i.PEDIDO_SERVICIO_ID=t.PEDIDO_SERVICIO_ID)';break;
 case 'FACTURAS':
  $joins=' LEFT JOIN op_EMPRESAS em ON em.lote_id=t.lote_id AND em.EMPRESA_ID=t.EMPRESA_ID LEFT JOIN op_CLIENTES_CUENTAS q ON q.lote_id=t.lote_id AND q.CLIENTE_CUENTA_ID=t.CLIENTE_CUENTA_ID LEFT JOIN op_CLIENTES c ON c.lote_id=q.lote_id AND c.CLIENTE_ID=q.CLIENTE_ID';
  array_push($fields,'em.NOMBRE EMPRESA','q.NOMBRE CUENTA','c.CLIENTE_ID','c.NOMBRE CLIENTE',"CASE WHEN t.NUMERO_PV IS NULL OR t.NUMERO IS NULL THEN 'Parcial en origen' ELSE 'Informada' END NUMERACION");
  $map=['empresa'=>'t.EMPRESA_ID','cuenta'=>'t.CLIENTE_CUENTA_ID','cliente'=>'c.CLIENTE_ID','numero'=>'t.NUMERO','pv'=>'t.NUMERO_PV','letra'=>'t.LETRA','tipo'=>'t.TIPO'];$date='t.FECHA_HORA';
  if(filterValue($f,'anulado')==='__NULL__')$where[]='t.ANULADO IS NULL';elseif(filterValue($f,'anulado')!==''){$where[]='t.ANULADO=?';$args[]=$f['anulado'];}break;
 case 'FACTURAS_ITEMS':$map=['factura'=>'t.FACTURA_ID','renglon'=>'t.IS_SERVICIO_ID','prestador'=>'t.PRESTADOR_ID'];break;
 case 'FACTURAS_IVA':$joins=' LEFT JOIN op_FACTURAS f ON f.lote_id=t.lote_id AND f.FACTURA_ID=t.FACTURA_ID';$fields[]="CASE WHEN t.FACTURA_ID IS NOT NULL AND f.FACTURA_ID IS NULL THEN 'Cabecera inexistente' ELSE 'Vínculo conservado' END CABECERA";$map=['factura'=>'t.FACTURA_ID'];if(filterValue($f,'sin_cabecera'))$where[]='t.FACTURA_ID IS NOT NULL AND f.FACTURA_ID IS NULL';break;
 case 'GASTOS':case 'LIQUIDACIONES':$joins=' LEFT JOIN op_PRESTADORES pr ON pr.lote_id=t.lote_id AND pr.PRESTADOR_ID=t.PRESTADOR_ID';$fields[]='pr.NOMBRE PRESTADOR';$date='t.FECHA';$map=['prestador'=>'t.PRESTADOR_ID','liquidacion'=>$table==='GASTOS'?'t.LIQUIDACION_ID':'t.LIQUIDACION_ID'];
  if($table==='LIQUIDACIONES'){ $fields[]='(SELECT COUNT(*) FROM op_IS_SERVICIOS r WHERE r.lote_id=t.lote_id AND r.LIQUIDACION_ID=t.LIQUIDACION_ID) RENGLONES_VINCULADOS';$fields[]='(SELECT COUNT(*) FROM op_GASTOS g WHERE g.lote_id=t.lote_id AND g.LIQUIDACION_ID=t.LIQUIDACION_ID) GASTOS_VINCULADOS';}break;
 case 'IS_SERVICIOS':$date='t.FECHA';$map=['informe'=>'t.INFORME_SERVICIO_ID','prestador'=>'t.PRESTADOR_ID','chofer'=>'t.CHOFER_ID','liquidacion'=>'t.LIQUIDACION_ID','renglon'=>'t.IS_SERVICIO_ID'];break;
 case 'INFORMES_SERVICIOS':$date='t.FECHA_HORA';$map=['pedido'=>'t.PEDIDO_SERVICIO_ID','cuenta'=>'t.CLIENTE_CUENTA_ID','area'=>'t.AREA_ID'];break;
 case 'TARIFAS_PRECIOS':$map=['tarifa'=>'t.TARIFA_ID'];break;
 case 'PUNTOS_DE_VENTA':case 'COMPROBANTES_NUMERACION':$map=['empresa'=>'t.EMPRESA_ID'];break;
 }
 if(resolutionInfo($lote))$fields[]=exceptionSql($table,'t',$meta['pk']).' EXCEPCIONES_DE_ORIGEN';
 addFilters($where,$args,$f,$map,$date);
 $search=filterValue($f,'q');if($search!==''){$field=in_array('NOMBRE',$meta['fields'],true)?'NOMBRE':(in_array('DESCRIPCION',$meta['fields'],true)?'DESCRIPCION':$meta['pk']);$where[]="t.$field LIKE ?";$args[]='%'.$search.'%';}
 return ['SELECT '.implode(',',$fields)." FROM op_$table t".$joins.' WHERE '.implode(' AND ',$where).' ORDER BY '.($date?$date.',':'').'t.'.$meta['pk'],$args];
}
function summaryQuery(string $kind,string $lote,array $f): array {
 [$sql,$args]=reportQuery($lote,$f);
 [$id,$name]=match($kind){'resumen_cliente'=>['CLIENTE_ID','CLIENTE'],'resumen_prestador'=>['PRESTADOR_ID','PRESTADOR'],default=>['CHOFER_ID','CHOFER']};
 $search=filterValue($f,'q');$searchWhere=$search!==''?" WHERE $name LIKE ?":'';if($search!=='')$args[]='%'.$search.'%';
 return ["SELECT $id,$name,COUNT(IS_SERVICIO_ID) RENGLONES,SUM(TOTAL) TOTAL_HISTORICO,SUM(TOTAL_A_FACTURAR) A_FACTURAR_HISTORICO,SUM(TOTAL_COMISION) COMISION_HISTORICA,SUM(IVA) IVA_HISTORICO,SUM(PRESTADOR_A_COBRAR) PRESTADOR_A_COBRAR_HISTORICO,SUM(PRESTADOR_COBRADO) PRESTADOR_COBRADO_HISTORICO FROM ($sql) base$searchWhere GROUP BY $id,$name ORDER BY $name,$id",$args];
}
function queryPage(string $sql,array $args): array {
 $count=(int)query('SELECT COUNT(*) FROM ('.$sql.') conteo',$args)->fetchColumn();$page=min(max(1,(int)($_GET['pagina']??1)),max(1,(int)ceil($count/100)));
 return [query($sql.' LIMIT 100 OFFSET '.(($page-1)*100),$args)->fetchAll(),$count,$page];
}
function pager(int $count,int $page): void {
 if($count<=100)return;echo '<div class="card"><p>Página '.$page.' de '.(int)ceil($count/100).'. XLSX incluye todos los resultados filtrados.</p>';
 foreach(['Anterior'=>$page-1,'Siguiente'=>$page+1] as $label=>$number)if($number>=1&&$number<=ceil($count/100))echo '<a class="button secondary" href="'.e(url(array_merge($_GET,['pagina'=>$number]))).'">'.$label.'</a> ';echo '</div>';
}
function lookupFilter(string $name,string $label,string $table,string $lote): void {
 $meta=tables()[$table];$display=in_array('NOMBRE',$meta['fields'],true)?'NOMBRE':$meta['pk'];
 echo '<label>'.e($label).'<select name="'.e($name).'"><option value="">Todos</option>';
 foreach(query("SELECT {$meta['pk']} id,$display label FROM op_$table WHERE lote_id=? ORDER BY $display",[$lote])->fetchAll() as $o)echo '<option value="'.e($o['id']).'" '.((string)$o['id']===filterValue($_GET,$name)?'selected':'').'>'.e($o['label']).' · #'.e($o['id']).'</option>';
 echo '</select></label>';
}
function historyFilters(string $table,string $lote,array $u): void {
 echo '<form class="card filters" method="get"><input type="hidden" name="p" value="'.e($table).'"><input type="hidden" name="lote" value="'.e($lote).'"><label>Buscar<input name="q" value="'.e(filterValue($_GET,'q')).'" placeholder="Nombre, descripción o ID"></label>';
 $lookups=match($table){'FACTURAS'=>['empresa','cliente','cuenta'],'PEDIDOS_SERVICIOS'=>['cliente','cuenta','area','prestador','chofer'],'LIQUIDACIONES'=>['prestador'],'GASTOS'=>['prestador','liquidacion'],'resumen_cliente','resumen_prestador','resumen_chofer'=>['cliente','cuenta','prestador','chofer','area'],default=>[]};
 $catalog=['liquidacion'=>['Liquidación','LIQUIDACIONES'],'empresa'=>['Empresa','EMPRESAS'],'cliente'=>['Cliente','CLIENTES'],'cuenta'=>['Cuenta','CLIENTES_CUENTAS'],'area'=>['Área','AREAS'],'prestador'=>['Prestador','PRESTADORES'],'chofer'=>['Chofer','CHOFERES']];
 foreach($lookups as $key){[$label,$source]=$catalog[$key];lookupFilter($key,$label,$source,$lote);}
 if(in_array($table,['FACTURAS','PEDIDOS_SERVICIOS','GASTOS','LIQUIDACIONES','resumen_cliente','resumen_prestador','resumen_chofer'],true))foreach(['desde'=>'Desde','hasta'=>'Hasta · inclusive'] as $key=>$label)echo '<label>'.$label.'<input type="date" name="'.$key.'" value="'.e(filterValue($_GET,$key)).'"></label>';
 if($table==='FACTURAS'){
  foreach(['numero'=>'Número','pv'=>'Punto de venta','letra'=>'Letra','tipo'=>'Tipo original'] as $key=>$label)echo '<label>'.$label.'<input name="'.$key.'" value="'.e(filterValue($_GET,$key)).'"></label>';
  echo '<label>Anulación literal<select name="anulado"><option value="">Todos</option>';foreach(['__NULL__'=>'NULL en origen','S'=>'S en origen','N'=>'N en origen'] as $value=>$label)echo '<option value="'.$value.'" '.(filterValue($_GET,'anulado')===$value?'selected':'').'>'.$label.'</option>';echo '</select></label>';
 }
 if($table==='FACTURAS_IVA')echo '<label>Cabecera<select name="sin_cabecera"><option value="">Todas</option><option value="1" '.(filterValue($_GET,'sin_cabecera')?'selected':'').'>Inexistente en origen</option></select></label>';
 if($table==='PEDIDOS_SERVICIOS')echo '<label>Vínculo a informe<select name="sin_informe"><option value="">Todos</option><option value="1" '.(filterValue($_GET,'sin_informe')?'selected':'').'>Sin informe asociado</option></select></label>';
 echo '<div class="actions"><button>Aplicar filtros</button>'.(can($u,'exportar')?'<button name="xlsx" value="1" class="secondary">Exportar XLSX</button>':'').'<a class="button secondary" href="'.e(url(['p'=>$table,'lote'=>$lote])).'">Limpiar</a></div></form>';
}
function navIcon(string $heading): string {
 $paths=match($heading){
 'Trabajo'=>'<path d="M3 6h11v11H3zM14 10h4l3 4v3h-7M6 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4zm12 0a2 2 0 1 0 0-4 2 2 0 0 0 0 4z"/>',
 'Servicios y maestros'=>'<path d="M20 4a6 6 0 0 1-7 8L6 20l-3-3 8-7a6 6 0 0 1 8-7l-4 4 2 2z"/>',
 'Resúmenes'=>'<rect x="4" y="3" width="16" height="18" rx="1"/><path d="M8 7h8M8 11h8M8 15h5M8 18h5"/>',
 'Facturación histórica'=>'<path d="M6 3h12v18l-3-2-3 2-3-2-3 2zM9 7h6M9 11h6M9 15h4"/>',
 'Administración'=>'<path d="m12 3 8 4v10l-8 4-8-4V7z"/><circle cx="12" cy="12" r="3"/>',
 default=>'<circle cx="12" cy="7" r="4"/><path d="M4 21v-3a8 8 0 0 1 16 0v3z"/>'};
 return '<svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'.$paths.'</svg>';
}
function renderNav(array $labels,string $page,string $lote,array $u): void {
 $groups=['Trabajo'=>['inicio','CLIENTES','CLIENTES_CUENTAS','PEDIDOS_SERVICIOS','informes'],
 'Servicios y maestros'=>['IS_SERVICIOS','GASTOS','LIQUIDACIONES','CHOFERES','PRESTADORES','PRESTACIONES','SERVICIOS','AREAS','TARIFAS','TARIFAS_PRECIOS'],
 'Resúmenes'=>['resumen_cliente','resumen_prestador','resumen_chofer'],
 'Facturación histórica'=>['FACTURAS','FACTURAS_ITEMS','FACTURAS_IVA','EMPRESAS','PUNTOS_DE_VENTA','COMPROBANTES_NUMERACION','ITEMS','TIPOS_CONTRIBUYENTES','ALICUOTAS_IVA','PROVINCIAS']];
 if(!can($u,'consultar'))$groups=[];
 $administration=[];if(can($u,'importar'))$administration[]='importacion';if(can($u,'seguridad'))array_push($administration,'usuarios','grupos','perfiles','accesos_auditoria');
 if(can($u,'gestionar_movil'))$administration[]='movil_admin';
 if($administration)$groups['Administración']=$administration;
 $groups['Mi cuenta']=['mi_perfil','mi_clave','android'];
 foreach($groups as $heading=>$keys){
  echo '<details class="nav-section" name="fraga-menu"><summary class="'.(in_array($page,$keys,true)?'current':'').'"><span class="nav-label">'.navIcon($heading).e($heading).'</span></summary><div class="nav-options">';
  foreach($keys as $key)echo '<a class="'.($page===$key?'active':'').'" '.($page===$key?'aria-current="page" ':'').'href="'.e(url(['p'=>$key,'lote'=>$lote])).'">'.e($labels[$key]).'</a>';
  echo '</div></details>';
 }
}

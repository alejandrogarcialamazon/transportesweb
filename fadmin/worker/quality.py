"""Lossless reception and explicit findings; never logs source business values."""
import datetime,hashlib,json,os,re
from contextlib import closing
from pathlib import Path
from zoneinfo import ZoneInfo
import importar_fdb as legacy

VERSION='relevamiento-2-v4'
SEMANTIC=(('FACTURAS_IVA','FACTURA_ID','FACTURAS','FACTURA_ID','bloqueo'),
 ('FACTURAS_IVA','ALICUOTA_IVA_ID','ALICUOTAS_IVA','ALICUOTA_IVA_ID','observacion'),
 ('CLIENTES','PROVINCIA_ID','PROVINCIAS','PROVINCIA_ID','observacion'),
 ('PRESTADORES','ITEM_ID','ITEMS','ITEM_ID','observacion'),
 ('COMPROBANTES_NUMERACION','PUNTO_DE_VENTA_ID','PUNTOS_DE_VENTA','PUNTO_DE_VENTA_ID','observacion'))

def receive(db,lote,source,available,result,schema_name):
    fields=legacy.expected_columns(schema_name)
    definitions=Path(legacy.__file__).with_name(schema_name).read_text()
    date_fields={t:set(re.findall(r'^\s*([A-Z_]+) (?:DATETIME|DATE)\b',body,re.M)) for t,body in re.findall(r'CREATE TABLE (\w+) \((.*?)\) ENGINE=',definitions,re.S)}
    relations=[(*fk,'bloqueo') for fk in legacy.foreign_keys(schema_name)]
    relations += [r for r in SEMANTIC if r[0] in fields and r[1] in fields[r[0]] and r[2] in fields]
    parent_ids={}
    for _,_,parent,pk,_ in relations:
        if (parent,pk) not in parent_ids:
            source.execute(f'SELECT {pk} FROM {parent}')
            parent_ids[parent,pk]={str(r[0]) for r in source.fetchall()}
    cutoff=datetime.date.fromisoformat(os.getenv('FLETES_REVIEW_DATE',datetime.datetime.now(ZoneInfo('America/Argentina/Buenos_Aires')).date().isoformat()))
    counts={'bloqueos':0,'observaciones':0,'por_codigo':{},'por_tabla':{}}
    db.autocommit=False
    try:
        with closing(db.cursor()) as out:
            out.execute('DELETE FROM hallazgos WHERE lote_id=%s',(lote,))
            out.execute('DELETE FROM recepcion_filas WHERE lote_id=%s',(lote,))
            out.execute('DELETE FROM recepcion_tablas WHERE lote_id=%s',(lote,))
            for table,cols in fields.items():
                missing=[f for f in cols if f not in available[table]]
                out.execute('INSERT INTO recepcion_tablas VALUES(%s,%s,%s,%s,%s,%s)',(lote,table,json.dumps(cols),json.dumps(missing),result['tablas'][table]['filas'],result['huellas_filas'][table]))
                ordinal=0;hashes=[]
                for batch in legacy.read_rows(source,table,available[table]):
                    values=[];findings=[]
                    for original in batch:
                        ordinal+=1;origin=dict(zip(available[table],original));row=tuple(origin.get(c) for c in cols)
                        digest=legacy.row_hash(row);hashes.append(digest);projection={}
                        def finding(field,code,severity,value):
                            findings.append((lote,table,ordinal,row[0],field,code,severity,str(value)))
                            key='bloqueos' if severity=='bloqueo' else 'observaciones';counts[key]+=1
                            counts['por_codigo'][code]=counts['por_codigo'].get(code,0)+1
                            counts['por_tabla'][table]=counts['por_tabla'].get(table,0)+1
                        for col in date_fields[table]:
                            val=origin.get(col)
                            if val is None:projection[col]=None;continue
                            iso=val.isoformat(timespec='microseconds') if isinstance(val,datetime.datetime) else val.isoformat()
                            date=val.date() if isinstance(val,datetime.datetime) else val
                            projection[col]=iso if 1000<=val.year<=9999 else None
                            if projection[col] is None:finding(col,'FECHA_NO_PROYECTABLE','bloqueo',iso)
                            elif val.year<1900 or date>cutoff:finding(col,'FECHA_A_REVISAR','observacion',iso)
                        for child,col,parent,pk,severity in relations:
                            if child==table and origin.get(col) is not None and str(origin[col]) not in parent_ids[parent,pk]:
                                finding(col,'RELACION_HUERFANA' if severity=='bloqueo' else 'VINCULO_SEMANTICO_A_REVISAR',severity,origin[col])
                        if table=='FACTURAS' and (origin.get('NUMERO_PV') is None or origin.get('NUMERO') is None):
                            finding('NUMERO','NUMERACION_PARCIAL','observacion','PV='+str(origin.get('NUMERO_PV'))+'; NUMERO='+str(origin.get('NUMERO')))
                        values.append((lote,table,ordinal,row[0],json.dumps([legacy.canonical(v) for v in row],ensure_ascii=False,separators=(',',':')),json.dumps(projection),digest))
                    out.executemany('INSERT INTO recepcion_filas VALUES(%s,%s,%s,%s,%s,%s,%s)',values)
                    if findings:out.executemany('INSERT INTO hallazgos(lote_id,tabla,ordinal,id_legado,campo,codigo,severidad,valor_original) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)',findings)
                if ordinal!=result['tablas'][table]['filas'] or hashlib.sha256(''.join(sorted(hashes)).encode()).hexdigest()!=result['huellas_filas'][table]:raise RuntimeError('RECEPCION_NO_CONCILIADA')
                # Verify what MySQL actually stored, not only the in-memory source hashes.
                out.execute('SELECT valores,huella FROM recepcion_filas WHERE lote_id=%s AND tabla=%s',(lote,table))
                persisted=[]
                while stored:=out.fetchmany(100):
                    for payload,fingerprint in stored:
                        calculated=hashlib.sha256(json.dumps(json.loads(payload),ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
                        if calculated!=fingerprint:raise RuntimeError('RECEPCION_HUELLA_INVALIDA')
                        persisted.append(calculated)
                if hashlib.sha256(''.join(sorted(persisted)).encode()).hexdigest()!=result['huellas_filas'][table]:raise RuntimeError('RECEPCION_NO_CONCILIADA')
                if os.getenv('FLETES_TEST_FAIL_RECEPTION')==table and os.getenv('FLETES_TEST_MODE')=='1':raise RuntimeError('INJECTED_RECEPTION_FAILURE')
            out.execute('UPDATE lotes SET recepcion_completa=1,mapeo_version=%s,calidad_bloqueos=%s,calidad_observaciones=%s WHERE id=%s',(VERSION,counts['bloqueos'],counts['observaciones'],lote))
        db.commit()
    except BaseException:
        db.rollback();raise
    finally:db.autocommit=True
    return dict(counts,indicadores=census(source,fields),calidad_fechas=date_census(source,fields,cutoff),version=VERSION,fecha_revision=cutoff.isoformat(),recepcion_integra=True,proyeccion_permitida=counts['bloqueos']==0)

def census(cursor,fields):
    if 'FACTURAS' not in fields:return {}
    queries={
      'pedidos_sin_informe':"SELECT COUNT(*) FROM PEDIDOS_SERVICIOS p WHERE NOT EXISTS(SELECT 1 FROM INFORMES_SERVICIOS i WHERE i.PEDIDO_SERVICIO_ID=p.PEDIDO_SERVICIO_ID)",
      'informes_sin_pedido':"SELECT COUNT(*) FROM INFORMES_SERVICIOS WHERE PEDIDO_SERVICIO_ID IS NULL",
      'informes_con_pedido':"SELECT COUNT(*) FROM INFORMES_SERVICIOS WHERE PEDIDO_SERVICIO_ID IS NOT NULL",
      'pedidos_distintos_vinculados':"SELECT COUNT(DISTINCT PEDIDO_SERVICIO_ID) FROM INFORMES_SERVICIOS",
      'pedidos_con_chofer':"SELECT COUNT(*) FROM PEDIDOS_SERVICIOS WHERE CHOFER_ID IS NOT NULL",
      'pedidos_con_prestador':"SELECT COUNT(*) FROM PEDIDOS_SERVICIOS WHERE PRESTADOR_ID IS NOT NULL",
      'renglones_con_chofer':"SELECT COUNT(*) FROM IS_SERVICIOS WHERE CHOFER_ID IS NOT NULL",
      'renglones_con_liquidacion':"SELECT COUNT(*) FROM IS_SERVICIOS WHERE LIQUIDACION_ID IS NOT NULL",
      'gastos_con_liquidacion':"SELECT COUNT(*) FROM GASTOS WHERE LIQUIDACION_ID IS NOT NULL",
      'facturas_anulado_S':"SELECT COUNT(*) FROM FACTURAS WHERE ANULADO='S'",
      'facturas_anulado_null':"SELECT COUNT(*) FROM FACTURAS WHERE ANULADO IS NULL",
      'facturas_sin_pv_o_numero':"SELECT COUNT(*) FROM FACTURAS WHERE NUMERO_PV IS NULL OR NUMERO IS NULL",
      'facturas_items_con_renglon':"SELECT COUNT(*) FROM FACTURAS_ITEMS WHERE IS_SERVICIO_ID IS NOT NULL",
      'facturas_iva_con_factura_inexistente':"SELECT COUNT(*) FROM FACTURAS_IVA v WHERE v.FACTURA_ID IS NOT NULL AND NOT EXISTS(SELECT 1 FROM FACTURAS f WHERE f.FACTURA_ID=v.FACTURA_ID)"}
    values={}
    for name,sql in queries.items():cursor.execute(sql);values[name]=cursor.fetchone()[0]
    return values

def date_census(cursor,fields,cutoff):
    result={}
    for name,table,col in [('pedidos','PEDIDOS_SERVICIOS','FECHA_HORA'),('informes','INFORMES_SERVICIOS','FECHA_HORA'),('renglones','IS_SERVICIOS','FECHA'),('facturas','FACTURAS','FECHA_HORA')]:
        if table not in fields:continue
        cursor.execute(f"SELECT MIN({col}),MAX({col}),SUM(CASE WHEN {col}<CAST('1900-01-01' AS TIMESTAMP) THEN 1 ELSE 0 END),SUM(CASE WHEN {col}>=? THEN 1 ELSE 0 END),COUNT(*)-COUNT({col}) FROM {table}",(datetime.datetime.combine(cutoff+datetime.timedelta(days=1),datetime.time.min),))
        minimum,maximum,old,future,nulls=cursor.fetchone()
        result[name]={'min':minimum.isoformat() if minimum else None,'max':maximum.isoformat() if maximum else None,'antes_de_1900':int(old or 0),'posteriores_al_dia_del_relevamiento':int(future or 0),'nulos':nulls}
    return result

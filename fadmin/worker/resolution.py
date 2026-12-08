"""Explicit, transactional projection from reconciled reception; no inferred business repairs."""
import argparse,datetime,hashlib,json,os,re,uuid,signal
from contextlib import closing
from decimal import Decimal
from pathlib import Path
import worker as w
import importar_fdb as legacy

VERSION='recepcion-v4-resolucion-conservadora-1'

def unpack(value,typ):
    if value==['null']:return None
    tag=value[0];v=value[1]
    if tag=='blob':return bytes.fromhex(v)
    if typ=='DATETIME':return datetime.datetime.fromisoformat(v)
    if typ=='DATE':return datetime.date.fromisoformat(v)
    if typ=='NUMERIC':return Decimal(v)
    if typ in ('BIGINT','INTEGER','SMALLINT'):return int(v)
    if typ in ('VARCHAR','CHAR'):return v
    raise RuntimeError('TIPO_NO_ADMITIDO')

def fingerprint(hashes):return hashlib.sha256(''.join(sorted(hashes)).encode()).hexdigest()

def plan(db,lote,sha):
    batches=w.execute(db,'SELECT * FROM lotes WHERE id=%s',(lote,),True)
    if not batches:raise RuntimeError('LOTE_INEXISTENTE')
    b=batches[0]
    if b['sha256']!=sha:raise RuntimeError('FILE_HASH')
    prior=w.execute(db,'SELECT * FROM lotes_resoluciones WHERE lote_id=%s',(lote,),True)
    if prior:
        if b['estado']!='aplicado' or prior[0]['version']!=VERSION:raise RuntimeError('RESOLUCION_INCONSISTENTE')
        return b,None,dict(json.loads(prior[0]['resumen']),estado='ya_aplicado')
    if b['estado'] not in ('revision','error') or not b['recepcion_completa'] or b['mapeo_version']!='relevamiento-2-v4' or b['perfil']!='fletes_25_tablas':raise RuntimeError('RECEPCION_NO_HABILITADA')
    diag=json.loads(b['diagnostico'] or '{}')
    if diag.get('sha256')!=sha or diag.get('estado')!='diagnostico':raise RuntimeError('DIAGNOSTICO_INVALIDO')
    findings=w.execute(db,"SELECT h.*,r.huella FROM hallazgos h JOIN recepcion_filas r ON r.lote_id=h.lote_id AND r.tabla=h.tabla AND r.ordinal=h.ordinal AND r.id_legado=h.id_legado WHERE h.lote_id=%s AND h.severidad='bloqueo' ORDER BY h.id",(lote,),True)
    if len(findings)!=b['calidad_bloqueos'] or not findings:raise RuntimeError('HALLAZGOS_NO_CONCILIADOS')
    schema=Path(legacy.__file__).with_name('mysql-extended.sql').read_text()
    types={t:{col:typ for col,typ in re.findall(r'^\s*([A-Z_]+) (BIGINT|SMALLINT|INTEGER|NUMERIC|VARCHAR|CHAR|DATETIME|DATE|LONGBLOB)\b',body,re.M)} for t,body in re.findall(r'CREATE TABLE (\w+) \((.*?)\) ENGINE=',schema,re.S)}
    for h in findings:
        if h['codigo']=='FECHA_NO_PROYECTABLE' and types.get(h['tabla'],{}).get(h['campo']) in ('DATETIME','DATE') and datetime.datetime.fromisoformat(h['valor_original']).year<1000:
            h['accion']='FECHA_NULL_CON_ORIGINAL'
        elif (h['tabla'],h['campo'],h['codigo'])==('FACTURAS_IVA','FACTURA_ID','RELACION_HUERFANA'):
            h['accion']='REFERENCIA_SIN_CABECERA'
        else:raise RuntimeError('RESOLUCION_NO_ADMITIDA')
    summary={'version':VERSION,'sha256':sha,'filas':sum(x['filas'] for x in diag['tablas'].values()),'fechas_null_con_original':sum(h['accion']=='FECHA_NULL_CON_ORIGINAL' for h in findings),'referencias_sin_cabecera':sum(h['accion']=='REFERENCIA_SIN_CABECERA' for h in findings),'estado':'planificado'}
    return b,(diag,types,findings),summary

def resolve(db,lote,sha,authorization,apply=False):
    if not authorization or len(authorization)>500:raise ValueError('AUTORIZACION_REQUERIDA')
    if w.execute(db,"SELECT GET_LOCK('fletes:destino:operativo',0) ok",fetch=True)[0]['ok']!=1:raise RuntimeError('DESTINO_OCUPADO')
    try:
        b,context,summary=plan(db,lote,sha)
        if not apply or context is None:return summary
        diag,types,findings=context
        actor=w.execute(db,"SELECT id FROM usuarios WHERE id=%s AND activo=1 AND rol='administracion'",(b['operador_id'],),True)
        if not actor:raise RuntimeError('ADMINISTRADOR_REQUERIDO')
        fields=legacy.expected_columns('mysql-extended.sql')
        received=w.execute(db,'SELECT * FROM recepcion_tablas WHERE lote_id=%s',(lote,),True)
        catalog={r['tabla']:r for r in received}
        if set(catalog)!=set(fields):raise RuntimeError('TABLAS_NO_CONCILIADAS')
        actions={(h['tabla'],h['ordinal'],h['campo']):h for h in findings}
        used=set();controls={};projected_fingerprints={};original_fingerprints={}
        execution=uuid.uuid4().hex
        # Operational rows, exception ledger, correspondences and applied state are one commit.
        db.autocommit=False
        try:
            w.execute(db,"SET SESSION sql_mode='STRICT_ALL_TABLES,NO_ZERO_DATE,NO_ZERO_IN_DATE,ERROR_FOR_DIVISION_BY_ZERO'")
            w.execute(db,'INSERT INTO lotes_resoluciones(lote_id,version,sha256,usuario_id,autorizacion,resumen) VALUES(%s,%s,%s,%s,%s,%s)',(lote,VERSION,sha,b['operador_id'],authorization,json.dumps(summary)))
            for table,cols in fields.items():
                meta=catalog[table]
                if json.loads(meta['campos'])!=list(cols) or meta['huella']!=diag['huellas_filas'][table] or meta['filas']!=diag['tablas'][table]['filas']:raise RuntimeError('PERFIL_NO_CONCILIADO')
                if w.execute(db,f'SELECT COUNT(*) n FROM op_{table} WHERE lote_id=%s',(lote,),True)[0]['n']:raise RuntimeError('DESTINO_NO_VACIO')
                original_hashes=[];projected_hashes=[];ordinal=0
                while True:
                    batch=w.execute(db,'SELECT * FROM recepcion_filas WHERE lote_id=%s AND tabla=%s AND ordinal>%s ORDER BY ordinal LIMIT 250',(lote,table,ordinal),True)
                    if not batch:break
                    inserts=[];correspondences=[]
                    for raw in batch:
                        ordinal=raw['ordinal'];encoded=json.loads(raw['valores'])
                        if len(encoded)!=len(cols):raise RuntimeError('FILA_NO_CONCILIADA')
                        original=tuple(unpack(v,types[table][c]) for c,v in zip(cols,encoded))
                        digest=legacy.row_hash(original)
                        if digest!=raw['huella'] or original[0]!=raw['id_legado']:raise RuntimeError('HUELLA_ORIGEN_INVALIDA')
                        row=list(original)
                        for n,c in enumerate(cols):
                            key=(table,ordinal,c);h=actions.get(key)
                            if h:
                                if h['huella']!=digest:raise RuntimeError('HALLAZGO_CAMBIADO')
                                if h['accion']=='FECHA_NULL_CON_ORIGINAL':
                                    if original[n] is None or original[n].year>=1000 or (original[n].isoformat(timespec='microseconds') if isinstance(original[n],datetime.datetime) else original[n].isoformat())!=h['valor_original']:raise RuntimeError('FECHA_NO_CONCILIADA')
                                    row[n]=None
                                elif str(original[n])!=h['valor_original']:raise RuntimeError('REFERENCIA_NO_CONCILIADA')
                                used.add(key)
                        projected=legacy.row_hash(row);original_hashes.append(digest);projected_hashes.append(projected)
                        inserts.append((lote,*row,*((ordinal,) if table=='REPORTES' else ())))
                        correspondences.append((lote,'op_'+table,table,raw['id_legado'],ordinal if table=='REPORTES' else 0,digest,projected))
                    sql=f"INSERT INTO op_{table}(lote_id,{','.join(cols)}"+(',recepcion_ordinal' if table=='REPORTES' else '')+") VALUES("+','.join(['%s']*len(inserts[0]))+")"
                    with closing(db.cursor(prepared=table=='REPORTES')) as out:out.executemany(sql,inserts)
                    with closing(db.cursor()) as out:out.executemany('INSERT INTO correspondencias(lote_id,entidad,tabla_legada,id_legado,ordinal,huella,huella_operativa) VALUES(%s,%s,%s,%s,%s,%s,%s)',correspondences)
                if len(original_hashes)!=meta['filas'] or fingerprint(original_hashes)!=meta['huella']:raise RuntimeError('RECEPCION_NO_CONCILIADA')
                stored_hashes=[]
                with closing(db.cursor()) as verify:
                    verify.execute(f"SELECT {','.join(cols)} FROM op_{table} WHERE lote_id=%s",(lote,))
                    while stored:=verify.fetchmany(250):stored_hashes.extend(legacy.row_hash(row) for row in stored)
                if len(stored_hashes)!=meta['filas'] or fingerprint(stored_hashes)!=fingerprint(projected_hashes):raise RuntimeError('PROYECCION_NO_CONCILIADA')
                sums={}
                for col in diag['tablas'][table]['sumas']:
                    value=w.execute(db,f'SELECT SUM({col}) total FROM op_{table} WHERE lote_id=%s',(lote,),True)[0]['total']
                    sums[col]=format(value.quantize(Decimal('0.01')),'f') if value is not None else None
                controls[table]={'filas':len(stored_hashes),'sumas':sums}
                if controls[table]!=diag['tablas'][table]:raise RuntimeError('IMPORTES_NO_CONCILIADOS')
                projected_fingerprints[table]=fingerprint(projected_hashes);original_fingerprints[table]=meta['huella']
                if os.getenv('FLETES_TEST_FAIL_RESOLUTION')==table and os.getenv('FLETES_TEST_MODE')=='1':raise RuntimeError('INJECTED_RESOLUTION_FAILURE')
            if used!=set(actions):raise RuntimeError('RESOLUCIONES_NO_CONCILIADAS')
            with closing(db.cursor()) as c:legacy.validate_relations(c,'mysql-extended.sql',prefix='op_',lote=lote)
            orphan_count=w.execute(db,'SELECT COUNT(*) n FROM op_FACTURAS_IVA v LEFT JOIN op_FACTURAS f ON f.lote_id=v.lote_id AND f.FACTURA_ID=v.FACTURA_ID WHERE v.lote_id=%s AND v.FACTURA_ID IS NOT NULL AND f.FACTURA_ID IS NULL',(lote,),True)[0]['n']
            if orphan_count!=summary['referencias_sin_cabecera']:raise RuntimeError('REFERENCIAS_NO_CONCILIADAS')
            with closing(db.cursor()) as out:out.executemany('INSERT INTO hallazgos_resoluciones VALUES(%s,%s,%s,%s)',[(h['id'],lote,h['accion'],h['huella']) for h in findings])
            summary.update(estado='aplicado',tablas=controls,huellas_origen=original_fingerprints,huellas_operativas=projected_fingerprints,observaciones_origen=b['calidad_observaciones'],bloqueos_tratados=len(findings))
            w.execute(db,'UPDATE lotes_resoluciones SET resumen=%s WHERE lote_id=%s',(json.dumps(summary),lote))
            report=dict(diag,estado='importado',resolucion=summary,huellas_origen=original_fingerprints,huellas_filas=projected_fingerprints)
            w.update(db,lote,estado='aplicado',progreso=100,calidad_bloqueos=0,conciliacion=json.dumps(report),error_codigo=None,ejecucion=execution,intento=b['intento']+1)
            w.execute(db,'INSERT INTO auditoria(usuario_id,lote_id,evento,ejecucion) VALUES(%s,%s,%s,%s)',(b['operador_id'],lote,'aplicado_con_excepciones_conservadoras',execution))
            db.commit();return summary
        except BaseException:db.rollback();raise
        finally:db.autocommit=True
    finally:w.execute(db,"SELECT RELEASE_LOCK('fletes:destino:operativo')",fetch=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--lote',required=True);p.add_argument('--sha256',required=True);p.add_argument('--autorizacion',required=True);p.add_argument('--apply',action='store_true');p.add_argument('--resumen',action='store_true');args=p.parse_args()
    def expired(signum,frame):raise RuntimeError('TIEMPO_AGOTADO')
    signal.signal(signal.SIGALRM,expired);signal.alarm(300);w.limits()
    try:
        with closing(w.connect()) as db:result=resolve(db,args.lote,args.sha256,args.autorizacion,args.apply)
        if args.resumen:result={k:v for k,v in result.items() if k not in ('tablas','huellas_origen','huellas_operativas')}
        print(json.dumps(result,ensure_ascii=False))
    except BaseException as exc:
        print(json.dumps({'estado':'error','codigo':str(exc) if isinstance(exc,RuntimeError) and re.fullmatch('[A-Z_]+',str(exc)) else type(exc).__name__}));raise SystemExit(1)

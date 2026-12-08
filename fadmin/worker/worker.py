"""Queue supervisor. Each FDB job runs in a bounded child, never in HTTP/PHP."""
import os,sys,json,time,uuid,subprocess,signal,resource,shutil
from pathlib import Path
from contextlib import closing
import mysql.connector
import importar_fdb as legacy
import quality

META=json.loads((Path(__file__).parents[1]/'tables.json').read_text())
UPLOAD=Path(os.environ.get('UPLOAD_DIR','/work/uploads'))

def connect():
    return mysql.connector.connect(host=os.getenv('DB_HOST','mysql'),user=os.environ['WORKER_DB_USER'],password=os.environ['WORKER_DB_PASSWORD'],database=os.getenv('DB_NAME','fletes'),charset='utf8mb4',autocommit=True,use_pure=True)

def execute(db,sql,args=(),fetch=False):
    with closing(db.cursor(dictionary=True)) as c:
        c.execute(sql,args)
        return c.fetchall() if fetch else c.rowcount

def update(db,id,**kw):
    execute(db,'UPDATE lotes SET '+','.join(f'{k}=%s' for k in kw)+',actualizado=UTC_TIMESTAMP(4) WHERE id=%s',(*kw.values(),id))

def stage_name(id):
    if len(id)!=32 or any(c not in '0123456789abcdef' for c in id): raise ValueError('ID')
    return 'fletes_rx_'+id

def stage(db,id,profile=None):
    schema_name=legacy.profile_schema(profile)
    profile_tables=tuple(legacy.expected_columns(schema_name))
    name=stage_name(id)
    execute(db,f'CREATE DATABASE IF NOT EXISTS `{name}` CHARACTER SET utf8mb4')
    tables=execute(db,'SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA=%s',(name,),True)
    present={r['TABLE_NAME'] for r in tables}
    if present and present!=set((*profile_tables,'FLETES_IMPORTACIONES')):
        execute(db,f'DROP DATABASE `{name}`');execute(db,f'CREATE DATABASE `{name}` CHARACTER SET utf8mb4');tables=[]
    if not tables:
        for stmt in Path(__file__).with_name(schema_name).read_text().split(';'):
            if stmt.strip():
                with closing(db.cursor()) as c:
                    c.execute('USE '+name);c.execute(stmt)
    execute(db,'USE '+os.getenv('DB_NAME','fletes'))
    return name

def promote(db,id,name,result):
    # All destination rows and applied status are committed together; source IDs remain intact.
    schema_name=legacy.profile_schema(result['perfil'])
    columns=legacy.expected_columns(schema_name)
    db.autocommit=False
    try:
        for table in columns:
            fields=columns[table];cols=','.join(fields)
            if table!='REPORTES':
                execute(db,f'INSERT INTO op_{table}(lote_id,{cols}) SELECT %s,{cols} FROM {name}.{table}',(id,))
            else:
                execute(db,f'INSERT INTO op_{table}(lote_id,{cols},recepcion_ordinal) SELECT %s,{cols},ROW_NUMBER() OVER(ORDER BY REPORTE_ID) FROM {name}.{table}',(id,))
            with closing(db.cursor()) as c:
                c.execute(f'SELECT {cols}'+(',recepcion_ordinal' if table=='REPORTES' else '')+f' FROM op_{table} WHERE lote_id=%s',(id,)); raw_rows=c.fetchall()
                rows=[r[:-1] for r in raw_rows] if table=='REPORTES' else raw_rows
                found=sorted(legacy.row_hash(row) for row in rows)
                import hashlib
                if hashlib.sha256(''.join(found).encode()).hexdigest()!=result['huellas_filas'][table]: raise RuntimeError('PROMOTION_HASH')
            with closing(db.cursor()) as cursor:
                for start in range(0,len(rows),500):
                    batch=[(id,'op_'+table,table,row[0],raw_rows[n][-1] if table=='REPORTES' else 0,legacy.row_hash(row)) for n,row in enumerate(rows[start:start+500],start)]
                    cursor.executemany('INSERT INTO correspondencias(lote_id,entidad,tabla_legada,id_legado,ordinal,huella) VALUES(%s,%s,%s,%s,%s,%s)',batch)
            if os.getenv('FLETES_TEST_FAIL_TABLE')==table and os.getenv('FLETES_TEST_MODE')=='1': raise RuntimeError('INJECTED_FAILURE')
        with closing(db.cursor()) as c:legacy.validate_relations(c,schema_name,prefix='op_',lote=id)
        result['validaciones']=['tipos','claves_foraneas','conteos','importes','huellas_filas_incluidos_textos_y_blobs','huellas_promocion']
        update(db,id,estado='aplicado',progreso=100,conciliacion=json.dumps(result),error_codigo=None)
        execute(db,'INSERT INTO auditoria(lote_id,evento,ejecucion) SELECT id,%s,ejecucion FROM lotes WHERE id=%s',('aplicado',id))
        db.commit()
    except BaseException:
        db.rollback();raise
    finally:
        db.autocommit=True

def job(id):
    with closing(connect()) as db:
        # One destination lock covers diagnostics, reception load and promotion.
        locked=execute(db,"SELECT GET_LOCK('fletes:destino:operativo',0) ok",fetch=True)[0]['ok']
        if locked!=1:return 75
        try:
            rows=execute(db,'SELECT *,vence>UTC_TIMESTAMP() vigente FROM lotes WHERE id=%s',(id,),True)
            if not rows:return 0
            b=rows[0]
            if b['estado']=='aplicado':return 0
            execution=uuid.uuid4().hex
            update(db,id,ejecucion=execution,estado='carga' if b['tarea']=='aplicar' else 'diagnostico',intento=b['intento']+1,progreso=10,error_codigo=None)
            if not b['vigente']:raise RuntimeError('EXPIRED')
            path=UPLOAD/(id+'.fdb')
            if legacy.file_digest(path)!=b['sha256']:raise RuntimeError('FILE_HASH')
            if b['tarea']=='diagnosticar':
                if b['diagnostico']:
                    execute(db,'INSERT INTO lotes_revisiones(lote_id,version_mapeo,diagnostico) VALUES(%s,%s,%s)',(id,b['mapeo_version'],b['diagnostico']))
                result=legacy.run(path,receive=lambda src,cols,r,schema:quality.receive(db,id,src,cols,r,schema))
                needs_mapping=result['estado']=='requiere_mapeo'
                blocked=result.get('calidad',{}).get('bloqueos',0)>0
                update(db,id,diagnostico=json.dumps(result),perfil=result.get('perfil'),estado='error' if needs_mapping else ('revision' if blocked else 'listo'),error_codigo='REQUIERE_MAPEO' if needs_mapping else ('REQUIERE_RESOLUCION' if blocked else None),progreso=100)
            else:
                diag=json.loads(b['diagnostico'] or '{}')
                if diag.get('estado')!='diagnostico' or diag.get('sha256')!=b['sha256']:raise RuntimeError('DIAG_REQUIRED')
                if b['calidad_bloqueos'] or not b['recepcion_completa'] or b['mapeo_version']!=quality.VERSION:raise RuntimeError('CALIDAD_REQUIERE_REVISION')
                name=stage(db,id,diag["perfil"])
                os.environ.update(FLETES_MY_HOST=os.getenv('DB_HOST','mysql'),FLETES_MY_DATABASE=name,FLETES_MY_USER=os.environ['WORKER_DB_USER'],FLETES_MY_PASSWORD=os.environ['WORKER_DB_PASSWORD'])
                result=legacy.run(path,True,quality_context=diag.get("calidad"))
                if result['estado'] not in ('importado','ya_importado') or result['perfil']!=diag['perfil'] or result['huellas_filas']!=diag['huellas_filas']:raise RuntimeError('DIAG_CHANGED')
                update(db,id,progreso=75)
                promote(db,id,name,result)
        except BaseException as exc:
            # Never store driver messages or submitted contents, only stable safe classification.
            code=str(exc) if str(exc) in ('EXPIRED','FILE_HASH','DIAG_REQUIRED','DIAG_CHANGED','INJECTED_FAILURE','CALIDAD_REQUIERE_REVISION') else 'IMPORTACION_FALLIDA'
            update(db,id,estado='error',error_codigo=code)
            print(json.dumps({'ejecucion':locals().get('execution',id),'codigo':code,'clase':type(exc).__name__,'errno':getattr(exc,'errno',None)}),flush=True)
            return 1
        finally:execute(db,"SELECT RELEASE_LOCK('fletes:destino:operativo')",fetch=True)
    return 0

def limits():
    os.umask(0o027)
    resource.setrlimit(resource.RLIMIT_CPU,(240,240))
    resource.setrlimit(resource.RLIMIT_AS,(768*1024**2,768*1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE,(256*1024**2,256*1024**2))

def cleanup(db):
    for b in execute(db,"SELECT id,estado FROM lotes WHERE vence<UTC_TIMESTAMP()",fetch=True):
        (UPLOAD/(b['id']+'.fdb')).unlink(missing_ok=True)
        name=stage_name(b['id']);execute(db,f'DROP DATABASE IF EXISTS `{name}`')
        if b['estado'] not in ('aplicado','error','revision'): update(db,b['id'],estado='error',error_codigo='EXPIRED')
    for folder in Path(os.getenv('TMPDIR','/work/tmp')).glob('fletes-*'):
        if folder.is_dir() and folder.stat().st_uid==os.geteuid() and time.time()-folder.stat().st_mtime>600:
            try:shutil.rmtree(folder)
            except OSError:print(json.dumps({'limpieza':'TEMPORAL_NO_DISPONIBLE'}),flush=True)

def supervise(once=False):
    while True:
        try:
            with closing(connect()) as db:
                # Supervisor mutex prevents duplicate child scheduling across worker replicas.
                if execute(db,"SELECT GET_LOCK('fletes:cola',0) ok",fetch=True)[0]['ok']!=1:
                    if once:return
                    time.sleep(2);continue
                cleanup(db)
                rows=execute(db,"SELECT id FROM lotes WHERE estado IN ('recepcion','diagnostico','carga') ORDER BY creado LIMIT 1",fetch=True)
                if rows:
                    id=rows[0]['id']
                    proc=subprocess.Popen([sys.executable,__file__,'--job',id],preexec_fn=limits,start_new_session=True)
                    try: proc.wait(timeout=int(os.getenv('JOB_TIMEOUT','300')))
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid,signal.SIGKILL);proc.wait();update(db,id,estado='error',error_codigo='TIEMPO_AGOTADO')
                    if proc.returncode not in (0,1,75):
                        update(db,id,estado='error',error_codigo='PROCESO_INTERRUMPIDO')
                execute(db,"SELECT RELEASE_LOCK('fletes:cola')",fetch=True)
        except Exception as exc: print(json.dumps({'supervisor':type(exc).__name__}),flush=True)
        if once:return
        time.sleep(2)

if __name__=='__main__':
    if '--job' in sys.argv:sys.exit(job(sys.argv[-1]))
    supervise('--once' in sys.argv)

"""Real MySQL + Firebird integration; generated synthetic fixtures are distributable.
--samples /reference opts into private historical reconciliation without logging rows.
"""
import sys,os,re,json,uuid,shutil,tempfile,subprocess,hashlib,datetime,time
from pathlib import Path
from contextlib import closing
from decimal import Decimal
sys.path.insert(0,str(Path(__file__).parents[1]/'worker'))
import worker as w
import resolution
import importar_fdb as imp
import firebirdsql
checks=[]
performance={}
def ok(name,condition=True):
    assert condition,name
    checks.append(name);print('OK '+name,flush=True)
def scalar(db,sql,args=()):return next(iter(w.execute(db,sql,args,True)[0].values()))
def fixture(folder,early=False,unknown=False,badtype=False,extended=False,many=False,difficult=False):
    folder.mkdir();folder.chmod(0o770)
    path=folder/'synthetic.fdb'
    fb=firebirdsql.create_database(host='127.0.0.1',database=str(path),user=os.environ['FLETES_FB_USER'],password=os.environ['FLETES_FB_PASSWORD'],charset='WIN1252')
    c=fb.cursor();schema=Path(imp.__file__).with_name('mysql-extended-source.sql' if extended else 'mysql-staging.sql').read_text()
    for table,body in re.findall(r'CREATE TABLE ([A-Z_]+) \((.*?)\) ENGINE=',schema,re.S):
        if table=='FLETES_IMPORTACIONES':continue
        if early:
            body='\n'.join(line for line in body.splitlines() if not any(re.match(r'\s*'+col+r'\b',line) for col in imp.EARLY_MISSING.get(table,[])))
        if early and table=='LIQUIDACIONES':body=re.sub(r',?\s*CONSTRAINT PK_LIQUIDACIONES PRIMARY KEY \(LIQUIDACION_ID\)', '', body).rstrip(',\n ')
        body=re.sub(r'DATETIME\(4\)','TIMESTAMP',body).replace('LONGBLOB','BLOB SUB_TYPE 0')
        if badtype and table=='IS_SERVICIOS':body=body.replace('TOTAL NUMERIC(8, 2)','TOTAL NUMERIC(8, 1)')
        c.execute(f'CREATE TABLE {table} ({body})')
    fb.commit()
    for stmt in schema.split(';'):
        if stmt.strip().startswith('ALTER TABLE'):
            match=re.search(r'ALTER TABLE (\w+).*FOREIGN KEY \((\w+)\)',stmt)
            if not (early and match and (match[2] in imp.EARLY_MISSING.get(match[1],[]) or match[1]=='LIQUIDACIONES')):c.execute(stmt)
    if extended:
        for table,data in [('CHOFERES',{'CHOFER_ID':1,'NOMBRE':'Chofer sintético Ñandú','FECHA_NACIMIENTO':datetime.date(1980,1,2)}),('EMPRESAS',{'EMPRESA_ID':1,'NOMBRE':'Empresa sintética','CUIT':'00000000000'}),('ITEMS',{'ITEM_ID':1}),('FACTURAS',{'FACTURA_ID':1,'EMPRESA_ID':1,'TIPO':'FC','TOTAL':Decimal('123.40')}),('FACTURAS_ITEMS',{'FACTURA_ITEM_ID':1,'FACTURA_ID':1,'ITEM_ID':1,'TOTAL':Decimal('123.40')})]:
            c.execute(f"INSERT INTO {table} ({','.join(data)}) VALUES ({','.join('?' for _ in data)})",tuple(data.values()))
        fb.commit()
    if unknown:c.execute('ALTER TABLE CLIENTES ADD DESCONOCIDO VARCHAR(20)')
    fb.commit()
    inserts=[('AREAS',{'AREA_ID':1,'NOMBRE':'Área de distribución'}),('CLIENTES',{'CLIENTE_ID':1,'NOMBRE':'Cliente sintético Ñandú','CUIT':'00-00000000-0'}),('PRESTACIONES',{'PRESTACION_ID':1,'NOMBRE':'Flete sintético'}),('PRESTADORES',{'PRESTADOR_ID':1,'PRESTACION_ID':1,'NOMBRE':'José Pérez sintético'}),('SERVICIOS',{'SERVICIO_ID':1,'NOMBRE':'Traslado'}),('TARIFAS',{'TARIFA_ID':1,'NOMBRE':'Tarifa sintética'}),('TARIFAS_PRECIOS',{'TARIFA_PRECIO_ID':1,'PRESTACION_ID':1,'TARIFA_ID':1,'PRECIO_HORA':Decimal('12.34')}),('CLIENTES_CUENTAS',{'CLIENTE_CUENTA_ID':1,'CLIENTE_ID':1,'TARIFA_ID':1,'NOMBRE':'Cuenta de prueba'}),('PEDIDOS_SERVICIOS',{'PEDIDO_SERVICIO_ID':1,'CLIENTE_CUENTA_ID':1,'FECHA_HORA':datetime.datetime(2010,5,11,10,15,0,123400),'DESCRIPCION':'=1+1; sólo texto'}),('INFORMES_SERVICIOS',{'INFORME_SERVICIO_ID':1,'CLIENTE_CUENTA_ID':1,'PEDIDO_SERVICIO_ID':1,'AREA_ID':1,'FECHA_HORA':datetime.datetime(2010,5,11,10,15,0,123400)}),('INFORMES_SERVICIOS',{'INFORME_SERVICIO_ID':2,'CLIENTE_CUENTA_ID':1,'PEDIDO_SERVICIO_ID':1,'AREA_ID':1,'FECHA_HORA':datetime.datetime(2010,5,12)}),('IS_SERVICIOS',{'IS_SERVICIO_ID':1,'INFORME_SERVICIO_ID':1,'PRESTADOR_ID':1,'SERVICIO_ID':1,'TOTAL':Decimal('123.40'),'TOTAL_COMISION':Decimal('12.34'),'IVA':Decimal('25.91')}),('REPORTES',{'REPORTE_ID':7,'NOMBRE':'Binario sintético','REPORTE':b'\x00\xff\x01Fraga\x80\r\n'}),('REPORTES',{'REPORTE_ID':7,'NOMBRE':'Duplicado permitido','REPORTE':b'\x00\xff\x01Fraga\x80\r\n'})]
    for table,data in inserts:
        data={k:v for k,v in data.items() if not (early and k in imp.EARLY_MISSING.get(table,[]))}
        c.execute(f"INSERT INTO {table} ({','.join(data)}) VALUES ({','.join('?' for _ in data)})",tuple(data.values()))
    if extended:
        for table,data in [('ALICUOTAS_IVA',{'ALICUOTA_IVA_ID':1,'PORCENTAJE':Decimal('21.00')}),('PROVINCIAS',{'PROVINCIA_ID':1,'NOMBRE':'Provincia sintética'}),('TIPOS_CONTRIBUYENTES',{'TIPO_CONTRIBUYENTE_ID':1,'NOMBRE':'Tipo sintético'}),('CHOFERES',{'CHOFER_ID':2,'NOMBRE':'Otro chofer sintético'}),('PUNTOS_DE_VENTA',{'PUNTO_DE_VENTA_ID':1,'NUMERO':1,'EMPRESA_ID':1}),('COMPROBANTES_NUMERACION',{'COMPROBANTES_NUMERACION_ID':1,'EMPRESA_ID':1,'TIPO_COMPROBANTE':'FC','PUNTO_DE_VENTA_ID':1,'LETRA':'A','NUMERO':125}),('LIQUIDACIONES',{'LIQUIDACION_ID':1,'PRESTADOR_ID':1,'NOMBRE':'Período sintético','FECHA':datetime.datetime(2015,5,31),'FECHA_DESDE':datetime.datetime(2015,5,1),'FECHA_HASTA':datetime.datetime(2015,5,31),'TOTAL':Decimal('123.40')}),('GASTOS',{'GASTO_ID':1,'PRESTADOR_ID':1,'LIQUIDACION_ID':1,'IMPORTE':Decimal('5.20'),'FECHA':datetime.datetime(2015,5,11)}),('FACTURAS',{'FACTURA_ID':2,'EMPRESA_ID':1,'TIPO':'FC','NUMERO_PV':1,'NUMERO':124,'LETRA':'A','CLIENTE_CUENTA_ID':1,'FECHA_HORA':datetime.datetime(2015,6,11),'ANULADO':'S','TOTAL':Decimal('10.20')}),('FACTURAS',{'FACTURA_ID':3,'EMPRESA_ID':1,'TIPO':'FC','ANULADO':None}),('FACTURAS_IVA',{'FACTURA_IVA_ID':1,'FACTURA_ID':1,'ALICUOTA_IVA_ID':1,'IVA':Decimal('25.91')})]:
            c.execute(f"INSERT INTO {table} ({','.join(data)}) VALUES ({','.join('?' for _ in data)})",tuple(data.values()))
        c.execute('UPDATE CLIENTES SET LOCALIDAD=?,CP=?,PROVINCIA_ID=1,TIPO_CONTRIBUYENTE_ID=1 WHERE CLIENTE_ID=1',('Localidad sintética','0012'))
        c.execute('UPDATE PEDIDOS_SERVICIOS SET CHOFER_ID=1,PRESTADOR_ID=1 WHERE PEDIDO_SERVICIO_ID=1')
        c.execute('UPDATE FACTURAS SET CLIENTE_CUENTA_ID=1,FECHA_HORA=?,NUMERO_PV=1,NUMERO=123,LETRA=\'A\' WHERE FACTURA_ID=1',(datetime.datetime(2015,5,11),))
        c.execute('UPDATE FACTURAS_ITEMS SET IS_SERVICIO_ID=1,PRESTADOR_ID=1,ALICUOTA_IVA_ID=1 WHERE FACTURA_ITEM_ID=1')
        c.execute('UPDATE IS_SERVICIOS SET LIQUIDACION_ID=1 WHERE IS_SERVICIO_ID=1')
        if difficult:
            c.execute('UPDATE INFORMES_SERVICIOS SET FECHA_HORA=? WHERE INFORME_SERVICIO_ID=1',(datetime.datetime(101,8,6,11),))
            c.execute('UPDATE IS_SERVICIOS SET FECHA=? WHERE IS_SERVICIO_ID=1',(datetime.datetime(101,6,15),))
            c.execute('UPDATE PEDIDOS_SERVICIOS SET FECHA_HORA=? WHERE PEDIDO_SERVICIO_ID=1',(datetime.datetime(4362,4,15,6),))
            c.execute('INSERT INTO FACTURAS_IVA(FACTURA_IVA_ID,FACTURA_ID,IVA) VALUES(999,404,1.23)')
    if many:
        for number in range(3,213):
            c.execute('INSERT INTO INFORMES_SERVICIOS(INFORME_SERVICIO_ID,CLIENTE_CUENTA_ID,FECHA_HORA) VALUES(?,?,?)',(number,1,datetime.datetime(2011,1,1)))
            c.execute('INSERT INTO IS_SERVICIOS(IS_SERVICIO_ID,INFORME_SERVICIO_ID,PRESTADOR_ID,SERVICIO_ID,TOTAL) VALUES(?,?,?,?,?)',(number,number,1,1,Decimal('0.01')))
    if extended:
        c.execute('UPDATE PRESTADORES SET ITEM_ID=1 WHERE PRESTADOR_ID=1')
        c.execute('UPDATE ITEMS SET PRESTADOR_ID=1 WHERE ITEM_ID=1')
        c.execute('UPDATE IS_SERVICIOS SET CHOFER_ID=2,TOTAL_A_FACTURAR=123.40,TOTAL=1234567.89 WHERE IS_SERVICIO_ID=1')
    fb.commit();fb.close();return path

def receive(db,path,user):
    id=uuid.uuid4().hex;dst=w.UPLOAD/(id+'.fdb');shutil.copyfile(path,dst);dst.chmod(0o600)
    w.execute(db,"INSERT INTO lotes(id,sha256,operador_id,operador_perfil,estado,vence) VALUES(%s,%s,%s,'administracion','recepcion',DATE_ADD(UTC_TIMESTAMP(),INTERVAL 1 DAY))",(id,imp.file_digest(dst),user))
    return id

def load(db,path,user,fail=False,bounded=False):
    id=receive(db,path,user);assert w.job(id)==0
    b=w.execute(db,'SELECT * FROM lotes WHERE id=%s',(id,),True)[0]
    assert b['estado']=='listo',b['error_codigo']
    w.update(db,id,tarea='aplicar',estado='carga')
    if fail:
        name=w.stage(db,id)
        w.execute(db,f'ALTER TABLE {name}.IS_SERVICIOS ADD CONSTRAINT fail_synthetic CHECK (TOTAL<0)')
        assert w.job(id)==1
        ok('rollback recepción: 14 tablas y registro vacíos',all(scalar(db,f'SELECT COUNT(*) FROM {name}.{t}')==0 for t in (*imp.TABLES,'FLETES_IMPORTACIONES')))
        w.execute(db,f'ALTER TABLE {name}.IS_SERVICIOS DROP CHECK fail_synthetic')
        w.update(db,id,estado='carga')
        os.environ.update(FLETES_TEST_MODE='1',FLETES_TEST_FAIL_TABLE='IS_SERVICIOS')
    if bounded:
        started=time.monotonic()
        result=subprocess.run([sys.executable,w.__file__,'--job',id],preexec_fn=w.limits,timeout=300,capture_output=True,text=True)
        print(result.stdout,end='');code=result.returncode
        performance['carga_real_segundos']=round(time.monotonic()-started,2)
        performance['limite_segundos']=300
    else:code=w.job(id)
    if fail:
        os.environ.pop('FLETES_TEST_FAIL_TABLE');os.environ.pop('FLETES_TEST_MODE')
        ok('fallo intermedio: ninguna fila operativa ni correspondencia',all(scalar(db,f'SELECT COUNT(*) n FROM op_{t} WHERE lote_id=%s',(id,))==0 for t in imp.TABLES) and scalar(db,'SELECT COUNT(*) n FROM correspondencias WHERE lote_id=%s',(id,))==0)
        ok('fallo inyectado alcanzado',scalar(db,'SELECT error_codigo FROM lotes WHERE id=%s',(id,))=='INJECTED_FAILURE')
        ok('error registrado sin aplicar',code==1 and scalar(db,'SELECT estado FROM lotes WHERE id=%s',(id,))=='error')
        w.update(db,id,estado='carga');assert w.job(id)==0
        ok('reintento tras rollback usa recepción conciliada')
    else:assert code==0
    assert scalar(db,'SELECT estado FROM lotes WHERE id=%s',(id,))=='aplicado'
    before=scalar(db,'SELECT COUNT(*) FROM correspondencias WHERE lote_id=%s',(id,));assert w.job(id)==0
    ok('reintento aplicado idempotente',before==scalar(db,'SELECT COUNT(*) FROM correspondencias WHERE lote_id=%s',(id,)))
    return id

def main():
    assert os.environ.get('DB_NAME')=='fletes_acceptance','Use dedicated acceptance DB'
    work=Path(tempfile.mkdtemp(prefix='acceptance-',dir=os.getenv('TMPDIR','/work/tmp')));work.chmod(0o770)
    with closing(w.connect()) as db:
        ok('MySQL real 8.4',str(scalar(db,'SELECT VERSION()')).startswith('8.4.'))
        ok('25 tablas operativas InnoDB',scalar(db,"SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME LIKE 'op_%' AND ENGINE='InnoDB'")==25)
        w.execute(db,"INSERT INTO usuarios(nombre,email,password_hash,rol) VALUES('Operador sintético',%s,'no-login','administracion')",(uuid.uuid4().hex+'@test.invalid',));user=scalar(db,'SELECT LAST_INSERT_ID()')
        try:
            path=fixture(work/'standard');id=load(db,path,user,fail=True)
            ok('acentos preservados',scalar(db,'SELECT NOMBRE FROM op_CLIENTES WHERE lote_id=%s',(id,))=='Cliente sintético Ñandú')
            ok('blob binario exacto y duplicados sin PK',w.execute(db,'SELECT REPORTE FROM op_REPORTES WHERE lote_id=%s',(id,),True)==[{'REPORTE':b'\x00\xff\x01Fraga\x80\r\n'}]*2)
            ok('decimal exacto sin recalcular',scalar(db,'SELECT TOTAL FROM op_IS_SERVICIOS WHERE lote_id=%s',(id,))==Decimal('123.40'))
            ok('fecha local y fracción',str(scalar(db,'SELECT FECHA_HORA FROM op_INFORMES_SERVICIOS WHERE lote_id=%s AND INFORME_SERVICIO_ID=1',(id,)))=='2010-05-11 10:15:00.123400')
            ok('dos informes para un pedido',scalar(db,'SELECT COUNT(*) FROM op_INFORMES_SERVICIOS WHERE lote_id=%s AND PEDIDO_SERVICIO_ID=1',(id,))==2)
            early=load(db,fixture(work/'early',early=True),user)
            ok('perfil temprano columnas ausentes NULL',scalar(db,'SELECT IVA FROM op_IS_SERVICIOS WHERE lote_id=%s',(early,)) is None and scalar(db,'SELECT PRESTADOR_A_COBRAR FROM op_IS_SERVICIOS WHERE lote_id=%s',(early,)) is None)
            ext=load(db,fixture(work/'extended',extended=True),user)
            ok('perfil 25 tablas reconocido',scalar(db,'SELECT perfil FROM lotes WHERE id=%s',(ext,))=='fletes_25_tablas')
            ok('ciclo prestador item preservado',scalar(db,'SELECT ITEM_ID FROM op_PRESTADORES WHERE lote_id=%s',(ext,))==1 and scalar(db,'SELECT PRESTADOR_ID FROM op_ITEMS WHERE lote_id=%s',(ext,))==1)
            ok('importe mayor a precisión declarada preservado sin redondeo',scalar(db,'SELECT TOTAL FROM op_IS_SERVICIOS WHERE lote_id=%s',(ext,))==Decimal('1234567.89'))
            ok('asignaciones independientes de chofer preservadas',scalar(db,'SELECT CHOFER_ID FROM op_PEDIDOS_SERVICIOS WHERE lote_id=%s',(ext,))==1 and scalar(db,'SELECT CHOFER_ID FROM op_IS_SERVICIOS WHERE lote_id=%s',(ext,))==2)
            ok('chofer y fecha DATE preservados',str(scalar(db,'SELECT FECHA_NACIMIENTO FROM op_CHOFERES WHERE lote_id=%s AND CHOFER_ID=1',(ext,)))=='1980-01-02')
            ok('facturas preservadas sin recalcular',scalar(db,'SELECT TOTAL FROM op_FACTURAS WHERE lote_id=%s',(ext,))==Decimal('123.40'))
            db.autocommit=False
            try:
                w.execute(db,'SET FOREIGN_KEY_CHECKS=0')
                w.execute(db,'UPDATE op_IS_SERVICIOS SET CHOFER_ID=999999 WHERE lote_id=%s',(ext,))
                caught=False
                try:
                    with closing(db.cursor()) as cur:imp.validate_relations(cur,'mysql-extended.sql',prefix='op_',lote=ext)
                except RuntimeError:caught=True
                ok('verificación integral rechaza vínculo huérfano en perfil25',caught)
            finally:
                db.rollback();w.execute(db,'SET FOREIGN_KEY_CHECKS=1');db.autocommit=True
            unknown25=imp.run(fixture(work/'extended-unknown',extended=True,unknown=True))
            ok('perfil25 no admite columnas nuevas sin mapeo',unknown25['estado']=='requiere_mapeo')
            for name,kwargs in [('unknown',{'unknown':True}),('badtype',{'badtype':True})]:
                result=imp.run(fixture(work/name,**kwargs));ok(name+': bloquea aplicación y registra diferencias',result['estado']=='requiere_mapeo')
            corrupt=work/'corrupt.fdb';corrupt.write_bytes(b'INVALID'*200)
            bad=receive(db,corrupt,user);ok('archivo corrupto error seguro',w.job(bad)==1 and scalar(db,'SELECT error_codigo FROM lotes WHERE id=%s',(bad,))=='IMPORTACION_FALLIDA')
            # Independent connection/process must not pass the target lock.
            assert scalar(db,"SELECT GET_LOCK('fletes:destino:operativo',0)")==1
            proc=subprocess.run([sys.executable,w.__file__,'--job',bad],capture_output=True)
            ok('concurrencia: bloqueo por destino',proc.returncode==75)
            scalar(db,"SELECT RELEASE_LOCK('fletes:destino:operativo')")
            expired=work/'expired.fdb';expired.write_bytes(b'EXPIRED'*200);ex=receive(db,expired,user)
            w.execute(db,'UPDATE lotes SET vence=DATE_SUB(UTC_TIMESTAMP(),INTERVAL 1 SECOND) WHERE id=%s',(ex,));w.cleanup(db)
            ok('vencimiento elimina archivo privado',(not (w.UPLOAD/(ex+'.fdb')).exists()) and scalar(db,'SELECT error_codigo FROM lotes WHERE id=%s',(ex,))=='EXPIRED')
            if '--samples' in sys.argv:
                base=Path(sys.argv[sys.argv.index('--samples')+1]);refs=json.loads((base/'CONCILIACION-MUESTRAS.json').read_text())
                for rel,expected in refs.items():
                    sample=base/rel
                    ok('huella referencia '+sample.name,imp.file_digest(sample)==expected['sha256'])
                    sample_id=load(db,sample,user)
                    b=w.execute(db,'SELECT conciliacion FROM lotes WHERE id=%s',(sample_id,),True)[0];result=json.loads(b['conciliacion'])
                    ok('conciliación 14 tablas '+sample.name,result['tablas']==expected['tablas'])
                    ok('total filas '+sample.name,sum(t['filas'] for t in result['tablas'].values())==sum(t['filas'] for t in expected['tablas'].values()))
                    if sample.name.endswith('178.fdb'):
                        ok('11 pedidos sin informe',scalar(db,'SELECT COUNT(*) FROM op_PEDIDOS_SERVICIOS p WHERE p.lote_id=%s AND NOT EXISTS(SELECT 1 FROM op_INFORMES_SERVICIOS i WHERE i.lote_id=p.lote_id AND i.PEDIDO_SERVICIO_ID=p.PEDIDO_SERVICIO_ID)',(sample_id,))==11)
            difficult=receive(db,fixture(work/'difficult',extended=True,difficult=True),user)
            assert w.job(difficult)==0
            ok('datos difíciles quedan en revisión',scalar(db,'SELECT estado FROM lotes WHERE id=%s',(difficult,))=='revision')
            ok('fecha 0101 e IVA huérfano detectados',scalar(db,"SELECT COUNT(*) FROM hallazgos WHERE lote_id=%s AND codigo='FECHA_NO_PROYECTABLE'",(difficult,))==2 and scalar(db,"SELECT COUNT(*) FROM hallazgos WHERE lote_id=%s AND codigo='RELACION_HUERFANA' AND tabla='FACTURAS_IVA'",(difficult,))==1)
            raw=json.loads(scalar(db,"SELECT valores FROM recepcion_filas WHERE lote_id=%s AND tabla='INFORMES_SERVICIOS' AND id_legado=1",(difficult,)))
            ok('ISO 0101 reversible sin convertir a NULL de origen',any(len(v)>1 and str(v[1]).startswith('0101-08-06T11:00:00') for v in raw))
            projected=json.loads(scalar(db,"SELECT proyeccion_fechas FROM recepcion_filas WHERE lote_id=%s AND tabla='INFORMES_SERVICIOS' AND id_legado=1",(difficult,)))
            ok('proyección tipada ausente distinta del original',projected['FECHA_HORA'] is None)
            w.update(db,difficult,tarea='aplicar',estado='carga');assert w.job(difficult)==1
            ok('no se aplica un lote bloqueado',all(scalar(db,f'SELECT COUNT(*) FROM op_{t} WHERE lote_id=%s',(difficult,))==0 for t in w.META))
            difficult_sha=scalar(db,'SELECT sha256 FROM lotes WHERE id=%s',(difficult,))
            planned=resolution.resolve(db,difficult,difficult_sha,'Prueba sintética autorizada')
            ok('plan conservador sin aplicar',planned['estado']=='planificado' and planned['fechas_null_con_original']==2 and planned['referencias_sin_cabecera']==1)
            try:resolution.resolve(db,difficult,'0'*64,'Prueba inválida',True);raise AssertionError('expected FILE_HASH')
            except RuntimeError as exc:ok('resolución exige huella exacta',str(exc)=='FILE_HASH')
            w.execute(db,"UPDATE hallazgos SET codigo='BLOQUEO_NO_RECONOCIDO' WHERE lote_id=%s AND codigo='FECHA_NO_PROYECTABLE'",(difficult,))
            try:resolution.resolve(db,difficult,difficult_sha,'Prueba inválida',True);raise AssertionError('expected rejection')
            except RuntimeError as exc:ok('resolución no omite bloqueos desconocidos',str(exc)=='RESOLUCION_NO_ADMITIDA')
            finally:w.execute(db,"UPDATE hallazgos SET codigo='FECHA_NO_PROYECTABLE' WHERE lote_id=%s AND codigo='BLOQUEO_NO_RECONOCIDO'",(difficult,))
            w.execute(db,"UPDATE usuarios SET rol='operacion' WHERE id=%s",(user,))
            try:resolution.resolve(db,difficult,difficult_sha,'Prueba inválida',True);raise AssertionError('expected admin')
            except RuntimeError as exc:ok('resolución exige responsable administrativo activo',str(exc)=='ADMINISTRADOR_REQUERIDO')
            finally:w.execute(db,"UPDATE usuarios SET rol='administracion' WHERE id=%s",(user,))
            os.environ.update(FLETES_TEST_MODE='1',FLETES_TEST_FAIL_RESOLUTION='IS_SERVICIOS')
            try:resolution.resolve(db,difficult,difficult_sha,'Prueba sintética autorizada',True);raise AssertionError('expected rollback')
            except RuntimeError as exc:assert str(exc)=='INJECTED_RESOLUTION_FAILURE'
            finally:os.environ.pop('FLETES_TEST_FAIL_RESOLUTION');os.environ.pop('FLETES_TEST_MODE')
            ok('rollback integral de resolución',scalar(db,'SELECT COUNT(*) FROM lotes_resoluciones WHERE lote_id=%s',(difficult,))==0 and scalar(db,'SELECT COUNT(*) FROM correspondencias WHERE lote_id=%s',(difficult,))==0 and all(scalar(db,f'SELECT COUNT(*) FROM op_{t} WHERE lote_id=%s',(difficult,))==0 for t in w.META))
            resolved=resolution.resolve(db,difficult,difficult_sha,'Prueba sintética autorizada',True)
            ok('proyección conservadora completa',resolved['estado']=='aplicado' and scalar(db,'SELECT FECHA_HORA FROM op_INFORMES_SERVICIOS WHERE lote_id=%s AND INFORME_SERVICIO_ID=1',(difficult,)) is None)
            ok('no inventa fechas ni factura huérfana',str(scalar(db,'SELECT FECHA_HORA FROM op_PEDIDOS_SERVICIOS WHERE lote_id=%s',(difficult,)))=='4362-04-15 06:00:00' and scalar(db,'SELECT FACTURA_ID FROM op_FACTURAS_IVA WHERE lote_id=%s AND FACTURA_IVA_ID=999',(difficult,))==404 and scalar(db,'SELECT COUNT(*) FROM op_FACTURAS WHERE lote_id=%s AND FACTURA_ID=404',(difficult,))==0)
            ok('ISO original y blobs conservados tras resolver',json.loads(scalar(db,"SELECT valores FROM recepcion_filas WHERE lote_id=%s AND tabla='INFORMES_SERVICIOS' AND id_legado=1",(difficult,)))==raw and scalar(db,'SELECT COUNT(*) FROM op_REPORTES WHERE lote_id=%s',(difficult,))==2)
            ok('resoluciones y dos huellas trazables',scalar(db,'SELECT COUNT(*) FROM hallazgos_resoluciones WHERE lote_id=%s',(difficult,))==3 and scalar(db,'SELECT COUNT(*) FROM correspondencias WHERE lote_id=%s AND huella<>huella_operativa',(difficult,))==2)
            ok('resolución idempotente sin duplicados',resolution.resolve(db,difficult,difficult_sha,'Reintento sintético',True)['estado']=='ya_aplicado')
            # Forced error during raw reception must not publish a partial snapshot.
            interrupted=receive(db,fixture(work/'interrupted'),user)
            os.environ.update(FLETES_TEST_MODE='1',FLETES_TEST_FAIL_RECEPTION='IS_SERVICIOS')
            assert w.job(interrupted)==1
            os.environ.pop('FLETES_TEST_FAIL_RECEPTION');os.environ.pop('FLETES_TEST_MODE')
            ok('recepción interrumpida es atómica',scalar(db,'SELECT COUNT(*) FROM recepcion_filas WHERE lote_id=%s',(interrupted,))==0 and not scalar(db,'SELECT recepcion_completa FROM lotes WHERE id=%s',(interrupted,)))
            w.update(db,interrupted,estado='recepcion');assert w.job(interrupted)==0
            ok('reintento de recepción sin duplicados',scalar(db,'SELECT COUNT(*) FROM recepcion_filas WHERE lote_id=%s',(interrupted,))==14)
            if '--current' in sys.argv:
                current_path=Path(sys.argv[sys.argv.index('--current')+1]);current_id=receive(db,current_path,user)
                started=time.monotonic();proc=subprocess.run([sys.executable,w.__file__,'--job',current_id],preexec_fn=w.limits,timeout=300,capture_output=True,text=True)
                assert proc.returncode==0
                performance['diagnostico_integro_real_segundos']=round(time.monotonic()-started,2)
                result=json.loads(scalar(db,'SELECT diagnostico FROM lotes WHERE id=%s',(current_id,)))
                reference=json.loads((Path('/reference')/'2/CENSO-FDB-LOCAL.json').read_text())
                ok('censo corresponde a la misma huella',result['sha256']==reference['sha256_respaldo_local'])
                ok('107835 filas íntegras en recepción',scalar(db,'SELECT COUNT(*) FROM recepcion_filas WHERE lote_id=%s',(current_id,))==reference['filas_total'])
                ok('conteos de las 25 tablas coinciden con censo',{t:v['filas'] for t,v in result['tablas'].items()}==reference['tablas'])
                ok('indicadores del relevamiento coinciden',result['calidad']['indicadores']==reference['indicadores'])
                ok('cuatro IVA huérfanos conservados y bloqueados',scalar(db,"SELECT COUNT(*) FROM hallazgos WHERE lote_id=%s AND tabla='FACTURAS_IVA' AND campo='FACTURA_ID' AND codigo='RELACION_HUERFANA'",(current_id,))==4 and scalar(db,'SELECT estado FROM lotes WHERE id=%s',(current_id,))=='revision')
                ok('ninguna fila operativa parcial',all(scalar(db,f'SELECT COUNT(*) FROM op_{t} WHERE lote_id=%s',(current_id,))==0 for t in w.META))
                started=time.monotonic()
                proc=subprocess.run([sys.executable,resolution.__file__,'--lote',current_id,'--sha256',result['sha256'],'--autorizacion','Ensayo aislado autorizado de resolución conservadora','--apply'],preexec_fn=w.limits,timeout=300,capture_output=True,text=True)
                assert proc.returncode==0,proc.stdout
                resolved=json.loads(proc.stdout);performance['resolucion_y_carga_real_segundos']=round(time.monotonic()-started,2)
                ok('carga real íntegra con excepciones trazables',resolved['estado']=='aplicado' and resolved['filas']==107835 and resolved['fechas_null_con_original']==12 and resolved['referencias_sin_cabecera']==4 and scalar(db,'SELECT COUNT(*) FROM correspondencias WHERE lote_id=%s',(current_id,))==107835)
                ok('conteos e importes reales sin cambios',resolved['tablas']==result['tablas'])
                ok('huellas originales reales preservadas',resolved['huellas_origen']==result['huellas_filas'])
                ok('dieciséis resoluciones reales auditadas',scalar(db,'SELECT COUNT(*) FROM hallazgos_resoluciones WHERE lote_id=%s',(current_id,))==16 and scalar(db,'SELECT estado FROM lotes WHERE id=%s',(current_id,))=='aplicado')

            print(json.dumps({'resultado':'aprobado','comprobaciones':checks,'rendimiento':performance},ensure_ascii=False))
        finally:
            # Only this test user owns these batches. Remove DB rows in FK order.
            for b in w.execute(db,'SELECT id FROM lotes WHERE operador_id=%s',(user,),True):
                bid=b['id']
                w.execute(db,'SET FOREIGN_KEY_CHECKS=0')
                for t in w.META:w.execute(db,f'DELETE FROM op_{t} WHERE lote_id=%s',(bid,))
                w.execute(db,'DELETE FROM hallazgos_resoluciones WHERE lote_id=%s',(bid,));w.execute(db,'DELETE FROM lotes_resoluciones WHERE lote_id=%s',(bid,));w.execute(db,'DELETE FROM hallazgos WHERE lote_id=%s',(bid,));w.execute(db,'DELETE FROM recepcion_filas WHERE lote_id=%s',(bid,));w.execute(db,'DELETE FROM recepcion_tablas WHERE lote_id=%s',(bid,));w.execute(db,'DELETE FROM lotes_revisiones WHERE lote_id=%s',(bid,));w.execute(db,'DELETE FROM correspondencias WHERE lote_id=%s',(bid,));w.execute(db,'DELETE FROM auditoria WHERE lote_id=%s',(bid,));w.execute(db,'DELETE FROM lotes WHERE id=%s',(bid,))
                w.execute(db,'DROP DATABASE IF EXISTS '+w.stage_name(bid));(w.UPLOAD/(bid+'.fdb')).unlink(missing_ok=True)
            w.execute(db,'SET FOREIGN_KEY_CHECKS=1')
            w.execute(db,'DELETE FROM usuarios WHERE id=%s',(user,))
            shutil.rmtree(work)
if __name__=='__main__':main()

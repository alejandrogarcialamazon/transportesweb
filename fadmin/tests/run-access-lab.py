"""Run ABM HTTP tests on isolated MySQL database and a private Docker bridge server."""
import subprocess,sys,json,tempfile,os,time,hashlib,argparse
from pathlib import Path
app=Path(__file__).parents[1].resolve();db='fletes_access_acceptance';container='fraga-access-qa'
def sql(s):return subprocess.run(['sudo','-n','docker','exec','-i','fraga-mysql-1','sh','-c','MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql --default-character-set=utf8mb4 -uroot -N -B'],input=s,text=True,capture_output=True,check=True).stdout
created=False;temp=None;granted=False;grant_sql=None
parser=argparse.ArgumentParser();parser.add_argument('--mobile',action='store_true');parser.add_argument('--browser',action='store_true');args=parser.parse_args()
try:
 sql('CREATE DATABASE '+db+' CHARACTER SET utf8mb4;');created=True
 sql('USE '+db+';\n'+''.join(p.read_text() for p in sorted((app/'migrations').glob('*.sql')) if p.name<'006_'))

 h=subprocess.run(['sudo','-n','docker','exec','-i','fraga-web-1','php','-r','echo password_hash(trim(stream_get_contents(STDIN)),PASSWORD_DEFAULT);'],input='Prueba-Accesos-2026!',text=True,capture_output=True,check=True).stdout
 sql("INSERT INTO "+db+".usuarios(nombre,email,password_hash,rol) VALUES('Admin sintético','admin@synthetic.invalid','"+h+"','administracion'),('Operador sintético','operacion@synthetic.invalid','"+h+"','operacion');")
 sql('USE '+db+';\n'+''.join(p.read_text() for p in sorted((app/'migrations').glob('*.sql')) if p.name>='006_'))
 sql("UPDATE "+db+".usuarios SET usuario='adminqa' WHERE id=1; UPDATE "+db+".usuarios SET usuario='operadorqa' WHERE id=2; INSERT INTO "+db+".usuarios(nombre,email,password_hash,rol,perfil_id,usuario,acceso_hasta) VALUES('Administrador vencido','vencido@synthetic.invalid','"+h+"','administracion',1,'vencidoqa',DATE_SUB(UTC_TIMESTAMP(),INTERVAL 1 DAY));")
 assert sql("SELECT COUNT(*) FROM "+db+".usuarios WHERE tema<>'gema';").strip()=='0','Gema inicial no aplicado a cuentas existentes/nuevas'
 print('Gema inicial confirmado en cuentas anteriores y nueva cuenta sin tema explícito.')
 grant_sql="GRANT SELECT ON "+db+".* TO 'fletes_web'@'%';\n"+(app/'deploy/web-grants.sql').read_text().replace('fletes.',db+'.')+"\nGRANT INSERT ON "+db+".auditoria TO 'fletes_web'@'%';\nGRANT INSERT,UPDATE,DELETE ON "+db+".login_intentos TO 'fletes_web'@'%';"
 sql(grant_sql);granted=True
 cfg={}
 for line in Path('/home/alejandro/.local/share/fraga-preview/compose.env').read_text().splitlines():
  if '=' in line and not line.startswith('#'):
   k,v=line.split('=',1);cfg[k]=v.strip().strip('\"\'')
 fd,temp=tempfile.mkstemp(prefix='fraga-access-env-');os.fchmod(fd,0o600)
 with os.fdopen(fd,'w') as f:f.write('DB_HOST=fraga-mysql-1\nDB_NAME='+db+'\nDB_USER=fletes_web\nDB_PASSWORD='+cfg['WEB_DB_PASSWORD']+'\nCOOKIE_SECURE=0\nBASE_PATH=/\n')
 subprocess.run(['sudo','-n','docker','run','--rm','-d','--name',container,'--network','fraga_backend','--tmpfs','/work/sessions:rw,noexec,nosuid,size=16m,uid=33,gid=33,mode=0700','--env-file',temp,'fraga-web:entrega1'],check=True,stdout=subprocess.DEVNULL)
 net=json.loads(subprocess.run(['sudo','-n','docker','inspect',container],capture_output=True,text=True,check=True).stdout)[0]['NetworkSettings']['Networks'];ip=net['fraga_backend']['IPAddress']
 result=None
 for _ in range(20):
  import urllib.request
  try:
   urllib.request.urlopen('http://'+ip+'/admin/index.php',timeout=2);break
  except Exception:time.sleep(.3)
 result=subprocess.run([sys.executable,str(app/'tests/access_http.py'),'http://'+ip+'/admin/'],capture_output=True,text=True)
 print(result.stdout,end='');print(result.stderr,end='',file=sys.stderr)
 if result.returncode==0:
  report=json.loads(result.stdout.strip().splitlines()[-1]);(app/'docs/access-acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
 if result.returncode==0 and args.mobile:
  fixture=(app/'tests/mobile-fixture.sql').read_text()
  for n in range(100,160):fixture+="\nINSERT INTO op_IS_SERVICIOS(lote_id,IS_SERVICIO_ID,INFORME_SERVICIO_ID,CHOFER_ID,FECHA,DESCRIPCION,TOTAL) VALUES('"+'b'*32+"',"+str(n)+",22,1,'2026-12-05 10:00:00','Renglón paginado sintético',0.01);"
  sql('USE '+db+';\n'+fixture)
  image_hash=hashlib.sha256((app/'tests/fixtures/comprobante-sintetico.png').read_bytes()).hexdigest()
  sql("USE "+db+";\nDELIMITER $$\nCREATE TRIGGER qa_comprobante_fallo BEFORE INSERT ON movil_comprobantes FOR EACH ROW BEGIN IF NEW.orden=2 AND NEW.sha256='"+image_hash+"' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Fallo sintetico controlado'; END IF; END$$\nDELIMITER ;\n")
  subprocess.run(['sudo','-n','docker','exec',container,'php','/var/www/fraga/bin/register-apk.php'],check=True)
  result=subprocess.run([sys.executable,str(app/'tests/mobile_http.py'),'http://'+ip+'/admin/'],capture_output=True,text=True);print(result.stdout,end='');print(result.stderr,end='',file=sys.stderr)
  assert sql("SELECT SUM(TOTAL) FROM "+db+".op_IS_SERVICIOS WHERE lote_id='"+'b'*32+"';").strip()=='580.70','Importes históricos modificados'
  if result.returncode==0:print('Importes operativos preservados tras novedades y revisiones.')
 if result.returncode==0 and args.browser:
  ready=app/'docs/.qa-browser.json';done=app/'docs/.qa-browser-done';done.unlink(missing_ok=True)
  ready.write_text(json.dumps({'ip':ip,'base':'http://'+ip+'/admin/'}));print('QA privada lista para navegador (máximo 300 segundos).',flush=True)
  try:
   deadline=time.monotonic()+300
   while not done.exists() and time.monotonic()<deadline:time.sleep(1)
  finally:ready.unlink(missing_ok=True);done.unlink(missing_ok=True)
 sys.exit(result.returncode)
finally:
 subprocess.run(['sudo','-n','docker','rm','-f',container],capture_output=True)
 if temp:Path(temp).unlink(missing_ok=True)
 if created:
  if granted:sql(grant_sql.replace('GRANT ','REVOKE ').replace(' TO ', ' FROM '))
  sql('DROP DATABASE '+db+';')
  assert sql("SELECT COUNT(*) FROM information_schema.TABLE_PRIVILEGES WHERE TABLE_SCHEMA='"+db+"';").strip()=='0'
  print('Base, contenedor y permisos de pruebas retirados.')

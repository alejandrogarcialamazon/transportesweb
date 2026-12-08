"""Host only. Backup private database before additive schema migration."""
import subprocess,datetime,os
from pathlib import Path
app=Path(__file__).parents[1]
def sql(text):return subprocess.run(['sudo','-n','docker','exec','-i','fraga-mysql-1','sh','-c','MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql --default-character-set=utf8mb4 -uroot -N -B fletes'],input=text,text=True,capture_output=True,check=True).stdout
pending=[p for p in sorted((app/'migrations').glob('*.sql')) if not sql("SELECT nombre FROM migraciones WHERE nombre='"+p.name+"';").strip()]
if not pending:
 sql((app/'deploy/web-grants.sql').read_text());print('Esquema y permisos actualizados.');raise SystemExit
backup=Path('/home/alejandro/.local/share/fraga-preview/backups');backup.mkdir(mode=0o700,parents=True,exist_ok=True)
path=backup/(datetime.datetime.now().strftime('%Y%m%dT%H%M%S')+'-antes-'+pending[-1].stem+'.sql')
fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
with os.fdopen(fd,'wb') as f:subprocess.run(['sudo','-n','docker','exec','fraga-mysql-1','sh','-c','MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysqldump -uroot --single-transaction --hex-blob --no-tablespaces fletes'],stdout=f,check=True)
for p in pending:
 sql(p.read_text()+"\nINSERT INTO migraciones(nombre) VALUES('"+p.name+"');")
 print(p.name+' aplicada')
sql((app/'deploy/web-grants.sql').read_text())
print('Respaldo privado: '+str(path))

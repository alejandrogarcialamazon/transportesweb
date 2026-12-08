"""Run on Docker host. Creates first admin/operation accounts, writes secrets privately."""
import subprocess,json,secrets,os,sys
from pathlib import Path
p=Path(sys.argv[1]);p.parent.mkdir(parents=True,exist_ok=True)
if p.exists():sys.exit('El archivo privado ya existe; no se cambian cuentas.')
accounts=[]
for email,role in [('admin@fraga.local','administracion'),('operacion@fraga.local','operacion')]:
 password=secrets.token_urlsafe(24)
 hashed=subprocess.run(['sudo','-n','docker','exec','-i','fraga-web-1','php','-r','echo password_hash(trim(stream_get_contents(STDIN)),PASSWORD_DEFAULT);'],input=password,text=True,capture_output=True,check=True).stdout
 assert hashed.startswith('$2')
 accounts.append({'email':email,'rol':role,'password':password})
 sql="INSERT INTO usuarios(nombre,email,password_hash,rol) VALUES('%s','%s','%s','%s');"%(email,email,hashed,role)
 subprocess.run(['sudo','-n','docker','exec','-i','fraga-mysql-1','sh','-c','MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql --default-character-set=utf8mb4 -uroot fletes'],input=sql,text=True,stdout=subprocess.DEVNULL,check=True)
fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
with os.fdopen(fd,'w') as f:json.dump(accounts,f,indent=2)
print('Cuentas creadas; acceso guardado en archivo privado.')

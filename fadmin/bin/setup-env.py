"""Create private deployment environment once; never print credentials."""
import os,secrets,sys
from pathlib import Path
p=Path(sys.argv[1]);p.parent.mkdir(parents=True,exist_ok=True)
values={k:secrets.token_hex(24) for k in ('MYSQL_ROOT_PASSWORD','WEB_DB_PASSWORD','WORKER_DB_PASSWORD')}
# Firebird 2.5 effectively uses only eight bytes for legacy authentication.
values.update(FLETES_FB_PASSWORD=secrets.token_hex(4),PHP_BASE='noz-preview-php:8.5.12',COOKIE_SECURE='0')
fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
with os.fdopen(fd,'w') as f:f.write(''.join(f'{k}={v}\n' for k,v in values.items()))
print('Configuración privada creada.')

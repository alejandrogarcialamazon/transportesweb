"""Metadata only; no business rows or credentials are printed."""
import sys,os,json,tempfile,shutil
from pathlib import Path
from contextlib import closing
import firebirdsql
with tempfile.TemporaryDirectory(prefix='fletes-') as d:
 os.chmod(d,0o750);p=Path(d)/'origen.fdb';shutil.copyfile(sys.argv[1],p);p.chmod(0o660)
 with closing(firebirdsql.connect(host='127.0.0.1',database=str(p),user=os.environ['FLETES_FB_USER'],password=os.environ['FLETES_FB_PASSWORD'],charset='WIN1252',isolation_level=firebirdsql.ISOLATION_LEVEL_READ_COMMITED_RO)) as fb:
  c=fb.cursor();c.execute('''SELECT TRIM(r.RDB$RELATION_NAME),TRIM(r.RDB$FIELD_NAME),f.RDB$FIELD_TYPE,f.RDB$FIELD_SUB_TYPE,f.RDB$FIELD_SCALE,f.RDB$FIELD_LENGTH,f.RDB$FIELD_PRECISION,r.RDB$NULL_FLAG FROM RDB$RELATION_FIELDS r JOIN RDB$FIELDS f ON f.RDB$FIELD_NAME=r.RDB$FIELD_SOURCE JOIN RDB$RELATIONS t ON t.RDB$RELATION_NAME=r.RDB$RELATION_NAME WHERE COALESCE(t.RDB$SYSTEM_FLAG,0)=0 AND t.RDB$VIEW_BLR IS NULL ORDER BY r.RDB$RELATION_NAME,r.RDB$FIELD_POSITION''');tables={}
  for t,col,*meta in c.fetchall():tables.setdefault(t,[]).append({'columna':col,'tipo':meta})
  sys.path.insert(0,'/app/worker');import importar_fdb
  keys=importar_fdb.inspect_keys(c,{})
  print(json.dumps({'tablas':tables,'claves':keys},ensure_ascii=False,indent=2))

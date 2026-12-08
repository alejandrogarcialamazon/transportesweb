"""HTTP repair verification. Credentials only through stdin; never confirms a load."""
import sys,json,re,time,http.cookiejar,urllib.request,urllib.parse
from pathlib import Path
base=sys.argv[1];id=sys.argv[2];accounts=json.load(sys.stdin);a=next(x for x in accounts if x['rol']=='administracion')
opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def get(path):
 with opener.open(base+path,timeout=30) as r:return r.read()
def post(data):
 with opener.open(base+'index.php',urllib.parse.urlencode(data).encode(),timeout=30) as r:return r.read()
def csrf(body):return re.search(r'name="csrf" value="([a-f0-9]+)"',body.decode())[1]
page=get('index.php');page=post({'action':'login','csrf':csrf(page),'email':a['email'],'password':a['password']});assert b'Salir' in page
r=json.loads(get('index.php?p=importacion&id='+id+'&download=1'))
if r.get('mapeo_version')!='relevamiento-2-v4' or r['estado']=='error':
 page=get('index.php?p=importacion&id='+id);post({'csrf':csrf(page),'action':'rediagnose','id':id})
for _ in range(150):
 r=json.loads(get('index.php?p=importacion&id='+id+'&download=1'))
 if r['estado'] in ('listo','revision','aplicado') and r.get('mapeo_version')=='relevamiento-2-v4':break
 if r['estado']=='error':raise RuntimeError('Diagnóstico fallido. Ejecución '+str(r['ejecucion']))
 time.sleep(2)
assert r['estado'] in ('listo','revision','aplicado')
diag=r['diagnostico'];report={'lote':id,'sha256':r['sha256'],'perfil':r['perfil'],'estado':r['estado'],'tablas':len(diag['tablas']),'filas':sum(t['filas'] for t in diag['tablas'].values()),'esquema':diag['esquema'],'calidad':diag.get('calidad'),'carga_confirmada_por_script':False}
(Path(__file__).parents[1]/'docs/fdb-actual-diagnostico.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:report[k] for k in ['perfil','estado','tablas','filas']},ensure_ascii=False))

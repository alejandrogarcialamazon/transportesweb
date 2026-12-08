"""Android API and control-panel acceptance; exclusively synthetic users/data."""
import base64,struct,zlib
import urllib.request,urllib.parse,urllib.error,http.cookiejar,re,json,uuid,sys,hashlib,concurrent.futures
from pathlib import Path
BASE=sys.argv[1];LOT='b'*32;PW='Prueba-Movil-2026!';checks=[]
class Client:
 def __init__(self):self.jar=http.cookiejar.CookieJar();self.o=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
 def request(self,path='index.php',data=None,headers=None,method=None):
  try:
   with self.o.open(urllib.request.Request(BASE+path,data=data,headers=headers or {},method=method),timeout=20) as r:return r.status,r.read(),r.headers,r.url
  except urllib.error.HTTPError as r:return r.code,r.read(),r.headers,r.url
 def get(self,path='index.php'):return self.request(path)
 def post(self,d,path='index.php'):return self.request(path,urllib.parse.urlencode({k+'[]' if isinstance(v,list) else k:v for k,v in d.items()},doseq=True).encode())
 def login(self,email,password=PW):return self.post({'csrf':csrf(self.get()[1]),'action':'login','email':email,'password':password})
 def api(self,action,data=None,token=None,extra=''):
  h={'Content-Type':'application/json'}
  if token:h['Authorization']='Bearer '+token
  r=self.request('index.php?p=api_movil&accion='+action+extra,json.dumps(data).encode() if data is not None else None,h)
  return r[0],json.loads(r[1])
def csrf(body):return re.search(rb'name="csrf" value="([a-f0-9]+)"',body)[1].decode()
def rev(body):return re.search(rb'name="revision" value="([0-9]+)"',body)[1].decode()
def ok(name,condition):assert condition,name;checks.append(name);print('OK '+name,flush=True)
def admin_form(c,tab,op,**fields):
 page=c.get('index.php?p=movil_admin&tab='+tab)[1]
 return c.post(dict({'csrf':csrf(page),'revision':rev(page),'action':'mobile_admin','tab':tab,'operacion':op},**fields),'index.php?p=movil_admin&tab='+tab)
def user_form(c,uid=0,**fields):
 page=c.get('index.php?p=usuarios&editar='+str(uid))[1]
 return c.post(dict({'csrf':csrf(page),'revision':rev(page),'action':'seguridad_guardar','entidad':'usuarios','id':uid},**fields),'index.php?p=usuarios&editar='+str(uid))
def uid(r):return urllib.parse.parse_qs(urllib.parse.urlparse(r[3]).query)['editar'][0]
def data(r):assert r[1]['ok'],r;return r[1]['datos']
a=Client();assert a.login('admin@synthetic.invalid','Prueba-Accesos-2026!')[0]==200
profile_page=a.get('index.php?p=usuarios&editar=0')[1].decode();profile=re.search(r'<option value="(\d+)"[^>]*>Chofer móvil</option>',profile_page)[1]
u1=uid(user_form(a,nombre='Móvil QA A',email='movil-a@synthetic.invalid',perfil_id=profile,usuario='choferqa',activo=1,password=PW,password_confirm=PW))
u2=uid(user_form(a,nombre='Móvil QA B',email='movil-b@synthetic.invalid',perfil_id=profile,activo=1,password=PW,password_confirm=PW))
ok('ABM muestra el usuario de ingreso',b'name="usuario"' in a.get('index.php?p=usuarios&editar='+u1)[1])
ok('usuario de ingreso único',user_form(a,u2,nombre='Móvil QA B',email='movil-b@synthetic.invalid',perfil_id=profile,usuario='choferqa',activo=1)[0]==422)
ok('usuario de ingreso sin espacios',user_form(a,u2,nombre='Móvil QA B',email='movil-b@synthetic.invalid',perfil_id=profile,usuario='chofer con espacios',activo=1)[0]==422)
lookup=a.get('index.php?p=usuarios&q=choferqa')[1];ok('buscar por usuario de ingreso','Móvil QA A'.encode() in lookup and b'choferqa' in lookup)
c=Client();webdriver=Client();r=webdriver.login('movil-a@synthetic.invalid');ok('perfil móvil no abre consulta general ni administración',r[0]==200 and webdriver.get('index.php?p=CLIENTES')[0]==403 and webdriver.get('index.php?p=movil_admin')[0]==403)
page=webdriver.get('index.php?p=mi_perfil')[1];ok('chofer conserva Mi cuenta',b'Mis datos y apariencia' in page)
ok('API no acepta sesión web como Bearer',webdriver.api('me')[0]==401)
install=str(uuid.uuid4());payload={'usuario':'choferqa','password':PW,'perfil':'chofer','instalacion':install,'dispositivo':'Android sintético A','plataforma':'Android prueba','version_codigo':1}
r=c.api('login',payload);ok('alias autentica pero sin vínculo no registra acceso móvil',r[0]==403 and r[1]['codigo']=='SIN_VINCULO')
ok('correo también autentica sin vínculo',c.api('login',dict(payload,usuario='movil-a@synthetic.invalid'))[1]['codigo']=='SIN_VINCULO')
ok('web muestra activación pendiente',b'Tu acceso Android' in webdriver.get('index.php?p=android')[1] and b'choferqa' in webdriver.get('index.php?p=android')[1])
ok('admin necesita permiso móvil y vínculo para ingresar a Android',c.api('login',dict(payload,usuario='admin@synthetic.invalid',password='Prueba-Accesos-2026!'))[0]==403)
for user,chofer in [(u1,1),(u2,2)]:ok('vínculo explícito '+str(chofer),admin_form(a,'vinculos','vincular',usuario_id=user,lote_id=LOT,chofer_id=chofer)[0]==200)
r=c.api('login',payload);device=data(r)['dispositivo_id'];ok('primera instalación requiere autorización',r[0]==202 and 'token' not in r[1]['datos'])
ok('operación no puede autorizar dispositivos',webdriver.post({'csrf':csrf(webdriver.get()[1]),'action':'mobile_admin','tab':'dispositivos','operacion':'dispositivo_estado','id':device,'estado':'autorizado'})[0]==403)
ok('admin autoriza dispositivo',admin_form(a,'dispositivos','dispositivo_estado',id=device,estado='autorizado')[0]==200)
r=c.api('login',payload);token=data(r)['token'];ok('token emitido tras autorización',r[0]==200 and len(token)==97)
me=data(c.api('me',token=token));ok('API anuncia perfil, capacidades y lote explícitos',me['perfil']=='chofer' and me['lote']==LOT and me['chofer']['id']=='1' and me['api_version']==1)
ok('token inválido rechazado',c.api('me',token=token[:-1]+('f' if token[-1]!='f' else 'e'))[0]==401)
pedidos=data(c.api('servicios',token=token,extra='&tipo=pedido'))['items'];ok('pedidos sólo del chofer vinculado',[p['id'] for p in pedidos]==['11'])
first=data(c.api('servicios',token=token,extra='&tipo=renglon'));second=data(c.api('servicios',token=token,extra='&tipo=renglon&antes_id='+first['siguiente']));ids=[p['id'] for p in first['items']+second['items']]
ok('renglones paginados sin duplicados ni herencia del pedido',len(first['items'])==50 and len(ids)==61 and len(set(ids))==61 and '32' in ids and '31' not in ids)
spoof=data(c.api('servicios',token=token,extra='&tipo=pedido&chofer_id=2'));ok('ignora suplantación de chofer en query',[p['id'] for p in spoof['items']]==['11'])
ok('detalle ajeno no disponible',c.api('detalle',token=token,extra='&tipo=renglon&id=31')[0]==404)
ok('id cero no devuelve primer registro',c.api('detalle',token=token,extra='&tipo=renglon&id=0')[0]==422)
detail=data(c.api('detalle',token=token,extra='&tipo=renglon&id=32'))['item'];ok('API omite importes, documentos y códigos fiscales',not any(k.upper() in ('TOTAL','IVA','CUIT','DNI','COMISION') for k in detail) and detail['cuenta']=='Cuenta móvil B')
event={'lote_id':LOT,'clave_cliente':str(uuid.uuid4()),'referencia_tipo':'renglon','referencia_id':'32','tipo':'inicio','texto':'Inicio sintético Ñandú','ocurrido_en':'2026-12-05T09:30:00-03:00'}
e=data(c.api('novedad',event,token));again=data(c.api('novedad',event,token));ok('novedad separada y reintento idempotente',e['estado']=='pendiente' and e['id']==again['id'] and again['reintento'])
ok('misma clave con otro contenido se rechaza',c.api('novedad',dict(event,texto='Otra cosa'),token)[0]==409)
ok('lote ajeno no recibe novedades',c.api('novedad',dict(event,lote_id='a'*32,clave_cliente=str(uuid.uuid4())),token)[0]==409)
ok('servicio ajeno no recibe novedades',c.api('novedad',dict(event,referencia_id='31',clave_cliente=str(uuid.uuid4())),token)[0]==404)
ok('fecha inválida rechazada',c.api('novedad',dict(event,ocurrido_en='2026-02-31T10:00:00-03:00',clave_cliente=str(uuid.uuid4())),token)[0]==422)
parallel=dict(event,clave_cliente=str(uuid.uuid4()),tipo='incidencia',texto='Incidencia concurrente')
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:responses=list(pool.map(lambda _:Client().api('novedad',parallel,token),[1,2]))
ok('concurrencia no duplica novedad',all(r[0]==200 for r in responses) and data(responses[0])['id']==data(responses[1])['id'])
ok('revisión operativa requiere nota',admin_form(a,'novedades','revisar_novedad',id=e['id'],estado='revisado',nota='')[0]==422)
ok('revisión registrada sin alterar legado',admin_form(a,'novedades','revisar_novedad',id=e['id'],estado='revisado',nota='Revisado con datos de prueba')[0]==200)
ok('decisión anterior no se sobrescribe',admin_form(a,'novedades','revisar_novedad',id=e['id'],estado='descartado',nota='Cambio no permitido')[0]==422)
notes=data(c.api('novedades',token=token))['items'];ok('chofer ve revisión de su novedad',any(x['id']==e['id'] and x['estado']=='revisado' for x in notes))
# Separate driver has a different assignment set and event visibility.
payload2=dict(payload,usuario='movil-b@synthetic.invalid',instalacion=str(uuid.uuid4()),dispositivo='Android sintético B');d2=data(c.api('login',payload2))['dispositivo_id'];admin_form(a,'dispositivos','dispositivo_estado',id=d2,estado='autorizado');t2=data(c.api('login',payload2))['token'];ok('otro chofer no ve novedades ajenas',data(c.api('novedades',token=t2))['items']==[])
# Receipts use synthetic images only; event and all images commit atomically.
jpeg=(Path(__file__).parent/'fixtures/comprobante-sintetico.jpg').read_bytes();png=(Path(__file__).parent/'fixtures/comprobante-sintetico.png').read_bytes()
jpg64=base64.b64encode(jpeg).decode();png64=base64.b64encode(png).decode()
receipt=dict(event,clave_cliente=str(uuid.uuid4()),tipo='comprobante',texto='Comprobante sintético QA-0001',imagenes=[jpg64,jpg64])
ok('comprobante exige token',Client().api('comprobante',receipt)[0]==401)
photo_event=data(c.api('comprobante',receipt,token));ok('comprobante con fotos recibido pendiente',photo_event['estado']=='pendiente')
photos=next(x for x in data(c.api('novedades',token=token))['items'] if x['id']==photo_event['id'])['imagenes'];photo_id=photos[0]['id']
ok('metadatos y huellas de cada imagen',len(photos)==2 and photos[0]['sha256']==hashlib.sha256(jpeg).hexdigest() and photos[0]['ancho']==800)
ok('reenvío de fotos no duplica',data(c.api('comprobante',receipt,token))['id']==photo_event['id'])
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rs=list(pool.map(lambda _:Client().api('comprobante',receipt,token),[1,2]))
ok('reintentos concurrentes de comprobante idempotentes',all(data(x)['id']==photo_event['id'] for x in rs))
ok('cambiar fotos con la misma clave se rechaza',c.api('comprobante',dict(receipt,imagenes=[png64]),token)[0]==409)
image_route='index.php?p=api_movil&accion=imagen&id='+photo_id
r=c.request(image_route,headers={'Authorization':'Bearer '+token});ok('chofer recupera foto propia con huella y MIME',r[0]==200 and r[1]==jpeg and r[2].get('Content-Type')=='image/jpeg' and r[2].get('Cache-Control')=='private, no-store')
ok('otro chofer no ve imagen',c.request(image_route,headers={'Authorization':'Bearer '+t2})[0]==404)
ok('imagen sin token rechazada',Client().request(image_route)[0]==401)
ok('imagen inexistente rechazada',c.request('index.php?p=api_movil&accion=imagen&id='+'c'*32,headers={'Authorization':'Bearer '+token})[0]==404)
ok('cookie web no sustituye Bearer de imágenes',webdriver.request(image_route)[0]==401)
web_image='index.php?p=movil_admin&imagen='+photo_id
ok('administración consulta foto',a.get(web_image)[1]==jpeg)
r=a.get(web_image+'&descargar=1');ok('administración descarga foto como adjunto',r[1]==jpeg and r[2].get('Content-Disposition','').startswith('attachment'))
ok('operación no consulta imagen administrativa',webdriver.get(web_image)[0]==403)
ok('foto administrativa no es pública',b'Bienvenido' in Client().get(web_image)[1])
page=a.get('index.php?p=movil_admin&tab=novedades')[1];ok('panel muestra fotos para revisión',photo_id.encode() in page and b'Comprobante' in page)
for label,images,status in [('sin fotos',[],422),('demasiadas fotos',[jpg64]*6,422),('base64 inválido',['###'],422),('HTML disfrazado',[base64.b64encode(b'<html>malicioso</html>').decode()],422),('SVG rechazado',[base64.b64encode(b'<svg xmlns="http://www.w3.org/2000/svg"></svg>').decode()],422),('foto truncada',[base64.b64encode(jpeg[:-10]).decode()],422),('foto demasiado grande',[base64.b64encode(b'x'*2097153).decode()],413)]:
 ok('validación '+label,c.api('comprobante',dict(receipt,clave_cliente=str(uuid.uuid4()),imagenes=images),token)[0]==status)
# Replace PNG dimensions while preserving a valid IHDR CRC: reject before decoding pixels.
wide=bytearray(png);wide[16:20]=struct.pack('>I',5000);wide[29:33]=struct.pack('>I',zlib.crc32(wide[12:29])&0xffffffff)
ok('dimensiones excesivas rechazadas',c.api('comprobante',dict(receipt,clave_cliente=str(uuid.uuid4()),imagenes=[base64.b64encode(wide).decode()]),token)[0]==422)
ok('comprobante ajeno rechazado',c.api('comprobante',dict(receipt,clave_cliente=str(uuid.uuid4()),referencia_id='31'),token)[0]==404)
before=len(data(c.api('novedades',token=token))['items']);broken=dict(receipt,clave_cliente=str(uuid.uuid4()),imagenes=[jpg64,png64])
r=c.api('comprobante',broken,token);ok('fallo controlado en segunda imagen devuelve error seguro',r[0]==500 and r[1]['codigo']=='ERROR_INTERNO' and 'sintetico' not in json.dumps(r[1]))
ok('fallo revierte también novedad y primera imagen',len(data(c.api('novedades',token=token))['items'])==before)
ok('reintento tras rollback permite nueva carga',data(c.api('comprobante',dict(broken,imagenes=[jpg64]),token))['estado']=='pendiente')
png_event=data(c.api('comprobante',dict(receipt,clave_cliente=str(uuid.uuid4()),imagenes=[png64]),token));ok('PNG sintético admitido',png_event['estado']=='pendiente')
ok('comprobante sigue circuito de revisión auditada',admin_form(a,'novedades','revisar_novedad',id=photo_event['id'],estado='revisado',nota='Comprobante sintético legible')[0]==200)
ok('revisar no sustituye las fotos',a.get(web_image)[1]==jpeg)
ok('filtro web de comprobantes revisados',photo_id.encode() in a.get('index.php?p=movil_admin&tab=novedades&estado=revisado&tipo=comprobante')[1])
ok('foto administrativa inexistente devuelve 404',a.get('index.php?p=movil_admin&imagen='+'c'*32)[0]==404)

# Existing password reset and permission changes revoke API credentials too.
user_form(a,u1,nombre='Móvil QA A editado',email='movil-a@synthetic.invalid',perfil_id=profile,activo=1)
ok('revocación también protege fotos',c.request(image_route,headers={'Authorization':'Bearer '+token})[0]==401)
ok('cambios de cuenta web invalidan sesión Android',c.api('me',token=token)[0]==401);token=data(c.api('login',payload))['token']
session=token.split('.')[0];ok('revocación manual de sesión',admin_form(a,'sesiones','revocar_sesion',id=session)[0]==200 and c.api('me',token=token)[0]==401);token=data(c.api('login',payload))['token']
ok('bloqueo del dispositivo invalida tokens',admin_form(a,'dispositivos','dispositivo_estado',id=device,estado='bloqueado')[0]==200 and c.api('me',token=token)[0]==401 and c.api('login',payload)[0]==403)
admin_form(a,'dispositivos','dispositivo_estado',id=device,estado='autorizado');token=data(c.api('login',payload))['token']
# APK is real, verified and only delivered to an authenticated web account.
assert webdriver.login('movil-a@synthetic.invalid')[0]==200
page=webdriver.get('index.php?p=android');release=re.search(rb'p=android&amp;descargar=(\d+)',page[1])[1].decode();download=webdriver.get('index.php?p=android&descargar='+release)
ok('APK firmado descargable desde la web',download[0]==200 and download[1].startswith(b'PK') and download[2].get('Content-Type')=='application/vnd.android.package-archive' and hashlib.sha256(download[1]).hexdigest()==download[2].get('X-Checksum-SHA256'))
ok('APK no se descarga sin login',b'Bienvenido' in Client().get('index.php?p=android&descargar='+release)[1])
ok('retirar versión bloquea descarga',admin_form(a,'versiones','version_estado',id=release,publicada='0')[0]==200 and webdriver.get('index.php?p=android&descargar='+release)[0]==422)
admin_form(a,'versiones','version_estado',id=release,publicada='1')
ok('versión mínima sin APK publicado rechazada',admin_form(a,'configuracion','configuracion',habilitado=1,version_minima=json.loads((Path(__file__).parents[1]/'mobile-release/release.json').read_text())['version_codigo']+1,aviso='Prueba')[0]==422)
ok('cliente obsoleto recibe actualización requerida',c.api('login',dict(payload,version_codigo=0))[0]==426)
ok('suspensión global corta acceso',admin_form(a,'configuracion','configuracion',version_minima=1,aviso='Pausa de prueba')[0]==200 and c.api('me',token=token)[0]==503 and c.api('login',payload)[0]==503)
admin_form(a,'configuracion','configuracion',habilitado=1,version_minima=1,aviso='Piloto reactivado')
ok('reactivar exige nueva sesión',c.api('me',token=token)[0]==401);token=data(c.api('login',payload))['token']
ok('logout revoca token',c.api('logout',{},token)[0]==200 and c.api('me',token=token)[0]==401)
# Rate limiting and safe audit output.
for _ in range(5):assert c.api('login',dict(payload2,password='incorrecta'))[0]==401
ok('límite de intentos en API',c.api('login',dict(payload2,password='incorrecta'))[0]==429)
audit=a.get('index.php?p=movil_admin&tab=auditoria')[1];sessions=a.get('index.php?p=movil_admin&tab=sesiones')[1]
ok('auditoría y panel no exponen tokens ni contraseñas',b'novedad_recibida' in audit and PW.encode() not in audit and token.encode() not in audit and token.encode() not in sessions and b'token_hash' not in sessions)
ok('CSRF protege administración móvil',a.post({'csrf':'invalido','action':'mobile_admin','operacion':'configuracion'})[0]==403)
report={'resultado':'aprobado','datos':'exclusivamente sintéticos','comprobaciones':checks}
(Path(__file__).parents[1]/'docs/mobile-acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))

"""Synthetic access-management HTTP acceptance against an isolated database/server."""
import urllib.request,urllib.parse,urllib.error,http.cookiejar,re,json,sys,concurrent.futures
from pathlib import Path
base=sys.argv[1];checks=[]
PW='Prueba-Accesos-2026!';NEW='Clave-Nueva-Sintetica-2026!'
class Client:
 def __init__(self):self.o=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
 def get(self,p='index.php'):
  try:
   with self.o.open(base+p,timeout=20) as r:return r.status,r.read().decode(),r.url
  except urllib.error.HTTPError as r:return r.code,r.read().decode(),r.url
 def post(self,data,p='index.php'):
  try:
   with self.o.open(base+p,urllib.parse.urlencode({(k+'[]' if isinstance(v,list) else k):v for k,v in data.items()},doseq=True).encode(),timeout=20) as r:return r.status,r.read().decode(),r.url
  except urllib.error.HTTPError as r:return r.code,r.read().decode(),r.url
 def login(self,email,pw=PW):
  r=self.get();return self.post({'action':'login','csrf':csrf(r[1]),'email':email,'password':pw})
def csrf(s):return re.search(r'name="csrf" value="([a-f0-9]+)"',s)[1]
def revision(s):return re.search(r'name="revision" value="(\d+)"',s)[1]
def check(name,condition):
 assert condition,name;checks.append(name);print('OK '+name,flush=True)
def form(c,entity,id=0,action='seguridad_guardar',extra=None):
 r=c.get(f'index.php?p={entity}&editar={id}');assert r[0]==200,(entity,id,r[0])
 d={'csrf':csrf(r[1]),'revision':revision(r[1]),'entidad':entity,'id':id,'action':action}
 if extra:d.update(extra)
 return d
def save(c,entity,id=0,**fields):return c.post(form(c,entity,id,extra=fields),f'index.php?p={entity}&editar={id}')
def saved_id(r):return urllib.parse.parse_qs(urllib.parse.urlparse(r[2]).query)['editar'][0]
a=Client();r=a.login('admin@synthetic.invalid');check('administrador migra y conserva acceso',r[0]==200 and 'Usuarios del sistema' in r[1])
alias=Client();check('ingreso por alias de usuario',alias.login('adminqa')[0]==200 and 'Salir' in alias.get()[1])
expired=Client();check('usuario vencido no ingresa por alias ni correo','incorrectos' in expired.login('vencidoqa')[1] and 'incorrectos' in expired.login('vencido@synthetic.invalid')[1])
op=Client();op.login('operacion@synthetic.invalid')
for entity in ['usuarios','grupos','perfiles','accesos_auditoria']:
 check('operación sin GET '+entity,op.get('index.php?p='+entity)[0]==403)
check('operación sin POST de accesos',op.post({'csrf':csrf(op.get()[1]),'action':'seguridad_guardar','entidad':'usuarios','id':0})[0]==403)
check('CSRF obligatorio en ABM',a.post({'csrf':'incorrecto','action':'seguridad_guardar','entidad':'usuarios','id':0})[0]==403)
# Immutable built-in profile and last-administrator guard.
forged=form(a,'usuarios',1,extra={'nombre':'Cambio no permitido','activo':1});forged['entidad']='perfiles';r=a.post(forged);check('perfil del sistema protegido',r[0]==422)
r=save(a,'usuarios',1,nombre='Admin sintético',email='admin@synthetic.invalid',perfil_id=2,activo=1)
check('último administrador no puede perder permisos',r[0]==422 and 'al menos un administrador' in r[1])
r=a.post(form(a,'usuarios',1,'seguridad_estado',{'activo':'0'}));check('no permite baja de la propia cuenta',r[0]==422)
# ABM profile and group, with explicit independent permissions.
r=save(a,'perfiles',nombre='Consulta QA',descripcion='Sólo lectura sintética',permisos=['consultar'],activo=1);check('alta de perfil',r[0]==200);read=saved_id(r)
r=save(a,'perfiles',nombre='Exportación QA',descripcion='Lectura y XLSX',permisos=['consultar','exportar'],activo=1);export=saved_id(r)
r=save(a,'perfiles',nombre='Importación QA',descripcion='Sin gestión de accesos',permisos=['importar'],activo=1);importer=saved_id(r)
r=save(a,'perfiles',nombre='Accesos QA',descripcion='Administrador de accesos sin datos históricos',permisos=['seguridad'],activo=1);manager=saved_id(r)
r=save(a,'grupos',nombre='Administración heredada QA',descripcion='Validación de último administrador por grupo',perfiles=[manager],usuarios=[1],activo=1);rescue=saved_id(r)
r=save(a,'usuarios',1,nombre='Admin sintético',email='admin@synthetic.invalid',perfil_id=read,grupos=[rescue],activo=1);check('administración puede heredarse de grupo activo',r[0]==200)
r=a.post(form(a,'grupos',rescue,'seguridad_estado',{'activo':'0'}));check('último administrador protegido al desactivar grupo',r[0]==422 and 'al menos un administrador' in r[1])
r=a.post(form(a,'perfiles',manager,'seguridad_estado',{'activo':'0'}));check('último administrador protegido al desactivar perfil',r[0]==422 and 'al menos un administrador' in r[1])
r=save(a,'usuarios',1,nombre='Admin sintético',email='admin@synthetic.invalid',perfil_id=1,activo=1);check('restaura perfil administrativo directo',r[0]==200)
r=save(a,'grupos',nombre='Equipo QA',descripcion='Equipo sintético',perfiles=[export],activo=1);check('alta de grupo y perfiles asignados',r[0]==200);group=saved_id(r)
r=save(a,'usuarios',nombre='Usuario QA',email='qa-user@synthetic.invalid',perfil_id=read,grupos=[group],activo=1,password=PW,password_confirm=PW);check('alta de usuario con perfil y grupo',r[0]==200);uid=saved_id(r)
u=Client();r=u.login('qa-user@synthetic.invalid');check('grupos aportan permisos efectivos',r[0]==200 and 'Salir' in r[1])
check('permiso de grupo permite XLSX',u.get('index.php?p=CLIENTES&xlsx=1')[0]==200)
r=save(a,'usuarios',uid,nombre='Usuario QA editado',email='qa-user@synthetic.invalid',perfil_id=read,grupos=[group],activo=1);check('modificación de usuario',r[0]==200)
check('modificación revoca sesión previa', 'Bienvenido' in u.get()[1]);u.login('qa-user@synthetic.invalid')
r=a.post(form(a,'grupos',group,'seguridad_estado',{'activo':'0'}));check('baja lógica del grupo',r[0]==200)
check('baja de grupo revoca sesiones', 'Bienvenido' in u.get()[1]);u.login('qa-user@synthetic.invalid')
check('baja de grupo retira permiso exportación',u.get('index.php?p=CLIENTES&xlsx=1')[0]==403)
check('interfaz oculta exportación sin permiso','Exportar XLSX' not in u.get('index.php?p=CLIENTES')[1])
r=a.post(form(a,'grupos',group,'seguridad_estado',{'activo':'1'}));check('reactivación de grupo',r[0]==200);u.login('qa-user@synthetic.invalid')
check('grupo reactivado restaura permisos',u.get('index.php?p=CLIENTES&xlsx=1')[0]==200)
r=save(a,'perfiles',export,nombre='Exportación QA',descripcion='Permisos actualizados',permisos=['consultar'],activo=1);check('edición de permisos revoca sesiones',r[0]==200 and 'Bienvenido' in u.get()[1]);u.login('qa-user@synthetic.invalid');check('permisos editados se aplican en servidor',u.get('index.php?p=CLIENTES&xlsx=1')[0]==403)
save(a,'perfiles',export,nombre='Exportación QA',descripcion='Restaurado',permisos=['consultar','exportar'],activo=1);u.login('qa-user@synthetic.invalid')
r=a.post(form(a,'perfiles',export,'seguridad_estado',{'activo':'0'}));check('baja de perfil revoca permisos heredados',r[0]==200 and 'Bienvenido' in u.get()[1]);u.login('qa-user@synthetic.invalid');check('perfil inactivo no otorga permisos',u.get('index.php?p=CLIENTES&xlsx=1')[0]==403)
a.post(form(a,'perfiles',export,'seguridad_estado',{'activo':'1'}))
# Membership editing from the group and optimistic concurrency.
stale=form(a,'grupos',group,extra={'nombre':'Equipo QA','descripcion':'Cambio obsoleto','perfiles':[export],'usuarios':[uid],'activo':1})
r=save(a,'grupos',group,nombre='Equipo QA actualizado',descripcion='Cambio vigente',perfiles=[export],usuarios=[uid],activo=1);check('edición de miembros desde grupo',r[0]==200)
r=a.post(stale);check('edición obsoleta no pisa cambios concurrentes',r[0]==422 and 'mientras editabas' in r[1])
r=save(a,'usuarios',nombre='Duplicado',email='qa-user@synthetic.invalid',perfil_id=read,activo=1,password=PW,password_confirm=PW);check('correo único sin filtrar error SQL',r[0]==422 and 'ya está registrado' in r[1] and 'SQLSTATE' not in r[1])
r=save(a,'usuarios',nombre='Inválido',email='invalido',perfil_id=read,activo=1,password=PW,password_confirm=PW);check('validación de correo',r[0]==422)
r=save(a,'usuarios',nombre='Débil',email='debil@synthetic.invalid',perfil_id=read,activo=1,password='corta',password_confirm='corta');check('contraseña mínima aplicada en servidor',r[0]==422)
r=save(a,'perfiles',nombre='Permiso falso',activo=1,permisos=['superuser']);check('rechazo de permisos desconocidos',r[0]==422)
# Administrative reset and required self-service password change.
u.login('qa-user@synthetic.invalid');r=a.post(form(a,'usuarios',uid,'seguridad_password',{'password':NEW,'password_confirm':NEW,'requiere_cambio':1}));check('restablecimiento de contraseña',r[0]==200)
check('restablecimiento cierra sesiones', 'Bienvenido' in u.get()[1]);r=u.login('qa-user@synthetic.invalid',PW);check('contraseña anterior rechazada','incorrectos' in r[1])
r=u.login('qa-user@synthetic.invalid',NEW);check('cambio obligatorio al ingresar','Cambiar mi contraseña' in r[1])
check('cambio obligatorio bloquea consultas','Cambiar mi contraseña' in u.get('index.php?p=CLIENTES')[1])
r=u.post({'csrf':csrf(r[1]),'action':'mi_password','actual':NEW,'password':PW,'password_confirm':PW},'index.php?p=mi_clave');check('usuario cambia su propia contraseña','Bienvenido' in r[1])
r=u.login('qa-user@synthetic.invalid');check('nueva contraseña habilita acceso normal',r[0]==200 and 'Cambiar mi contraseña' not in r[1])
r=a.post(form(a,'usuarios',uid,'seguridad_estado',{'activo':'0'}));check('baja de usuario cierra sesión',r[0]==200 and 'Bienvenido' in u.get()[1]);r=u.login('qa-user@synthetic.invalid');check('usuario inactivo no ingresa','incorrectos' in r[1])
a.post(form(a,'usuarios',uid,'seguridad_estado',{'activo':'1'}));check('reactivación conserva contraseña',u.login('qa-user@synthetic.invalid')[0]==200 and 'Salir' in u.get()[1])
# A profile with import privileges has no implicit security access or consultation.
r=save(a,'usuarios',nombre='Importador QA',email='importador@synthetic.invalid',perfil_id=importer,activo=1,password=PW,password_confirm=PW);i=Client();rr=i.login('importador@synthetic.invalid');check('perfil importador entra a su módulo',rr[0]==200 and 'Recibir un respaldo' in rr[1]);check('importar no concede administración de usuarios',i.get('index.php?p=usuarios')[0]==403);check('importar no concede consultas',i.get('index.php?p=CLIENTES')[0]==403)
# Access-only manager can manage access but not the historical payload or import module.
r=save(a,'usuarios',nombre='Gestor QA',email='gestor@synthetic.invalid',perfil_id=manager,activo=1,password=PW,password_confirm=PW);m=Client();rr=m.login('gestor@synthetic.invalid');check('gestor de accesos sin consulta histórica',rr[0]==200 and 'Usuarios del sistema' in rr[1] and m.get('index.php?p=CLIENTES')[0]==403 and m.get('index.php?p=importacion')[0]==403)
second=Client();second.login('admin@synthetic.invalid')
d1=form(a,'perfiles',extra={'nombre':'Concurrente A','descripcion':'Prueba concurrente','permisos':['consultar'],'activo':1});d2=form(second,'perfiles',extra={'nombre':'Concurrente B','descripcion':'Prueba concurrente','permisos':['consultar'],'activo':1})
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda item:item[0].post(item[1]),[(a,d1),(second,d2)]))
check('concurrencia serializa cambios y rechaza revisión obsoleta',sorted(r[0] for r in results)==[200,422])
# Self-service profile and persistent per-user color themes.
def own_form(c,name,email,theme,**extra):
 rr=c.get('index.php?p=mi_perfil');assert rr[0]==200
 return dict({'csrf':csrf(rr[1]),'revision':revision(rr[1]),'action':'mi_perfil_guardar','nombre':name,'email':email,'tema':theme},**extra)
r=op.get('index.php?p=mi_perfil');check('operación edita su perfil sin permiso administrativo',r[0]==200 and 'Mis datos y apariencia' in r[1] and 'name="tema" value="claro"' in r[1] and 'name="tema" value="oscuro"' in r[1])
check('Gema inicial en usuarios existentes','data-theme="gema"' in r[1])
r=op.post(own_form(op,'Operador sintético','operacion@synthetic.invalid','oscuro'));check('guarda tema oscuro en cuenta propia',r[0]==200 and 'data-theme="oscuro"' in r[1])
check('tema acompaña navegación','data-theme="oscuro"' in op.get('index.php?p=CLIENTES')[1])
check('tema de otro usuario permanece independiente','data-theme="gema"' in a.get('index.php?p=mi_perfil')[1])
r=op.get();op.post({'csrf':csrf(r[1]),'action':'logout'});r=op.login('operacion@synthetic.invalid');check('tema persiste al cerrar sesión e ingresar','data-theme="oscuro"' in r[1])
r=op.post(own_form(op,'Operador perfil Ñandú','operacion@synthetic.invalid','oscuro'));check('nombre propio se actualiza y conserva acentos',r[0]==200 and 'Operador perfil Ñandú' in r[1])
r=op.post(own_form(op,'Intruso','operacion@synthetic.invalid','oscuro',id=1,rol='administracion'));check('perfil propio no admite ID ni elevación de rol',r[0]==422 and op.get('index.php?p=usuarios')[0]==403)
r=op.post(own_form(op,'Operador perfil Ñandú','operacion@synthetic.invalid','inexistente'));check('tema desconocido rechazado sin alterar preferencia',r[0]==422 and 'data-theme="oscuro"' in op.get('index.php?p=mi_perfil')[1])
d=own_form(op,'Operador perfil Ñandú','operacion@synthetic.invalid','claro');d['csrf']='incorrecto';check('CSRF protege edición propia',op.post(d)[0]==403)
r=op.post(own_form(op,'Operador perfil Ñandú','nuevo@synthetic.invalid','oscuro'));check('correo propio exige contraseña actual',r[0]==422)
r=op.post(own_form(op,'Operador perfil Ñandú','admin@synthetic.invalid','oscuro',actual=PW));check('correo propio respeta unicidad',r[0]==422 and 'ya está registrado' in r[1])
other=Client();other.login('operacion@synthetic.invalid')
r=op.post(own_form(op,'Operador perfil Ñandú','operador-nuevo@synthetic.invalid','oscuro',actual=PW));check('cambio de correo verificado mantiene sesión actual',r[0]==200 and 'operador-nuevo@synthetic.invalid' in r[1])
check('cambio de identidad cierra otras sesiones','Bienvenido' in other.get()[1])
old=Client();check('correo anterior deja de autenticar','incorrectos' in old.login('operacion@synthetic.invalid')[1]);check('correo nuevo autentica y conserva tema','data-theme="oscuro"' in other.login('operador-nuevo@synthetic.invalid')[1])
stale=own_form(op,'Nombre obsoleto','operador-nuevo@synthetic.invalid','claro')
save(a,'perfiles',nombre='Revisión de perfil propio',descripcion='Prueba de revisión',permisos=['consultar'],activo=1)
r=op.post(stale);check('perfil propio evita sobrescrituras obsoletas',r[0]==422 and 'Nombre obsoleto' not in r[1])
r=op.post(own_form(op,'Operador perfil Ñandú','operador-nuevo@synthetic.invalid','claro'));check('permite volver al tema claro',r[0]==200 and 'data-theme="claro"' in r[1])
check('apariencia se actualiza en otras sesiones sin cerrarlas','data-theme="claro"' in other.get('index.php?p=mi_perfil')[1])
r=op.post(own_form(op,'Operador perfil Ñandú','operador-nuevo@synthetic.invalid','gema'));check('guarda tercer tema Gema',r[0]==200 and 'data-theme="gema"' in r[1] and 'name="tema" value="gema" checked' in r[1])
check('Gema acompaña tablas y conserva menú','data-theme="gema"' in op.get('index.php?p=CLIENTES')[1] and 'name="fraga-menu"' in op.get()[1])
check('Gema no cambia apariencia de otra cuenta','data-theme="gema"' in a.get()[1])
check('logo compartido presente en Gema','class="brand-logo"' in r[1] and 'index.php?p=logo' in r[1])
op.post({'csrf':csrf(op.get()[1]),'action':'logout'});r=op.login('operador-nuevo@synthetic.invalid');check('Gema persiste al volver a ingresar','data-theme="gema"' in r[1])
check('logo compartido presente en tema inicial','class="brand-logo"' in a.get()[1])
r=op.post(own_form(op,'Operador perfil Ñandú','operador-nuevo@synthetic.invalid','oscuro'));check('permite regresar de Gema a Oscuro',r[0]==200 and 'data-theme="oscuro"' in r[1] and 'class="brand-logo"' in r[1])
r=a.get('index.php?p=accesos_auditoria');check('auditoría registra operaciones sin contraseñas',r[0]==200 and 'cambio_password' in r[1] and PW not in r[1] and NEW not in r[1] and 'password_hash' not in r[1])
print(json.dumps({'resultado':'aprobado','comprobaciones':checks},ensure_ascii=False))

import test from 'node:test';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
const valid={nombre:'QA',email:'qa@example.com',telefono:'1100000000',servicio:'storage',espacio:'10 m³',plazo:'30 días',consentimiento:'aceptado'};
test('servidor HTTP: páginas, SEO, redirecciones, errores y cotización segura',async t=>{
 const proc=spawn(process.execPath,['server.mjs'],{cwd:new URL('../',import.meta.url),env:{...process.env,PORT:'0',HOST:'127.0.0.1',QUOTE_WEBHOOK_URL:'',QUOTE_WEBHOOK_TOKEN:'',PUBLIC_ORIGIN:''},stdio:['ignore','pipe','pipe']});
 t.after(()=>proc.kill());
 const base=await new Promise((resolve,reject)=>{let output='';const timer=setTimeout(()=>reject(new Error('Servidor no inició')),5000);proc.stdout.on('data',b=>{output+=b;const match=output.match(/http:\/\/127\.0\.0\.1:\d+/);if(match){clearTimeout(timer);resolve(match[0]);}});proc.on('error',e=>{clearTimeout(timer);reject(e);});proc.once('exit',code=>{if(code){clearTimeout(timer);reject(new Error(`Servidor cerró con ${code}`));}});});
 await t.test('inicio y todas las páginas responden HTML',async()=>{for(const path of ['/','/nosotros/','/flota/','/storage/','/galeria/','/contacto/','/cine-tv-publicidad/','/logistica-distribucion/']){const r=await fetch(base+path);assert.equal(r.status,200,path);assert.match(r.headers.get('content-type'),/text\/html/);assert.ok((await r.text()).includes('<h1>'));}});
 await t.test('rutas heredadas redirigen con 301',async()=>{for(const [old,target]of [['/sample-page/','/nosotros/'],['/vehiculos/','/flota/'],['/nuestras-imagenes/','/galeria/']]){const r=await fetch(base+old,{redirect:'manual'});assert.equal(r.status,301);assert.equal(r.headers.get('location'),target);}});
 await t.test('404, dotfiles y métodos no permitidos',async()=>{assert.equal((await fetch(base+'/no-existe')).status,404);assert.equal((await fetch(base+'/.env')).status,404);assert.equal((await fetch(base+'/',{method:'POST'})).status,405);assert.equal((await fetch(base+'/api/cotizaciones')).status,405);});
 await t.test('SEO, config y cabeceras de seguridad',async()=>{for(const p of ['/sitemap.xml','/robots.txt','/site-config.json','/assets/hero-640.webp'])assert.equal((await fetch(base+p)).status,200);const r=await fetch(base);assert.ok(r.headers.get('content-security-policy'));assert.equal(r.headers.get('x-content-type-options'),'nosniff');});
 const post=(body,origin=base)=>fetch(base+'/api/cotizaciones',{method:'POST',headers:{'Content-Type':'application/json',Origin:origin},body:JSON.stringify(body)});
 await t.test('rechaza origen ajeno y consulta incompleta',async()=>{assert.equal((await post(valid,'https://otro.example')).status,403);assert.equal((await post({...valid,plazo:''})).status,422);});
 await t.test('sin webhook devuelve 503 y nunca confirma envío',async()=>{const r=await post(valid);assert.equal(r.status,503);assert.equal((await r.json()).ok,undefined);});
 await t.test('limita spam de consultas',async()=>{let status;for(let i=0;i<9;i++)status=(await post(valid)).status;assert.equal(status,429);});
 proc.kill();await once(proc,'exit');
});

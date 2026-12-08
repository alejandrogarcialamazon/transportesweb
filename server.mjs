import http from 'node:http';
import {readFile,stat} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {redirects} from './src/content.mjs';
import {validateQuote} from './src/quote.mjs';
const root=fileURLToPath(new URL('./dist/',import.meta.url));
const port=Number(process.env.PORT||4173);const host=process.env.HOST||'127.0.0.1';
const mime={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8','.json':'application/json; charset=utf-8','.webp':'image/webp','.xml':'application/xml; charset=utf-8','.txt':'text/plain; charset=utf-8'};
const limits=new Map();
const windowMs=60_000;
function rateLimit(ip){const now=Date.now();for(const [key,value]of limits)if(now-value.at>windowMs)limits.delete(key);let item=limits.get(ip);if(!item){if(limits.size>=10000)return false;item={at:now,count:0};limits.set(ip,item);}return ++item.count<=8;}
function json(res,status,data){res.writeHead(status,{'Content-Type':mime['.json'],'Cache-Control':'no-store'});res.end(JSON.stringify(data));}
const server=http.createServer(async(req,res)=>{
 res.setHeader('X-Content-Type-Options','nosniff');res.setHeader('Referrer-Policy','strict-origin-when-cross-origin');res.setHeader('X-Frame-Options','DENY');res.setHeader('Permissions-Policy','camera=(), microphone=(), geolocation=()');
 res.setHeader('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'");
 try{
  const url=new URL(req.url,'http://localhost');let pathname;
  try{pathname=decodeURIComponent(url.pathname);}catch{json(res,400,{error:'Ruta inválida'});return;}
  if(pathname==='/api/cotizaciones'){
   if(req.method!=='POST'){res.setHeader('Allow','POST');json(res,405,{error:'Método no permitido'});return;}
   const origin=req.headers.origin;
   const allowedOrigin=process.env.PUBLIC_ORIGIN||`http://${req.headers.host}`;
   if(!origin||origin!==allowedOrigin){json(res,403,{error:'Origen no permitido'});return;}
   if(!rateLimit(req.socket.remoteAddress)){json(res,429,{error:'Demasiadas consultas; intentá más tarde'});return;}
   if(!/^application\/json(?:;|$)/i.test(req.headers['content-type']||'')){json(res,415,{error:'Se requiere JSON'});return;}
   let size=0,parts=[];
   for await(const chunk of req){size+=chunk.length;if(size>16_384){json(res,413,{error:'Consulta demasiado extensa'});return;}parts.push(chunk);}
   let payload;try{payload=JSON.parse(Buffer.concat(parts).toString());}catch{json(res,400,{error:'JSON inválido'});return;}
   const checked=validateQuote(payload);if(!checked.ok){json(res,422,{error:checked.error});return;}
   if(!process.env.QUOTE_WEBHOOK_URL){json(res,503,{error:'Envío automático no configurado. Utilizá WhatsApp o correo.'});return;}
   const destination=new URL(process.env.QUOTE_WEBHOOK_URL);if(destination.protocol!=='https:'){json(res,503,{error:'Canal comercial no configurado correctamente'});return;}
   try{const response=await fetch(destination,{method:'POST',redirect:'error',headers:{'Content-Type':'application/json',...(process.env.QUOTE_WEBHOOK_TOKEN?{Authorization:`Bearer ${process.env.QUOTE_WEBHOOK_TOKEN}`}:{})},body:JSON.stringify({source:'transportes-fraga-web',...checked.data}),signal:AbortSignal.timeout(10000)});if(!response.ok)throw new Error('delivery');json(res,200,{ok:true});}catch{json(res,502,{error:'No se pudo confirmar la entrega al canal comercial'});}return;
  }
  if(req.method!=='GET'&&req.method!=='HEAD'){res.setHeader('Allow','GET, HEAD');json(res,405,{error:'Método no permitido'});return;}
  if(redirects[pathname]||redirects[pathname+'/']){const destination=redirects[pathname]||redirects[pathname+'/'];res.writeHead(301,{Location:destination+url.search});res.end();return;}
  if(pathname.split('/').some(part=>part.startsWith('.'))||pathname.includes('\\')||pathname.includes('\0')){json(res,404,{error:'No encontrado'});return;}
  const file=path.resolve(root,'.'+pathname);if(file!==path.resolve(root)&&!file.startsWith(root)){json(res,404,{error:'No encontrado'});return;}
  let target=file;let status=200;
  try{if((await stat(target)).isDirectory()){if(!pathname.endsWith('/')){res.writeHead(301,{Location:pathname+'/'+url.search});res.end();return;}target=path.join(target,'index.html');}await stat(target);}catch{target=path.join(root,'404.html');status=404;}
  if(pathname==='/site-config.json'){
   const config=JSON.parse(await readFile(path.join(root,'site-config.json'),'utf8'));if(process.env.QUOTE_WEBHOOK_URL)config.quoteEndpoint='/api/cotizaciones';
   const body=JSON.stringify(config);res.writeHead(200,{'Content-Type':mime['.json'],'Cache-Control':'no-store'});res.end(req.method==='HEAD'?undefined:body);return;
  }
  const data=await readFile(target);res.writeHead(status,{'Content-Type':mime[path.extname(target)]||'application/octet-stream','Cache-Control':target.endsWith('.webp')?'public, max-age=2592000':'no-cache'});res.end(req.method==='HEAD'?undefined:data);
 }catch{if(!res.headersSent)json(res,500,{error:'No se pudo procesar la solicitud'});else res.end();}
});
server.requestTimeout=20000;server.headersTimeout=10000;
server.listen(port,host,()=>console.log(`Transportes Fraga · http://${host}:${server.address().port}`));

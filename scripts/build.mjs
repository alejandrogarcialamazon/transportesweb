import {mkdir,rm,cp,writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {company as c,redirects} from '../src/content.mjs';
import {pages,document,eyebrow,btn} from '../src/templates.mjs';
const root=fileURLToPath(new URL('../',import.meta.url));
const out=root+'dist';
await rm(out,{recursive:true,force:true});await mkdir(out,{recursive:true});await cp(root+'public',out,{recursive:true});
for (const [path,title,description,render] of pages){await mkdir(out+path,{recursive:true});await writeFile(out+path+'index.html',document(path,title,description,render()));}
await writeFile(out+'/404.html',document('/404.html','Página no encontrada','La página solicitada no existe.',`<section class="section container not-found">${eyebrow('ERROR 404')}<h1>Esta ruta no existe.<br> Encontremos la tuya.</h1><p>Podés volver al inicio o consultar por tu operación.</p>${btn('Volver al inicio','/')}</section>`,true));
for(const [old,target] of Object.entries(redirects)){const file=old.endsWith('/')?old+'index.html':old;await mkdir(out+file.slice(0,file.lastIndexOf('/')),{recursive:true});await writeFile(out+file,`<!doctype html><html lang="es-AR"><head><meta charset="utf-8"><title>Transportes Fraga</title><link rel="canonical" href="${c.domain}${target}"><meta http-equiv="refresh" content="0;url=${target}"></head><body><a href="${target}">Continuar a Transportes Fraga</a></body></html>`);}
await writeFile(out+'/sitemap.xml',`<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${pages.map(([p])=>`<url><loc>${c.domain}${p}</loc></url>`).join('')}</urlset>`);
await writeFile(out+'/robots.txt',`User-agent: *\nAllow: /\nSitemap: ${c.domain}/sitemap.xml\n`);
await writeFile(out+'/_redirects',Object.entries(redirects).map(([a,b])=>`${a} ${b} 301`).join('\n')+'\n');
await writeFile(out+'/.htaccess',`Options -Indexes\nDirectoryIndex index.html\nErrorDocument 404 /404.html\nRewriteEngine On\n${Object.entries(redirects).map(([a,b])=>`RewriteRule ^${(a.endsWith('/')?a.slice(1,-1).replaceAll('.','\\.')+'/?':a.slice(1).replaceAll('.','\\.'))}$ ${b} [R=301,L]`).join('\n')}\n<IfModule mod_headers.c>\nHeader always set X-Content-Type-Options "nosniff"\nHeader always set Referrer-Policy "strict-origin-when-cross-origin"\n</IfModule>\n<IfModule mod_expires.c>\nExpiresActive On\nExpiresByType image/webp "access plus 30 days"\nExpiresByType text/css "access plus 1 hour"\nExpiresByType application/javascript "access plus 1 hour"\n</IfModule>\n`);
await writeFile(out+'/site-config.json',JSON.stringify({email:c.email,whatsapp:c.whatsapp,quoteEndpoint:process.env.QUOTE_ENDPOINT||''}));
console.log(`Build completo: ${pages.length} páginas + 404, ${Object.keys(redirects).length} rutas heredadas. Salida: ${out}`);

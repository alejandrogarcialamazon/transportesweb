import {readFile,stat} from 'node:fs/promises';
import {pages} from '../src/templates.mjs';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('../dist/',import.meta.url));
let checked=0;
for(const [route]of pages){
 const html=await readFile(root+route+'index.html','utf8');
 const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);
 if(new Set(ids).size!==ids.length)throw new Error(`IDs duplicados: ${route}`);
 if((html.match(/<h1[ >]/g)||[]).length!==1)throw new Error(`H1 inválido: ${route}`);
 for(const match of html.matchAll(/(?:href|src)="(\/[^"?#]*)(?:[?#][^"]*)?"/g)){
  let target=match[1];if(target.endsWith('/'))target+='index.html';
  await stat(root+target).catch(()=>{throw new Error(`Enlace roto ${route}: ${target}`);});checked++;
 }
 for(const img of html.matchAll(/<img\b[^>]*>/g))if(!/\balt="[^"]*"/.test(img[0]))throw new Error(`Imagen sin alt: ${route}`);
 const json=html.match(/<script type="application\/ld\+json">(.*?)<\/script>/s)?.[1];JSON.parse(json);
}
console.log(`Verificación completa: ${pages.length} páginas, ${checked} enlaces/activos locales, H1, IDs, alt y JSON-LD.`);

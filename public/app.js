'use strict';
const menuButton = document.querySelector('.menu-toggle');
const nav = document.querySelector('#main-nav');
function closeMenu(){menuButton?.setAttribute('aria-expanded','false');nav?.classList.remove('open');}
menuButton?.addEventListener('click',()=>{const open=menuButton.getAttribute('aria-expanded')!=='true';menuButton.setAttribute('aria-expanded',String(open));nav.classList.toggle('open',open);});
nav?.addEventListener('click',event=>{if(event.target.closest('a'))closeMenu();});
document.addEventListener('keydown',event=>{if(event.key==='Escape'&&nav?.classList.contains('open')){closeMenu();menuButton.focus();}});
matchMedia('(min-width:951px)').addEventListener('change',closeMenu);
for(const bar of document.querySelectorAll('[data-filters]')){
 const type=bar.dataset.filters;const selector=type==='fleet'?'.fleet-card':'.gallery-grid figure';
 const items=[...bar.parentElement.querySelectorAll(selector)];
 bar.addEventListener('click',event=>{const button=event.target.closest('[data-filter]');if(!button)return;
  bar.querySelectorAll('button').forEach(b=>{const active=b===button;b.classList.toggle('active',active);b.setAttribute('aria-pressed',String(active));});
  items.forEach(item=>{item.hidden=button.dataset.filter!=='all'&&item.dataset.category!==button.dataset.filter;});
  bar.parentElement.querySelector('[data-filter-status]').textContent=`${items.filter(i=>!i.hidden).length} ${type==='fleet'?'unidades':'imágenes'} disponibles en esta categoría.`;
 });
}
const dialog=document.querySelector('#lightbox');
if(dialog&&typeof dialog.showModal==='function'){
 let links=[],index=0,opener;
 const picture=dialog.querySelector('img');const caption=dialog.querySelector('figcaption');
 function display(){const link=links[index];picture.src=link.href;picture.alt=link.dataset.alt;caption.textContent=`${link.dataset.caption} · ${index+1} de ${links.length}`;}
 function move(offset){index=(index+offset+links.length)%links.length;display();}
 document.querySelectorAll('.gallery-open').forEach(link=>link.addEventListener('click',event=>{event.preventDefault();links=[...document.querySelectorAll('.gallery-open')].filter(a=>!a.closest('figure').hidden);index=links.indexOf(link);opener=link;display();dialog.showModal();dialog.querySelector('.lightbox-close').focus();}));
 dialog.querySelector('.lightbox-close').addEventListener('click',()=>dialog.close());
 dialog.querySelector('.lightbox-prev').addEventListener('click',()=>move(-1));
 dialog.querySelector('.lightbox-next').addEventListener('click',()=>move(1));
 dialog.addEventListener('keydown',event=>{if(event.key==='ArrowLeft'){event.preventDefault();move(-1);}if(event.key==='ArrowRight'){event.preventDefault();move(1);}});
 dialog.addEventListener('click',event=>{if(event.target===dialog){const r=dialog.getBoundingClientRect();if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)dialog.close();}});
 dialog.addEventListener('close',()=>opener?.focus());
}
const form=document.querySelector('#quote-form');
if(form){
 const select=form.elements.servicio;const result=document.querySelector('#form-result');const submit=form.querySelector('[type=submit]');
 const configPromise=fetch('/site-config.json').then(r=>{if(!r.ok)throw new Error('config');return r.json();}).catch(()=>null);
 const params=new URLSearchParams(location.search);
 if([...select.options].some(o=>o.value===params.get('servicio')))select.value=params.get('servicio');
 const unit=params.get('unidad');if(unit&&[...form.elements.unidad.options].some(o=>o.value===unit))form.elements.unidad.value=unit;
 function setFields(){form.querySelectorAll('[data-services]').forEach(fieldset=>{const active=fieldset.dataset.services.split(' ').includes(select.value);fieldset.hidden=!active;fieldset.disabled=!active;});result.hidden=true;}
 setFields();select.addEventListener('change',setFields);
 const labels={servicio:'Servicio',nombre:'Nombre',empresa:'Empresa / productora',email:'Correo',telefono:'Teléfono',origen:'Origen',destino:'Destino',carga:'Peso y volumen',turno:'Turno',espacio:'Espacio requerido',plazo:'Plazo de guardado',equipos:'Equipos',llamado:'Fecha y hora',unidad:'Unidad',plataforma:'Plataforma hidráulica',generador:'Gancho para generador',mensaje:'Detalles'};
 const element=(tag,text,cls)=>{const node=document.createElement(tag);if(text)node.textContent=text;if(cls)node.className=cls;return node;};
 form.addEventListener('submit',async event=>{event.preventDefault();if(!form.reportValidity())return;
  if(form.elements.website.value)return;
  submit.disabled=true;
  try{
   const config=await configPromise;
   result.replaceChildren();result.classList.remove('error');
   if(!config){result.append(element('h3','No pudimos preparar la consulta'),element('p','Contactanos directamente por los canales de esta página. Tus datos no fueron enviados.'));result.classList.add('error');return;}
   const data=Object.fromEntries(new FormData(form));
   const serviceLabel=select.selectedOptions[0].textContent;
   const message='Hola, Transportes Fraga. Quiero solicitar una cotización.\n\n'+Object.entries(data).filter(([k,v])=>labels[k]&&v).map(([k,v])=>`${labels[k]}: ${k==='servicio'?serviceLabel:k==='unidad'?(form.elements.unidad.selectedOptions[0]?.textContent||v):v}`).join('\n');
   result.append(element('h3','Tu consulta está lista para revisar'),element('p','Elegí un canal para enviarla. Todavía no enviamos tus datos.'));
   const previewLabel=element('label','Mensaje preparado');const preview=element('textarea');preview.readOnly=true;preview.value=message;preview.rows=7;previewLabel.append(preview);result.append(previewLabel);
   const actions=element('div',null,'result-actions');
   const whats=element('a','Enviar por WhatsApp','button primary');whats.href=`https://wa.me/${config.whatsapp}?text=${encodeURIComponent(message)}`;whats.target='_blank';whats.rel='noopener noreferrer';
   const email=element('a','Abrir en mi correo','button subtle');email.href=`mailto:${config.email}?subject=${encodeURIComponent('Cotización · '+serviceLabel)}&body=${encodeURIComponent(message)}`;
   actions.append(whats,email);result.append(actions);
   const copy=element('button','Copiar mensaje','button subtle');copy.type='button';copy.addEventListener('click',async()=>{try{await navigator.clipboard.writeText(message);copy.textContent='Mensaje copiado';}catch{preview.focus();preview.select();copy.textContent='Seleccionado: copiá el texto';}});result.append(copy);
   if(config.quoteEndpoint){const send=element('button','Enviar consulta directamente','button dark-button');send.type='button';actions.append(send);const status=element('p');status.setAttribute('role','status');result.append(status);
    send.addEventListener('click',async()=>{send.disabled=true;status.textContent='Enviando…';try{const response=await fetch(config.quoteEndpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),signal:AbortSignal.timeout(15000)});if(!response.ok)throw new Error('send');const body=await response.json();if(body.ok!==true)throw new Error('send');status.textContent='Consulta entregada al canal comercial. Te contactaremos para coordinar; esto no confirma una reserva.';send.textContent='Consulta enviada';}catch{status.textContent='No pudimos confirmar la entrega. Podés reenviar o usar WhatsApp o correo.';send.disabled=false;}});
   }
  }finally{submit.disabled=false;result.hidden=false;result.focus();}
 });
}

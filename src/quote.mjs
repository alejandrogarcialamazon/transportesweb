const common=['nombre','email','telefono'];
const serviceFields={logistica:['origen','destino','carga'],storage:['espacio','plazo'],audiovisual:['origen','destino','equipos','llamado'],urgencia:['origen','destino','equipos','llamado']};
const allowed=['servicio',...common,'empresa','origen','destino','carga','turno','espacio','plazo','equipos','llamado','unidad','plataforma','generador','mensaje','consentimiento'];
export function validateQuote(input){
 const invalid=error=>({ok:false,error});
 if(!input||typeof input!=='object'||Array.isArray(input))return invalid('Consulta inválida');
 if(input.website)return invalid('Consulta inválida');
 const data={};for(const key of allowed){if(input[key]!==undefined){if(typeof input[key]!=='string')return invalid('Formato de campo inválido');data[key]=input[key].trim();if(data[key].length>(key==='mensaje'?3000:key==='email'?254:150))return invalid('Un campo excede el límite permitido');}}
 if(!Object.hasOwn(serviceFields,data.servicio))return invalid('Servicio inválido');
 if(data.consentimiento!=='aceptado')return invalid('Se requiere consentimiento');
 if([...common,...serviceFields[data.servicio]].some(k=>!data[k]))return invalid('Completá los campos obligatorios del servicio');
 if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email))return invalid('Correo inválido');
 if(data.telefono.replace(/\D/g,'').length<7)return invalid('Teléfono inválido');
 if(data.llamado&&!Number.isFinite(Date.parse(data.llamado)))return invalid('Fecha de llamado inválida');
 const active=new Set(['servicio',...common,'empresa','mensaje','consentimiento',...serviceFields[data.servicio],...(data.servicio==='logistica'?['turno']:[]),...(['audiovisual','urgencia'].includes(data.servicio)?['unidad','plataforma','generador']:[])]);
 return {ok:true,data:Object.fromEntries(Object.entries(data).filter(([k])=>active.has(k)))};
}

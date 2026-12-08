export const company = {
 name:'Transportes Fraga', domain:'https://transportesfraga.com.ar',
 email:'info@transportesfraga.com.ar', phone:'+54 (11) 4897-5464', tel:'+541148975464',
 whatsapp:'541151550527', address:'Bucarelli 945, C1427BDA', city:'Ciudad Autónoma de Buenos Aires',
};
export const navigation = [
 ['Inicio','/'],['Nosotros','/nosotros/'],['Logística','/logistica-distribucion/'],
 ['Cine & TV','/cine-tv-publicidad/'],['Flota','/flota/'],['Galería','/galeria/'],
];
export const fleet = [
 {id:'712',name:'Mercedes-Benz 712',category:'audiovisual',label:'Audiovisual',dimensions:'5,00 × 2,30 × 2,20 m',volume:'27,00 m³',load:'1.000 kg',platform:1000,access:'Puerta lateral · 2 bauleras',use:'Cámaras, luces y grip'},
 {id:'1114',name:'Mercedes-Benz 1114',category:'carga',label:'Carga y plataforma',dimensions:'6,00 × 2,20 × 2,10 m',volume:'30,50 m³',load:'6.500 kg',platform:750,access:'2 puertas laterales · buche delantero · 5 bauleras',use:'Equipos de grip, cámaras y luces'},
 {id:'915',name:'Mercedes-Benz 915',category:'audiovisual',label:'Audiovisual',dimensions:'5,50 × 2,30 × 2,20 m',volume:'27,00 m³',load:'1.000 kg',platform:1000,access:'Puerta lateral · 2 bauleras',use:'Cámaras, luces y grip'},
 {id:'310',name:'Mercedes Sprinter 310',category:'apoyo',label:'Apoyo de rodaje',dimensions:'3,70 × 2,00 × 1,90 m',volume:'15,00 m³',load:'1.000 kg',platform:null,access:'Consultar accesos y configuración',use:'Equipos de cámaras'},
 {id:'311',name:'Mercedes Sprinter 311',category:'apoyo',label:'Apoyo de rodaje',dimensions:'3,70 × 2,00 × 2,10 m',volume:'15,50 m³',load:'1.000 kg',platform:null,access:'Consultar accesos y configuración',use:'Equipos de cámaras'},
 {id:'1720',name:'Mercedes-Benz 1720',category:'carga',label:'Carga y plataforma',dimensions:'7,20 × 2,50 × 2,20 m',volume:'38,50 m³',load:'8.000 kg',platform:2000,access:'2 puertas laterales · 6 bauleras',use:'Luces y adaptación para Tecnocrane, Pegasus y Phoenix'},
 {id:'1215',name:'Mercedes-Benz 1215',category:'carga',label:'Carga y plataforma',dimensions:'7,20 × 2,50 × 2,20 m',volume:'38,50 m³',load:'8.000 kg',platform:750,access:'2 puertas laterales · 6 bauleras',use:'Luces y producción audiovisual'},
 {id:'1218',name:'Mercedes-Benz 1218',category:'carga',label:'Carga y plataforma',dimensions:'7,50 × 2,40 × 2,30 m',volume:'42 m³',load:'8.000 kg',platform:1000,access:'2 puertas laterales · 6 bauleras',use:'Luces y producción audiovisual'},
].map(v=>({...v,image:`fleet-${v.id}`,alt:`${v.name} de Transportes Fraga`,power:true,generator:true}));
export const gallery = [
 {id:'road',title:'La flota en Purmamarca',alt:'Unidades de Fraga alineadas en un camino entre cerros en Purmamarca',category:'ruta'},
 {id:'forest',title:'En cada locación',alt:'Camión Fraga entre una arboleda de álamos',category:'rodajes'},
 {id:'sunset',title:'Hasta la última toma',alt:'Unidades Fraga al atardecer en una locación exterior',category:'rodajes'},
 {id:'photo-1',title:'Listos para salir',alt:'Furgón y camiones Fraga alineados junto a un depósito',category:'flota'},
 {id:'photo-5',title:'Kilómetros de experiencia',alt:'Camión Fraga junto al mar en una ruta costera',category:'ruta'},
 {id:'photo-18',title:'El respaldo de nuestra flota',alt:'Camiones Fraga estacionados en una locación de campo',category:'flota'},
];
export const services=[
 {title:'Logística & distribución',text:'De un retiro puntual a una operación dedicada. Coordinamos la carga, los turnos y cada entrega.',href:'/logistica-distribucion/',tag:'CABA · GBA · INTERIOR · MERCOSUR',icon:'truck'},
 {title:'Cine, TV & publicidad',text:'El transporte también es parte del rodaje. Unidades equipadas y atención personalizada, las 24 horas.',href:'/cine-tv-publicidad/',tag:'OPERACIÓN 24/7 · 365 DÍAS',icon:'film'},
 {title:'Storage & resguardo',text:'Un espacio para tu mercadería, utilería o equipos. Almacenamiento con asistencia para carga y descarga.',href:'/storage/',tag:'ESPACIO · ASISTENCIA · SEGURIDAD',icon:'box'},
];
export const redirects={'/sample-page/':'/nosotros/','/vehiculos/':'/flota/','/nuestras-imagenes/':'/galeria/','/nuestras-imagenes.html':'/galeria/','/logistica-distribucion.html':'/logistica-distribucion/'};

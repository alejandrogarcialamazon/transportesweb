# Transportes Fraga · Web corporativa

Sitio de logística, distribución, storage y transporte especializado para cine,
televisión y publicidad. Versión actual **1.0.0**.

HTML completo por página, CSS y JavaScript sin framework. El generador y el
servidor opcional usan Node.js, sin dependencias de runtime externas.

![Portada del sitio](docs/vista-escritorio.jpg)

## Iniciar

Requiere **Node.js 22 o superior**. No hace falta ejecutar `npm install`.

```bash
npm run build
npm start
```

Abrir `http://127.0.0.1:4173/`. Para otro puerto:

```bash
PORT=8080 npm start
```

Después de editar, volver a compilar y recargar el navegador.

## Estructura

| Archivo o carpeta | Contenido |
| --- | --- |
| `src/content.mjs` | Empresa, contactos, servicios, flota, galería y rutas heredadas |
| `src/templates.mjs` | Páginas, componentes HTML, formulario y metadatos SEO |
| `src/quote.mjs` | Validación de consultas en el servidor |
| `public/styles.css` | Tokens, estilos y responsive |
| `public/app.js` | Menú, filtros, lightbox y formulario contextual |
| `public/assets/` | Fotografías y logo optimizados en WebP |
| `scripts/build.mjs` | Generación estática |
| `scripts/build-preview.mjs` | Compilación para una revisión bajo `/transportesfraga/` |
| `server.mjs` | Servidor HTTP y endpoint opcional de cotización |
| `dist/` | Sitio compilado listo para un dominio servido desde `/` |
| `tests/` | Pruebas de contenido, formularios, HTTP y prefijo de preview |

## Editar contenidos

- **Contacto y empresa:** modificar `company` en `src/content.mjs`. WhatsApp lleva
  código de país y solo dígitos. Cambiar `domain` si cambia el dominio canónico.
- **Textos:** las tarjetas están en `services`; los textos extensos están en las
  funciones de `src/templates.mjs`. `pages` define títulos y descripciones SEO.
- **Flota:** editar `fleet`, con identificador único, nombre, categoría, medidas,
  volumen, carga máxima, capacidad de plataforma, accesos y aplicaciones.
  Las categorías son `audiovisual`, `carga` y `apoyo`.
- **Equipamiento:** el mapeo al final de `fleet` asigna `power` y `generator` a las
  unidades actuales. Si una nueva unidad tiene otro equipamiento, definir esos
  campos por vehículo y ajustar ese mapeo común.
- **Galería:** editar `gallery` con nombre base de imagen, título humano, texto
  alternativo y categoría (`flota`, `rodajes`, `ruta`).
- **Formulario:** su HTML está en `src/templates.mjs`, el mensaje preparado en
  `public/app.js` y las reglas del servidor en `src/quote.mjs`.

Las fichas reproducen datos publicados históricamente por la empresa. Confirmar
medidas, volúmenes, equipamiento y disponibilidad comercial antes de migrar el
sitio productivo. Carga máxima y capacidad de plataforma son valores diferentes.

### Agregar imágenes

El repositorio ya incluye los archivos optimizados necesarios. Para preparar
otras fotos, el conversor opcional requiere Python y Pillow:

```bash
python3 scripts/optimize-image.py foto.jpg public/assets/nueva-foto
```

Genera variantes de 640, 1280 y 1920 píxeles sin ampliar el original. Agregar
`nueva-foto` al modelo correspondiente y escribir un `alt` descriptivo.
La procedencia de los activos se registra en `docs/assets-sources.json`.

## Cotización

El modo predeterminado valida los campos del servicio y prepara un mensaje que
el visitante revisa y envía por **WhatsApp** o por su **cliente de correo**.
Preparar el mensaje no confirma recepción ni reserva una unidad. No se guardan
formularios en `localStorage`. Sin JavaScript quedan los contactos directos.

Para habilitar envío directo con el servidor Node:

1. Configurar un receptor comercial HTTPS que acepte JSON y responda 2xx al
   aceptar la consulta para su entrega.
2. Inyectar `QUOTE_WEBHOOK_URL`, `PUBLIC_ORIGIN` y, si se requiere,
   `QUOTE_WEBHOOK_TOKEN` en el entorno del servidor.
3. Iniciar el servidor. `/site-config.json` habilita la opción de envío directo.

`.env.example` documenta los nombres, sin credenciales. `npm start` no carga
`.env` automáticamente; se puede usar `node --env-file=.env server.mjs`.
Nunca subir credenciales al repositorio ni a `dist/`.

La API comprueba origen, campos por servicio, consentimiento, tamaño, honeypot
y frecuencia de solicitudes. El servidor no almacena ni registra el cuerpo de
las consultas. El límite de frecuencia es local al proceso.

## Desplegar

### Hosting estático o Apache

```bash
npm run build
```

Subir **el contenido de `dist/`**, incluido `.htaccess`, al directorio público del
dominio. Las páginas tienen URLs propias: no configurar un fallback SPA que
convierta los errores en respuestas 200. Activar HTTPS en el hosting.

Apache requiere `mod_rewrite` y una configuración compatible de `AllowOverride`.
Para Nginx, adaptar `docs/nginx.conf.example`. `_redirects` y `_headers` sirven
en proveedores que admitan esa convención. Incluye sitemap, robots, canonical,
Open Graph, JSON-LD y compatibilidad con rutas heredadas.

El formulario estático funciona por WhatsApp/correo. Para una API del mismo
origen, compilar con `QUOTE_ENDPOINT=/api/cotizaciones` y configurar el proxy
al backend Node. No habilitar ese endpoint si no hay un receptor disponible.

### Node o Docker

```bash
npm run build
npm start
```

Usar un proxy HTTPS y un gestor de procesos en producción. Docker está
preparado con usuario sin privilegios y puerto 8080:

```bash
docker build -t transportes-fraga-web .
docker run --rm -p 8080:8080 transportes-fraga-web
```

### Preview bajo un prefijo

```bash
npm run build:preview
```

Genera `dist-preview/` para `/transportesfraga/`, con noindex y una banda de
revisión. El enlace al administrador requiere un servicio independiente;
la aplicación administrativa no forma parte de este repositorio. `dist/`
conserva la versión para la raíz del dominio productivo.

## Verificar

```bash
npm run build
npm run check
npm test
```

La suite genera el preview y abre un servidor temporal en loopback. Comprueba
páginas, activos, metadatos, rutas heredadas, campos por servicio, errores HTTP,
control de origen y límites del endpoint. Sin webhook, la API devuelve 503 y
no simula un envío exitoso.

La validación de contraste de la paleta no sustituye una auditoría WCAG completa.
Medir Core Web Vitals en el hosting final; no se atribuyen puntajes no medidos.

## Licencia

Se conserva la licencia GPL-3.0 existente en el repositorio. Ver `LICENSE`.


## Administración de fletes

La aplicación interna PHP/MySQL está en [`fadmin/`](fadmin/README.md). Incluye importación Firebird, consulta y XLSX, usuarios/grupos/perfiles, temas Claro/Oscuro/Gema, API de choferes y comprobantes con imágenes. Código y fixtures sintéticas; sin credenciales, respaldos ni datos históricos del cliente.

# Fadmin — Fletes Web

Publicación del código actual de `sites.dev/admin` al 08/12/2026. Aplicación PHP con MySQL8.4/InnoDB y worker Python/Firebird aislado. Directorio servido: **`public/`**, nunca la raíz de este proyecto.

Incluye importación FDB con diagnóstico/confirmación/conciliación, recepción separada del modelo operativo, consulta por cliente/cuenta/pedido/informe/renglón y exportación XLSX; ABM de usuarios/grupos/perfiles; perfil propio; temas Claro/Oscuro/Gema; API de choferes, aprobación de dispositivos y comprobantes fotográficos con auditoría. Gema es el tema inicial; cada usuario puede cambiarlo después.

## Contenido

- `public/`, `src/`: aplicación y recursos de marca.
- `migrations/001...012`: esquema y evolución de la aplicación.
- `worker/`: importador Firebird, validación y tratamientos conservadores.
- `deploy/`, `compose.yml`: contenedores y permisos SQL separados.
- `bin/`: comandos de configuración, cuentas, migración y registro de APK.
- `tests/`: aceptación con usuarios/datos/imágenes sintéticos.
- `mobile-release/`: cliente firmado0.2.0 y metadatos públicos requeridos para la descarga web; sin claves de firma. El desarrollo Android no forma parte de esta carpeta web.
- `VERSION-PUBLICADA.json`: SHA-256 de los archivos copiados desde la versión de trabajo.

No se incluyen FDB/Access, datos operativos, volcados SQL, conciliaciones reales, capturas con información del cliente, sesiones, secretos ni configuración privada del laboratorio. Los SQL publicados son DDL/migraciones y fixtures sintéticas.

## Instancia local limpia

Requiere DockerEngine/Composev2, Linuxx86_64 con ejecucióni386 para Firebird2.5 y acceso inicial a imágenes/paquetes oficiales. El Firebird32 corresponde a los perfiles históricos soportados. Los puertos MySQL y Firebird permanecen internos.

```sh
cd fadmin
python3 bin/setup-env.py .env
```

El generador crea el archivo privado con contraseñas aleatorias y se niega a sobrescribirlo. Es un utilitario del despliegue original: **ajustar en `.env`** `PHP_BASE=php:8.4-apache`, `COOKIE_SECURE=0` y `PREVIEW_NETWORK=fletes_portal`, tomando `.env.example` como referencia y conservando los secretos recién generados. No subir `.env` al repositorio.

```sh
docker network create fletes_portal
docker compose --env-file .env -f compose.yml -f compose.local.yml build web worker firebird
docker compose --env-file .env -f compose.yml -f compose.local.yml up -d
```

Abrir `http://127.0.0.1:8088/transportesfraga/admin/`. El nombre `fadmin` es la carpeta del repositorio; el prefijo HTTP heredado se conserva en `BASE_PATH` y Apache.

Para las primeras cuentas, en un host con `sudo -n docker` disponible:

```sh
python3 bin/bootstrap-users.py /ruta/privada/fadmin-accesos.json
```

Guarda las contraseñas aleatorias fuera del proyecto, modo600. No hay cuentas ni contraseñas universales en la publicación. La aplicación conserva los perfiles de Administración/Operación; los choferes requieren cuenta, permiso móvil, vínculo explícito y autorización del dispositivo.

La inicialización MySQL aplica las migraciones en un volumen vacío. En un volumen existente, no reinicializar: respaldar y aplicar sólo las pendientes con una identidad de mantenimiento. `bin/migrate-lab.py` es específico del laboratorio original y su ruta privada de configuración/respaldo debe adaptarse antes de usarlo en otro host. Cambiar una preferencia personal no vuelve a ejecutar la asignación inicial Gema de la migración012.

## APK y comprobantes

El módulo Android permite descargar la versión registrada y publicada. Registrar el APK incluido después de iniciar la base:

```sh
docker exec fraga-web-1 php /var/www/fraga/bin/register-apk.php
```

La app0.2.0 permite cámara/galería y hasta5 imágenes por comprobante; el servidor valida formatos/tamaños, guarda evento e imágenes en una transacción y restringe la consulta al chofer vinculado o a administración. Las fotos no recalculan importes ni emiten facturas. El servidor de revisión precargado en este APK es temporal; configurar la URL HTTPS de la instalación desde el ingreso Android. La API móvil exige HTTPS; el HTTP por loopback de este ejemplo sirve para probar la web.

## Pruebas reproducibles

En un host de pruebas con los contenedores anteriores y `sudo -n docker`, el runner de aceptación usa una base MySQL y un servidor HTTP privados, separados del modelo operativo:

```sh
# Runner original: adaptar la ruta del archivo privado de Compose si corresponde.
# Por defecto: /home/alejandro/.local/share/fraga-preview/compose.env
python3 tests/run-access-lab.py --mobile
```

`tests/access_http.py` verifica81 condiciones de accesos, perfiles y temas; `tests/mobile_http.py` verifica84 condiciones móviles/comprobantes. `tests/integration.py` genera FDB sintéticos para importación y admite muestras privadas sólo de manera explícita. No distribuir muestras del cliente. Los reportes de ejecución se escriben en `docs/` y están excluidos de Git.

Esta publicación se comprobó contra los archivos de trabajo mediante SHA-256 y revisión de sintaxis. Los resultados de aceptación de la versión original constan en `docs/VALIDACION.md`; no equivale a afirmar una nueva instalación completa desde este clon. La prueba física de cámara/galería en los teléfonos debe completarse en la instalación destinataria.

## Despliegue y pendientes funcionales

Para acceso externo, usar un proxy HTTPS y `COOKIE_SECURE=1`, con acceso exclusivo al directorio/controlador público. `compose.local.yml` no publica puertos SQL y limita el HTTP a loopback. No se incluye el túnel temporal ni la configuración de otros proyectos.

La conservación de IDs, importes y excepciones históricas no define reglas nuevas de negocio. Identidad de choferes, jornadas/horas/extras/km, mínimos, bonificación, comisión, IVA, liquidación y facturación operativa/fiscal requieren validación con operadores antes de automatizarlas. Nunca aplicar cargas de prueba sobre datos reales.

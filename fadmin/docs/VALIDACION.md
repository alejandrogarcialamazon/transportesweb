# Validación de la versión publicada

La versión de trabajo tuvo81 comprobaciones de accesos/perfil/temas y84 de APIAndroid/comprobantes aprobadas sobre MySQL8.4 real aislado, con fixtures sintéticas. La compilación Android0.2.0 tuvo13 controles JVM y verificación de firma. Esos resultados son antecedentes de esta versión; no se publican reportes de laboratorio ni datos de clientes.

Para esta copia se comprueba igualdad SHA-256 de los archivos de runtime, migraciones y pruebas respecto al origen; coherencia del APK con `release.json`; sintaxis PHP, Python y shell; ausencia de respaldos/configuración privada y revisión de archivos a publicar. Consultar `VERSION-PUBLICADA.json` para el contenido exacto.

Las capturas de pantallas reales, conciliaciones, lotes y credenciales no forman parte del repositorio público. La instalación limpia y el recorrido de cámara/galería en un teléfono real deben verificarse en el entorno de destino.

Comprobación de esta publicación: todos los PHP de src/bin/public pasan php -l con el runtimePHP8.5 del proyecto en contenedor sin red ni credenciales; los Python pasan ast.parse; los scripts de entrada pasan bash -n; git diff --check sin errores. La copia mantiene SHA-256 idéntico en62archivos de origen, incluido el DDL con CRLF preservado mediante .gitattributes. El APK coincide con su metadato SHA-256.

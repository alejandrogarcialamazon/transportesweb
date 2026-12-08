#!/bin/bash
set -euo pipefail
export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"
for fletes_schema in /schema/*.sql; do
 mysql -uroot fletes < "$fletes_schema"
done
# Values are generated as hex; no arbitrary SQL input is accepted.
[[ "$WEB_DB_PASSWORD" =~ ^[a-f0-9]{48}$ && "$WORKER_DB_PASSWORD" =~ ^[a-f0-9]{48}$ ]]
mysql -uroot fletes <<SQL
CREATE TABLE migraciones(nombre VARCHAR(100) PRIMARY KEY, aplicado DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP) ENGINE=InnoDB;
CREATE USER 'fletes_web'@'%' IDENTIFIED BY '$WEB_DB_PASSWORD';
GRANT SELECT ON fletes.* TO 'fletes_web'@'%';
GRANT INSERT,UPDATE ON fletes.usuarios TO 'fletes_web'@'%';
GRANT INSERT,UPDATE ON fletes.perfiles TO 'fletes_web'@'%';
GRANT INSERT,UPDATE ON fletes.grupos TO 'fletes_web'@'%';
GRANT INSERT,UPDATE,DELETE ON fletes.usuario_grupos TO 'fletes_web'@'%';
GRANT INSERT,UPDATE,DELETE ON fletes.grupo_perfiles TO 'fletes_web'@'%';
GRANT INSERT,UPDATE,DELETE ON fletes.perfil_permisos TO 'fletes_web'@'%';
GRANT UPDATE ON fletes.seguridad_candado TO 'fletes_web'@'%';
GRANT INSERT ON fletes.seguridad_auditoria TO 'fletes_web'@'%';
GRANT INSERT,UPDATE ON fletes.lotes TO 'fletes_web'@'%';
GRANT INSERT ON fletes.auditoria TO 'fletes_web'@'%';
GRANT INSERT,UPDATE,DELETE ON fletes.login_intentos TO 'fletes_web'@'%';
GRANT INSERT,UPDATE ON fletes.movil_config TO 'fletes_web'@'%';
GRANT INSERT,UPDATE ON fletes.movil_vinculos TO 'fletes_web'@'%';
GRANT INSERT,UPDATE ON fletes.movil_dispositivos TO 'fletes_web'@'%';
GRANT INSERT,UPDATE ON fletes.movil_sesiones TO 'fletes_web'@'%';
GRANT INSERT,UPDATE ON fletes.movil_eventos TO 'fletes_web'@'%';
GRANT INSERT,UPDATE ON fletes.movil_versiones TO 'fletes_web'@'%';
GRANT INSERT ON fletes.movil_comprobantes TO 'fletes_web'@'%';
GRANT INSERT ON fletes.movil_auditoria TO 'fletes_web'@'%';
CREATE USER 'fletes_worker'@'%' IDENTIFIED BY '$WORKER_DB_PASSWORD';
GRANT SELECT,INSERT,UPDATE,DELETE ON fletes.* TO 'fletes_worker'@'%';
GRANT ALL ON \`fletes_rx_%\`.* TO 'fletes_worker'@'%';
SQL

for fletes_schema in /schema/*.sql; do
 fletes_migration=$(basename "$fletes_schema")
 mysql -uroot fletes --execute="INSERT INTO migraciones(nombre) VALUES('$fletes_migration')"
done

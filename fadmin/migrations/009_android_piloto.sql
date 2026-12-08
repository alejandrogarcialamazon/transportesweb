ALTER TABLE perfil_permisos DROP CHECK perfil_permisos_chk_1;
ALTER TABLE perfil_permisos ADD CONSTRAINT permiso_catalogo CHECK (permiso IN ('consultar','exportar','importar','seguridad','movil','gestionar_movil'));
INSERT INTO perfil_permisos SELECT id,'gestionar_movil' FROM perfiles WHERE sistema=1 AND nombre='Administración';
INSERT INTO perfiles(nombre,descripcion,sistema) VALUES('Chofer móvil','Acceso Android limitado al chofer vinculado. Sin consulta general ni importes.',1);
INSERT INTO perfil_permisos SELECT id,'movil' FROM perfiles WHERE sistema=1 AND nombre='Chofer móvil';
CREATE TABLE movil_config (
 id SMALLINT PRIMARY KEY, habilitado BOOLEAN NOT NULL DEFAULT TRUE,
 version_minima INT NOT NULL DEFAULT 1, aviso VARCHAR(500) NOT NULL DEFAULT 'Piloto de consulta y novedades. Los importes históricos no se modifican.'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO movil_config(id) VALUES(1);
CREATE TABLE movil_vinculos (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, usuario_id BIGINT NOT NULL, perfil VARCHAR(30) NOT NULL,
 lote_id CHAR(32) NOT NULL, chofer_id BIGINT NOT NULL, activo BOOLEAN NOT NULL DEFAULT TRUE,
 actualizado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4),
 UNIQUE(usuario_id,perfil), UNIQUE(lote_id,chofer_id),
 FOREIGN KEY(usuario_id) REFERENCES usuarios(id), FOREIGN KEY(lote_id,chofer_id) REFERENCES op_CHOFERES(lote_id,CHOFER_ID)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE movil_dispositivos (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, usuario_id BIGINT NOT NULL,
 instalacion CHAR(36) NOT NULL, nombre VARCHAR(100) NOT NULL,
 plataforma VARCHAR(40) NOT NULL, version_codigo INT NOT NULL,
 estado ENUM('pendiente','autorizado','bloqueado') NOT NULL DEFAULT 'pendiente',
 creado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4), ultimo_acceso DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4),
 UNIQUE(usuario_id,instalacion), FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE movil_sesiones (
 id CHAR(32) PRIMARY KEY, usuario_id BIGINT NOT NULL, dispositivo_id BIGINT NOT NULL,
 vinculo_id BIGINT NOT NULL, token_hash CHAR(64) NOT NULL UNIQUE, auth_version BIGINT NOT NULL,
 version_codigo INT NOT NULL, creado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4),
 vence DATETIME(4) NOT NULL, ultimo_acceso DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4), revocada DATETIME(4) NULL,
 FOREIGN KEY(usuario_id) REFERENCES usuarios(id), FOREIGN KEY(dispositivo_id) REFERENCES movil_dispositivos(id), FOREIGN KEY(vinculo_id) REFERENCES movil_vinculos(id),
 INDEX vigente(usuario_id,revocada,vence)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE movil_eventos (
 id CHAR(32) PRIMARY KEY, usuario_id BIGINT NOT NULL, dispositivo_id BIGINT NOT NULL,
 lote_id CHAR(32) NOT NULL, chofer_id BIGINT NOT NULL,
 clave_cliente CHAR(36) NOT NULL, referencia_tipo ENUM('pedido','renglon') NOT NULL, referencia_id BIGINT NOT NULL,
 tipo ENUM('inicio','fin','incidencia') NOT NULL, texto VARCHAR(1000) NOT NULL,
 ocurrido_cliente VARCHAR(40) NOT NULL, recibido DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4),
 payload_hash CHAR(64) NOT NULL,
 estado ENUM('pendiente','revisado','descartado') NOT NULL DEFAULT 'pendiente',
 nota_revision VARCHAR(500) NULL, revisor_id BIGINT NULL, revisado DATETIME(4) NULL,
 UNIQUE(dispositivo_id,clave_cliente), INDEX chofer(lote_id,chofer_id,recibido),
 FOREIGN KEY(usuario_id) REFERENCES usuarios(id), FOREIGN KEY(dispositivo_id) REFERENCES movil_dispositivos(id),
 FOREIGN KEY(lote_id,chofer_id) REFERENCES op_CHOFERES(lote_id,CHOFER_ID), FOREIGN KEY(revisor_id) REFERENCES usuarios(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE movil_versiones (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, version_codigo INT NOT NULL UNIQUE,
 version_nombre VARCHAR(60) NOT NULL, paquete VARCHAR(150) NOT NULL,
 api_version INT NOT NULL, sdk_minimo INT NOT NULL, sdk_objetivo INT NOT NULL,
 sha256 CHAR(64) NOT NULL UNIQUE, firma_sha256 CHAR(64) NOT NULL, archivo VARCHAR(80) NOT NULL,
 notas VARCHAR(1000) NOT NULL, publicada BOOLEAN NOT NULL DEFAULT FALSE,
 creado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE movil_auditoria (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, actor_id BIGINT NULL, usuario_id BIGINT NULL,
 dispositivo_id BIGINT NULL, evento VARCHAR(60) NOT NULL, detalle JSON NOT NULL,
 ejecucion CHAR(32) NOT NULL, creado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4),
 INDEX seguimiento(usuario_id,creado), FOREIGN KEY(actor_id) REFERENCES usuarios(id),
 FOREIGN KEY(usuario_id) REFERENCES usuarios(id), FOREIGN KEY(dispositivo_id) REFERENCES movil_dispositivos(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

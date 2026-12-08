CREATE TABLE usuarios (
 id BIGINT AUTO_INCREMENT PRIMARY KEY,
 nombre VARCHAR(120) NOT NULL, email VARCHAR(190) NOT NULL UNIQUE,
 password_hash VARCHAR(255) NOT NULL, rol ENUM('operacion','administracion') NOT NULL,
 activo BOOLEAN NOT NULL DEFAULT TRUE, creado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE login_intentos (
 clave CHAR(64) PRIMARY KEY, fallos INT NOT NULL, hasta DATETIME NOT NULL
) ENGINE=InnoDB;
CREATE TABLE lotes (
 id CHAR(32) PRIMARY KEY, sha256 CHAR(64) NOT NULL UNIQUE,
 operador_id BIGINT NOT NULL, operador_perfil VARCHAR(30) NOT NULL,
 perfil VARCHAR(60), estado ENUM('recepcion','diagnostico','listo','carga','aplicado','error') NOT NULL,
 tarea ENUM('diagnosticar','aplicar') NOT NULL DEFAULT 'diagnosticar',
 progreso SMALLINT NOT NULL DEFAULT 0, intento INT NOT NULL DEFAULT 0,
 ejecucion CHAR(32), error_codigo VARCHAR(60), diagnostico JSON, conciliacion JSON,
 creado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4),
 actualizado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4),
 vence DATETIME(4) NOT NULL,
 FOREIGN KEY(operador_id) REFERENCES usuarios(id), INDEX cola(estado,creado)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE correspondencias (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, lote_id CHAR(32) NOT NULL,
 entidad VARCHAR(60) NOT NULL, tabla_legada VARCHAR(60) NOT NULL,
 id_legado BIGINT NOT NULL, ordinal BIGINT NOT NULL DEFAULT 0,
 huella CHAR(64) NOT NULL,
 UNIQUE(lote_id,tabla_legada,id_legado,ordinal),
 FOREIGN KEY(lote_id) REFERENCES lotes(id)
) ENGINE=InnoDB;
CREATE TABLE auditoria (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, usuario_id BIGINT,
 lote_id CHAR(32), evento VARCHAR(60) NOT NULL, ejecucion CHAR(32),
 creado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4)
) ENGINE=InnoDB;

CREATE TABLE perfiles (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, nombre VARCHAR(120) NOT NULL UNIQUE,
 descripcion VARCHAR(500) NOT NULL DEFAULT '', activo BOOLEAN NOT NULL DEFAULT TRUE,
 sistema BOOLEAN NOT NULL DEFAULT FALSE, creado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE perfil_permisos (
 perfil_id BIGINT NOT NULL, permiso VARCHAR(40) NOT NULL,
 PRIMARY KEY(perfil_id,permiso), FOREIGN KEY(perfil_id) REFERENCES perfiles(id),
 CHECK (permiso IN ('consultar','exportar','importar','seguridad'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO perfiles(nombre,descripcion,sistema) VALUES('Administración','Acceso completo. Perfil del sistema protegido.',1),('Operación','Consulta y exportación de datos históricos.',1);
INSERT INTO perfil_permisos SELECT id,'consultar' FROM perfiles;
INSERT INTO perfil_permisos SELECT id,'exportar' FROM perfiles;
INSERT INTO perfil_permisos SELECT id,'importar' FROM perfiles WHERE nombre='Administración';
INSERT INTO perfil_permisos SELECT id,'seguridad' FROM perfiles WHERE nombre='Administración';
CREATE TABLE grupos (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, nombre VARCHAR(120) NOT NULL UNIQUE,
 descripcion VARCHAR(500) NOT NULL DEFAULT '', activo BOOLEAN NOT NULL DEFAULT TRUE,
 creado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE grupo_perfiles (
 grupo_id BIGINT NOT NULL, perfil_id BIGINT NOT NULL,
 PRIMARY KEY(grupo_id,perfil_id), FOREIGN KEY(grupo_id) REFERENCES grupos(id), FOREIGN KEY(perfil_id) REFERENCES perfiles(id)
) ENGINE=InnoDB;
CREATE TABLE usuario_grupos (
 usuario_id BIGINT NOT NULL, grupo_id BIGINT NOT NULL,
 PRIMARY KEY(usuario_id,grupo_id), FOREIGN KEY(usuario_id) REFERENCES usuarios(id), FOREIGN KEY(grupo_id) REFERENCES grupos(id)
) ENGINE=InnoDB;
ALTER TABLE usuarios ADD perfil_id BIGINT NULL, ADD auth_version BIGINT NOT NULL DEFAULT 1,
 ADD requiere_cambio BOOLEAN NOT NULL DEFAULT FALSE, ADD ultimo_acceso DATETIME(4) NULL,
 ADD FOREIGN KEY(perfil_id) REFERENCES perfiles(id);
UPDATE usuarios u JOIN perfiles p ON p.nombre=IF(u.rol='administracion','Administración','Operación') SET u.perfil_id=p.id;
CREATE TABLE seguridad_candado (id SMALLINT PRIMARY KEY, revision BIGINT NOT NULL DEFAULT 1) ENGINE=InnoDB;
INSERT INTO seguridad_candado(id) VALUES(1);
CREATE TABLE seguridad_auditoria (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, actor_id BIGINT NULL, entidad VARCHAR(20) NOT NULL,
 entidad_id BIGINT NOT NULL, evento VARCHAR(40) NOT NULL, antes JSON NULL, despues JSON NULL,
 creado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4), INDEX entidad(entidad,entidad_id),
 FOREIGN KEY(actor_id) REFERENCES usuarios(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

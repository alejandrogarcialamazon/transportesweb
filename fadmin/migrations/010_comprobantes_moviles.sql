ALTER TABLE movil_eventos MODIFY tipo ENUM('inicio','fin','incidencia','comprobante') NOT NULL;
CREATE TABLE movil_comprobantes (
 id CHAR(32) PRIMARY KEY,
 evento_id CHAR(32) NOT NULL,
 orden SMALLINT NOT NULL,
 mime VARCHAR(30) NOT NULL,
 ancho INT NOT NULL, alto INT NOT NULL,
 bytes INT NOT NULL, sha256 CHAR(64) NOT NULL,
 contenido MEDIUMBLOB NOT NULL,
 creado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4),
 UNIQUE(evento_id,orden),
 FOREIGN KEY(evento_id) REFERENCES movil_eventos(id),
 CHECK (bytes BETWEEN 1 AND 2097152),
 CHECK (orden BETWEEN 1 AND 5),
 CHECK (mime IN ('image/jpeg','image/png'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

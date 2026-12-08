CREATE TABLE lotes_resoluciones (
 lote_id CHAR(32) PRIMARY KEY, version VARCHAR(60) NOT NULL,
 sha256 CHAR(64) NOT NULL, usuario_id BIGINT NOT NULL,
 autorizacion VARCHAR(500) NOT NULL, resumen JSON NOT NULL,
 creado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4),
 FOREIGN KEY(lote_id) REFERENCES lotes(id), FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE hallazgos_resoluciones (
 hallazgo_id BIGINT PRIMARY KEY, lote_id CHAR(32) NOT NULL,
 accion ENUM('FECHA_NULL_CON_ORIGINAL','REFERENCIA_SIN_CABECERA') NOT NULL,
 huella_origen CHAR(64) NOT NULL,
 FOREIGN KEY(hallazgo_id) REFERENCES hallazgos(id), FOREIGN KEY(lote_id) REFERENCES lotes_resoluciones(lote_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
ALTER TABLE correspondencias ADD huella_operativa CHAR(64) NULL;
CREATE INDEX hallazgo_registro ON hallazgos(lote_id,tabla,id_legado);

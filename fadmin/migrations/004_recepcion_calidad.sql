ALTER TABLE lotes MODIFY estado ENUM('recepcion','diagnostico','listo','revision','carga','aplicado','error') NOT NULL;
ALTER TABLE lotes ADD archivo_nombre VARCHAR(255) NULL, ADD mapeo_version VARCHAR(40) NULL, ADD recepcion_completa BOOLEAN NOT NULL DEFAULT FALSE, ADD calidad_bloqueos INT NOT NULL DEFAULT 0, ADD calidad_observaciones INT NOT NULL DEFAULT 0;
CREATE TABLE recepcion_tablas (
 lote_id CHAR(32) NOT NULL, tabla VARCHAR(64) NOT NULL, campos JSON NOT NULL,
 columnas_ausentes JSON NOT NULL, filas BIGINT NOT NULL, huella CHAR(64) NOT NULL,
 PRIMARY KEY(lote_id,tabla), FOREIGN KEY(lote_id) REFERENCES lotes(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE recepcion_filas (
 lote_id CHAR(32) NOT NULL, tabla VARCHAR(64) NOT NULL, ordinal BIGINT NOT NULL,
 id_legado BIGINT NOT NULL, valores JSON NOT NULL, proyeccion_fechas JSON NOT NULL,
 huella CHAR(64) NOT NULL,
 PRIMARY KEY(lote_id,tabla,ordinal), INDEX legado(lote_id,tabla,id_legado),
 FOREIGN KEY(lote_id,tabla) REFERENCES recepcion_tablas(lote_id,tabla)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE hallazgos (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, lote_id CHAR(32) NOT NULL,
 tabla VARCHAR(64) NOT NULL, ordinal BIGINT NOT NULL, id_legado BIGINT NOT NULL,
 campo VARCHAR(64) NOT NULL, codigo VARCHAR(60) NOT NULL,
 severidad ENUM('observacion','bloqueo') NOT NULL, valor_original VARCHAR(100) NULL,
 INDEX lote(lote_id,severidad,tabla,campo), FOREIGN KEY(lote_id) REFERENCES lotes(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
ALTER TABLE op_COMPROBANTES_NUMERACION ADD UNIQUE KEY unq_numerador_origen(lote_id,EMPRESA_ID,TIPO_COMPROBANTE,PUNTO_DE_VENTA_ID,LETRA);
CREATE TABLE lotes_revisiones (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, lote_id CHAR(32) NOT NULL, version_mapeo VARCHAR(40), diagnostico JSON NOT NULL,
 creado DATETIME(4) NOT NULL DEFAULT CURRENT_TIMESTAMP(4), FOREIGN KEY(lote_id) REFERENCES lotes(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
UPDATE lotes SET mapeo_version='legacy-v3';

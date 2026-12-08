-- Initial rollout requested for all accounts. Later personal choices are preserved.
ALTER TABLE usuarios ALTER COLUMN tema SET DEFAULT 'gema';
START TRANSACTION;
SELECT revision FROM seguridad_candado WHERE id=1 FOR UPDATE;
INSERT INTO seguridad_auditoria(actor_id,entidad,entidad_id,evento,antes,despues)
 SELECT NULL,'usuarios',id,'tema_inicial_gema',JSON_OBJECT('tema',tema),JSON_OBJECT('tema','gema','origen','migracion012_solicitada')
 FROM usuarios WHERE tema<>'gema';
UPDATE usuarios SET tema='gema' WHERE tema<>'gema';
UPDATE seguridad_candado SET revision=revision+1 WHERE id=1;
COMMIT;

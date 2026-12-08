"""Releva o carga una copia cerrada de Fletes en un esquema MySQL de ensayo."""

import argparse
from contextlib import closing
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import datetime

import firebirdsql
import mysql.connector


TABLES = (
    "AREAS", "CLIENTES", "PRESTACIONES", "PRESTADORES", "SERVICIOS",
    "TARIFAS", "TARIFAS_PRECIOS", "CLIENTES_CUENTAS", "PEDIDOS_SERVICIOS",
    "INFORMES_SERVICIOS", "LIQUIDACIONES", "IS_SERVICIOS", "GASTOS", "REPORTES",
)
TOTALS = {
    "GASTOS": ("IMPORTE",),
    "FACTURAS": ("NETO_GRAVADO","NETO_NO_GRAVADO","IVA","TOTAL"),
    "FACTURAS_ITEMS": ("BRUTO","NETO","IVA","TOTAL"),
    "FACTURAS_IVA": ("NETO","IVA"),
    "LIQUIDACIONES": ("TOTAL",),
    "IS_SERVICIOS": ("TOTAL", "TOTAL_COMISION", "IVA", "PRESTADOR_A_COBRAR", "PRESTADOR_COBRADO"),
}
EARLY_MISSING = {
    "GASTOS": ["LIQUIDACION_ID"],
    "IS_SERVICIOS": [
        "IVA", "IVA_PORCENTAJE", "LIQUIDACION_ID", "NOMBRE_TERCERO",
        "PRESTADOR_A_COBRAR", "PRESTADOR_COBRADO",
    ],
    "LIQUIDACIONES": ["FECHA", "FECHA_DESDE", "FECHA_HASTA", "NOMBRE", "TOTAL"],
}


def file_digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def expected_columns(schema_name="mysql-staging.sql"):
    schema = Path(__file__).with_name(schema_name).read_text(encoding="utf-8-sig")
    parsed = {
        table: tuple(re.findall(r"^\s*([A-Z_]+) (?:BIGINT|VARCHAR|SMALLINT|INTEGER|NUMERIC|DATETIME|DATE|LONGBLOB|CHAR)\b", body, re.M))
        for table, body in re.findall(r"CREATE TABLE ([A-Z_]+) \((.*?)\) ENGINE=", schema, re.S)
        if table != "FLETES_IMPORTACIONES"
    }
    preferred=(*TABLES,*(t for t in parsed if t not in TABLES))
    dependencies={t:set() for t in parsed}
    for child,col,parent,pk in foreign_keys(schema_name):dependencies[child].add(parent)
    ordered={}
    while len(ordered)<len(parsed):
        ready=[t for t in preferred if t not in ordered and dependencies[t]<=ordered.keys()]
        if not ready:raise ValueError('El perfil requiere un orden explícito para claves cíclicas.')
        for t in ready:ordered[t]=parsed[t]
    return ordered



def inspect_source(cursor, columns):
    cursor.execute("""
        SELECT r.RDB$RELATION_NAME, f.RDB$FIELD_NAME
        FROM RDB$RELATIONS r
        JOIN RDB$RELATION_FIELDS f ON f.RDB$RELATION_NAME = r.RDB$RELATION_NAME
        WHERE COALESCE(r.RDB$SYSTEM_FLAG, 0) = 0 AND r.RDB$VIEW_BLR IS NULL
        ORDER BY r.RDB$RELATION_NAME, f.RDB$FIELD_POSITION
    """)
    actual = {}
    for table, column in cursor.fetchall():
        actual.setdefault(table.strip(), []).append(column.strip())
    missing = sorted(set(columns) - set(actual))
    extra = sorted(set(actual) - set(columns))
    absent = {}
    added = {}
    for table in sorted(columns.keys() & actual.keys()):
        if difference := sorted(set(columns[table]) - set(actual[table])):
            absent[table] = difference
        if difference := sorted(set(actual[table]) - set(columns[table])):
            added[table] = difference
    return {
        "tablas_faltantes": missing, "tablas_adicionales": extra,
        "columnas_faltantes": absent, "columnas_adicionales": added,
    }


def reconcile(cursor, table, available=None):
    totals = TOTALS.get(table, ())
    aggregates = ["COUNT(*)", *(
        f"SUM({column})" if available is None or column in available else "CAST(NULL AS DECIMAL(15,2))"
        for column in totals
    )]
    cursor.execute(f"SELECT {', '.join(aggregates)} FROM {table}")
    count, *sums = cursor.fetchone()
    return {
        "filas": count,
        "sumas": {
            name: format(Decimal(value).quantize(Decimal("0.01")), "f") if value is not None else None
            for name, value in zip(totals, sums)
        },
    }


def read_rows(cursor, table, columns):
    cursor.execute(f"SELECT {', '.join(columns)} FROM {table}")
    while batch := cursor.fetchmany(100):
        yield batch


def canonical(value):
    if value is None: return ['null']
    if isinstance(value, (bytes, bytearray, memoryview)): return ['blob', bytes(value).hex()]
    if isinstance(value, datetime.datetime): return ['date', value.isoformat(timespec='microseconds')]
    if isinstance(value, Decimal): return ['decimal', format(value, 'f')]
    return ['value', str(value)]


def inspect_keys(cursor, columns, schema_name="mysql-staging.sql"):
    schema=Path(__file__).with_name(schema_name).read_text()
    expected_pk={(table,fields[0]) for table,fields in columns.items() if table!='REPORTES'}
    expected_fk=set(re.findall(r'ALTER TABLE (\w+) ADD CONSTRAINT \w+ FOREIGN KEY \((\w+)\) REFERENCES (\w+) \((\w+)\)',schema))
    # Early profile lacks the corresponding foreign keys as well as the columns.
    cursor.execute("SELECT TRIM(rc.RDB$RELATION_NAME),TRIM(seg.RDB$FIELD_NAME) FROM RDB$RELATION_CONSTRAINTS rc JOIN RDB$INDEX_SEGMENTS seg ON seg.RDB$INDEX_NAME=rc.RDB$INDEX_NAME WHERE rc.RDB$CONSTRAINT_TYPE='PRIMARY KEY'")
    actual_pk=set(cursor.fetchall())
    cursor.execute("""SELECT TRIM(src.RDB$RELATION_NAME),TRIM(ss.RDB$FIELD_NAME),TRIM(dst.RDB$RELATION_NAME),TRIM(ds.RDB$FIELD_NAME)
        FROM RDB$RELATION_CONSTRAINTS src JOIN RDB$REF_CONSTRAINTS ref ON ref.RDB$CONSTRAINT_NAME=src.RDB$CONSTRAINT_NAME
        JOIN RDB$RELATION_CONSTRAINTS dst ON dst.RDB$CONSTRAINT_NAME=ref.RDB$CONST_NAME_UQ
        JOIN RDB$INDEX_SEGMENTS ss ON ss.RDB$INDEX_NAME=src.RDB$INDEX_NAME
        JOIN RDB$INDEX_SEGMENTS ds ON ds.RDB$INDEX_NAME=dst.RDB$INDEX_NAME AND ds.RDB$FIELD_POSITION=ss.RDB$FIELD_POSITION""")
    actual_fk=set(cursor.fetchall())
    cursor.execute("SELECT TRIM(RDB$RELATION_NAME),TRIM(RDB$FIELD_NAME) FROM RDB$RELATION_FIELDS")
    available=set(cursor.fetchall())
    expected_fk={fk for fk in expected_fk if (fk[0],fk[1]) in available}
    return {'pk_faltantes':sorted(expected_pk-actual_pk),'pk_adicionales':sorted(actual_pk-expected_pk),'fk_faltantes':sorted(expected_fk-actual_fk),'fk_adicionales':sorted(actual_fk-expected_fk)}


def row_hash(row):
    return hashlib.sha256(json.dumps([canonical(v) for v in row], ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def fingerprints(cursor, table, columns):
    # Multiset: REPORTES has no primary key; duplicates are preserved.
    hashes = sorted(row_hash(row) for batch in read_rows(cursor, table, columns) for row in batch)
    return hashlib.sha256(''.join(hashes).encode()).hexdigest()


def inspect_unique(cursor,schema_name):
    expected={('COMPROBANTES_NUMERACION',('EMPRESA_ID','TIPO_COMPROBANTE','PUNTO_DE_VENTA_ID','LETRA'))} if schema_name=='mysql-extended.sql' else set()
    cursor.execute("SELECT TRIM(c.RDB$RELATION_NAME),TRIM(c.RDB$CONSTRAINT_NAME),TRIM(s.RDB$FIELD_NAME) FROM RDB$RELATION_CONSTRAINTS c JOIN RDB$INDEX_SEGMENTS s ON s.RDB$INDEX_NAME=c.RDB$INDEX_NAME WHERE c.RDB$CONSTRAINT_TYPE='UNIQUE' ORDER BY c.RDB$CONSTRAINT_NAME,s.RDB$FIELD_POSITION")
    groups={}
    for table,key,col in cursor.fetchall():groups.setdefault((table,key),[]).append(col)
    actual={(t,tuple(cols)) for (t,k),cols in groups.items()}
    return {'faltantes':sorted(expected-actual),'adicionales':sorted(actual-expected)} if expected!=actual else {}


def inspect_types(cursor, columns, schema_name="mysql-staging.sql"):
    if schema_name=="mysql-extended.sql":schema_name="mysql-extended-source.sql"
    cursor.execute("""SELECT TRIM(r.RDB$RELATION_NAME), TRIM(r.RDB$FIELD_NAME),
        f.RDB$FIELD_TYPE, f.RDB$FIELD_SUB_TYPE, f.RDB$FIELD_SCALE,
        f.RDB$FIELD_LENGTH, f.RDB$FIELD_PRECISION, r.RDB$NULL_FLAG
        FROM RDB$RELATION_FIELDS r JOIN RDB$FIELDS f ON f.RDB$FIELD_NAME=r.RDB$FIELD_SOURCE
        JOIN RDB$RELATIONS t ON t.RDB$RELATION_NAME=r.RDB$RELATION_NAME
        WHERE COALESCE(t.RDB$SYSTEM_FLAG,0)=0 AND t.RDB$VIEW_BLR IS NULL""")
    actual={(t,c):(typ,sub or 0,scale or 0,length,precision,null or 0) for t,c,typ,sub,scale,length,precision,null in cursor.fetchall()}
    schema=Path(__file__).with_name(schema_name).read_text()
    differences=[]
    for table, body in re.findall(r'CREATE TABLE ([A-Z_]+) \((.*?)\) ENGINE=',schema,re.S):
        if table not in columns: continue
        for col,typ,size,scale,required in re.findall(r'^\s*([A-Z_]+) (BIGINT|SMALLINT|INTEGER|NUMERIC|VARCHAR|CHAR|DATETIME|DATE|LONGBLOB)(?:\((\d+)(?:,\s*(\d+))?\))?( NOT NULL)?',body,re.M):
            if (table,col) not in actual: continue
            a=actual[table,col]; ok=True
            if typ=='NUMERIC': ok=a[0] in (7,8,16) and a[2]==-int(scale) and a[4]==int(size)
            elif typ in ('VARCHAR','CHAR'): ok=a[0]==(37 if typ=='VARCHAR' else 14) and a[3]==int(size)
            else: ok=a[0]=={'BIGINT':16,'SMALLINT':7,'INTEGER':8,'DATETIME':35,'DATE':12,'LONGBLOB':261}[typ] and (typ!='LONGBLOB' or a[1]==0) and (typ not in ('BIGINT','SMALLINT','INTEGER') or (a[1]==0 and a[2]==0))
            if not ok or bool(required)!=bool(a[5]): differences.append({'tabla':table,'columna':col,'tipo_origen':list(a),'tipo_destino':typ,'tamano':size,'escala':scale,'no_nulo':bool(required)})
    return differences


def profile_schema(profile):
    return 'mysql-extended.sql' if profile=='fletes_25_tablas' else 'mysql-staging.sql'


def foreign_keys(schema_name):
    schema=Path(__file__).with_name(schema_name).read_text()
    return re.findall(r'ALTER TABLE (\w+) ADD CONSTRAINT \w+ FOREIGN KEY \((\w+)\) REFERENCES (\w+) \((\w+)\)',schema)


def validate_relations(cursor, schema_name, prefix='', lote=None):
    for table,col,parent,pk in foreign_keys(schema_name):
        on=f'p.{pk}=c.{col}'+(' AND p.lote_id=c.lote_id' if lote else '')
        where=f'c.{col} IS NOT NULL AND p.{pk} IS NULL'
        if lote:where+=' AND c.lote_id=%s'
        cursor.execute(f'SELECT COUNT(*) FROM {prefix}{table} c LEFT JOIN {prefix}{parent} p ON {on} WHERE {where}',(lote,) if lote else ())
        if cursor.fetchone()[0]:raise RuntimeError('RELACION_NO_CONCILIADA')


def import_mysql(source, columns, digest, counts, schema_name="mysql-staging.sql"):
    tables=tuple(columns)
    target_options = dict(
        host=os.environ.get("FLETES_MY_HOST", "127.0.0.1"),
        port=int(os.environ.get("FLETES_MY_PORT", "3306")),
        user=os.environ["FLETES_MY_USER"],
        password=os.environ["FLETES_MY_PASSWORD"],
        database=os.environ["FLETES_MY_DATABASE"],
        charset="utf8mb4", use_pure=True, raise_on_warnings=True, connection_timeout=15,
    )
    with closing(mysql.connector.connect(**target_options)) as target, closing(target.cursor(prepared=True)) as out:
        out.execute("SELECT GET_LOCK(SHA2(CONCAT('fletes-import:', DATABASE()), 256), 10)")
        if out.fetchone()[0] != 1:
            raise RuntimeError("No se obtuvo el bloqueo de importación.")
        out.execute("SET SESSION sql_mode = 'STRICT_ALL_TABLES,NO_ZERO_DATE,NO_ZERO_IN_DATE,ERROR_FOR_DIVISION_BY_ZERO'")
        out.execute("SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE()")
        engines = {table.upper(): engine for table, engine in out.fetchall()}
        if any(engines.get(table) != "InnoDB" for table in (*tables, "FLETES_IMPORTACIONES")):
            raise ValueError("Inicializá un esquema dedicado con mysql-staging.sql.")
        out.execute("SELECT SHA256, RECONCILIACION FROM FLETES_IMPORTACIONES")
        history = out.fetchall()
        if history:
            if len(history) == 1 and history[0][0] == digest:
                confirmed = {table: reconcile(out, table) for table in tables}
                if json.loads(history[0][1]) == counts == confirmed and all(fingerprints(source, t, columns[t]) == fingerprints(out, t, columns[t]) for t in tables):
                    return "ya_importado"
                raise RuntimeError("La conciliación del lote registrado cambió.")
            raise ValueError("El esquema ya tiene otro lote. Usá un esquema nuevo.")
        for table in tables:
            if reconcile(out, table)["filas"]:
                raise ValueError(f"El destino de ensayo no está vacío ({table}).")
        source_hashes = {table: fingerprints(source, table, columns[table]) for table in tables}
        try:
            for table in tables:
                fields = ", ".join(columns[table])
                placeholders = ", ".join(["%s"] * len(columns[table]))
                schema_text=Path(__file__).with_name(schema_name).read_text()
                table_body=re.search(r'CREATE TABLE '+table+r' \((.*?)\) ENGINE=',schema_text,re.S)[1]
                binary='LONGBLOB' in table_body
                with closing(target.cursor()) as bulk:
                    for batch in read_rows(source, table, columns[table]):
                        writer=out if binary else bulk
                        writer.executemany(f"INSERT INTO {table} ({fields}) VALUES ({placeholders})", batch)
                if fingerprints(out, table, columns[table]) != source_hashes[table]:
                    raise RuntimeError(f"La huella por filas no coincide: {table}.")
                if reconcile(out, table) != counts[table]:
                    raise RuntimeError(f"Falló la conciliación de {table}.")
            validate_relations(out, schema_name)
            out.execute(
                "INSERT INTO FLETES_IMPORTACIONES VALUES (%s, %s, UTC_TIMESTAMP())",
                (digest, json.dumps(counts)),
            )
            target.commit()
        except BaseException as exc:
            column=re.search(r"column '([A-Z_]+)'",getattr(exc,'msg',''))
            print(json.dumps({'fase':'recepcion','tabla':table,'columna':column[1] if column else None,'errno':getattr(exc,'errno',None)}),flush=True)
            target.rollback()
            raise
        return "importado"


def run(path, apply=False, charset="WIN1252", receive=None, quality_context=None):
    path = Path(path)
    if path.suffix.lower() != ".fdb" or not path.is_file():
        raise ValueError("Indicá un archivo FDB existente.")
    columns = expected_columns()
    if set(columns) != set(TABLES) or not all(columns.values()):
        raise RuntimeError("El esquema de ensayo no coincide con el inventario esperado.")
    digest = file_digest(path)
    with tempfile.TemporaryDirectory(prefix="fletes-") as work:
        os.chmod(work, 0o750)
        snapshot = Path(work) / "origen.fdb"
        shutil.copyfile(path, snapshot)
        os.chmod(snapshot, 0o660)
        if digest != file_digest(snapshot) or digest != file_digest(path):
            raise ValueError("El archivo cambió durante la copia. Usá un respaldo cerrado.")
        with closing(firebirdsql.connect(
            host=os.environ.get("FLETES_FB_HOST","127.0.0.1"), port=int(os.environ.get("FLETES_FB_PORT", "3050")),
            database=str(snapshot), user=os.environ["FLETES_FB_USER"],
            password=os.environ["FLETES_FB_PASSWORD"], charset=charset, timeout=15,
            isolation_level=firebirdsql.ISOLATION_LEVEL_READ_COMMITED_RO,
        )) as origin, closing(origin.cursor()) as source:
            source.execute("SELECT TRIM(RDB$RELATION_NAME) FROM RDB$RELATIONS WHERE COALESCE(RDB$SYSTEM_FLAG,0)=0 AND RDB$VIEW_BLR IS NULL")
            actual_tables={r[0] for r in source.fetchall()}
            schema_name='mysql-extended.sql' if actual_tables==set(expected_columns('mysql-extended.sql')) else 'mysql-staging.sql'
            columns=expected_columns(schema_name)
            tables=tuple(columns)
            differences = inspect_source(source, columns)
            result = {"sha256": digest, "charset": charset, "esquema": differences}
            differences["tipos_diferentes"] = inspect_types(source, columns, schema_name)
            keys = inspect_keys(source, columns, schema_name)
            differences["claves_diferentes"] = keys if any(keys.values()) else {}
            differences["unicidad_diferente"]=inspect_unique(source,schema_name)
            absent = differences["columnas_faltantes"]
            other_changes = any(value for key, value in differences.items() if key not in ("columnas_faltantes", "claves_diferentes"))
            early_keys = {'pk_faltantes': [('LIQUIDACIONES', 'LIQUIDACION_ID')], 'pk_adicionales': [], 'fk_faltantes': [('LIQUIDACIONES', 'PRESTADOR_ID', 'PRESTADORES', 'PRESTADOR_ID')], 'fk_adicionales': []}
            key_changes = differences['claves_diferentes']
            known_keys = (not absent and not key_changes) or (absent == EARLY_MISSING and key_changes == early_keys)
            if other_changes or not known_keys or (absent and absent != EARLY_MISSING):
                return dict(result, estado="requiere_mapeo")
            if absent:
                columns = {
                    table: tuple(field for field in fields if field not in absent.get(table, ()))
                    for table, fields in columns.items()
                }
            result["perfil"] = "fletes_25_tablas" if schema_name=="mysql-extended.sql" else ("prueba_temprana" if absent else "fletes_14_tablas")
            counts = {table: reconcile(source, table, columns[table]) for table in tables}
            if not apply:
                for table in tables:
                    rows = sum(len(batch) for batch in read_rows(source, table, columns[table]))
                    if rows != counts[table]["filas"]:
                        raise RuntimeError(f"El conteo no coincide con las filas leídas de {table}.")
            hashes = {table: fingerprints(source, table, tuple(field if field in columns[table] else 'NULL' for field in expected_columns(schema_name)[table])) for table in tables}
            result.update(tablas=counts,huellas_filas=hashes,columnas_completadas_null=absent)
            if receive:result['calidad']=receive(source,columns,result,schema_name)
            if apply:
                if not quality_context or quality_context.get('version')!='relevamiento-2-v4' or not quality_context.get('recepcion_integra') or quality_context.get('bloqueos'):
                    raise ValueError('CALIDAD_REQUIERE_REVISION')
                result['calidad']=quality_context
            state = import_mysql(source, columns, digest, counts, schema_name) if apply else 'diagnostico'
            return dict(result,estado=state)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo", type=Path)
    parser.add_argument("--charset", default="WIN1252")
    parser.add_argument("--aplicar", action="store_true", help="Carga un esquema MySQL dedicado.")
    args = parser.parse_args()
    result = run(args.archivo, args.aplicar, args.charset)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 2 if result["estado"] == "requiere_mapeo" else 0


if __name__ == "__main__":
    raise SystemExit(main())

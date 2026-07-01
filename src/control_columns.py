"""
src/control_columns.py

Migración para agregar y poblar columnas de control en tablas raw existentes.

Columnas de control:
- _row_hash: hash SHA256 calculado a partir de las columnas de datos originales.
- _excel_row_number: posición de fila heredada; para tablas ya cargadas se asigna según orden físico aproximado.
"""

from sqlalchemy import text
from sqlalchemy.engine import Engine


CONTROL_COLUMNS = {"_row_hash", "_excel_row_number"}


def ensure_control_columns_exist(
    engine: Engine,
    schema: str,
    table: str,
) -> None:
    """
    Agrega las columnas de control si no existen.
    """
    with engine.begin() as conn:
        conn.execute(
            text(f'''
                ALTER TABLE "{schema}"."{table}"
                ADD COLUMN IF NOT EXISTS "_row_hash" TEXT;
            ''')
        )

        conn.execute(
            text(f'''
                ALTER TABLE "{schema}"."{table}"
                ADD COLUMN IF NOT EXISTS "_excel_row_number" TEXT;
            ''')
        )

    print(f"Columnas de control verificadas/agregadas en {schema}.{table}")

def get_data_columns(
    engine: Engine,
    schema: str,
    table: str,
) -> list[str]:
    """
    Obtiene las columnas de datos originales de la tabla.

    Excluye las columnas de control:
    - _row_hash
    - _excel_row_number

    El orden de columnas se conserva según ordinal_position,
    porque el hash por fila depende del orden de los valores.
    """
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = :schema
                  AND table_name = :table
                ORDER BY ordinal_position;
            """),
            {"schema": schema, "table": table},
        ).fetchall()

    data_columns = [
        row.column_name
        for row in rows
        if row.column_name not in CONTROL_COLUMNS
    ]

    if not data_columns:
        raise RuntimeError(
            f"No se encontraron columnas de datos en {schema}.{table}."
        )

    return data_columns

def backfill_control_columns(
    engine: Engine,
    schema: str,
    table: str,
    data_columns: list[str],
) -> None:
    """
    Pobla las columnas de control para filas existentes.

    _row_hash:
        Calcula SHA256 concatenando las columnas de datos originales
        en el mismo orden en que aparecen en la tabla.

    _excel_row_number:
        Para tablas ya cargadas, asigna una posición aproximada basada
        en row_number() sobre ctid. No representa necesariamente la fila
        original exacta del Excel, pero sirve como trazabilidad interna.
    """
    quoted_columns = [
        f'COALESCE("{column}", \'\')'
        for column in data_columns
    ]

    concatenated_columns = " || '||' || ".join(quoted_columns)

    sql = f'''
        WITH numbered_rows AS (
            SELECT
                ctid,
                row_number() OVER (ORDER BY ctid) + 1 AS generated_excel_row_number
            FROM "{schema}"."{table}"
        )
        UPDATE "{schema}"."{table}" AS target
        SET
            "_row_hash" = encode(
                digest(({concatenated_columns})::bytea, 'sha256'),
                'hex'
            ),
            "_excel_row_number" = numbered_rows.generated_excel_row_number::text
        FROM numbered_rows
        WHERE target.ctid = numbered_rows.ctid;
    '''

    with engine.begin() as conn:
        conn.execute(text('CREATE EXTENSION IF NOT EXISTS pgcrypto;'))
        conn.execute(text(sql))

    print(f"Columnas de control pobladas en {schema}.{table}")
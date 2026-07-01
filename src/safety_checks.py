"""
src/safety_checks.py

Controles de seguridad para cargas manuales:
- Calcular hash del archivo completo.
- Crear tabla de control de cargas.
- Bloquear si el archivo ya fue cargado.
"""

from pathlib import Path
import hashlib

from sqlalchemy import text
from sqlalchemy.engine import Engine

import pandas as pd


def calculate_file_hash(file_path: Path, algorithm: str = "sha256") -> str:
    """
    Calcula el hash del archivo completo.

    Args:
        file_path: ruta del archivo origen.
        algorithm: algoritmo de hash. Por defecto sha256.

    Returns:
        Hash hexadecimal del archivo.
    """
    hash_obj = hashlib.new(algorithm)

    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            hash_obj.update(chunk)

    return hash_obj.hexdigest()


def ensure_load_control_table(engine: Engine, control_schema: str = "raw") -> None:
    """
    Crea la tabla de control de cargas si no existe.
    """
    with engine.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{control_schema}";'))

        conn.execute(text(f'''
            CREATE TABLE IF NOT EXISTS "{control_schema}"."load_control" (
                load_id BIGSERIAL PRIMARY KEY,
                source_file_name TEXT NOT NULL,
                source_file_path TEXT NOT NULL,
                source_file_hash TEXT NOT NULL,
                target_schema TEXT NOT NULL,
                target_table TEXT NOT NULL,
                sheet_name TEXT NOT NULL,
                row_count INTEGER,
                column_count INTEGER,
                status TEXT NOT NULL,
                loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (source_file_hash, target_schema, target_table, sheet_name)
            );
        '''))


def check_file_not_already_loaded(
    engine: Engine,
    file_hash: str,
    target_schema: str,
    target_table: str,
    sheet_name: str,
    control_schema: str = "raw",
) -> None:
    """
    Bloquea la carga si el mismo archivo ya fue cargado exitosamente
    para la misma tabla y hoja.
    """
    with engine.connect() as conn:
        existing_load = conn.execute(
            text(f'''
                SELECT
                    load_id,
                    source_file_name,
                    source_file_path,
                    loaded_at,
                    row_count,
                    column_count,
                    status
                FROM "{control_schema}"."load_control"
                WHERE source_file_hash = :file_hash
                  AND target_schema = :target_schema
                  AND target_table = :target_table
                  AND sheet_name = :sheet_name
                  AND status = 'SUCCESS'
                LIMIT 1;
            '''),
            {
                "file_hash": file_hash,
                "target_schema": target_schema,
                "target_table": target_table,
                "sheet_name": sheet_name,
            },
        ).mappings().first()

    if existing_load:
        raise RuntimeError(
            "\nCarga bloqueada: este archivo ya fue cargado anteriormente.\n"
            f"load_id: {existing_load['load_id']}\n"
            f"archivo: {existing_load['source_file_name']}\n"
            f"ruta: {existing_load['source_file_path']}\n"
            f"fecha carga: {existing_load['loaded_at']}\n"
            f"filas: {existing_load['row_count']}\n"
            f"columnas: {existing_load['column_count']}"
        )


def register_successful_load(
    engine: Engine,
    file_path: Path,
    file_hash: str,
    target_schema: str,
    target_table: str,
    sheet_name: str,
    row_count: int,
    column_count: int,
    control_schema: str = "raw",
) -> None:
    """
    Registra una carga exitosa en la tabla de control.
    """
    with engine.begin() as conn:
        conn.execute(
            text(f'''
                INSERT INTO "{control_schema}"."load_control" (
                    source_file_name,
                    source_file_path,
                    source_file_hash,
                    target_schema,
                    target_table,
                    sheet_name,
                    row_count,
                    column_count,
                    status
                )
                VALUES (
                    :source_file_name,
                    :source_file_path,
                    :source_file_hash,
                    :target_schema,
                    :target_table,
                    :sheet_name,
                    :row_count,
                    :column_count,
                    'SUCCESS'
                );
            '''),
            {
                "source_file_name": file_path.name,
                "source_file_path": str(file_path),
                "source_file_hash": file_hash,
                "target_schema": target_schema,
                "target_table": target_table,
                "sheet_name": sheet_name,
                "row_count": row_count,
                "column_count": column_count,
            },
        )

def calculate_row_hashes(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula un hash SHA256 por cada fila del DataFrame.

    La función:
    - Convierte cada valor a texto.
    - Reemplaza nulos por cadena vacía.
    - Concatena los valores de la fila en orden de columnas.
    - Calcula un hash SHA256.
    - Agrega dos columnas técnicas:
        _row_hash
        _excel_row_number
    """
    df_hashed = df.copy()

    data_as_text = df_hashed.fillna("").astype(str)

    row_strings = data_as_text.apply(
        lambda row: "||".join(row.values),
        axis=1,
    )

    df_hashed["_row_hash"] = row_strings.apply(
        lambda value: hashlib.sha256(value.encode("utf-8")).hexdigest()
    )

    df_hashed["_excel_row_number"] = df_hashed.index + 2

    return df_hashed


def check_internal_duplicate_rows(df: pd.DataFrame) -> None:
    """
    Bloquea la carga si el archivo contiene filas duplicadas internamente.

    Usa la columna _row_hash.
    Reporta las posiciones reales de las filas en Excel.
    """
    duplicated = df[df["_row_hash"].duplicated(keep=False)].copy()

    if duplicated.empty:
        print("No se encontraron filas duplicadas internas en el Excel.")
        return

    duplicate_report = (
        duplicated[["_row_hash", "_excel_row_number"]]
        .sort_values(["_row_hash", "_excel_row_number"])
        .groupby("_row_hash")["_excel_row_number"]
        .apply(list)
        .reset_index()
    )

    print("=== INTERNAL DUPLICATE ROWS FOUND ===")
    print("Se encontraron filas duplicadas dentro del archivo Excel.")
    print()
    print(duplicate_report)

    raise RuntimeError(
        "Carga bloqueada: el archivo contiene filas duplicadas internas. "
        "Revisa las posiciones reportadas antes de reintentar."
    )

def check_existing_row_hashes_in_target(
    df: pd.DataFrame,
    engine: Engine,
    target_schema: str,
    target_table: str,
) -> None:
    """
    Bloquea la carga si alguna fila del archivo ya existe en la tabla destino.

    Compara la columna _row_hash del DataFrame contra la columna _row_hash
    existente en PostgreSQL.

    Reporta:
    - número real de fila en Excel
    - hash de fila duplicado
    """
    with engine.connect() as conn:
        table_exists = conn.execute(
            text("""
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.tables
                    WHERE table_schema = :schema
                      AND table_name = :table
                );
            """),
            {"schema": target_schema, "table": target_table},
        ).scalar()

        if not table_exists:
            print("La tabla destino no existe todavía. No hay filas previas contra las cuales comparar.")
            return

        row_hash_column_exists = conn.execute(
            text("""
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.columns
                    WHERE table_schema = :schema
                      AND table_name = :table
                      AND column_name = '_row_hash'
                );
            """),
            {"schema": target_schema, "table": target_table},
        ).scalar()

        if not row_hash_column_exists:
            print("La tabla destino existe, pero no tiene columna _row_hash. No se puede comparar contra filas previas.")
            return

        existing_hashes = conn.execute(
            text(f'''
                SELECT "_row_hash"
                FROM "{target_schema}"."{target_table}"
                WHERE "_row_hash" IS NOT NULL;
            ''')
        ).scalars().all()

    existing_hashes_set = set(existing_hashes)

    duplicated_against_db = df[df["_row_hash"].isin(existing_hashes_set)].copy()

    if duplicated_against_db.empty:
        print("No se encontraron filas ya existentes en PostgreSQL.")
        return

    duplicate_report = duplicated_against_db[
        ["_excel_row_number", "_row_hash"]
    ].sort_values("_excel_row_number")

    print("=== EXISTING ROWS FOUND IN POSTGRESQL ===")
    print("Se encontraron filas del Excel que ya existen en la tabla destino.")
    print()
    print(duplicate_report)

    raise RuntimeError(
        "Carga bloqueada: el archivo contiene filas que ya existen en PostgreSQL. "
        "Revisa las posiciones reportadas antes de reintentar."
    )
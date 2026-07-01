"""
src/postgres_loader.py

Funciones para:
- Confirmar parámetros de carga.
- Cargar DataFrame a PostgreSQL.
- Verificar la tabla cargada.
- Consultar una muestra desde PostgreSQL.
"""

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.types import Text


def confirm_data_and_load_parameters(
    df: pd.DataFrame,
    params: dict,
    source_path,
    sheet_name: str | None = None,
) -> None:
    """
    Muestra una confirmación final antes de cargar datos.
    """
    target_schema = params["target"]["schema"]
    target_table = params["target"]["table"]
    if_exists = params["target"]["if_exists"]
    include_index = params["load"]["include_index"]

    valid_if_exists_options = {"fail", "replace", "append"}

    if if_exists not in valid_if_exists_options:
        raise ValueError(
            f"Valor inválido para target.if_exists: {if_exists}. "
            f"Debe ser uno de: {valid_if_exists_options}"
        )

    print("=== CONFIRM DATA AND LOAD PARAMETERS ===")
    print()
    print("Origen:")
    print(f"- Archivo: {source_path}")
    print(f"- Hoja:          {sheet_name}")
    print()
    print("Destino PostgreSQL:")
    print(f"- Schema:        {target_schema}")
    print(f"- Tabla:         {target_table}")
    print(f"- Tabla completa:{target_schema}.{target_table}")
    print()
    print("Modo de carga:")
    print(f"- if_exists:     {if_exists}")
    print(f"- include_index: {include_index}")
    print()
    print("Datos a cargar:")
    print(f"- Filas:         {len(df)}")
    print(f"- Columnas:      {len(df.columns)}")
    print()
    print("Columnas:")
    for i, col in enumerate(df.columns, start=1):
        print(f"{i:02d}. {col}")

    print()
    if if_exists == "replace":
        print("ADVERTENCIA: target.if_exists = 'replace'.")
        print("Si la tabla existe, será eliminada y recreada.")
    elif if_exists == "append":
        print("ADVERTENCIA: target.if_exists = 'append'.")
        print("Los datos serán agregados a la tabla existente.")
    else:
        print("target.if_exists = 'fail'.")
        print("La carga fallará si la tabla ya existe.")


def load_dataframe_to_postgresql_as_text(
    df: pd.DataFrame,
    engine: Engine,
    params: dict,
) -> None:
    """
    Carga el DataFrame en PostgreSQL forzando todas las columnas como TEXT.
    """
    target_schema = params["target"]["schema"]
    target_table = params["target"]["table"]
    if_exists = params["target"]["if_exists"]
    include_index = params["load"]["include_index"]

    column_types = {
        column_name: Text()
        for column_name in df.columns
    }

    df.to_sql(
        name=target_table,
        con=engine,
        schema=target_schema,
        if_exists=if_exists,
        index=include_index,
        dtype=column_types,
    )

    print("=== LOAD DATAFRAME TO POSTGRESQL AS TEXT ===")
    print(f"Tabla cargada: {target_schema}.{target_table}")
    print(f"Filas cargadas: {len(df)}")
    print(f"Columnas cargadas: {len(df.columns)}")
    print()
    print("Todas las columnas fueron enviadas a PostgreSQL como TEXT.")


def verify_postgresql_loaded_table(
    df: pd.DataFrame,
    engine: Engine,
    params: dict,
) -> None:
    """
    Verifica que la tabla exista, cuenta filas y muestra tipos de columnas.
    """
    target_schema = params["target"]["schema"]
    target_table = params["target"]["table"]

    with engine.connect() as conn:
        table_exists_after_load = conn.execute(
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

        row_count = conn.execute(
            text(f'SELECT COUNT(*) FROM "{target_schema}"."{target_table}";')
        ).scalar()

        columns_info = conn.execute(
            text("""
                SELECT
                    column_name,
                    data_type,
                    is_nullable
                FROM information_schema.columns
                WHERE table_schema = :schema
                  AND table_name = :table
                ORDER BY ordinal_position;
            """),
            {"schema": target_schema, "table": target_table},
        ).fetchall()

    print("=== VERIFY POSTGRESQL LOADED TABLE ===")
    print(f"Tabla destino: {target_schema}.{target_table}")
    print(f"¿Existe?: {table_exists_after_load}")
    print(f"Filas en PostgreSQL: {row_count}")
    print(f"Filas esperadas desde df: {len(df)}")
    print()

    print("Columnas en PostgreSQL:")
    for col in columns_info:
        print(f"- {col.column_name}: {col.data_type}, nullable={col.is_nullable}")


def preview_loaded_data_from_postgresql(
    engine: Engine,
    params: dict,
    limit: int = 10,
) -> pd.DataFrame:
    """
    Consulta una muestra de la tabla cargada desde PostgreSQL.

    Returns:
        df_preview: muestra consultada desde PostgreSQL.
    """
    target_schema = params["target"]["schema"]
    target_table = params["target"]["table"]

    query = text(f'''
        SELECT *
        FROM "{target_schema}"."{target_table}"
        LIMIT {limit};
    ''')

    df_preview = pd.read_sql_query(query, con=engine)

    print("=== PREVIEW LOADED DATA FROM POSTGRESQL ===")
    print(f"Tabla consultada: {target_schema}.{target_table}")
    print(f"Filas mostradas: {len(df_preview)}")
    print()
    print(df_preview)

    return df_preview
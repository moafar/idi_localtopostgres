"""
src/db.py

Funciones relacionadas con PostgreSQL:
- Crear engine SQLAlchemy.
- Verificar conexión.
- Crear schema destino si no existe.
- Verificar si la tabla destino existe.
"""

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


def create_postgres_engine(db_config: dict) -> Engine:
    """
    Crea un engine SQLAlchemy para PostgreSQL.

    Se fuerza client_encoding=UTF8 porque la base puede estar en WIN1252,
    pero Python trabaja internamente con Unicode.
    """
    connection_url = (
        f"postgresql+psycopg2://{db_config['user']}:{db_config['password']}"
        f"@{db_config['host']}:{db_config['port']}/{db_config['database']}"
    )

    return create_engine(
        connection_url,
        connect_args={"options": "-c client_encoding=UTF8"},
    )


def check_database_connection_and_target_table(
    engine: Engine,
    db_config: dict,
    target_schema: str,
    target_table: str,
) -> bool:
    """
    Verifica conexión, crea schema destino si no existe
    e informa si la tabla destino ya existe.
    """
    with engine.begin() as conn:
        postgres_version = conn.execute(text("SELECT version();")).scalar()

        conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{target_schema}";'))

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

    print("=== CHECK DATABASE CONNECTION AND TARGET TABLE ===")
    print("PostgreSQL conectado correctamente.")
    print(f"Versión: {postgres_version}")
    print()
    print(f"Base de datos: {db_config['database']}")
    print(f"Schema destino: {target_schema}")
    print("Schema verificado o creado correctamente.")
    print()
    print(f"Tabla destino: {target_schema}.{target_table}")
    print(f"¿La tabla ya existe?: {table_exists}")
    print()
    print("Parámetros de conexión cargados:")
    print({k: v for k, v in db_config.items() if k != "password"})

    return table_exists
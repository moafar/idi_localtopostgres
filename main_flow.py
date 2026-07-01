"""
main.py

Orquesta el flujo completo de carga CSV o Excel → PostgreSQL.

Flujo:
1. Cargar configuración.
2. Crear conexión a PostgreSQL.
3. Verificar conexión, schema y tabla destino.
4. Verificar archivos locales y hash del archivo.
5. Leer, limpiar y validar datos origen.
6. Confirmar parámetros de carga.
7. Cargar tabla en PostgreSQL.
8. Verificar tabla cargada.
9. Consultar muestra final.
"""

import argparse

from src.config_loader import load_config
from src.db import create_postgres_engine, check_database_connection_and_target_table
from src.file_checks import check_local_configuration_and_required_files

# Importa funciones propias para leer CSV o Excel, limpiar y validar la estructura.
from src.source_reader import (
    read_source_as_text,
    remove_empty_rows_and_columns,
    visual_validate_source_file_structure,
)

# Importa funciones propias para cargar datos a PostgreSQL y verificar la carga.
from src.postgres_loader import (
    confirm_data_and_load_parameters,
    load_dataframe_to_postgresql_as_text,
    verify_postgresql_loaded_table,
    preview_loaded_data_from_postgresql,
)

# Controles de seguridad propios para evitar cargas duplicadas por archivo y por fila.
from src.safety_checks import (
    calculate_file_hash,
    ensure_load_control_table,
    check_file_not_already_loaded,
    register_successful_load,
    calculate_row_hashes,
    check_internal_duplicate_rows,
    check_existing_row_hashes_in_target,
)


TOTAL_STEPS = 9

def parse_arguments() -> argparse.Namespace:
    """
    Lee el nombre lógico del flujo desde la línea de comandos.

    Ejemplo:
        python main.py --flow llee_centreprova
    """
    description=(
        "Carga un archivo CSV, XLS o XLSX a PostgreSQL usando "
        "la configuración YAML asociada a un flujo."
    )

    parser = argparse.ArgumentParser(description=description)

    parser.add_argument(
        "--flow",
        required=True,
        help="Nombre del flujo sin extensión. Ejemplo: llee_centreprova",
    )

    return parser.parse_args()



def ask_to_continue(
    step_number: int,
    step_name: str,
    details: str | None = None,
) -> None:
    """
    Muestra el paso que se va a ejecutar y pide confirmación.

    Para continuar, el usuario debe digitar 1.
    Cualquier otra entrada cancela el proceso.
    """
    print()
    print("=" * 72)
    print(f"{step_number}/{TOTAL_STEPS} · {step_name}")

    if details:
        print("-" * 72)
        print(details)

    print("=" * 72)

    confirmation = input("Digite 1 para continuar; cualquier otra tecla cancela: ")

    if confirmation.strip() != "1":
        print("Proceso cancelado por el usuario.")
        raise SystemExit(0)


def print_step_result(title: str, lines: list[str]) -> None:
    """
    Imprime un resultado breve y uniforme después de cada paso.
    """
    print()
    print(f"OK · {title}")
    for line in lines:
        print(f"- {line}")


def main() -> None:
    """Ejecuta el proceso completo de carga CSV o Excel → PostgreSQL."""
    args = parse_arguments()
    params_filename = f"{args.flow}.yaml"

    # ------------------------------------------------------------------
    # 1. Cargar configuración
    # ------------------------------------------------------------------

    ask_to_continue(
        step_number=1,
        step_name="Cargar configuración",
        details=(
            "Se leerán los archivos de configuración:\n"
            "- config/db_connection.env\n"
            f"- config/{params_filename}"
        ),
    )

    db_config, params, db_env_path, params_path = load_config(
        params_filename
    )

    target_schema = params["target"]["schema"]
    target_table = params["target"]["table"]
    if_exists = params["target"]["if_exists"]
    include_index = params["load"]["include_index"]
    sheet_name = params["source"].get("sheet_name")
    header_row = params["source"].get("header_row", 1)
    column_names = params["source"].get("column_names")
    csv_separator = params["source"].get("csv_separator", ",")
    csv_encoding = params["source"].get("csv_encoding", "utf-8")
    flow_name = params.get("flow", {}).get("name", args.flow)

    print_step_result(
        title="Configuración cargada",
        lines=[
            f"Flujo: {flow_name}",
            f"Archivo YAML: {params_path.name}",
            f"Base de datos: {db_config['database']}",
            f"Destino: {target_schema}.{target_table}",
            (
                f"Hoja Excel: {sheet_name}"
                if sheet_name is not None
                else "Archivo CSV: no aplica hoja"
            ),
            f"Fila de encabezados: {header_row}",
            (
                f"Nombres de columnas definidos en YAML: "
                f"{len(column_names)}"
                if column_names
                else "Nombres de columnas tomados del archivo"
            ),
            f"Modo de carga: {if_exists}",
        ],
    )

    # ------------------------------------------------------------------
    # 2. Crear conexión a PostgreSQL
    # ------------------------------------------------------------------

    ask_to_continue(
        step_number=2,
        step_name="Crear conexión a PostgreSQL",
        details=(
            f"Base de datos: {db_config['database']}\n"
            f"Host: {db_config['host']}:{db_config['port']}\n"
            "Se forzará client_encoding=UTF8."
        ),
    )

    engine = create_postgres_engine(db_config)

    # Asegura que exista la tabla de control de cargas.
    ensure_load_control_table(
        engine=engine,
        control_schema=target_schema,
    )

    print_step_result(
        title="Conexión creada",
        lines=[
            f"Base de datos: {db_config['database']}",
            "Tabla de control verificada",
            "client_encoding=UTF8 activado",
        ],
    )

    # ------------------------------------------------------------------
    # 3. Verificar conexión, schema y tabla destino
    # ------------------------------------------------------------------

    ask_to_continue(
        step_number=3,
        step_name="Verificar conexión, schema y tabla destino",
        details=(
            f"Base de datos: {db_config['database']}\n"
            f"Schema destino: {target_schema}\n"
            f"Tabla destino: {target_table}"
        ),
    )

    table_exists = check_database_connection_and_target_table(
        engine=engine,
        db_config=db_config,
        target_schema=target_schema,
        target_table=target_table,
    )

    print_step_result(
        title="Conexión y destino verificados",
        lines=[
            f"Schema disponible: {target_schema}",
            f"Tabla existe antes de cargar: {table_exists}",
        ],
    )

    # ------------------------------------------------------------------
    # 4. Verificar archivos locales y hash del archivo
    # ------------------------------------------------------------------

    ask_to_continue(
        step_number=4,
        step_name="Verificar archivos locales y hash del archivo",
        details=(
            "Se comprobará la existencia de:\n"
            "- Archivo .env\n"
            "- Archivo YAML\n"
            "- Archivo origen CSV, XLS o XLSX\n\n"
            "También se calculará el hash SHA256 del archivo origen."
        ),
    )

    source_path = check_local_configuration_and_required_files(
        params=params,
        db_env_path=db_env_path,
        params_path=params_path,
    )

    control_sheet_name = sheet_name if sheet_name is not None else "__CSV__"

    # Calcula el hash SHA256 del archivo origen completo.
    file_hash = calculate_file_hash(source_path)

    if params.get("safety", {}).get("block_if_file_already_loaded", False):
        check_file_not_already_loaded(
            engine=engine,
            file_hash=file_hash,
            target_schema=target_schema,
            target_table=target_table,
            sheet_name=control_sheet_name,
            control_schema=target_schema,
        )
        file_hash_status = "Archivo no cargado previamente para esta tabla"
    else:
        file_hash_status = "Control de archivo ya cargado desactivado"

    print_step_result(
        title="Archivos y hash verificados",
        lines=[
            f"Archivo: {source_path}",
            f"SHA256: {file_hash}",
            file_hash_status,
        ],
    )

    # ------------------------------------------------------------------
    # 5. Leer, limpiar y validar datos origen
    # ------------------------------------------------------------------

    ask_to_continue(
        step_number=5,
        step_name="Leer, limpiar y validar datos origen",
        details=(
            f"Archivo: {source_path}\n"
            f"Hoja: {sheet_name if sheet_name is not None else 'No aplica'}\n\n"
            "Acciones:\n"
            "- Leer el archivo origen con dtype=str\n"
            "- Eliminar filas y columnas completamente vacías\n"
            "- Crear hashes y columnas técnicas de trazabilidad\n"
            "- Validar duplicados según configuración\n"
            "- Mostrar estructura del DataFrame final"
        ),
    )

    df = read_source_as_text(
        source_path=source_path,
        sheet_name=sheet_name,
        header_row=header_row,
        column_names=column_names,
        csv_separator=csv_separator,
        csv_encoding=csv_encoding,
    )

    # Elimina filas y columnas completamente vacías antes de calcular hashes.
    df = remove_empty_rows_and_columns(df)

    # Calcula hash por fila y agrega columnas técnicas para trazabilidad y control de duplicados.
    df = calculate_row_hashes(df)

    if params.get("safety", {}).get("block_if_duplicate_rows_found", False):
        # Bloquea la carga si el archivo origen contiene filas duplicadas internas.
        check_internal_duplicate_rows(df)

        # Bloquea la carga si alguna fila ya existe en PostgreSQL.
        if if_exists != "replace":
            check_existing_row_hashes_in_target(
                df=df,
                engine=engine,
                target_schema=target_schema,
                target_table=target_table,
            )
        else:
            print(
                "Validación contra filas existentes omitida: "
                "el modo de carga es replace."
            )

        duplicate_status = "Validación estricta de duplicados aplicada"
    else:
        duplicate_status = "Validación estricta de duplicados desactivada"

    structure_summary = visual_validate_source_file_structure(
        df=df,
        source_path=source_path,
        sheet_name=sheet_name,
    )

    total_nulls = int(structure_summary["nulls"].sum())
    columns_with_nulls = int((structure_summary["nulls"] > 0).sum())

    print_step_result(
        title="Datos origen listos",
        lines=[
            f"Filas finales: {len(df)}",
            f"Columnas finales: {len(df.columns)}",
            f"Valores nulos: {total_nulls}",
            f"Columnas con nulos: {columns_with_nulls}",
            duplicate_status,
        ],
    )

    # ------------------------------------------------------------------
    # 6. Confirmar parámetros de carga
    # ------------------------------------------------------------------

    ask_to_continue(
        step_number=6,
        step_name="Confirmar parámetros de carga",
        details=(
            f"Base de datos: {db_config['database']}\n"
            f"Destino: {target_schema}.{target_table}\n"
            f"Modo: {if_exists}\n"
            f"Filas a cargar: {len(df)}\n"
            f"Columnas a cargar: {len(df.columns)}"
        ),
    )

    confirm_data_and_load_parameters(
        df=df,
        params=params,
        source_path=source_path,
        sheet_name=sheet_name,
    )

    print_step_result(
        title="Parámetros confirmados",
        lines=[
            f"Destino: {target_schema}.{target_table}",
            f"if_exists: {if_exists}",
            f"include_index: {include_index}",
            f"Columnas SQL: TEXT",
        ],
    )

    # ------------------------------------------------------------------
    # 7. Cargar tabla en PostgreSQL
    # ------------------------------------------------------------------

    ask_to_continue(
        step_number=7,
        step_name="Cargar tabla en PostgreSQL",
        details=(
            f"Destino: {target_schema}.{target_table}\n"
            f"Modo: {if_exists}\n"
            f"Filas: {len(df)}\n"
            f"Columnas: {len(df.columns)}\n"
            "Columnas SQL: TEXT\n\n"
            "Advertencia: si if_exists=replace y la tabla existe, "
            "será eliminada y recreada."
        ),
    )

    load_dataframe_to_postgresql_as_text(
        df=df,
        engine=engine,
        params=params,
    )

    # Registra la carga como exitosa en la tabla de control.
    register_successful_load(
        engine=engine,
        file_path=source_path,
        file_hash=file_hash,
        target_schema=target_schema,
        target_table=target_table,
        sheet_name=control_sheet_name,
        row_count=len(df),
        column_count=len(df.columns),
        control_schema=target_schema,
    )

    print_step_result(
        title="Carga ejecutada",
        lines=[
            f"Tabla cargada: {target_schema}.{target_table}",
            f"Filas cargadas: {len(df)}",
            f"Columnas cargadas: {len(df.columns)}",
            "Carga registrada en tabla de control",
        ],
    )

    # ------------------------------------------------------------------
    # 8. Verificar tabla cargada
    # ------------------------------------------------------------------

    ask_to_continue(
        step_number=8,
        step_name="Verificar tabla cargada",
        details=(
            f"Base de datos: {db_config['database']}\n"
            f"Tabla: {target_schema}.{target_table}"
        ),
    )

    verify_postgresql_loaded_table(
        df=df,
        engine=engine,
        params=params,
    )

    print_step_result(
        title="Carga verificada",
        lines=[
            f"Tabla: {target_schema}.{target_table}",
            f"Filas esperadas: {len(df)}",
        ],
    )

    # ------------------------------------------------------------------
    # 9. Consultar muestra final
    # ------------------------------------------------------------------

    ask_to_continue(
        step_number=9,
        step_name="Consultar muestra final",
        details=(
            f"Tabla: {target_schema}.{target_table}\n"
            "Límite: 10 filas"
        ),
    )

    preview_loaded_data_from_postgresql(
        engine=engine,
        params=params,
        limit=10,
    )

    print()
    print("=" * 72)
    print("PROCESO COMPLETADO CORRECTAMENTE")
    print("-" * 72)
    print(f"Flujo: {flow_name}")
    print(f"Base de datos: {db_config['database']}")
    print(f"Tabla final: {target_schema}.{target_table}")
    print(f"Filas cargadas: {len(df)}")
    print(f"Columnas cargadas: {len(df.columns)}")
    print("=" * 72)


if __name__ == "__main__":
    main()

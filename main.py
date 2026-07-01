# main.py
"""
Orquesta la carga controlada de archivos CSV o Excel hacia PostgreSQL.

Este módulo coordina la configuración del flujo, la validación del archivo
origen, los controles de duplicados, la carga de todas las columnas como TEXT
y la verificación final de la tabla.

Antes de escribir en PostgreSQL, el usuario debe indicar y confirmar
explícitamente el esquema de destino (`raw` o `test`).

Uso:
    python main.py --flow <nombre_flujo> --schema <raw|test>
    python main.py --flow <nombre_flujo> --schema <raw|test> --preview

La instalación, la configuración YAML, la estructura del proyecto y el detalle
de los controles se documentan en README.md.
"""

import argparse
import io
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Callable, TypeVar

from src.config_loader import load_config
from src.db import (
    check_database_connection_and_target_table,
    create_postgres_engine,
)
from src.file_checks import check_local_configuration_and_required_files
from src.postgres_loader import (
    load_dataframe_to_postgresql_as_text,
    preview_loaded_data_from_postgresql,
    verify_postgresql_loaded_table,
)
from src.safety_checks import (
    calculate_file_hash,
    calculate_row_hashes,
    check_existing_row_hashes_in_target,
    check_file_not_already_loaded,
    check_internal_duplicate_rows,
    ensure_load_control_table,
    register_successful_load,
)
from src.source_reader import (
    read_source_as_text,
    remove_empty_rows_and_columns,
    visual_validate_source_file_structure,
)


T = TypeVar("T")
TOTAL_STAGES = 6


def parse_arguments() -> argparse.Namespace:
    """Lee los argumentos de ejecución."""
    parser = argparse.ArgumentParser(
        description="Carga un archivo CSV, XLS o XLSX a PostgreSQL."
    )

    parser.add_argument(
        "--flow",
        required=True,
        help="Nombre del flujo sin extensión. Ejemplo: llee_centreprova",
    )

    parser.add_argument(
        "--schema",
        required=True,
        choices=["raw", "test"],
        help="Esquema PostgreSQL de destino.",
    )

    parser.add_argument(
        "--preview",
        action="store_true",
        help="Muestra 10 filas de la tabla al finalizar.",
    )

    return parser.parse_args()


def stage(number: int, title: str) -> None:
    """Muestra el inicio de una etapa."""
    print(f"\n[{number}/{TOTAL_STAGES}] {title}")


def success(message: str) -> None:
    """Muestra un resultado satisfactorio."""
    print(f"  OK  {message}")


def info(label: str, value: Any) -> None:
    """Muestra un dato breve de contexto."""
    print(f"      {label}: {value}")


def warning(message: str) -> None:
    """Muestra una advertencia relevante."""
    print(f"  !   {message}")


def run_silently(
    function: Callable[..., T],
    *args: Any,
    **kwargs: Any,
) -> T:
    """
    Ejecuta una función ocultando mensajes internos no esenciales.

    Si ocurre un error, muestra la salida capturada antes de propagarlo.
    """
    captured_output = io.StringIO()

    try:
        with redirect_stdout(captured_output):
            return function(*args, **kwargs)
    except Exception:
        details = captured_output.getvalue().strip()

        if details:
            print("\nDetalle generado antes del error:")
            print(details)

        raise


def confirm_target_schema(target_schema: str) -> None:
    """Exige confirmar explícitamente el esquema de destino."""
    allowed_schemas = {"raw", "test"}

    if target_schema not in allowed_schemas:
        raise ValueError(
            f"Esquema no autorizado: {target_schema}. "
            f"Permitidos: {sorted(allowed_schemas)}"
        )

    print()
    print("=" * 56)
    print(f"ESQUEMA DESTINO: {target_schema.upper()}")
    print("=" * 56)

    confirmation = input(
        f"Escribe '{target_schema}' para confirmar el esquema destino: "
    ).strip()

    if confirmation != target_schema:
        raise SystemExit("Esquema no confirmado. Carga cancelada.")


def confirm_load(
    *,
    database: str,
    destination: str,
    mode: str,
    rows: int,
    columns: int,
    table_exists: bool,
) -> None:
    """Solicita confirmación antes de modificar PostgreSQL."""
    print("\nResumen de la carga")
    info("Base de datos", database)
    info("Destino", destination)
    info("Modo", mode)
    info("Datos", f"{rows:,} filas × {columns} columnas")

    if mode == "replace" and table_exists:
        warning("La tabla existente será eliminada y creada nuevamente.")

    answer = input("\nContinuar con la carga? [s/N]: ").strip().lower()

    if answer not in {"s", "si", "sí"}:
        raise SystemExit("Carga cancelada por el usuario.")


def main() -> None:
    """Ejecuta el flujo completo de carga."""
    args = parse_arguments()
    params_filename = f"{args.flow}.yaml"

    try:
        # 1. Configuración
        stage(1, "Configuración")

        db_config, params, db_env_path, params_path = run_silently(
            load_config,
            params_filename,
        )

        target_schema = args.schema
        target_table = params["target"]["table"]
        destination = f"{target_schema}.{target_table}"
        if_exists = params["target"]["if_exists"]

        source_type = params["source"]["type"]
        sheet_name = params["source"].get("sheet_name")
        header_row = params["source"].get("header_row", 1)
        column_names = params["source"].get("column_names")
        separator = params["source"].get("separator", ",")
        encoding = params["source"].get("encoding", "utf-8")

        flow_name = params.get("flow", {}).get("name", args.flow)

        success(f"Flujo '{flow_name}' cargado desde {params_path.name}")
        info("Tipo de fuente", source_type)
        info("Destino", destination)
        info("Modo", if_exists)

        # 2. Conexión y destino
        stage(2, "Conexión y destino")

        engine = run_silently(
            create_postgres_engine,
            db_config,
        )

        run_silently(
            ensure_load_control_table,
            engine=engine,
            control_schema=target_schema,
        )

        table_exists = run_silently(
            check_database_connection_and_target_table,
            engine=engine,
            db_config=db_config,
            target_schema=target_schema,
            target_table=target_table,
        )

        success(f"Conexión establecida con {db_config['database']}")
        info("Tabla existente", "sí" if table_exists else "no")

        # 3. Archivo origen
        stage(3, "Archivo origen")

        source_path = run_silently(
            check_local_configuration_and_required_files,
            params=params,
            db_env_path=db_env_path,
            params_path=params_path,
        )

        source_path = Path(source_path)
        file_hash = calculate_file_hash(source_path)

        control_sheet_name = (
            sheet_name
            if sheet_name is not None
            else "__CSV__"
        )

        file_control_enabled = params.get("safety", {}).get(
            "block_if_file_already_loaded",
            False,
        )

        if file_control_enabled:
            run_silently(
                check_file_not_already_loaded,
                engine=engine,
                file_hash=file_hash,
                target_schema=target_schema,
                target_table=target_table,
                sheet_name=control_sheet_name,
                control_schema=target_schema,
            )

        success(f"Archivo localizado: {source_path.name}")
        info("Tipo", source_type)
        info("Hoja", sheet_name or "no aplica")
        info(
            "Control de archivo repetido",
            "activo" if file_control_enabled else "inactivo",
        )
        info("SHA256", f"{file_hash[:12]}…")

        # 4. Lectura y validación
        stage(4, "Lectura y validación")

        dataframe = run_silently(
            read_source_as_text,
            source_path=source_path,
            sheet_name=sheet_name,
            header_row=header_row,
            column_names=column_names,
            separator=separator,
            encoding=encoding,
        )

        dataframe = run_silently(
            remove_empty_rows_and_columns,
            dataframe,
        )

        dataframe = run_silently(
            calculate_row_hashes,
            dataframe,
        )

        duplicate_control_enabled = params.get("safety", {}).get(
            "block_if_duplicate_rows_found",
            False,
        )

        database_duplicate_check = False

        if duplicate_control_enabled:
            run_silently(
                check_internal_duplicate_rows,
                dataframe,
            )

            if if_exists != "replace":
                run_silently(
                    check_existing_row_hashes_in_target,
                    df=dataframe,
                    engine=engine,
                    target_schema=target_schema,
                    target_table=target_table,
                )

                database_duplicate_check = True

        structure_summary = run_silently(
            visual_validate_source_file_structure,
            dataframe=dataframe,
            source_path=source_path,
            sheet_name=sheet_name,
        )

        total_nulls = int(structure_summary["nulls"].sum())
        columns_with_nulls = int(
            (structure_summary["nulls"] > 0).sum()
        )

        success(
            f"Datos preparados: "
            f"{len(dataframe):,} filas × "
            f"{len(dataframe.columns)} columnas"
        )

        info(
            "Valores nulos",
            f"{total_nulls:,} en {columns_with_nulls} columnas",
        )

        info(
            "Duplicados internos",
            (
                "validados"
                if duplicate_control_enabled
                else "control desactivado"
            ),
        )

        if duplicate_control_enabled:
            info(
                "Duplicados en destino",
                (
                    "validados"
                    if database_duplicate_check
                    else "no aplica con replace"
                ),
            )

        # Confirmación obligatoria del esquema
        confirm_target_schema(target_schema)

        # Confirmación general de la carga
        confirm_load(
            database=db_config["database"],
            destination=destination,
            mode=if_exists,
            rows=len(dataframe),
            columns=len(dataframe.columns),
            table_exists=table_exists,
        )

        # 5. Carga
        stage(5, "Carga en PostgreSQL")

        run_silently(
            load_dataframe_to_postgresql_as_text,
            df=dataframe,
            engine=engine,
            params=params,
            target_schema=target_schema,
        )

        success(
            f"{len(dataframe):,} filas cargadas en {destination}"
        )

        # 6. Verificación
        stage(6, "Verificación final")

        run_silently(
            verify_postgresql_loaded_table,
            df=dataframe,
            engine=engine,
            params=params,
            target_schema=target_schema,
        )

        run_silently(
            register_successful_load,
            engine=engine,
            file_path=source_path,
            file_hash=file_hash,
            target_schema=target_schema,
            target_table=target_table,
            sheet_name=control_sheet_name,
            row_count=len(dataframe),
            column_count=len(dataframe.columns),
            control_schema=target_schema,
        )

        success("Cantidad y estructura verificadas")

        if args.preview:
            print("\nMuestra de la tabla")

            preview_loaded_data_from_postgresql(
                engine=engine,
                params=params,
                limit=10,
                target_schema=target_schema,
            )

        print("\nCarga completada")
        info("Flujo", flow_name)
        info("Tabla", destination)
        info(
            "Resultado",
            (
                f"{len(dataframe):,} filas × "
                f"{len(dataframe.columns)} columnas"
            ),
        )

    except KeyboardInterrupt:
        raise SystemExit(
            "\nProceso interrumpido por el usuario."
        )
    except Exception as exc:
        print(f"\nERROR · {type(exc).__name__}: {exc}")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
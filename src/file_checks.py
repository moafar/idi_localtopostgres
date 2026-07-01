"""
src/file_checks.py

Validaciones locales:
- Existencia de archivos de configuración.
- Existencia del archivo origen.
- Formato permitido: CSV, XLS o XLSX.
- Presencia de parámetros mínimos en el archivo YAML.
"""

from pathlib import Path


SUPPORTED_EXTENSIONS = {".csv", ".xls", ".xlsx"}


def check_local_configuration_and_required_files(
    params: dict,
    db_env_path: Path,
    params_path: Path,
) -> Path:
    """
    Verifica los archivos requeridos y los parámetros mínimos.

    Returns:
        source_path: ruta absoluta al archivo origen.
    """
    project_root = db_env_path.parents[1]

    required_config_files = {
        "Archivo de credenciales": db_env_path,
        "Archivo de parámetros YAML": params_path,
    }

    missing_config_files = [
        f"{label}: {path}"
        for label, path in required_config_files.items()
        if not path.exists()
    ]

    if missing_config_files:
        raise FileNotFoundError(
            "Faltan archivos de configuración requeridos:\n"
            + "\n".join(missing_config_files)
        )

    required_params = [
        ("source", "type"),
        ("source", "path"),
        ("target", "table"),
        ("target", "if_exists"),
        ("load", "include_index"),
    ]

    missing_params = []

    for section, key in required_params:
        if section not in params or key not in params[section]:
            missing_params.append(f"{section}.{key}")

    if missing_params:
        raise KeyError(
            "Faltan parámetros obligatorios en el archivo YAML:\n"
            + "\n".join(missing_params)
        )

    source_path = Path(params["source"]["path"])

    if not source_path.is_absolute():
        source_path = project_root / source_path

    if not source_path.exists():
        raise FileNotFoundError(
            f"No existe el archivo origen: {source_path}"
        )

    extension = source_path.suffix.lower()

    source_type = params["source"]["type"].lower()

    if source_type not in {"csv", "excel"}:
        raise ValueError(
            f"Tipo de fuente no soportado: {source_type}. "
            "Valores permitidos: csv y excel."
        )

    if source_type == "csv" and extension != ".csv":
        raise ValueError(
            f"El tipo de fuente es csv, pero el archivo tiene extensión {extension}."
        )

    if source_type == "excel" and extension not in {".xls", ".xlsx"}:
        raise ValueError(
            f"El tipo de fuente es excel, pero el archivo tiene extensión {extension}."
        )

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Formato de archivo no soportado: {extension}\n"
            "Formatos permitidos: .csv, .xls y .xlsx"
        )

    sheet_name = params["source"].get("sheet_name")

    if extension in {".xls", ".xlsx"} and sheet_name is None:
        raise KeyError(
            "Para archivos Excel debe definirse source.sheet_name "
            "en el archivo YAML."
        )

    print("=== CHECK LOCAL CONFIGURATION AND REQUIRED FILES ===")
    print(f"PROJECT_ROOT: {project_root}")
    print()
    print("Archivos de configuración:")
    print(f"- db_connection.env existe: {db_env_path.exists()} -> {db_env_path}")
    print(f"- YAML existe:              {params_path.exists()} -> {params_path}")
    print()
    print("Archivo origen:")
    print(f"- Existe:   {source_path.exists()}")
    print(f"- Ruta:     {source_path}")
    print(f"- Formato:  {extension}")
    print()
    print("Parámetros principales:")
    print(f"- source.type:           {params['source']['type']}")
    print(f"- source.path:           {params['source']['path']}")
    if extension in {".xls", ".xlsx"}:
        print(f"- source.sheet_name:     {sheet_name}")

    print(f"- target.table:          {params['target']['table']}")
    print(f"- target.if_exists:      {params['target']['if_exists']}")
    print(f"- load.include_index:    {params['load']['include_index']}")

    return source_path
"""
src/config_loader.py

Carga la configuración del proyecto:
- Credenciales de PostgreSQL desde config/db_connection.env
- Parámetros de carga desde config/params.yaml
"""

from pathlib import Path
import os

import yaml
from dotenv import load_dotenv


def get_project_root() -> Path:
    """Devuelve la ruta raíz del proyecto."""
    return Path(__file__).resolve().parents[1]


def load_config(
    params_filename: str,
) -> tuple[dict, dict, Path, Path]:
    """
    Carga las credenciales de PostgreSQL y el YAML específico del flujo.

    Args:
        params_filename:
            Nombre del archivo YAML ubicado dentro de config/.
            Ejemplo: llee_centreprova.yaml

    Returns:
        db_config:
            Credenciales y parámetros de conexión a PostgreSQL.

        params:
            Configuración específica del flujo.

        db_env_path:
            Ruta absoluta al archivo db_connection.env.

        params_path:
            Ruta absoluta al YAML del flujo.
    """

    # Obtiene la raíz del proyecto.
    project_root = get_project_root()

    # Define la ruta del archivo de credenciales.
    db_env_path = project_root / "config" / "db_connection.env"

    # Define la ruta del YAML específico del flujo.
    params_path = project_root / "config" / params_filename

    # Verifica que exista el archivo de credenciales.
    if not db_env_path.exists():
        raise FileNotFoundError(
            f"No existe el archivo de credenciales: {db_env_path}"
        )

    # Verifica que exista el YAML solicitado.
    if not params_path.exists():
        raise FileNotFoundError(
            f"No existe el archivo de configuración del flujo: {params_path}"
        )

    # Carga las variables de entorno de PostgreSQL.
    load_dotenv(db_env_path)

    # Lee el YAML específico del flujo.
    with open(params_path, "r", encoding="utf-8") as file:
        params = yaml.safe_load(file)

    # Construye la configuración de conexión.
    db_config = {
        "host": os.getenv("POSTGRES_HOST"),
        "port": os.getenv("POSTGRES_PORT"),
        "database": os.getenv("POSTGRES_DB"),
        "user": os.getenv("POSTGRES_USER"),
        "password": os.getenv("POSTGRES_PASSWORD"),
        "schema": os.getenv("POSTGRES_SCHEMA"),
    }

    return db_config, params, db_env_path, params_path
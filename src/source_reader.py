# src/source_reader.py
"""Lee archivos CSV o Excel como texto y valida su estructura."""

from pathlib import Path

import pandas as pd


SUPPORTED_EXTENSIONS = {".csv", ".xls", ".xlsx"}


def read_source_as_text(
    source_path: Path | str,
    header_row: int | None = 1,
    sheet_name: str | int | None = None,
    column_names: list[str] | None = None,
    separator: str = ",",
    encoding: str = "utf-8",
) -> pd.DataFrame:
    """
    Lee un archivo CSV, XLS o XLSX y devuelve todas las columnas como texto.

    Parameters
    ----------
    source_path:
        Ruta del archivo origen.

    header_row:
        Número de fila humana donde están los encabezados.
        Por ejemplo, header_row=1 corresponde a la primera fila.
        Si el archivo no tiene encabezados, debe ser None.

    sheet_name:
        Nombre o posición de la hoja. Solo se utiliza para archivos Excel.

    column_names:
        Nombres de columnas opcionales definidos en el YAML.

    separator:
        Separador del archivo CSV.

    encoding:
        Codificación del archivo CSV.

    Returns
    -------
    pandas.DataFrame
        DataFrame con todas las columnas leídas como texto.
    """
    source_path = Path(source_path)
    extension = source_path.suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Formato no soportado: {extension}. "
            "Formatos permitidos: .csv, .xls y .xlsx."
        )

    # pandas utiliza índice base cero para la fila de encabezados.
    pandas_header = header_row - 1 if header_row is not None else None

    if extension == ".csv":
        dataframe = pd.read_csv(
            source_path,
            dtype=str,
            header=pandas_header,
            sep=separator,
            encoding=encoding,
            keep_default_na=False,
            na_values=[""],
        )
    else:
        dataframe = pd.read_excel(
            source_path,
            dtype=str,
            header=pandas_header,
            sheet_name=sheet_name if sheet_name is not None else 0,
            keep_default_na=False,
            na_values=[""],
        )

    if column_names:
        if len(column_names) != len(dataframe.columns):
            raise ValueError(
                "La cantidad de nombres definidos en column_names "
                f"({len(column_names)}) no coincide con las columnas "
                f"leídas ({len(dataframe.columns)})."
            )

        dataframe.columns = column_names

    return dataframe


def remove_empty_rows_and_columns(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """Elimina filas y columnas completamente vacías."""
    dataframe = dataframe.replace(r"^\s*$", pd.NA, regex=True)

    dataframe = dataframe.dropna(
        axis=0,
        how="all",
    )

    dataframe = dataframe.dropna(
        axis=1,
        how="all",
    )

    return dataframe.reset_index(drop=True)


def visual_validate_source_file_structure(
    dataframe: pd.DataFrame,
    source_path: Path | str,
    sheet_name: str | int | None = None,
) -> pd.DataFrame:
    """Muestra un resumen de la estructura del archivo leído."""
    source_path = Path(source_path)

    print()
    print("Archivo origen:", source_path)
    print("Formato:", source_path.suffix.lower())

    if source_path.suffix.lower() in {".xls", ".xlsx"}:
        print("Hoja:", sheet_name if sheet_name is not None else 0)

    print("Dimensiones:", dataframe.shape)
    print()
    print("Columnas:")
    print(dataframe.columns.tolist())
    print()
    print("Muestra:")
    print(dataframe.head())

    return pd.DataFrame(
        {
            "column": dataframe.columns,
            "dtype": dataframe.dtypes.astype(str).values,
            "nulls": dataframe.isna().sum().values,
            "non_nulls": dataframe.notna().sum().values,
        }
    )
from pathlib import Path

import pandas as pd


SUPPORTED_EXTENSIONS = {".csv", ".xls", ".xlsx"}


def read_source_as_text(
    source_path: Path | str,
    header_row: int = 1,
    sheet_name: str | int | None = None,
    column_names: list[str] | None = None,
    csv_separator: str = ",",
    csv_encoding: str = "utf-8",
) -> pd.DataFrame:
    """
    Lee archivos CSV, XLS o XLSX y devuelve todas las columnas como texto.

    Parámetros
    ----------
    source_path:
        Ruta del archivo origen.

    header_row:
        Número de fila humana donde están los encabezados.
        Por ejemplo, header_row=1 corresponde a la primera fila.

    sheet_name:
        Nombre o posición de la hoja. Solo se utiliza para XLS/XLSX.

    column_names:
        Nombres técnicos opcionales definidos en el YAML.

    csv_separator:
        Separador del archivo CSV.

    csv_encoding:
        Codificación del archivo CSV.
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
        df = pd.read_csv(
            source_path,
            dtype=str,
            header=pandas_header,
            sep=csv_separator,
            encoding=csv_encoding,
            keep_default_na=False,
            na_values=[""],
        )

    else:
        df = pd.read_excel(
            source_path,
            dtype=str,
            header=pandas_header,
            sheet_name=sheet_name or 0,
            keep_default_na=False,
            na_values=[""],
        )

    if column_names:
        if len(column_names) != len(df.columns):
            raise ValueError(
                "La cantidad de nombres definidos en column_names "
                f"({len(column_names)}) no coincide con las columnas "
                f"leídas ({len(df.columns)})."
            )

        df.columns = column_names

    return df


def remove_empty_rows_and_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Elimina filas y columnas completamente vacías.
    """
    df = df.replace(r"^\s*$", pd.NA, regex=True)

    df = df.dropna(
        axis=0,
        how="all",
    )

    df = df.dropna(
        axis=1,
        how="all",
    )

    return df.reset_index(drop=True)


def visual_validate_source_file_structure(
    df: pd.DataFrame,
    source_path: Path | str,
    sheet_name: str | int | None = None,
) -> pd.DataFrame:
    """
    Muestra un resumen de la estructura del archivo leído.
    """
    source_path = Path(source_path)

    print()
    print("Archivo origen:", source_path)
    print("Formato:", source_path.suffix.lower())

    if source_path.suffix.lower() in {".xls", ".xlsx"}:
        print("Hoja:", sheet_name or 0)

    print("Dimensiones:", df.shape)
    print()
    print("Columnas:")
    print(df.columns.tolist())
    print()
    print("Muestra:")
    print(df.head())

    return pd.DataFrame(
        {
            "column": df.columns,
            "dtype": df.dtypes.astype(str).values,
            "nulls": df.isna().sum().values,
            "non_nulls": df.notna().sum().values,
        }
    )
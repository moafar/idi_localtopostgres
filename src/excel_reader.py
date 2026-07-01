"""
src/excel_reader.py

Lectura y validación visual del archivo Excel origen.
"""

from pathlib import Path

import pandas as pd


def read_excel_as_text(
    excel_path: Path,
    sheet_name: str,
    header_row: int | None = 1,
    column_names: list[str] | None = None,
) -> pd.DataFrame:
    """
    Lee una hoja de Excel forzando todas las columnas como texto.

    Comportamiento:
    - Si header_row tiene un número, lee los encabezados desde el Excel.
    - Si además existe column_names, valida que coincidan exactamente.
    - Si header_row es None, usa column_names como encabezados.
    """

    pandas_header = None if header_row is None else header_row - 1

    df = pd.read_excel(
        excel_path,
        sheet_name=sheet_name,
        dtype=str,
        header=pandas_header,
    )

    if column_names is None:
        return df

    detected_columns = len(df.columns)
    configured_columns = len(column_names)

    if detected_columns != configured_columns:
        raise ValueError(
            "La cantidad de columnas no coincide. "
            f"Excel: {detected_columns}; "
            f"YAML: {configured_columns}."
        )

    if header_row is None:
        # El archivo no tiene encabezados.
        df.columns = column_names
        return df

    # El archivo sí tiene encabezados: se valida nombre y orden.
    excel_columns = [str(column).strip() for column in df.columns]
    expected_columns = [str(column).strip() for column in column_names]

    if excel_columns != expected_columns:
        differences = []

        for position, (excel_name, expected_name) in enumerate(
            zip(excel_columns, expected_columns),
            start=1,
        ):
            if excel_name != expected_name:
                differences.append(
                    f"{position}: Excel='{excel_name}' | "
                    f"YAML='{expected_name}'"
                )

        difference_text = "\n".join(differences[:20])

        raise ValueError(
            "Los encabezados del Excel no coinciden con los definidos "
            "en el YAML.\n"
            f"Diferencias encontradas:\n{difference_text}"
        )

    # Conserva como nombres oficiales los definidos en el YAML.
    df.columns = column_names

    return df


def visual_validate_source_file_structure(
    df: pd.DataFrame,
    excel_path: Path,
    sheet_name: str,
) -> pd.DataFrame:
    """
    Muestra una validación visual de la estructura del DataFrame.

    Returns:
        structure_summary: resumen de columnas, tipos y nulos.
    """
    structure_summary = pd.DataFrame({
        "column": df.columns,
        "dtype": [str(dtype) for dtype in df.dtypes],
        "non_null": df.notna().sum().values,
        "nulls": df.isna().sum().values,
        "null_pct": (df.isna().mean().values * 100).round(2),
    })

    print("=== VISUAL VALIDATION OF SOURCE FILE STRUCTURE ===")
    print(f"Archivo Excel: {excel_path}")
    print(f"Hoja:          {sheet_name}")
    print()
    print(f"Filas leídas:    {len(df)}")
    print(f"Columnas leídas: {len(df.columns)}")
    print()
    print("Columnas detectadas:")
    for i, col in enumerate(df.columns, start=1):
        print(f"{i:02d}. {col}")

    print()
    print("Resumen de estructura:")
    print(structure_summary)

    print()
    print("Primeras filas:")
    print(df.head(10))

    return structure_summary

def remove_empty_rows_and_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Elimina filas y columnas completamente vacías.

    Qué elimina:
    - Filas donde todos los valores son nulos o cadenas vacías.
    - Columnas donde todos los valores son nulos o cadenas vacías.

    Nota:
    Como el Excel se lee con dtype=str, algunas celdas vacías pueden llegar
    como NaN y otras como cadenas vacías. Por eso se normalizan espacios.
    """
    original_rows = len(df)
    original_columns = len(df.columns)

    df_clean = df.copy()

    # Convierte cadenas con solo espacios en valores nulos.
    df_clean = df_clean.replace(r"^\s*$", pd.NA, regex=True)

    # Elimina filas completamente vacías.
    df_clean = df_clean.dropna(axis=0, how="all")

    # Elimina columnas completamente vacías.
    df_clean = df_clean.dropna(axis=1, how="all")

    final_rows = len(df_clean)
    final_columns = len(df_clean.columns)

    print("=== CLEAN EMPTY ROWS AND COLUMNS ===")
    print(f"Filas originales:      {original_rows}")
    print(f"Filas finales:         {final_rows}")
    print(f"Filas eliminadas:      {original_rows - final_rows}")
    print()
    print(f"Columnas originales:   {original_columns}")
    print(f"Columnas finales:      {final_columns}")
    print(f"Columnas eliminadas:   {original_columns - final_columns}")

    return df_clean
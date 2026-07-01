# Excel/CSV to PostgreSQL

Proyecto para cargar archivos Excel o CSV en PostgreSQL mediante flujos
configurados externamente.

El programa:

- lee el archivo origen como texto;
- elimina filas y columnas completamente vacías;
- agrega columnas técnicas de trazabilidad;
- aplica controles de archivo y filas duplicadas;
- carga todas las columnas en PostgreSQL como `TEXT`;
- registra la carga;
- verifica el resultado;
- exige confirmar explícitamente el esquema destino antes de escribir.

## Estructura del proyecto

```text
excel_to_postgresql/
├─ config/
│  ├─ db_connection.env
│  └─ <flujo>.yaml
├─ data/
│  └─ input/
├─ notebooks/
├─ src/
│  ├─ __init__.py
│  ├─ config_loader.py
│  ├─ db.py
│  ├─ file_checks.py
│  ├─ source_reader.py
│  ├─ postgres_loader.py
│  └─ safety_checks.py
├─ main.py
├─ requirements.txt
└─ README.md
```

## Configuración de conexión

### `config/db_connection.env`

Contiene las credenciales de PostgreSQL:

```env
POSTGRES_HOST=172.24.192.1
POSTGRES_PORT=5432
POSTGRES_DB=etl2025
POSTGRES_USER=postgres
POSTGRES_PASSWORD=password
```

No debe subirse al repositorio si contiene credenciales reales.

## Configuración de un flujo

Cada carga utiliza un archivo YAML independiente:

```text
config/<flujo>.yaml
```

Ejemplo:

```yaml
flow:
  name: td_ambulatoris

source:
  excel_path: data/input/td.xlsx
  sheet_name: td_ambulatoris
  header_row: 1

target:
  schema: raw
  table: td_ambulatoris
  if_exists: replace

load:
  include_index: false

safety:
  block_if_file_already_loaded: true
  block_if_duplicate_rows_found: true
```

Para CSV pueden añadirse:

```yaml
source:
  csv_path: data/input/datos.csv
  csv_separator: ","
  csv_encoding: utf-8
```

Los parámetros exactos admitidos dependen de las validaciones implementadas en
`src/config_loader.py` y `src/source_reader.py`.

## Parámetros principales

### `source`

Define el archivo origen y cómo debe leerse.

Parámetros habituales:

- `excel_path` o `csv_path`: ruta del archivo;
- `sheet_name`: hoja de Excel;
- `header_row`: fila donde se encuentran los encabezados;
- `column_names`: nombres técnicos opcionales;
- `csv_separator`: separador del CSV;
- `csv_encoding`: codificación del CSV.

### `target.schema`

Esquema PostgreSQL de destino.

El programa solo autoriza cargas en:

```yaml
schema: raw
```

o:

```yaml
schema: test
```

Antes de cargar, el usuario debe escribir exactamente el esquema configurado.
Esta confirmación no se omite con `--yes`.

### `target.table`

Nombre de la tabla destino:

```yaml
table: td_ambulatoris
```

### `target.if_exists`

Comportamiento cuando la tabla ya existe:

```yaml
if_exists: replace
```

Valores:

- `replace`: elimina y recrea la tabla;
- `append`: agrega filas;
- `fail`: detiene la carga si la tabla existe.

Cuando se usa `replace` sobre una tabla existente, la consola muestra una
advertencia explícita.

### `load.include_index`

Indica si el índice del DataFrame se carga como columna:

```yaml
include_index: false
```

### `safety`

Activa o desactiva los controles de duplicados:

```yaml
safety:
  block_if_file_already_loaded: true
  block_if_duplicate_rows_found: true
```

- `block_if_file_already_loaded`: compara el hash SHA256 del archivo con la
  tabla de control;
- `block_if_duplicate_rows_found`: valida duplicados internos y, cuando
  corresponde, filas ya existentes en PostgreSQL.

## Instalación

Crear y activar el entorno virtual:

```bash
python -m venv .venv
source .venv/bin/activate
```

En Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Instalar dependencias:

```bash
pip install -r requirements.txt
```

## Ejecución

Desde la raíz del proyecto:

```bash
python main.py --flow activitat
```

El nombre indicado en `--flow` corresponde al archivo:

```text
config/activitat.yaml
```

### Mostrar una muestra final

```bash
python main.py --flow activitat --preview
```

### Omitir la confirmación general

```bash
python main.py --flow activitat --yes
```

`--yes` no omite la confirmación explícita del esquema destino.

## Flujo de ejecución

La consola resume seis etapas:

1. Carga de configuración.
2. Conexión y verificación del destino.
3. Validación del archivo origen.
4. Lectura, limpieza y controles de seguridad.
5. Carga en PostgreSQL.
6. Verificación final.

Antes de escribir se muestra:

```text
========================================================
ESQUEMA DESTINO: RAW
========================================================
Escriba 'raw' para confirmar el esquema destino:
```

Después se presenta el resumen general:

```text
Resumen de la carga
      Base de datos: etl2025
      Destino: raw.td_ambulatoris
      Modo: replace
      Datos: 12,996 filas × 19 columnas
  !   La tabla existente será eliminada y creada nuevamente.

Continuar con la carga? [s/N]:
```

## Ejemplo de ejecución correcta

```text
[1/6] Configuración
  OK  Flujo 'td_ambulatoris' cargado desde td_ambulatoris.yaml
      Destino: raw.td_ambulatoris
      Modo: replace

[2/6] Conexión y destino
  OK  Conexión establecida con etl2025
      Tabla existente: sí

[3/6] Archivo origen
  OK  Archivo localizado: td.xlsx
      Hoja: td_ambulatoris
      Control de archivo repetido: activo
      SHA256: a3d16f8297bc…

[4/6] Lectura y validación
  OK  Datos preparados: 12,996 filas × 19 columnas
      Valores nulos: 1,842 en 6 columnas
      Duplicados internos: validados
      Duplicados en destino: omitidos por modo replace

========================================================
ESQUEMA DESTINO: RAW
========================================================
Escriba 'raw' para confirmar el esquema destino: raw

Resumen de la carga
      Base de datos: etl2025
      Destino: raw.td_ambulatoris
      Modo: replace
      Datos: 12,996 filas × 19 columnas
  !   La tabla existente será eliminada y creada nuevamente.

Continuar con la carga? [s/N]: s

[5/6] Carga en PostgreSQL
  OK  12,996 filas cargadas en raw.td_ambulatoris

[6/6] Verificación final
  OK  Cantidad y estructura verificadas

Carga completada
      Flujo: td_ambulatoris
      Tabla: raw.td_ambulatoris
      Resultado: 12,996 filas × 19 columnas
```

## Tipo de datos

El archivo se lee inicialmente con datos de tipo texto y todas las columnas se
envían explícitamente a PostgreSQL como `TEXT`.

Esto evita inferencias automáticas de pandas o SQLAlchemy y conserva valores
como identificadores largos, códigos con ceros iniciales y fechas heterogéneas.

## Codificación

La conexión fuerza `client_encoding=UTF8` para manejar correctamente tildes,
caracteres especiales y nombres de columnas en catalán o español.

## Controles de seguridad

El proceso puede detenerse antes de modificar PostgreSQL cuando:

- falta un archivo requerido;
- el archivo ya fue cargado;
- existen duplicados internos;
- algunas filas ya existen en la tabla destino;
- el esquema no es `raw` o `test`;
- el usuario no confirma exactamente el esquema;
- el usuario rechaza la confirmación general;
- falla la verificación posterior a la carga.

Las cargas correctas se registran en una tabla de control con información del
archivo, hash, destino y dimensiones.

## Criterio de documentación

`main.py` documenta únicamente la responsabilidad del orquestador y sus
garantías principales.

Este README concentra:

- instalación;
- estructura del proyecto;
- configuración;
- parámetros;
- ejecución;
- comportamiento de la consola;
- controles operativos.

Los detalles internos de cada función deben documentarse en su propio módulo.

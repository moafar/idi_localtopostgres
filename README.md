# Excel/CSV to PostgreSQL

Proyecto para cargar archivos Excel o CSV en PostgreSQL mediante flujos
configurados externamente.

El programa:

- lee el archivo origen como texto;
- elimina filas y columnas completamente vacías;
- agrega columnas técnicas de trazabilidad;
- aplica controles de archivo y filas duplicadas;
- carga todas las columnas en PostgreSQL como `TEXT`;
- verifica el resultado de la carga;
- registra únicamente las cargas verificadas correctamente;
- exige indicar y confirmar explícitamente el esquema de destino antes de escribir.

## Estructura del proyecto

```text
excel_to_postgresql/
├─ config/
│  ├─ db_connection.env
│  ├─ act_compl.yaml
│  ├─ activitat.yaml
│  ├─ demanda.yaml
│  ├─ llee_centreprova.yaml
│  └─ llee_trams.yaml
├─ data/
│  └─ input/
├─ notebooks/
├─ src/
│  ├─ __init__.py
│  ├─ config_loader.py
│  ├─ control_columns.py
│  ├─ db.py
│  ├─ excel_reader.py
│  ├─ file_checks.py
│  ├─ postgres_loader.py
│  ├─ safety_checks.py
│  └─ source_reader.py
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

Este archivo no debe subirse al repositorio si contiene credenciales reales.

El esquema de destino no se declara en este archivo. Debe indicarse mediante el
argumento obligatorio `--schema` en cada ejecución.

## Configuración de un flujo

Cada carga utiliza un archivo YAML independiente:

```text
config/<flujo>.yaml
```

Cada YAML declara una única fuente, que puede ser de tipo `excel` o `csv`.

### Ejemplo de fuente Excel

```yaml
flow:
  name: td_ambulatoris

source:
  type: excel
  path: data/input/td.xlsx
  sheet_name: td_ambulatoris
  header_row: 1

target:
  table: td_ambulatoris
  if_exists: replace

load:
  include_index: false

safety:
  require_confirmation: true
  block_if_file_already_loaded: true
  block_if_duplicate_rows_found: true
  report_duplicate_row_positions: true
```

### Ejemplo de fuente CSV

```yaml
flow:
  name: activitat

source:
  type: csv
  path: data/input/activitat.csv
  header_row: 1
  separator: ";"
  encoding: utf-8

target:
  table: activitat
  if_exists: append

load:
  include_index: false

safety:
  require_confirmation: true
  block_if_file_already_loaded: true
  block_if_duplicate_rows_found: true
  report_duplicate_row_positions: true
```

## Parámetros principales

### `flow.name`

Identificador descriptivo del flujo:

```yaml
flow:
  name: activitat
```

El argumento `--flow activitat` hace que el programa cargue:

```text
config/activitat.yaml
```

### `source.type`

Define el tipo de archivo origen:

```yaml
type: excel
```

o:

```yaml
type: csv
```

Valores permitidos:

- `excel`;
- `csv`.

El tipo declarado debe coincidir con la extensión del archivo:

- `excel` admite `.xls` y `.xlsx`;
- `csv` admite `.csv`.

### `source.path`

Ruta del archivo origen:

```yaml
path: data/input/td.xlsx
```

Puede ser absoluta o relativa a la raíz del proyecto.

### `source.sheet_name`

Nombre o posición de la hoja que debe leerse:

```yaml
sheet_name: td_ambulatoris
```

Solo se utiliza para fuentes de tipo `excel`.

### `source.header_row`

Fila humana donde se encuentran los encabezados:

```yaml
header_row: 1
```

Ejemplos:

- `1`: los encabezados están en la primera fila;
- `2`: los encabezados están en la segunda fila;
- `null`: el archivo no contiene encabezados.

Cuando se usa `null`, deben declararse los nombres mediante `column_names`.

### `source.column_names`

Lista opcional de nombres que se asignarán a las columnas:

```yaml
column_names:
  - any
  - mes
  - Centre
  - Prestacions
```

La cantidad de nombres debe coincidir exactamente con la cantidad de columnas
leídas desde el archivo.

### `source.separator`

Separador utilizado por una fuente CSV:

```yaml
separator: ";"
```

Si no se declara, se utiliza `,`.

Solo se aplica a fuentes de tipo `csv`.

### `source.encoding`

Codificación utilizada para leer una fuente CSV:

```yaml
encoding: utf-8
```

Si no se declara, se utiliza `utf-8`.

Solo se aplica a fuentes de tipo `csv`.

### `target.table`

Nombre de la tabla PostgreSQL de destino:

```yaml
target:
  table: td_ambulatoris
```

### `target.if_exists`

Define qué debe hacerse cuando la tabla ya existe:

```yaml
if_exists: replace
```

Valores permitidos:

- `replace`: elimina la tabla existente y la crea nuevamente;
- `append`: agrega las filas a la tabla existente;
- `fail`: detiene la carga si la tabla ya existe.

Cuando se usa `replace` sobre una tabla existente, la consola muestra una
advertencia explícita antes de solicitar la confirmación.

### `load.include_index`

Indica si el índice del DataFrame debe cargarse como una columna:

```yaml
load:
  include_index: false
```

Normalmente debe mantenerse en `false`.

### `safety`

Configura los controles de seguridad:

```yaml
safety:
  require_confirmation: true
  block_if_file_already_loaded: true
  block_if_duplicate_rows_found: true
  report_duplicate_row_positions: true
```

Parámetros:

- `require_confirmation`: documenta que la carga requiere confirmación manual;
- `block_if_file_already_loaded`: compara el hash SHA-256 del archivo con la
  tabla de control;
- `block_if_duplicate_rows_found`: valida duplicados internos y, cuando
  corresponde, filas ya existentes en PostgreSQL;
- `report_duplicate_row_positions`: permite mostrar las posiciones asociadas a
  las filas duplicadas.

La confirmación del esquema y la confirmación general son obligatorias en el
orquestador, independientemente del contenido del YAML.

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

Instalar las dependencias:

```bash
pip install -r requirements.txt
```

## Ejecución

Desde la raíz del proyecto:

```bash
python main.py --flow activitat --schema test
```

El argumento `--flow` identifica el archivo YAML:

```text
--flow activitat → config/activitat.yaml
```

El argumento obligatorio `--schema` define el esquema PostgreSQL de destino.

Valores permitidos:

```text
raw
test
```

El esquema no se declara en los archivos YAML ni en `db_connection.env`.

### Mostrar una muestra final

```bash
python main.py --flow activitat --schema test --preview
```

La opción `--preview` consulta y muestra diez filas de la tabla después de
completar y verificar la carga.

## Flujo de ejecución

La consola resume seis etapas:

1. Carga de configuración.
2. Conexión y verificación del destino.
3. Validación del archivo origen.
4. Lectura, limpieza y controles de seguridad.
5. Carga en PostgreSQL.
6. Verificación final y registro de la carga.

Antes de escribir, el usuario debe confirmar exactamente el esquema indicado
mediante `--schema`:

```text
========================================================
ESQUEMA DESTINO: TEST
========================================================
Escribe 'test' para confirmar el esquema destino:
```

Después se presenta el resumen de la operación:

```text
Resumen de la carga
      Base de datos: etl2025
      Destino: test.activitat
      Modo: append
      Datos: 12,996 filas × 19 columnas

Continuar con la carga? [s/N]:
```

La carga solo se ejecuta cuando ambas confirmaciones son correctas.

## Ejemplo de ejecución correcta

```text
[1/6] Configuración
  OK  Flujo 'td_ambulatoris' cargado desde td_ambulatoris.yaml
      Tipo de fuente: excel
      Destino: test.td_ambulatoris
      Modo: replace

[2/6] Conexión y destino
  OK  Conexión establecida con etl2025
      Tabla existente: sí

[3/6] Archivo origen
  OK  Archivo localizado: td.xlsx
      Tipo: excel
      Hoja: td_ambulatoris
      Control de archivo repetido: activo
      SHA256: a3d16f8297bc…

[4/6] Lectura y validación
  OK  Datos preparados: 12,996 filas × 19 columnas
      Valores nulos: 1,842 en 6 columnas
      Duplicados internos: validados
      Duplicados en destino: no aplica con replace

========================================================
ESQUEMA DESTINO: TEST
========================================================
Escribe 'test' para confirmar el esquema destino: test

Resumen de la carga
      Base de datos: etl2025
      Destino: test.td_ambulatoris
      Modo: replace
      Datos: 12,996 filas × 19 columnas
  !   La tabla existente será eliminada y creada nuevamente.

Continuar con la carga? [s/N]: s

[5/6] Carga en PostgreSQL
  OK  12,996 filas cargadas en test.td_ambulatoris

[6/6] Verificación final
  OK  Cantidad y estructura verificadas

Carga completada
      Flujo: td_ambulatoris
      Tabla: test.td_ambulatoris
      Resultado: 12,996 filas × 19 columnas
```

## Tipo de datos

El archivo se lee inicialmente con datos de tipo texto y todas las columnas se
envían explícitamente a PostgreSQL como `TEXT`.

Esto evita inferencias automáticas de pandas o SQLAlchemy y conserva valores
como:

- identificadores largos;
- códigos con ceros iniciales;
- fechas heterogéneas;
- valores alfanuméricos.

## Codificación

La conexión fuerza `client_encoding=UTF8` para manejar correctamente tildes,
caracteres especiales y nombres de columnas en catalán o español.

Las fuentes CSV pueden declarar adicionalmente su codificación mediante:

```yaml
encoding: utf-8
```

## Controles de seguridad

El proceso puede detenerse antes de modificar PostgreSQL cuando:

- falta el archivo `.env`;
- falta el YAML solicitado;
- falta el archivo origen;
- `source.type` no es `csv` o `excel`;
- el tipo declarado no coincide con la extensión;
- una fuente Excel no declara `sheet_name`;
- la cantidad de `column_names` no coincide con las columnas del archivo;
- el archivo ya fue cargado;
- existen duplicados internos;
- algunas filas ya existen en la tabla destino;
- el esquema no es `raw` o `test`;
- el usuario no confirma exactamente el esquema;
- el usuario rechaza la confirmación general;
- falla la carga;
- falla la verificación posterior.

Una carga se registra en la tabla de control únicamente después de que la
verificación final termina correctamente.

## Validaciones locales sin PostgreSQL

La sintaxis de los archivos Python puede comprobarse sin conectarse a la base
de datos:

```bash
python -m compileall main.py src
```

La interfaz de línea de comandos puede revisarse con:

```bash
python main.py --help
```

Estas comprobaciones no realizan conexiones, consultas ni inserciones en
PostgreSQL.

## Criterio de documentación

`main.py` documenta la responsabilidad del orquestador y sus garantías
principales.

Este README concentra:

- instalación;
- estructura del proyecto;
- configuración;
- parámetros;
- ejecución;
- comportamiento de la consola;
- controles operativos;
- validaciones locales.

Los detalles internos de cada función deben documentarse en su propio módulo.
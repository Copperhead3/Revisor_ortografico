# Revisor ortográfico de piezas gráficas

Sistema que analiza afiches y banners en formato PNG o JPEG, extrae el texto mediante OCR y entrega una decisión:

- **APROBAR:** no se detectaron faltas.
- **CORREGIR:** se detectaron palabras que deben corregirse.
- **REVISION_MANUAL:** el texto no se pudo leer con suficiente seguridad y una persona debe revisar la pieza.

El proyecto está compuesto por un contenedor para el modelo, una API REST en FastAPI, un gateway Nginx que publica HTTPS y un dashboard en Streamlit.

## 1. Requisitos previos

Para levantar el sistema completo se necesita:

- Docker Desktop (Windows/macOS) o Docker Engine y el complemento Docker Compose (Linux).
- Docker Compose v2 (`docker compose version`).
- Git, si se clonará el repositorio.
- Navegador web actualizado.

Para ejecutar las pruebas Python y recalcular las métricas fuera de Docker:

- Python 3.11 o superior.
- Tesseract OCR instalado y disponible en el `PATH`, con el paquete de idioma español (`spa`).

> El contenedor del modelo ya instala Tesseract y el idioma español. El requisito de instalación local aplica únicamente cuando se ejecuta `pytest` o `entrenamiento/evaluar.py` directamente desde el computador.

## 2. Estructura del proyecto

```text
revisor-ortografico/
├── app/
│   ├── api.py                  # API REST y validaciones
│   ├── modelo.py               # Lógica del revisor ortográfico
│   └── servidor_modelo.py      # Endpoints /ping e /invocations del modelo
├── dashboard/
│   └── app.py                  # Interfaz Streamlit
├── datos/
│   ├── etiquetas.csv           # Etiquetas y particiones del dataset
│   └── imagenes/               # Imágenes utilizadas en evaluación
├── entrenamiento/
│   ├── evaluar.py              # Cálculo de métricas en train/test
│   ├── entrenar.py             # Entrenamiento y búsqueda de hiperparámetros
│   ├── comparar_parametro.py   # Experimento de comparación de parámetros
│   └── vocabulario_dominio.txt # Términos propios del dominio
├── modelo/                     # Artefactos entrenados que consume el servicio
├── pruebas/
│   ├── test_modelo.py          # Pruebas unitarias del modelo
│   ├── test_api.py             # Pruebas de la API
│   └── locustfile.py           # Prueba de carga
├── resultados/
│   ├── evaluacion.json         # Métricas de evaluación registradas
│   └── busqueda_hiperparametros.csv
├── gateway/                    # Nginx y certificado TLS autofirmado
├── Dockerfile.modelo
├── Dockerfile.api
├── Dockerfile.dashboard
├── docker-compose.yml
├── verificar_contrato.py       # Verificación externa del contrato de la API
└── README.md
```

## 3. Configuración inicial

Abre una terminal en la carpeta raíz `revisor-ortografico`, donde se encuentra `docker-compose.yml`.

### 3.1 Crear la clave de acceso

El proyecto incluye `.env.example`. Crea una copia llamada `.env` y modifica la clave:

**Windows PowerShell:**

```powershell
Copy-Item .env.example .env
notepad .env
```

**Linux/macOS:**

```bash
cp .env.example .env
nano .env
```

Contenido de ejemplo:

```env
API_KEY=escribe_aqui_una_clave_larga_y_no_predecible
```

La misma clave será utilizada por la API y el dashboard. El `docker-compose.yml` establece `clave-de-prueba` como valor predeterminado si no se configura `API_KEY`; se recomienda definir una clave propia en `.env`.

**Importante:** no publiques `.env`, contraseñas ni claves reales en GitHub. El archivo `.env` está excluido mediante `.gitignore`.

## 4. Levantar todo el sistema con Docker

Desde la raíz del proyecto ejecuta:

```bash
docker compose up --build -d
```

La primera ejecución puede tardar porque Docker debe descargar las imágenes base, instalar dependencias y construir los cuatro servicios.

Comprueba el estado de los contenedores:

```bash
docker compose ps
```

Para revisar los registros de todos los servicios:

```bash
docker compose logs -f
```

Para revisar un servicio específico:

```bash
docker compose logs -f modelo
docker compose logs -f api
docker compose logs -f gateway
docker compose logs -f dashboard
```

### 4.1 Direcciones para acceder al sistema

| Componente | Dirección | Uso |
|---|---|---|
| Dashboard | http://localhost:8501 | Interfaz para subir y revisar imágenes |
| API mediante HTTPS | https://localhost:8443 | Acceso seguro a la API a través de Nginx |
| Swagger | https://localhost:8443/docs | Documentación interactiva de la API |
| Salud de la API | https://localhost:8443/salud | Verificar que la API responde |
| Modelo directo | http://localhost:8080/ping | Comprobar el contenedor del modelo |

El gateway genera un certificado **autofirmado** para pruebas locales. El navegador puede mostrar una advertencia de seguridad al abrir `https://localhost:8443`; es esperable en este entorno de desarrollo. No debe utilizarse este certificado como sustituto de uno emitido por una autoridad certificadora (CA) en producción.

### 4.2 Comprobar el modelo

En el navegador abre:

```text
http://localhost:8080/ping
```

La respuesta esperada es similar a:

```json
{"estado":"ok"}
```

También se puede probar desde la terminal con una imagen incluida en el dataset.

**Windows PowerShell:**

```powershell
curl.exe -X POST "http://localhost:8080/invocations" `
  -H "Content-Type: image/png" `
  --data-binary "@datos/imagenes/img_000.png"
```

**Linux/macOS:**

```bash
curl -X POST http://localhost:8080/invocations \
  -H "Content-Type: image/png" \
  --data-binary @datos/imagenes/img_000.png
```

El endpoint `/invocations` devuelve un JSON con la decisión, el texto detectado, el resumen, las faltas y las palabras dudosas. Este endpoint es el del **modelo**; para el uso normal de la aplicación se recomienda consumir la API mediante el gateway.

### 4.3 Probar el dashboard

1. Abre http://localhost:8501.
2. Selecciona una imagen PNG o JPEG.
3. Presiona **Revisar**.
4. Observa la decisión entregada, el motivo, las palabras detectadas y las sugerencias.
5. En la imagen resultante, los recuadros rojos identifican faltas y los amarillos palabras dudosas.
6. En el expansor de texto detectado puedes consultar el resultado del OCR.

El dashboard se comunica con la API (`http://api:8000`) dentro de la red de Docker; no llama directamente al contenedor del modelo.

## 5. Probar la API REST

La API se publica a través de Nginx en `https://localhost:8443`. Las rutas principales son:

| Método | Ruta | Autenticación | Descripción |
|---|---|---|---|
| GET | `/salud` | No | Estado de la API |
| GET | `/docs` | No | Swagger UI |
| GET | `/openapi.json` | No | Especificación OpenAPI |
| POST | `/v1/revisiones` | Sí | Envía una imagen para revisión |
| GET | `/v1/revisiones` | Sí | Consulta el historial reciente |
| GET | `/v1/metricas` | Sí | Consulta solicitudes, errores y latencias |

Las rutas protegidas requieren el encabezado `X-API-Key` con el mismo valor definido en `.env`.

### 5.1 Revisar una imagen con curl

Reemplaza `TU_CLAVE` por el valor configurado en `.env`.

**Windows PowerShell:**

```powershell
curl.exe -k -X POST "https://localhost:8443/v1/revisiones" `
  -H "X-API-Key: TU_CLAVE" `
  -F "archivo=@datos/imagenes/img_003.png;type=image/png"
```

**Linux/macOS:**

```bash
curl -k -X POST https://localhost:8443/v1/revisiones \
  -H "X-API-Key: TU_CLAVE" \
  -F "archivo=@datos/imagenes/img_003.png;type=image/png"
```

La opción `-k` permite que curl acepte el certificado autofirmado utilizado en el entorno local.

### 5.2 Consultar historial y métricas de operación

```bash
curl -k https://localhost:8443/v1/revisiones \
  -H "X-API-Key: TU_CLAVE"

curl -k https://localhost:8443/v1/metricas \
  -H "X-API-Key: TU_CLAVE"
```

En PowerShell se puede utilizar el mismo comando en una sola línea, o reemplazar `curl` por `curl.exe`.

La ruta `/v1/metricas` informa solicitudes correctas, errores HTTP 4xx y 5xx, tasa de error y percentiles de latencia **p50, p95 y p99**. Son métricas de operación de la API, no métricas de calidad del clasificador ortográfico.

## 6. Evaluación de calidad del modelo (Hito 6)

La evaluación del modelo mide qué tan bien identifica las faltas del conjunto de imágenes etiquetadas. El script `entrenamiento/evaluar.py` permite evaluar la partición `test` o `train` y guarda los resultados en formato JSON.

### 6.1 Instalar dependencias para ejecutar la evaluación localmente

Crea un entorno virtual (recomendado):

**Windows PowerShell:**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux/macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Instala las dependencias Python:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt -r requirements-api.txt pytest httpx
```

Además, instala Tesseract OCR con el idioma español y comprueba que está disponible:

```bash
tesseract --version
tesseract --list-langs
```

En la lista de idiomas debe aparecer `spa`. Si no aparece, instala el paquete de idioma español correspondiente a tu sistema operativo y vuelve a comprobarlo.

### 6.2 Ejecutar la evaluación sobre TEST

Desde la raíz del proyecto ejecuta:

```bash
python entrenamiento/evaluar.py --datos datos --modelo modelo --particion test --salida resultados/evaluacion.json
```

El programa realiza OCR sobre las imágenes de la partición indicada, compara las palabras marcadas con las etiquetas reales, muestra las métricas en la terminal y guarda el detalle en `resultados/evaluacion.json`.

Para evaluar la partición de entrenamiento, cambia `test` por `train`:

```bash
python entrenamiento/evaluar.py --datos datos --modelo modelo --particion train --salida resultados/evaluacion_train.json
```

**Para reportar el rendimiento final, utiliza TEST.** La partición `train` sirve para analizar el conjunto usado durante el desarrollo; no reemplaza la evaluación con datos reservados.

### 6.3 ¿Qué métricas entrega?

El script presenta resultados para todas las imágenes y separados por dificultad (`facil`, `media` y `dificil`). Calcula métricas a dos niveles:

**Nivel imagen:** determina si la pieza debe detenerse para corrección o revisión. Una predicción positiva corresponde a una decisión distinta de `APROBAR`.

- **Accuracy:** proporción total de imágenes clasificadas correctamente.
- **Precision:** de las imágenes que el sistema marcó para detener, cuántas realmente tenían faltas.
- **Recall:** de las imágenes que realmente tenían faltas, cuántas fueron detectadas.
- **F1:** equilibrio entre precision y recall.
- **Matriz de confusión:** cantidad de verdaderos positivos (TP), verdaderos negativos (TN), falsos positivos (FP) y falsos negativos (FN).

**Nivel palabra:** compara las palabras que el sistema marcó con las faltas reales. Informa precision, recall y F1. No informa accuracy a este nivel porque la cantidad de palabras correctas puede ser mucho mayor que la de palabras con errores y producir una accuracy engañosamente alta.

También entrega `sugerencia_top1`, que mide la proporción de sugerencias cuya primera opción coincide con la corrección esperada, entre las faltas emparejadas para las que se evalúa una sugerencia.

### 6.4 Resultados que vienen registrados en el proyecto

El archivo `resultados/evaluacion.json` incluido contiene una evaluación de la partición `test` sobre 60 imágenes. Sus resultados globales registrados son:

| Nivel | Accuracy | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Imagen | 0.9833 | 0.9706 | 1.0000 | 0.9851 |
| Palabra | No aplica | 0.9796 | 0.9412 | 0.9600 |

La exactitud de la primera sugerencia (`sugerencia_top1`) registrada a nivel palabra es **0.9583**.

Estos valores son los que contiene el archivo de resultados distribuido. Si vuelves a ejecutar el script, utiliza la salida recién generada como resultado actualizado; no asumas que coincidirá exactamente si cambian el código, el modelo, las dependencias o el entorno OCR.

### 6.5 Comparar un hiperparámetro

Para observar el efecto de un parámetro, ejecuta por ejemplo:

```bash
python entrenamiento/comparar_parametro.py --param conf_ocr_min --valor 60
```

El script compara el resultado base registrado en `resultados/evaluacion.json` con una variante temporal del modelo que utiliza `conf_ocr_min=60`. No modifica los artefactos originales de `modelo/`.

Los parámetros permitidos son:

- `conf_ocr_min`
- `razon_tilde`
- `umbral_zipf`
- `largo_minimo`

Ejemplo para probar otro valor:

```bash
python entrenamiento/comparar_parametro.py --param umbral_zipf --valor 2.0
```

Al analizar los resultados, no elijas una configuración solamente porque aumente accuracy. Revisa precision, recall, F1, falsos positivos y falsos negativos, considerando que no detectar una falta real puede permitir que se publique una pieza incorrecta.

### 6.6 Volver a entrenar el modelo (opcional)

El proyecto ya incluye los artefactos entrenados en `modelo/`; por lo tanto, no es necesario volver a entrenar para levantar Docker ni para ejecutar la evaluación.

Si se necesita reconstruir el vocabulario y ejecutar la búsqueda de hiperparámetros, instala adicionalmente `wordfreq`:

```bash
pip install wordfreq
python entrenamiento/entrenar.py --datos datos --salida modelo
```

Este proceso puede tardar varios minutos porque ejecuta OCR sobre las imágenes de entrenamiento y realiza una búsqueda en grilla. Al finalizar, vuelve a ejecutar la evaluación de TEST. No utilices TEST para elegir los hiperparámetros.

## 7. Pruebas automatizadas de software

Estas pruebas verifican el comportamiento del código y los endpoints; no reemplazan la evaluación estadística de la calidad del modelo.

Instala las dependencias indicadas en la sección 6.1 y ejecuta desde la raíz:

```bash
pytest -q
```

Para ver el nombre de cada prueba y su resultado:

```bash
pytest -v
```

Los archivos de pruebas cubren, entre otros, los siguientes escenarios:

- Palabra correctamente escrita.
- Palabra con error y sugerencia de corrección.
- Omisión de tilde.
- Respeto de mayúsculas.
- Palabra con baja confianza OCR.
- Palabras cortas, números y signos.
- Imagen real limpia y con faltas.
- Autenticación correcta e incorrecta.
- Tipo de archivo no permitido, imagen inválida, archivo ausente y tamaño superior a 5 MB.
- Historial, métricas de latencia y límite de solicitudes.

Las pruebas de API utilizan un modelo simulado para comprobar el contrato de la API de forma aislada. Las pruebas de modelo incluyen imágenes del dataset y requieren Tesseract en el computador donde se ejecutan.

## 8. Verificar el contrato de la API

El script `verificar_contrato.py` realiza peticiones HTTP reales a la API levantada y comprueba rutas, autenticación, validaciones, respuesta de revisión, historial y métricas.

Ejecuta:

```bash
python verificar_contrato.py --url https://localhost:8443 --clave TU_CLAVE
```

Si también quieres comprobar el límite de solicitudes por minuto, indica el límite configurado. Por ejemplo, si `LIMITE_POR_MINUTO=60`:

```bash
python verificar_contrato.py --url https://localhost:8443 --clave TU_CLAVE --limite 60
```

La prueba de límite genera varias solicitudes consecutivas. Ejecútala con cuidado porque puede activar el rate limiting durante esa ventana de tiempo. El script acepta el certificado autofirmado para pruebas locales.

## 9. Prueba de carga con Locust (Hito 5 / IE10)

Locust permite simular varios usuarios que envían imágenes a la API y medir latencia, solicitudes por segundo y errores.

Instala Locust en el entorno Python:

```bash
pip install -r requirements-carga.txt
```

Antes de iniciar una prueba de carga, revisa el límite de solicitudes por minuto. Para medir la capacidad del sistema sin que el rate limiting sea el factor dominante, configura temporalmente en `.env` un valor alto:

```env
API_KEY=tu_clave
LIMITE_POR_MINUTO=100000
```

El `docker-compose.yml` utiliza esa variable para configurar la API. Reinicia los servicios para aplicar el cambio:

```bash
docker compose down
docker compose up --build -d
```

Ejemplo de ejecución de Locust durante 60 segundos, con 20 usuarios y una tasa de incorporación de 5 usuarios por segundo:

```bash
locust -f pruebas/locustfile.py --headless -u 20 -r 5 -t 60s --host https://localhost:8443 --csv resultados/carga_r1
```

El archivo de pruebas desactiva la validación del certificado autofirmado para esta prueba local. Locust generará archivos CSV bajo `resultados/`, incluyendo estadísticas y percentiles.

Para resumir una corrida:

```bash
python pruebas/resumen_carga.py resultados/carga_r1_stats.csv
```

Guarda cada corrida con un nombre distinto (`carga_r1`, `carga_r2`, `carga_r3`) para poder comparar los resultados.

### 9.1 Comparar 1, 2 y 3 réplicas

El gateway Nginx distribuye las solicitudes entre las réplicas de la API. El servicio `modelo` también puede ejecutarse con varias instancias. Para escalar los servicios, hay que tener en cuenta que `modelo` publica el puerto `8080` en el host para la prueba directa del Hito 1. Docker no puede publicar el mismo puerto del host para varias réplicas.

Por eso, **antes de escalar `modelo`**, edita `docker-compose.yml` y comenta o elimina temporalmente esta línea dentro de `modelo`:

```yaml
ports: ["8080:8080"]
```

El modelo seguirá accesible para la API por la red interna de Docker (`http://modelo:8080`), pero ya no estará publicado directamente en `localhost:8080`. El acceso externo seguirá realizándose por el gateway y el dashboard.

Luego puedes levantar una réplica:

```bash
docker compose up --build -d --scale modelo=1 --scale api=1
```

Dos réplicas:

```bash
docker compose up -d --scale modelo=2 --scale api=2
```

Tres réplicas:

```bash
docker compose up -d --scale modelo=3 --scale api=3
```

Después de cada cambio, comprueba los contenedores:

```bash
docker compose ps
docker stats
```

Ejecuta Locust con la misma cantidad de usuarios, duración y tasa de incorporación para cada escenario. Registra al menos:

- Número de réplicas de API y modelo.
- Cantidad de solicitudes y fallos.
- Throughput (solicitudes por segundo).
- Latencia p50, p95 y p99.
- Tasa de error.
- Uso de CPU y memoria observado con `docker stats`.

No concluyas que una configuración es mejor solo por tener más réplicas: compara el throughput y las latencias junto con los recursos consumidos.

**Consideración sobre el rate limiting y las métricas:** la API mantiene contadores en memoria dentro de cada proceso. Al escalar `api`, cada réplica tendrá su propio contador de solicitudes, historial y métricas. Esto significa que el límite efectivo puede distribuirse entre instancias y que el historial/métricas no serán globales. Es una limitación de esta implementación; en un sistema productivo se podría centralizar ese estado en Redis o una base de datos compartida.

Al terminar las mediciones, restaura el límite normal en `.env` (por ejemplo, `LIMITE_POR_MINUTO=60`) y vuelve a iniciar los servicios.

## 10. Detener y limpiar los contenedores

Detener y eliminar los contenedores y la red creada por Compose:

```bash
docker compose down
```

Reconstruir las imágenes si cambiaste código o Dockerfiles:

```bash
docker compose up --build -d
```

Ver los servicios activos:

```bash
docker compose ps
```

Para detener y eliminar también los volúmenes declarados por Compose (este proyecto no declara volúmenes persistentes):

```bash
docker compose down -v
```

## 11. Solución de problemas frecuentes

| Problema | Posible causa | Solución |
|---|---|---|
| Docker no reconoce `docker compose` | Docker Compose no está instalado o Docker Desktop no está iniciado | Inicia Docker Desktop o instala el complemento Compose v2 y comprueba `docker compose version` |
| El contenedor del modelo no inicia | Fallo al instalar Tesseract o descargar dependencias | Revisa `docker compose logs modelo`; vuelve a construir con `docker compose up --build` |
| `/ping` no responde | El modelo todavía está iniciando o falló al cargar los artefactos | Espera unos segundos y revisa `docker compose logs -f modelo` |
| Dashboard no se conecta | API o modelo no están disponibles, o la clave no coincide | Revisa `docker compose ps`, los logs de `api` y que `API_KEY` sea la misma |
| API responde 401 | Falta `X-API-Key` o la clave es incorrecta | Usa el valor exacto de `API_KEY` configurado en `.env` |
| API responde 429 | Se superó el límite de solicitudes por minuto | Espera a que se renueve la ventana o ajusta temporalmente `LIMITE_POR_MINUTO` |
| API responde 502 | La API no pudo obtener respuesta del modelo | Revisa que `modelo` esté saludable y consulta los logs de `api` y `modelo` |
| El navegador advierte sobre HTTPS | El gateway usa un certificado autofirmado | Es normal en desarrollo local; continúa solo si estás trabajando en tu propio entorno de pruebas |
| `pytest` falla al ejecutar OCR | Tesseract no está instalado o falta el idioma español | Instala Tesseract y el idioma `spa`, y verifica que esté en el `PATH` |
| No se puede escalar el modelo | El puerto `8080` del host está publicado por cada réplica | Comenta temporalmente `ports: ["8080:8080"]` en el servicio `modelo` antes de escalar |
| Locust muestra muchos 429 | El rate limiting está restringiendo la prueba | Aumenta temporalmente `LIMITE_POR_MINUTO` en `.env` y recrea los servicios |

## 12. Consideraciones y límites del modelo

- El modelo está orientado a detectar palabras que no aparecen en su vocabulario y omisiones de tildes.
- No identifica necesariamente errores que forman otra palabra válida (por ejemplo, sustituir una palabra por otra que también existe).
- El OCR puede confundir caracteres visualmente parecidos, especialmente en imágenes borrosas o con tipografías complejas.
- Por esta razón existe la decisión `REVISION_MANUAL` para los casos que no se pueden resolver con suficiente seguridad.
- Las métricas del dataset deben interpretarse con cautela: las faltas fueron generadas/integradas en imágenes de una familia de fuentes similar, por lo que el rendimiento puede ser menor con piezas reales muy diferentes.
- El vocabulario utiliza datos de `wordfreq`; revisa y cita su licencia CC BY-SA 4.0 en el informe del proyecto.



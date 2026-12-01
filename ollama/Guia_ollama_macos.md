# Ollama y Open WebUI en MacBook Pro M4 Pro (24 GB): instalación, uso y purga

Fecha: 28 de noviembre de 2026

> **Estado de las pruebas:** la guía se basa en documentación y guías publicadas. Los scripts **no se han probado en macOS** y **Open WebUI no se ha arrancado** al preparar la guía. Las órdenes de actualización, copia de seguridad y diagnóstico tampoco están probadas, y los pasos de la interfaz de Open WebUI provienen de su documentación, no de una comprobación en tu equipo. Antes de purgar Ollama, ejecuta el modo simulación.

## Índice

1. Qué opción elegir
2. Requisitos y comprobaciones previas
3. Homebrew
4. Instalación de Ollama
5. Modelos y uso básico
6. API local
7. Configuración
8. Actualización
9. Resolución de problemas
10. Open WebUI
11. Uso de Open WebUI: primeros pasos y ejemplos
12. Modelos externos: OpenAI y Anthropic
13. Purga completa
- Anexo: máquina virtual con Debian 13

---

## 1. Qué opción elegir

| Opción | GPU Metal | Aislamiento | Complejidad |
|---|---|---|---|
| **Ollama en macOS (recomendada)** | Sí | No | Baja |
| Híbrida: Ollama en macOS y programas en una VM | Sí, para el modelo | Solo de tus programas | Media |
| Ollama dentro de una VM Linux | No, solo CPU | Sí | Media |

En la opción recomendada Ollama no queda aislado del sistema. La limpieza depende de la desinstalación y de los scripts del apartado 13.

## 2. Requisitos y comprobaciones previas

- macOS Sonoma (14) o posterior.
- Conexión a Internet para instalar y descargar modelos.
- Espacio libre en disco para los modelos.

```bash
sw_vers -productVersion     # versión de macOS
uname -m                    # debe mostrar arm64
df -h ~                     # espacio libre
```

Comprueba si quedan restos de una instalación anterior:

```bash
ls -d /Applications/Ollama.app ~/.ollama 2>/dev/null
which -a ollama
echo "$OLLAMA_MODELS"
```

Si ya tienes modelos o datos que quieras conservar, cópialos antes de seguir.

## 3. Homebrew

Comprueba si ya lo tienes:

```bash
brew --version
```

Si no aparece, instálalo con la orden oficial de <https://brew.sh>:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

Al terminar, ejecuta las órdenes que el instalador indique en *Next steps* para añadir `brew` al `PATH`.

La purga de Ollama **no desinstala Homebrew**.

## 4. Instalación de Ollama

Usa el *cask* `ollama-app` (aplicación con icono en la barra de menús y comando de terminal). No instales a la vez la fórmula `ollama`.

### 4.1 Manual

```bash
brew update
brew install --cask ollama-app
open -a Ollama
ollama --version
```

Si la aplicación pide permiso para crear el comando en `/usr/local/bin`, normalmente no hace falta: Homebrew ya lo enlaza.

### 4.2 Con script

Guarda este contenido como `instalar_ollama.sh`:

```bash
#!/bin/bash
# instalar_ollama.sh - Instala Ollama en macOS (Homebrew) y descarga un modelo.
# Uso:  bash instalar_ollama.sh [modelo]     (por defecto: qwen3.5:0.8b)
set -e
MODELO="${1:-qwen3.5:0.8b}"

[ "$(uname -s)" = "Darwin" ] || { echo "Este script es solo para macOS."; exit 1; }
VER="$(sw_vers -productVersion)"
[ "${VER%%.*}" -ge 14 ] || { echo "Se necesita macOS 14 o posterior (tienes $VER)."; exit 1; }
command -v brew >/dev/null 2>&1 || { echo "Falta Homebrew (ver apartado 3 de la guia)."; exit 1; }
if brew list --formula ollama >/dev/null 2>&1; then
  echo "Ya tienes la formula 'ollama'. Desinstalala antes: brew uninstall ollama"; exit 1
fi

if brew list --cask ollama-app >/dev/null 2>&1; then
  echo "ollama-app ya esta instalado."
else
  brew install --cask ollama-app
fi

open -a Ollama
echo "Esperando al servidor..."
listo=0
for _ in $(seq 1 30); do
  if curl -fs http://127.0.0.1:11434/api/version >/dev/null 2>&1; then listo=1; break; fi
  sleep 2
done
[ "$listo" -eq 1 ] || { echo "El servidor no responde. Revisa ~/.ollama/logs/server.log"; exit 1; }

ollama pull "$MODELO"
echo "Listo. Ejecuta: ollama run $MODELO"
```

Ejecútalo:

```bash
bash instalar_ollama.sh                 # qwen3.5:0.8b
bash instalar_ollama.sh qwen3.5:2b      # otro modelo
```

## 5. Modelos y uso básico

| Modelo | Uso orientativo |
|---|---|
| `qwen3.5:0.8b` | Primera prueba; ocupa alrededor de 1 GB. Se equivoca con facilidad |
| `qwen3.5:2b` | Siguiente paso, todavía ligero |
| `qwen3.5:4b` | Debería responder mejor y es razonable para 24 GB |
| `qwen3.5:9b` | Salto de calidad razonable en 24 GB; ver apartado 5.1 |

```bash
ollama pull qwen3.5:0.8b             # descargar
ollama run qwen3.5:0.8b --verbose    # conversar y ver estadísticas
ollama list                          # modelos descargados
ollama ps                            # modelos cargados en memoria
ollama show qwen3.5:0.8b             # información del modelo
ollama stop qwen3.5:0.8b             # descargar de memoria
ollama rm qwen3.5:0.8b               # borrar del disco
```

Dentro del chat:

| Orden | Función |
|---|---|
| `/set nothink` | Desactiva el razonamiento para responder antes |
| `/set think` | Lo vuelve a activar |
| `/?` | Muestra la ayuda |
| `/bye` | Sale |

Los modelos cuya etiqueta incluye `cloud` se ejecutan en servidores remotos. Para trabajar en local, no los uses.

### 5.1 Elegir modelo según la memoria

Los tamaños son los de descarga que indica la biblioteca de Ollama para la familia `qwen3.5`; varían según la cuantización.

| Modelo | Descarga | Con 24 GB |
|---|---|---|
| `qwen3.5:0.8b` | 1,2–1,3 GB | De sobra; solo para comprobar que todo funciona |
| `qwen3.5:2b` | 2,7–3,1 GB | De sobra |
| `qwen3.5:4b` | 3,3–4,0 GB | De sobra |
| `qwen3.5:9b` | 6,6–7,6 GB | **Recomendado**: cabe con holgura junto a Open WebUI y el navegador |
| `qwen3.5:27b` | 17–20 GB | No recomendado: deja unos 5–7 GB para macOS y el resto, y es probable que se llegue al intercambio |
| `qwen3.5:35b` | 22 GB | No cabe |

Con una carga como la del ejemplo de la guía (16 GB de memoria usada, sin intercambio y presión en verde), pasar de un modelo de 4 GB a uno de unos 7 GB sigue dejando margen. Dos reglas prácticas:

- Elige un modelo cuyo tamaño de descarga sea como mucho la mitad de tu memoria, y menos si vas a usar contextos largos: el contexto (`num_ctx`) también consume memoria.
- macOS no suele ofrecer a la GPU toda la memoria del equipo, así que un modelo que roce los 24 GB no va a funcionar bien aunque «quepa» sobre el papel.

Para probar el 9b y comprobar que usa la GPU:

```bash
ollama pull qwen3.5:9b
ollama run qwen3.5:9b --verbose
ollama ps        # en otra terminal; debe indicar 100% GPU
```

Si `ollama ps` muestra un reparto con CPU, el modelo no cabe entero en la memoria de la GPU. Si el Monitor de Actividad pasa la presión de memoria a amarillo o empieza a usar intercambio, baja de modelo o reduce el contexto. Con el 9b puedes subir `num_ctx` a 8192 o 16384 sin problema; con el 27b ese margen desaparece.

## 6. API local

El servidor escucha por defecto en `http://127.0.0.1:11434`.

```bash
curl http://127.0.0.1:11434/api/version
curl http://127.0.0.1:11434/api/tags

curl http://127.0.0.1:11434/api/generate -d '{
  "model": "qwen3.5:0.8b",
  "prompt": "¿Qué es el gramaje de un tejido?",
  "stream": false,
  "think": false
}'
```

Ejemplo en Python sin instalar paquetes. Guárdalo como `prueba_ollama.py` y ejecútalo con `python3 prueba_ollama.py`:

```python
import json
import urllib.request

datos = {
    "model": "qwen3.5:0.8b",
    "prompt": "Explica en dos frases qué es el patronaje.",
    "stream": False,
    "think": False,
}
peticion = urllib.request.Request(
    "http://127.0.0.1:11434/api/generate",
    data=json.dumps(datos).encode("utf-8"),
    headers={"Content-Type": "application/json"},
)
with urllib.request.urlopen(peticion, timeout=300) as respuesta:
    print(json.load(respuesta)["response"])
```

### 6.1 Script de comprobación

Guarda este contenido como `comprobar_ollama.sh` y ejecútalo con `bash comprobar_ollama.sh`:

```bash
#!/bin/bash
# comprobar_ollama.sh - Estado de Ollama, prueba de un modelo y uso de la GPU.
# Uso:  bash comprobar_ollama.sh [modelo]     (por defecto: qwen3.5:0.8b)
MODELO="${1:-qwen3.5:0.8b}"
API="http://127.0.0.1:11434"

command -v ollama >/dev/null 2>&1 || { echo "No se encuentra el comando ollama."; exit 1; }
echo "== Version";  ollama --version
echo "== Servidor"
curl -fs "$API/api/version" || { echo "No responde. Abre la app: open -a Ollama"; exit 1; }
echo
echo "== Modelos descargados"; ollama list
echo "== Prueba con $MODELO"
curl -fsS "$API/api/generate" \
  -d "{\"model\":\"$MODELO\",\"prompt\":\"Responde en una frase: que es un tejido de punto?\",\"stream\":false,\"think\":false}" \
  || { echo "La prueba ha fallado. Esta descargado el modelo?"; exit 1; }
echo
echo "== Modelos en memoria (PROCESSOR deberia indicar 100% GPU)"; ollama ps
echo "== Espacio usado"; du -sh "$HOME/.ollama" 2>/dev/null
```

## 7. Configuración

Con la aplicación de macOS, las variables de entorno se definen con `launchctl`. Después hay que salir de Ollama desde la barra de menús y volver a abrirlo. Estos valores no se conservan al reiniciar el Mac.

| Variable | Función | Ejemplo |
|---|---|---|
| `OLLAMA_CONTEXT_LENGTH` | Tamaño del contexto; a mayor valor, más memoria | `8192` |
| `OLLAMA_KEEP_ALIVE` | Tiempo que el modelo sigue en memoria | `10m` |
| `OLLAMA_MODELS` | Carpeta de modelos | ruta absoluta |
| `OLLAMA_HOST` | Dirección en la que escucha el servidor | `0.0.0.0:11434` |

```bash
launchctl setenv OLLAMA_KEEP_ALIVE "10m"     # definir
launchctl getenv OLLAMA_KEEP_ALIVE           # consultar
launchctl unsetenv OLLAMA_KEEP_ALIVE         # eliminar
```

La aplicación también tiene ajustes propios, como la carpeta de modelos.

> **Seguridad:** no cambies `OLLAMA_HOST` si solo usas Ollama en el Mac. Con `0.0.0.0` otros equipos de la red pueden acceder a la API, que no pide autenticación por defecto.

## 8. Actualización

La aplicación se actualiza sola. Para forzarlo desde Homebrew:

```bash
brew update
brew upgrade --cask --greedy ollama-app
```

Para actualizar un modelo, repite `ollama pull nombre_del_modelo`.

## 9. Resolución de problemas

| Síntoma | Qué hacer |
|---|---|
| `command not found: ollama` | Abre otra terminal y revisa `which -a ollama` y `brew list --cask ollama-app` |
| El servidor no responde | `open -a Ollama` y revisa los registros |
| Puerto 11434 ocupado | `lsof -nP -iTCP:11434 -sTCP:LISTEN` |
| `ollama ps` indica uso de CPU | Prueba un modelo menor o reduce el contexto; comprueba la versión |
| Va lento o el Mac usa mucha memoria de intercambio | Revisa el Monitor de Actividad, usa un modelo menor y detén los que no necesites |

Registros:

```bash
tail -n 50 ~/.ollama/logs/server.log
tail -n 50 ~/.ollama/logs/app.log
```

## 10. Open WebUI

Interfaz web para usar desde el navegador los modelos de Ollama. En esta guía se instala con `uv`, sin Docker, para poder purgarlo con facilidad.

### 10.1 Opciones de instalación

| Opción | Ventajas | A tener en cuenta |
|---|---|---|
| **`uv` (recomendada aquí)** | Sin Docker; el script reúne datos y componentes en una carpeta | Se arranca desde la terminal |
| Aplicación de escritorio | Sin Docker ni configuración manual | Su purga hay que revisarla por separado |
| Docker | Instalación en contenedor | Añade Docker y una máquina virtual; el volumen de datos se elimina aparte |

### 10.2 Instalación y arranque

Necesitas Homebrew y Ollama en marcha (`open -a Ollama`), con al menos un modelo descargado.

```bash
brew list --formula uv     # indica si ya tenías uv
brew install uv
```

Anota si ya tenías `uv`: así sabrás si puedes desinstalarlo al purgar.

Guarda este contenido como `openwebui.sh`:

```bash
#!/bin/bash
# openwebui.sh - Open WebUI en macOS con uv, contenido en una sola carpeta.
# Uso:  bash openwebui.sh iniciar     (Ctrl+C para detenerlo)
#       bash openwebui.sh purgar
BASE="$HOME/openwebui-local"
MARCA="$BASE/.creado-por-openwebui-sh"

case "$1" in
  iniciar)
    command -v uvx >/dev/null 2>&1 || { echo "Falta uv. Instalalo con: brew install uv"; exit 1; }
    if [ -d "$BASE" ] && [ ! -f "$MARCA" ] && [ -n "$(ls -A "$BASE")" ]; then
      echo "$BASE ya existe y no la creo este script. No se toca."; exit 1
    fi
    mkdir -p "$BASE/datos" && touch "$MARCA" && cd "$BASE" || exit 1
    # Python, cache y datos, dentro de la carpeta
    export UV_CACHE_DIR="$BASE/uv-cache"
    export UV_PYTHON_INSTALL_DIR="$BASE/python"
    export UV_PYTHON_PREFERENCE="only-managed"
    export UV_PYTHON_INSTALL_BIN=0
    export HF_HOME="$BASE/huggingface"
    export DATA_DIR="$BASE/datos"
    export OLLAMA_BASE_URL="http://127.0.0.1:11434"
    curl -fs "$OLLAMA_BASE_URL/api/version" >/dev/null 2>&1 || echo "Aviso: Ollama no responde (open -a Ollama)."
    echo "Cuando termine de arrancar, abre http://localhost:8080"
    exec uvx --python 3.12 open-webui@latest serve --host 127.0.0.1 --port 8080
    ;;
  purgar)
    [ -f "$MARCA" ] || { echo "No hay una instalacion creada por este script en $BASE."; exit 1; }
    if lsof -nP -iTCP:8080 -sTCP:LISTEN >/dev/null 2>&1; then
      echo "El puerto 8080 esta en uso. Deten Open WebUI (Ctrl+C) antes de purgar."; exit 1
    fi
    du -sh "$BASE"
    read -r -p "Se borrara $BASE (chats y documentos incluidos). Escribe SI: " resp
    [ "$resp" = "SI" ] || { echo "Cancelado."; exit 1; }
    rm -rf "$BASE" && echo "Eliminado."
    ;;
  *) echo "Uso: bash $0 iniciar | purgar"; exit 1 ;;
esac
```

Arranca Open WebUI:

```bash
bash openwebui.sh iniciar
```

La primera vez tarda más porque descarga los componentes. Entre ellos está el modelo de *embeddings* que Open WebUI usa para buscar en tus documentos (RAG): en una instalación propia se descargó `all-MiniLM-L6-v2`, de unos 931 MB. Queda dentro de la carpeta del script, en `~/openwebui-local/huggingface/`, así que la purga se lo lleva, y solo se descarga una vez.

Durante ese arranque puede aparecer un informe de carga con la clave `embeddings.position_ids` marcada como `UNEXPECTED`. El propio mensaje indica que puede ignorarse cuando se carga desde otra arquitectura o tarea.

Cuando termine de arrancar:

1. Abre <http://localhost:8080>.
2. Crea la cuenta de administrador (la primera cuenta).
3. Elige en el selector un modelo de Ollama, por ejemplo `qwen3.5:0.8b`.

### 10.3 Qué hace el script

| Elemento | Configuración |
|---|---|
| Carpeta principal | `~/openwebui-local` |
| Datos | `~/openwebui-local/datos` (`DATA_DIR`) |
| Caché de `uv` y Python que descargue | Dentro de la carpeta principal |
| Caché de Hugging Face | Dentro de la carpeta principal (`HF_HOME`) |
| Conexión con Ollama | `http://127.0.0.1:11434` |
| Acceso | Solo desde el Mac (`--host 127.0.0.1`), puerto 8080 |
| Arranque | Manual; no crea un servicio |

El lanzador no limpia las variables de tu *shell*. Si tienes definida `OPENAI_API_KEY` o `ANTHROPIC_API_KEY`, Open WebUI puede tomarla y ofrecer también esos modelos de pago: apartado 12.

Por esas cachés, la carpeta ocupa bastante más que los chats que contiene: cuenta con más de 1 GB desde el primer arranque, más lo que añadan los documentos que subas. Consúltalo con `du -sh ~/openwebui-local`.

El script cambia a la carpeta principal antes de arrancar. Usa siempre el script: si ejecutas `uvx` por tu cuenta, los datos y las cachés pueden acabar en otro sitio.

### 10.4 Detener, volver a arrancar y actualizar

- **Detener:** pulsa **Ctrl+C** en la terminal donde se ejecuta.
- **Volver a arrancar:** `bash openwebui.sh iniciar`.
- **Versiones:** el script pide `open-webui@latest`. Antes de actualizar con datos importantes, haz una copia. `uv` puede reutilizar la versión que tiene en caché; para pedir expresamente la última, cambia en el script `uvx --python 3.12` por `uvx --refresh --python 3.12`.

### 10.5 Copia de seguridad

Con Open WebUI detenido:

```bash
tar -czf ~/openwebui-copia-$(date +%Y%m%d-%H%M).tar.gz -C ~/openwebui-local datos
```

Solo copia la carpeta `datos`, que es la que guarda chats, cuentas y documentos; deja fuera las cachés, que se vuelven a descargar. La copia queda fuera de la carpeta principal y **la purga no la borra**. Contiene tus datos, así que guárdala en un lugar seguro. Si existe `~/openwebui-local/.webui_secret_key`, consérvalo también (de forma segura) si quieres restaurar la instalación.

### 10.6 Problemas habituales

| Síntoma | Qué hacer |
|---|---|
| `Falta uv` | `brew install uv` |
| No aparecen modelos | Comprueba `curl http://127.0.0.1:11434/api/version` y `ollama list`; revisa la conexión de Ollama en los ajustes de administración |
| Puerto 8080 ocupado | `lsof -nP -iTCP:8080 -sTCP:LISTEN` para ver qué proceso lo usa |
| La carpeta ya existe y no se toca | No la creó el script: revisa su contenido y cámbiale el nombre si procede |
| La página no carga al principio | Espera a que termine el arranque y revisa los mensajes de la terminal |

Si cambias el puerto en el script, cámbialo en la orden `uvx`, en el mensaje con la dirección y en la comprobación de `purgar`.

---

## 11. Uso de Open WebUI: primeros pasos y ejemplos

Los pasos de este apartado provienen de la documentación de Open WebUI. Los nombres de los menús pueden cambiar entre versiones.

### 11.1 Primeros pasos tras el arranque

1. Abre <http://localhost:8080>.
2. Regístrate. **La primera cuenta que se crea es la de administrador.** Es una cuenta local, guardada en tu carpeta de datos, no un servicio externo.
3. Comprueba que en el selector de modelos, en la parte superior del chat, aparecen los de Ollama. Si no salen, ve al apartado 10.6.
4. Escribe un primer mensaje para confirmar que responde.

Después, este orden te permite avanzar de lo más simple a lo más útil:

| Paso | Para qué sirve | Apartado |
|---|---|---|
| Conversación básica | Comprobar modelos y velocidad | 11.2 |
| Modelo de tareas | Que las tareas de fondo no ralenticen el chat | 11.3 |
| Base de conocimiento | Preguntar a tus propios documentos | 11.4 |
| Modelo propio | Fijar instrucciones y parámetros reutilizables | 11.5 |
| Prompts guardados | Plantillas que se llaman con `/` | 11.6 |
| Contexto y memoria | Entender los límites | 11.7 |

### 11.2 Conversación básica

El selector de la parte superior cambia el modelo, incluso a mitad de conversación. Las conversaciones quedan en la barra lateral.

Ejemplos para probar:

```text
Explica en cinco líneas la diferencia entre tejido de punto y tejido de calada,
con un ejemplo de prenda para cada uno.
```

```text
Escribe un script de Python que lea un CSV con las columnas talla,cantidad
y dibuje un gráfico de barras con matplotlib. Comenta cada línea.
```

Con `qwen3.5:0.8b` las respuestas llegan rápido, pero se equivoca a menudo: úsalo para comprobar que todo funciona, no para contenido que vayas a dar por bueno. Para trabajar, `qwen3.5:4b` es una base más razonable y `qwen3.5:9b` es el mejor punto de partida con 24 GB (apartado 5.1).

Los modelos `qwen3.5` pueden razonar antes de responder, lo que alarga la espera. En la terminal se desactiva con `/set nothink`; en Open WebUI busca el control de razonamiento del propio chat o del modelo. No he comprobado dónde aparece en tu versión.

### 11.3 Modelo de tareas

Open WebUI hace peticiones pequeñas en segundo plano, por ejemplo para poner título a las conversaciones. Si las atiende tu modelo principal, el chat se nota más lento.

En **Settings → Admin → Interface**, la sección **Tasks** tiene dos selectores. El que se aplica a Ollama es **Local Task Model**, porque su conexión es de tipo local. La documentación recomienda un modelo rápido y sin razonamiento.

Ejemplo de reparto que encaja con esta guía:

| Función | Modelo |
|---|---|
| Chat principal | `qwen3.5:4b` |
| Local Task Model | `qwen3.5:0.8b` |

Así el modelo pequeño se ocupa de los títulos y el grande solo de responderte.

### 11.4 Base de conocimiento: preguntar a tus documentos

Esto es RAG: Open WebUI busca en tus archivos los fragmentos relacionados con la pregunta y se los pasa al modelo.

Para crear una:

1. Ve a **Workspace → Knowledge** y pulsa **Create**. Ponle nombre y descripción, por ejemplo «Tecnología en Moda».
2. Sube un archivo de texto o un PDF con texto (no escaneado) y **espera a que termine de procesarse**.
3. Añádela a una conversación, o asóciala a un modelo propio (apartado 11.5).
4. Pregunta algo cuya respuesta esté en el archivo y pide que cite el fragmento.
5. **Comprueba la respuesta y las fuentes contra el documento original.**

Para referenciarla desde el chat, escribe `#` en el cuadro de mensaje: se abre una lista con carpetas, bases de conocimiento y archivos sueltos. También acepta la dirección de una página web o de un vídeo de YouTube.

```text
# [elige aquí la base de conocimiento]
¿Qué criterios de evaluación figuran en el documento? Cita el fragmento exacto.
```

Cada elemento añadido tiene un interruptor **Full text**:

| Estado | Qué hace | Cuándo conviene |
|---|---|---|
| Desactivado (por defecto) | Solo recupera los fragmentos más relacionados | Muchos documentos o documentos largos |
| Activado | Inserta el archivo completo en el mensaje | Documentos cortos de referencia, cuando importa la precisión |

> **Con modelos pequeños.** Una base de conocimiento asociada a un modelo se consulta mediante herramientas, así que el modelo necesita admitir llamadas a funciones de forma fiable. La documentación advierte de que los modelos pequeños tienen dificultades con esa búsqueda en varios pasos. Si ves que no usa tus documentos, prueba a añadir el archivo directamente en la conversación con **Full text** activado, y revisa que el modelo tenga activadas las herramientas integradas y la categoría de base de conocimiento.

### 11.5 Modelo propio: instrucciones fijas

En **Workspace → Models → Create** envuelves un modelo de Ollama con un *system prompt*, parámetros, bases de conocimiento y herramientas, y lo guardas como una opción más del selector.

| Campo | Para qué |
|---|---|
| Base Model (From) | El modelo de Ollama que lo mueve, por ejemplo `qwen3.5:4b` |
| System prompt | Instrucciones fijas que recibe en cada conversación |
| Knowledge | Bases de conocimiento o archivos siempre disponibles |
| Parámetros avanzados | Temperatura, tamaño de contexto y similares |
| Prompt suggestions | Ejemplos que se ofrecen al abrir el chat |

Ejemplo de *system prompt* para un ayudante de asignatura:

```text
Eres un ayudante para una asignatura universitaria de tecnología en moda.
Responde en español de España y con precisión técnica.
Cuando la respuesta esté en los documentos adjuntos, cítalos textualmente
e indica el archivo. Si no está, dilo claramente en lugar de improvisar.
Si te piden código, usa Python comentado y explica qué hace cada bloque.
```

Esa última instrucción es la que más rinde con modelos pequeños: **prefieren decir «no lo sé» antes que inventar**, aunque no siempre lo cumplen.

### 11.6 Prompts guardados

En **Workspace → Prompts → Create** se guardan plantillas reutilizables que admiten variables, y se llaman en cualquier chat con una orden que empieza por `/`.

Ejemplo de plantilla, pensada para preparar material:

```text
Redacta 5 preguntas de test sobre el tema indicado, cada una con 4 opciones
y una sola correcta. Marca la correcta al final, no junto a la opción.
Nivel: alumnado de primer curso de grado.
```

La sintaxis exacta de las variables se indica en el editor y en la página *Prompts* de la documentación; no la he comprobado en tu versión, así que empieza con una plantilla sin variables y añádelas después.

### 11.7 Contexto y memoria

El modelo recibe la conversación completa en cada mensaje, no solo lo último que escribes. Por eso las conversaciones largas se vuelven más lentas y pueden terminar en un error de contexto excedido, que proviene del propio modelo y no de Open WebUI. La documentación avisa de que Open WebUI **no incluye un recortador de contexto propio**: eso se resuelve con extensiones.

En la práctica:

- Abre una conversación nueva al cambiar de tema, en lugar de alargar una enorme.
- Con **Full text** activado, un documento largo consume mucho contexto; valóralo según el tamaño del archivo.
- Ampliar el contexto en los parámetros avanzados consume más memoria. Con 24 GB tienes margen, pero vigila el Monitor de Actividad si subes mucho ese valor con un modelo mediano.

### 11.8 Siguientes pasos

| Qué hacer | Cómo | Dónde |
|---|---|---|
| Descargar un modelo más capaz | `ollama pull qwen3.5:9b` | Apartado 5.1 |
| Repartir el trabajo de fondo | Configurar el *Local Task Model* | Apartado 11.3 |
| Preguntar a tus documentos | Crear una base de conocimiento | Apartado 11.4 |
| Dejar fijas tus instrucciones | Crear un modelo propio | Apartado 11.5 |
| Automatizar lo que repitas | Guardar prompts con `/` | Apartado 11.6 |
| Usarlo desde tus programas | API de Ollama en `127.0.0.1:11434` | Apartado 6 |
| Proteger lo que acumules | Copia de seguridad de `datos` | Apartado 10.5 |
| Usar modelos de pago con criterio | Revisar coste y privacidad | Apartado 12 |
| Dejar el Mac como estaba | Purga de ambos programas | Apartado 13 |

Si vas a usarlo a menudo, instalar la página como aplicación desde el navegador (en Chrome o Edge, el icono de instalación de la barra de direcciones) te deja una ventana propia; seguirá necesitando que el servidor esté arrancado en la terminal.

Dos cosas que conviene no perder de vista:

- **Con los modelos de Ollama, tus datos no salen del Mac** (con modelos externos sí: apartado 12), pero tampoco hay nada que los revise: un modelo pequeño se equivoca con seguridad aparente, así que comprueba lo que vayas a reutilizar.
- **No es un servicio**: si cierras la terminal o reinicias el Mac, hay que volver a ejecutar `bash openwebui.sh iniciar`.

---

## 12. Modelos externos: OpenAI y Anthropic

Open WebUI no se limita a Ollama. Este apartado explica por qué pueden aparecer modelos que no has configurado, qué implica usarlos y cómo dejarlo como prefieras.

### 12.1 Por qué aparecen modelos que no has configurado

La conexión con OpenAI viene activada de serie (`ENABLE_OPENAI_API` vale `True`) y la clave puede leerse de la variable `OPENAI_API_KEY`. El lanzador hereda el entorno de tu terminal, así que una clave definida en tu configuración personal llega a Open WebUI sin que hagas nada más. Entonces se muestra **el catálogo completo al que da acceso esa clave**.

Una señal inconfundible: en la lista aparecen modelos de transcripción o *realtime*, que no son de chat y fallarán si los seleccionas.

Para comprobar de dónde sale la clave:

```bash
echo "${OPENAI_API_KEY:+definida}" "${ANTHROPIC_API_KEY:+definida}"
grep -n 'OPENAI_API_KEY\|ANTHROPIC_API_KEY' \
  ~/.zshrc ~/.zprofile ~/.zshenv ~/.zlogin ~/.profile ~/.bashrc ~/.bash_profile 2>/dev/null
launchctl getenv OPENAI_API_KEY
```

La segunda orden busca en los archivos de configuración habituales; la tercera comprueba si está definida con `launchctl`, en cuyo caso también la ven las aplicaciones con interfaz.

> **No tiene nada que ver con Siri.** La integración de ChatGPT en Siri usa una cuenta de ChatGPT, no una clave de API, y una aplicación de macOS no escribe variables en tu *shell*. Si la variable existe, la añadió un archivo de configuración tuyo o un instalador.

### 12.2 Qué cambia al usarlos

| Aspecto | Modelos de Ollama | Modelos externos |
|---|---|---|
| Dónde se procesa | En tu Mac | En los servidores del proveedor |
| Coste | Ninguno | Por *token*, a tu cuenta |
| Sin conexión | Funcionan | No funcionan |
| Calidad | Limitada en modelos pequeños | Muy superior |

Dos precisiones:

- **Tus documentos se siguen indexando en local.** El modelo de *embeddings* que se descarga al arrancar trabaja en tu equipo, así que, al usar una base de conocimiento con un modelo externo, viajan tu pregunta y los fragmentos recuperados, no el archivo completo ni el índice.
- **Con material de alumnado o datos personales**, el uso de un servicio externo entra en el ámbito de la normativa de protección de datos de tu institución. Para eso, los modelos locales evitan el problema de raíz.

### 12.3 Cómo se factura

Se paga por *token*, de entrada y de salida, con tarifas propias de cada modelo. **Es independiente de cualquier suscripción:** tener ChatGPT Plus no incluye uso de la API.

Tres factores que encarecen más de lo esperado:

| Factor | Efecto |
|---|---|
| La conversación se reenvía entera en cada mensaje | El coste de un hilo crece a cada turno; lo mismo con los fragmentos de una base de conocimiento |
| Los modelos de razonamiento | Cobran como salida lo que «piensan», aunque no se vea en la respuesta |
| Las tareas de fondo | Títulos y etiquetas también se facturan |

Sobre lo último: cuando el modelo del chat es externo, Open WebUI usa el selector **External Task Model** de **Settings → Admin → Interface**, sección *Tasks*, el mismo sitio del apartado 11.3. La documentación recomienda poner ahí un modelo rápido, barato y sin razonamiento. Si lo dejas sin configurar y chateas con un modelo «pro», esas llamadas pueden acabar en el modelo caro.

Antes de usarlo de forma habitual:

1. Consulta las tarifas en la página de precios del proveedor, porque varían mucho entre modelos y cambian a menudo.
2. Configura un límite de gasto con avisos en el panel de facturación de tu cuenta.
3. Revisa el consumo los primeros días.

### 12.4 Dejar solo modelos locales

En **Settings → Admin → Connections**, cada conexión tiene un interruptor para desactivarla. Desactiva la de OpenAI y vacía el campo de la clave.

Hazlo desde ahí, no quitando la variable de entorno: esos ajustes se guardan en la base de datos, y lo que cambies en el panel de administración tiene prioridad sobre la variable. Dicho de otro modo, **tu clave ya está guardada dentro de `~/openwebui-local/datos`** en cuanto Open WebUI la ha leído una vez.

Para que una instalación futura no vuelva a tomarla, añade esta línea en `openwebui.sh`, justo antes de la orden `exec`:

```bash
unset OPENAI_API_KEY ANTHROPIC_API_KEY
exec uvx --python 3.12 open-webui@latest serve --host 127.0.0.1 --port 8080
```

Esto solo evita que las lea; no borra lo ya guardado. Para eso, el panel de administración o la purga del apartado 13.5.

### 12.5 Mantener ambos con la lista ordenada

Si prefieres conservar los modelos de pago, merece la pena limpiar el selector. En **Admin Panel → Settings → Models** puedes ocultar modelos sin borrarlos, y hay acciones en bloque para activar o desactivar todos los de la vista, pensadas justo para proveedores que exponen cientos de modelos.

Un reparto práctico:

| Para qué | Modelo |
|---|---|
| Pruebas, borradores y cualquier cosa sensible | Ollama en local |
| Respuestas que vas a reutilizar | Un modelo externo de chat |
| Tareas de fondo | El más barato disponible |

Puedes cambiar de modelo a mitad de conversación, así que una opción cómoda es empezar en local y pasar al externo solo cuando la respuesta no te convenza.

### 12.6 Añadir Anthropic (Claude)

Open WebUI se conecta a Anthropic a través de su endpoint compatible con OpenAI. Anthropic indica que ese endpoint está pensado para evaluación y pruebas: para chat funciona, pero PDF, citas, *thinking* extendido o caché de prompts requieren su API nativa.

**Desde la interfaz:**

1. Abre **Settings → Admin → Connections** y pulsa **Add Connection** (➕).
2. Si tu versión ofrece selector de proveedor, elige **Anthropic**; si no, añádela en la sección OpenAI.
3. URL: `https://api.anthropic.com/v1` (sin barra final). Clave: tu API key de Anthropic.
4. Guarda y recarga la página: los modelos de Claude aparecen en el selector.

**Desde la terminal, con el script** `anadir_anthropic_openwebui.sh`. Usa la API de administración de Open WebUI, que debe estar en marcha, y conserva las conexiones que ya tengas. Te pide el correo y la contraseña de tu cuenta de administrador de Open WebUI, que usa solo para iniciar sesión y obtener un token temporal; **la contraseña no sirve como clave de API**. Si prefieres una clave de API, defínela en `OPENWEBUI_TOKEN` (Ajustes → Cuenta → Claves de API; si no aparece, actívalas en Panel de administración → Ajustes → General). Las claves y la contraseña se piden sin eco y no se guardan en ningún fichero.

```bash
bash anadir_anthropic_openwebui.sh ver      # lista las conexiones (sin mostrar claves)
bash anadir_anthropic_openwebui.sh anadir   # añade Anthropic, o actualiza su clave
bash anadir_anthropic_openwebui.sh quitar   # elimina la conexión de Anthropic
```

```bash
#!/bin/bash
# anadir_anthropic_openwebui.sh - Añade (o quita) la conexión de Anthropic en Open WebUI
# mediante su API de administración. Open WebUI debe estar en marcha.
#
# Uso:  bash anadir_anthropic_openwebui.sh [ver|anadir|quitar]     (por defecto: anadir)
#
# Variables opcionales:
#   OPENWEBUI_URL        dirección de Open WebUI   (por defecto http://127.0.0.1:8080)
#   OPENWEBUI_TOKEN      clave de API de un administrador (o JWT). Si no la defines,
#                        el script inicia sesión con el correo y la contraseña de tu
#                        cuenta de administrador (se piden; la contraseña, sin eco)
#   ANTHROPIC_API_KEY    clave de Anthropic; si falta, se pide
# Las claves se piden sin eco y no se escriben en ningún fichero ni en la línea de órdenes.
#
# La contraseña de Open WebUI NO sirve como clave de API: por eso el script la usa solo
# para iniciar sesión y obtener un token temporal. Si prefieres una clave de API:
# Ajustes → Cuenta → Claves de API (un administrador debe activarlas antes en
# Panel de administración → Ajustes → General).
set -euo pipefail

ACCION="${1:-anadir}"
case "$ACCION" in ver|anadir|quitar) ;; *) echo "Uso: bash $0 [ver|anadir|quitar]" >&2; exit 2 ;; esac
command -v python3 >/dev/null || { echo "Hace falta python3." >&2; exit 1; }

export OPENWEBUI_URL="${OPENWEBUI_URL:-http://127.0.0.1:8080}"
export OPENWEBUI_TOKEN="${OPENWEBUI_TOKEN:-}"
if [ -z "$OPENWEBUI_TOKEN" ]; then
  read -r -p "Correo de la cuenta de administrador de Open WebUI: " OPENWEBUI_EMAIL
  read -r -s -p "Contraseña: " OPENWEBUI_PASSWORD; echo
  export OPENWEBUI_EMAIL OPENWEBUI_PASSWORD
fi
if [ "$ACCION" = "anadir" ] && [ -z "${ANTHROPIC_API_KEY:-}" ]; then
  read -r -s -p "Clave de API de Anthropic: " ANTHROPIC_API_KEY; echo
fi
export ACCION
export ANTHROPIC_API_KEY="${ANTHROPIC_API_KEY:-}"

python3 -I - <<'PY'
import json, os, sys, urllib.request, urllib.error

BASE = os.environ["OPENWEBUI_URL"].rstrip("/")
TOKEN = os.environ["OPENWEBUI_TOKEN"]
ACCION = os.environ["ACCION"]
ANT_URL = "https://api.anthropic.com/v1"

def llamar(metodo, ruta, cuerpo=None, auth=True):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    cab = {"Content-Type": "application/json"}
    if auth:
        cab["Authorization"] = "Bearer " + TOKEN
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo, headers=cab)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if not auth:
            sys.exit(f"Inicio de sesión rechazado ({e.code}): revisa el correo y la contraseña.")
        sys.exit(f"Open WebUI respondió {e.code} en {ruta}. Comprueba que la cuenta sea de "
                 "administrador (o que la clave de API sea válida y esté permitida); "
                 "si sigue fallando, usa los pasos manuales del apartado 12.6.")
    except urllib.error.URLError as e:
        sys.exit(f"No se pudo conectar con {BASE}: {e.reason}. ¿Está en marcha Open WebUI?")

if not TOKEN:
    r = llamar("POST", "/api/v1/auths/signin",
               {"email": os.environ["OPENWEBUI_EMAIL"], "password": os.environ["OPENWEBUI_PASSWORD"]},
               auth=False)
    TOKEN = r.get("token") or sys.exit("El inicio de sesión no devolvió token.")

cfg = llamar("GET", "/openai/config")
urls = list(cfg.get("OPENAI_API_BASE_URLS", []))
claves = list(cfg.get("OPENAI_API_KEYS", []))
claves += [""] * (len(urls) - len(claves))
confs = dict(cfg.get("OPENAI_API_CONFIGS", {}))

def indices():
    return [i for i, u in enumerate(urls) if u.rstrip("/") == ANT_URL]

def listar():
    print(f"Conexiones en {BASE} (OpenAI activo: {cfg.get('ENABLE_OPENAI_API')}):")
    for i, u in enumerate(urls):
        on = confs.get(str(i), {}).get("enable", True)
        print(f"  [{i}] {u}  clave: {'sí' if claves[i] else 'no'}  activa: {'sí' if on else 'no'}")

if ACCION == "ver":
    listar(); sys.exit(0)

if ACCION == "anadir":
    clave = os.environ["ANTHROPIC_API_KEY"].strip()
    if not clave:
        sys.exit("Falta la clave de Anthropic.")
    idx = indices()
    if idx:
        i = idx[0]; claves[i] = clave
        confs[str(i)] = {**confs.get(str(i), {}), "enable": True}
        print("Ya existía la conexión de Anthropic: clave actualizada.")
    else:
        urls.append(ANT_URL); claves.append(clave)
        confs[str(len(urls) - 1)] = {"enable": True, "connection_type": "external",
                                     "provider": "anthropic", "prefix_id": "", "tags": [], "model_ids": []}
        print("Conexión de Anthropic añadida.")
else:  # quitar
    idx = indices()
    if not idx:
        print("No hay ninguna conexión de Anthropic."); sys.exit(0)
    n0 = len(urls)
    conservar = [i for i in range(n0) if i not in idx]
    # las configuraciones se indexan por posición: se reasignan al quitar una conexión
    confs = {str(n): confs[str(i)] for n, i in enumerate(conservar) if str(i) in confs}
    urls = [urls[i] for i in conservar]; claves = [claves[i] for i in conservar]
    print("Conexión de Anthropic eliminada.")

nuevo = {"ENABLE_OPENAI_API": cfg.get("ENABLE_OPENAI_API", True),
         "OPENAI_API_BASE_URLS": urls, "OPENAI_API_KEYS": claves, "OPENAI_API_CONFIGS": confs}
res = llamar("POST", "/openai/config/update", nuevo)
cfg.update(res); urls = res.get("OPENAI_API_BASE_URLS", urls)
claves = res.get("OPENAI_API_KEYS", claves); confs = res.get("OPENAI_API_CONFIGS", confs)
listar()
print("Recarga la página de Open WebUI; los modelos de Claude aparecerán en el selector.")
PY
```

> **Sin probar en Open WebUI real:** el script se ha comprobado contra un servidor simulado con la forma de la API descrita en el código de Open WebUI, no contra una instalación. Si responde 401 o 403, usa los pasos de la interfaz.

Después de conectarla:

- Pon un modelo barato como **External Task Model** (apartado 12.3), porque títulos y etiquetas también se facturan.
- Oculta los modelos que no uses en **Admin Panel → Settings → Models** (apartado 12.5).
- El gasto va contra el crédito de tu cuenta de la consola de Anthropic: revisa ahí el consumo los primeros días.
- La clave queda guardada en la base de datos de Open WebUI (`~/openwebui-local/datos`), igual que la de OpenAI; la purga del apartado 13.5 la elimina.

---

## 13. Purga completa

Orden recomendado si quieres eliminarlo todo:

1. Detén Open WebUI con **Ctrl+C** y ejecuta `bash openwebui.sh purgar` (apartado 13.5).
2. Purga Ollama (apartados 13.1 a 13.4).
3. Si instalaste `uv` solo para esto: `brew uninstall uv`.

> ⚠️ **Acción irreversible.** Borra modelos, configuración y todo lo guardado en `~/.ollama`, sin pasar por la Papelera. También elimina otras instalaciones de Ollama en las rutas habituales. Copia antes lo que quieras conservar.

### 13.1 Script (recomendado)

Guarda este contenido como `purgar_ollama.sh`:

```bash
#!/bin/bash
# purgar_ollama.sh - Elimina Ollama de macOS, incluidos modelos y configuracion.
# Uso:  bash purgar_ollama.sh            -> simulacion (no borra nada)
#       bash purgar_ollama.sh --purgar   -> borra tras pedir confirmacion

RUTAS=(
  "/Applications/Ollama.app"
  "$HOME/.ollama"
  "$HOME/Library/Application Support/Ollama"
  "$HOME/Library/Caches/com.electron.ollama"
  "$HOME/Library/Caches/ollama"
  "$HOME/Library/Preferences/com.electron.ollama.plist"
  "$HOME/Library/Saved Application State/com.electron.ollama.savedState"
  "$HOME/Library/WebKit/com.electron.ollama"
)
CLI="/usr/local/bin/ollama"

listar() {
  for r in "${RUTAS[@]}" "$CLI"; do
    if [ -e "$r" ] || [ -L "$r" ]; then echo "  $r"; fi
  done
  if command -v brew >/dev/null 2>&1; then
    brew list --cask ollama-app >/dev/null 2>&1 && echo "  Homebrew cask: ollama-app"
    brew list --formula ollama >/dev/null 2>&1 && echo "  Homebrew formula: ollama"
    find "$(brew --cache)" -iname '*ollama*' 2>/dev/null | sed 's/^/  /'
  fi
}

echo "Elementos de Ollama encontrados:"
listar

if [ "$1" != "--purgar" ]; then
  echo; echo "Simulacion: no se ha borrado nada. Para borrar: bash $0 --purgar"
  exit 0
fi

echo
read -r -p "Se borraran sin pasar por la Papelera. Escribe SI para continuar: " resp
[ "$resp" = "SI" ] || { echo "Cancelado."; exit 1; }

# 1. Detener la app y el servidor
osascript -e 'quit app "Ollama"' >/dev/null 2>&1
sleep 2
pkill -x Ollama 2>/dev/null
pkill -x ollama 2>/dev/null

# 2. Desinstalar lo gestionado por Homebrew
if command -v brew >/dev/null 2>&1; then
  if brew list --formula ollama >/dev/null 2>&1; then
    brew services stop ollama
    brew uninstall --formula ollama
  fi
  if brew list --cask ollama-app >/dev/null 2>&1; then
    brew uninstall --cask ollama-app
  fi
  # Instaladores descargados que Homebrew guarda en cache
  find "$(brew --cache)" -iname '*ollama*' -prune -exec rm -rf {} + 2>/dev/null
fi

# 3. Borrar restos
for r in "${RUTAS[@]}"; do
  if [ -e "$r" ] || [ -L "$r" ]; then
    rm -rf "$r" 2>/dev/null || sudo rm -rf "$r"
  fi
done
if [ -e "$CLI" ] || [ -L "$CLI" ]; then sudo rm -f "$CLI"; fi

# 4. Variables de entorno definidas con launchctl
for v in OLLAMA_HOST OLLAMA_MODELS OLLAMA_ORIGINS OLLAMA_KEEP_ALIVE OLLAMA_CONTEXT_LENGTH; do
  launchctl unsetenv "$v" 2>/dev/null
done

# 5. Comprobacion
echo; echo "Restos en las rutas conocidas (vacio = ninguno):"
listar
echo; echo "Comprobaciones finales:"
fallos=0
comprobar() {  # comprobar "descripcion" <0 si esta bien>
  if [ "$2" -eq 0 ]; then echo "  OK     $1"; else echo "  AVISO  $1"; fallos=1; fi
}
command -v ollama >/dev/null 2>&1;                         comprobar "el comando ollama ya no existe" $(( $? == 0 ))
curl -fs --max-time 3 http://127.0.0.1:11434 >/dev/null 2>&1; comprobar "no hay servidor en el puerto 11434" $(( $? == 0 ))
[ -e "$HOME/.ollama" ];                                    comprobar "~/.ollama no existe" $(( $? == 0 ))
if command -v brew >/dev/null 2>&1; then
  brew list 2>/dev/null | grep -qi ollama;                 comprobar "Homebrew no tiene paquetes de ollama" $(( $? == 0 ))
fi
[ "$fallos" -eq 0 ] && echo "  Todo limpio." || echo "  Revisa los AVISO: queda algo de Ollama."
echo; echo "Otros ficheros con 'ollama' en el nombre (revisalos a mano):"
find "$HOME/Library" /Library/LaunchAgents /Library/LaunchDaemons -iname '*ollama*' -prune -print 2>/dev/null
```

Primero simula y revisa la lista. Después, purga:

```bash
bash purgar_ollama.sh
bash purgar_ollama.sh --purgar
```

La lista de la simulación no incluye la búsqueda de otros ficheros ni las variables de `launchctl`. Al purgar, el script elimina las variables `OLLAMA_*` que contempla y al final muestra otros ficheros que encuentre en las carpetas `Library` revisadas.

### 13.2 Alternativa corta con Homebrew

```bash
brew uninstall --zap --cask ollama-app
```

Según una prueba publicada, mueve los datos a la Papelera: hay que vaciarla para eliminarlos (y se borrará **todo** lo que contenga). Su lista no incluye `~/Library/Caches/ollama`.

### 13.3 Revisión manual

El script no elimina:

- Modelos en una carpeta personalizada (`OLLAMA_MODELS` o ajustes de la app). **Anota la ruta antes de purgar** y borra después solo los datos de Ollama.
- Líneas añadidas a `~/.zshrc`, `~/.zprofile` u otros ficheros. Localízalas con `grep -n OLLAMA ~/.zshrc ~/.zprofile 2>/dev/null`.
- LaunchAgents u otros ficheros propios. El script solo lista los que contengan «ollama» en el nombre.
- Open WebUI y sus datos (apartado 13.5), ni otros programas complementarios.
- Scripts descargados, Homebrew, historial de la terminal y copias de seguridad.

Revisa también *Ajustes del Sistema → General → Ítems de inicio*.

### 13.4 Verificación final

```bash
which -a ollama
ls -d /Applications/Ollama.app ~/.ollama 2>/dev/null
pgrep -il ollama
curl -s --max-time 3 http://127.0.0.1:11434/api/version
brew list 2>/dev/null | grep -i ollama
```

Si todo se ha eliminado, ninguna orden debería mostrar resultados relativos a Ollama (`which` puede indicar que no lo encuentra).

### 13.5 Purga de Open WebUI

> ⚠️ **Acción irreversible.** Borra `~/openwebui-local`, incluidos chats y documentos, sin pasar por la Papelera.

Detén Open WebUI y ejecuta uno de los dos scripts. El segundo, `purgar_openwebui.sh`, es independiente de `openwebui.sh`, funciona en macOS y en Linux, y empieza con una simulación:

```bash
bash openwebui.sh purgar          # el de siempre: pide SI y borra
bash purgar_openwebui.sh          # simulación: muestra qué borraría y no toca nada
bash purgar_openwebui.sh --purgar # borra tras pedir que escribas SI
```

Ambos solo actúan si la carpeta tiene la marca que creó `openwebui.sh`, se detienen si Open WebUI sigue en marcha y piden que escribas `SI`. `purgar_openwebui.sh` además desglosa el espacio por subcarpeta (datos, modelo de embeddings, Python y caché de uv) y avisa, sin borrarlos, de posibles restos fuera de la carpeta, como `~/.cache/huggingface`. No toca Ollama ni sus modelos: para eso está `purgar_ollama.sh`.

```bash
#!/bin/bash
# purgar_openwebui.sh - Elimina la instalacion de Open WebUI hecha con openwebui.sh
# (macOS o Linux): datos, chats, documentos, Python, cache de uv y modelo de embeddings.
# Uso:  bash purgar_openwebui.sh            -> simulacion (no borra nada)
#       bash purgar_openwebui.sh --purgar   -> borra tras pedir confirmacion
# No toca Ollama ni sus modelos (para eso: purgar_ollama.sh).

BASE="$HOME/openwebui-local"
MARCA="$BASE/.creado-por-openwebui-sh"
PUERTO=8080

en_uso() {
  if command -v lsof >/dev/null 2>&1; then
    lsof -nP -iTCP:"$PUERTO" -sTCP:LISTEN >/dev/null 2>&1
  elif command -v ss >/dev/null 2>&1; then
    ss -ltn "sport = :$PUERTO" 2>/dev/null | grep -q LISTEN
  else
    return 1
  fi
}

echo "Open WebUI encontrado:"
if [ -d "$BASE" ]; then
  echo "  $BASE ($(du -sh "$BASE" 2>/dev/null | cut -f1))"
  for d in datos huggingface python uv-cache; do
    [ -e "$BASE/$d" ] && echo "    - $d: $(du -sh "$BASE/$d" 2>/dev/null | cut -f1)"
  done
else
  echo "  (nada en $BASE)"
fi

# Restos fuera de la carpeta: solo se avisa, no se borran (pueden ser de otros programas)
echo
echo "Posibles restos fuera de la carpeta (revisalos a mano; no se borran):"
for r in "$HOME/.cache/huggingface" "$HOME/.cache/open-webui" "$HOME/.local/share/open-webui" \
         "$HOME/Library/Caches/open-webui" "$HOME/.config/open-webui"; do
  [ -e "$r" ] && echo "  $r"
done
if command -v uv >/dev/null 2>&1; then
  uv tool list 2>/dev/null | grep -i 'open-webui' | sed 's/^/  uv tool: /'
fi

if [ "$1" != "--purgar" ]; then
  echo; echo "Simulacion: no se ha borrado nada. Para borrar: bash $0 --purgar"
  exit 0
fi

[ -d "$BASE" ] || { echo "Nada que borrar."; exit 0; }
if [ ! -f "$MARCA" ]; then
  echo "$BASE no la creo openwebui.sh (falta $MARCA). No se toca."; exit 1
fi
if en_uso || pgrep -f 'open-webui' >/dev/null 2>&1; then
  echo "Open WebUI sigue en marcha (puerto $PUERTO o proceso open-webui)."
  echo "Detenlo con Ctrl+C en su terminal, o con: pkill -f open-webui"; exit 1
fi

echo
read -r -p "Se borrara $BASE con chats, documentos y cuentas, sin Papelera. Escribe SI: " resp
[ "$resp" = "SI" ] || { echo "Cancelado."; exit 1; }

rm -rf "$BASE"

echo
if [ -e "$BASE" ]; then echo "No se pudo borrar $BASE por completo."; exit 1; fi
echo "Eliminado: $BASE"

echo; echo "Comprobaciones finales:"
fallos=0
comprobar() {  # comprobar "descripcion" <0 si esta bien>
  if [ "$2" -eq 0 ]; then echo "  OK     $1"; else echo "  AVISO  $1"; fallos=1; fi
}
[ -e "$BASE" ];                                comprobar "$BASE no existe" $(( $? == 0 ))
en_uso;                                        comprobar "nada escucha en el puerto $PUERTO" $(( $? == 0 ))
pgrep -f 'open-webui' >/dev/null 2>&1;         comprobar "no hay procesos open-webui" $(( $? == 0 ))
[ "$fallos" -eq 0 ] && echo "  Todo limpio." || echo "  Revisa los AVISO."
echo "No se ha tocado: Ollama y sus modelos, el navegador (datos de localhost:8080) ni lineas de ~/.zshrc."
```

Después:

- Desinstala `uv` solo si no lo usas para nada más: `brew uninstall uv`.
- Borra desde el navegador los datos del sitio `localhost:8080`.
- Revisa las copias de seguridad y exportaciones que hayas guardado; si configuraste una clave de API, la copia de la carpeta `datos` también la contiene.
- No puedo garantizar que ningún componente o extensión escriba fuera de la carpeta.

Comprobación (con `openwebui-local` eliminada, no debería aparecer):

```bash
ls -d ~/openwebui-local 2>/dev/null
lsof -nP -iTCP:8080 -sTCP:LISTEN
```

La segunda orden puede mostrar otro programa que use ese puerto.

---

## Anexo: máquina virtual con Debian 13

Solo si necesitas aislamiento. En una VM Linux, Ollama funciona con la CPU, sin la GPU Metal. Los ajustes de Debian son una adaptación de una guía de UTM hecha con Ubuntu.

### A.1 UTM y la máquina virtual

```bash
brew install --cask utm
```

Descarga desde <https://www.debian.org> la ISO *netinst* **arm64** de Debian 13. En UTM: **+ → Virtualize → Linux**, marca **Use Apple Virtualization** y elige la ISO.

| Parámetro | Valor propuesto |
|---|---|
| Memoria | 8 GB |
| CPU | 6 núcleos |
| Disco | 40 GB |
| Red | Shared Network |
| Rosetta | Desactivado |

### A.2 Instalación de Debian

- Deja vacía la contraseña de root para que tu usuario tenga `sudo`.
- Sin escritorio; marca **SSH server** y las utilidades estándar.
- Al terminar, apaga, quita la ISO y arranca de nuevo.
- Consulta la IP con `ip -4 a` y conecta desde el Mac con `ssh tu_usuario@IP_DE_LA_VM`.

### A.3 Ollama dentro de la VM

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y curl zstd
curl -fsSL https://ollama.com/install.sh | sh
systemctl status ollama
ollama run qwen3.5:0.8b --verbose
ollama ps        # en otra sesión: 100% CPU
```

Para acceder a la API desde el Mac, ejecuta `sudo systemctl edit ollama`, añade lo siguiente y reinicia con `sudo systemctl restart ollama`:

```ini
[Service]
Environment="OLLAMA_HOST=0.0.0.0:11434"
```

Mantén la red en *Shared Network*, no en *Bridged*.

### A.4 Variante híbrida

Ollama se ejecuta en macOS y tus programas en la VM. Estos usan la dirección del Mac **vista desde la VM** (consulta la puerta de enlace con `ip route`). Ollama debe escuchar en una dirección accesible desde la VM (apartado 7). Con `0.0.0.0` también queda expuesto a tu red local: protege el acceso con un cortafuegos. No he comprobado esta configuración con UTM.

```bash
# En la VM
ip route | grep default
curl http://IP_DEL_MAC:11434/api/version
```

### A.5 Purga de la VM

Apaga la VM y elimínala desde UTM: se borran su sistema y los modelos guardados en su disco. Borra aparte la ISO y las carpetas compartidas que ya no necesites. Si tampoco quieres UTM:

```bash
brew uninstall --cask utm
```

Esta orden quita la aplicación; no garantiza el borrado de sus datos.

---

## Referencias

- Ollama en macOS: <https://docs.ollama.com/macos>
- Open WebUI, documentación: <https://docs.openwebui.com/>
- Open WebUI, inicio rápido: <https://docs.openwebui.com/getting-started/quick-start/>
- Open WebUI, lo esencial: <https://docs.openwebui.com/getting-started/essentials/>
- Open WebUI, Workspace: <https://docs.openwebui.com/features/workspace/>
- Open WebUI, bases de conocimiento: <https://docs.openwebui.com/features/workspace/knowledge/>
- Open WebUI, RAG: <https://docs.openwebui.com/features/chat-conversations/rag/>
- Open WebUI, modelos de tareas: <https://docs.openwebui.com/features/administration/task-models>
- Open WebUI, variables de entorno: <https://docs.openwebui.com/reference/env-configuration/>
- Open WebUI, conexión con OpenAI: <https://docs.openwebui.com/getting-started/quick-start/connect-a-provider/starting-with-openai>
- Open WebUI, conexión con Anthropic: <https://docs.openwebui.com/getting-started/quick-start/connect-a-provider/starting-with-anthropic>
- Open WebUI, conectar un modelo: <https://docs.openwebui.com/ecosystem/computer/ai/connect-a-model>
- Ollama en Linux: <https://docs.ollama.com/linux>
- Desinstalación (código de la documentación): <https://github.com/ollama/ollama/blob/main/docs/macos.mdx>
- Cask `ollama-app`: <https://github.com/Homebrew/homebrew-cask/blob/main/Casks/o/ollama-app.rb>
- Prueba de desinstalación con Homebrew: <https://mole.fit/tested-apps/ollama>
- Modelo: <https://ollama.com/library/qwen3.5:0.8b>
- Etiquetas y tamaños de qwen3.5: <https://ollama.com/library/qwen3.5/tags>
- Guía de UTM: <https://computingforgeeks.com/?p=181950>

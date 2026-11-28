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

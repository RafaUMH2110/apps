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

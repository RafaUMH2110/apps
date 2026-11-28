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

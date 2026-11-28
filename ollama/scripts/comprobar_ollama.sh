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

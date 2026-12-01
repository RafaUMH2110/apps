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

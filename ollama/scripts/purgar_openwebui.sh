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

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

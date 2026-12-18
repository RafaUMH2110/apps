# TeleHomeFamily · iPad

Versión de **TeleHomeFamily** para iPad: una sola pantalla con **Dispositivos** a la izquierda y **Horarios** a la derecha (en vertical se apilan). Sin gráficas ni consumos y sin pantalla de Ajustes.

## Cómo funciona

- La primera vez pide la **clave del servidor** (se guarda en el iPad).
- Después pide una sola vez la **clave de usuario**; no caduca salvo que la versión Pro la cambie (entonces se vuelve a pedir sola).
- Con la clave de usuario se puede **encender/apagar** dispositivos y crear, editar, activar o borrar **horarios de encendido/apagado**.
- Requiere el servicio TeleHome 0.15.0 o superior (característica `horarios-usuario`).
- La API se busca en `/rafa/telehome/api/` y, por último, en `api/` relativa a la página.

## Ficheros

- `index.html`: la app (un solo fichero, sin librerías).
- `apple-touch-icon.png`: icono de pantalla de inicio (casa con una familia).
- `servir.py`: servidor local de pruebas.

Autor: Rafael Puerto · Departamento de Ingeniería de Sistemas y Automática · Universidad Miguel Hernández de Elche. Generado con IA · Revisado por el autor.

# TeleHomeFamily

**Autor:** Rafa · Departamento de Ingeniería de Sistemas y Automática · Universidad Miguel Hernández de Elche · r.puerto@umh.es
*Generado con IA · Revisado por el autor*

Versión **familiar** de [`telehome-iphone`](../telehome-iphone/README.md): una app para el móvil de casa que solo sirve
para **encender y apagar** los dispositivos y **programar horarios de encendido y apagado**. No hay gráficas, ni
resumen, ni consumos (potencia, tensión, corriente, energía): nada que pueda confundir.

Es **una sola página** (`index.html`, sin dependencias) que habla con el servicio TeleHome ya instalado.

## Qué hace

| Pestaña | Qué hay |
|---|---|
| **Dispositivos** | Enchufes y luces con su interruptor (apagar pide confirmación), luces con brillo, blanco y color, persianas con subir/parar/bajar, y la temperatura y humedad de los sensores |
| **Horarios** | Crear, cambiar, activar, desactivar y eliminar horarios de **encender o apagar** un dispositivo a una hora, en los días que se marquen |
| **Ajustes** | Estado del acceso, cambiar las claves guardadas y la URL del servicio |

## Las claves, una sola vez

1. **Primera vez**: la app pide sola la **clave del servidor** (la contraseña del servicio) y, a continuación, la **clave de usuario**.
2. Las dos se **guardan en el móvil** y **no caducan**. Cuando la sesión del servicio caduca (7 días) o el servicio se
   reinicia, la app **entra sola** con la clave de usuario guardada: nadie vuelve a escribir nada.
3. Solo se vuelven a pedir si **la versión Pro cambia** esa clave (o la del servidor): la app avisa («La clave de usuario
   ha cambiado») y pide la nueva, que se recuerda de nuevo.
4. La app **no acepta la clave de administrador** cuando el servicio tiene clave de usuario: así no queda guardada en el
   móvil de la familia. Esta app nunca configura nada.

Safari y el icono de la pantalla de inicio guardan sus datos por separado: las claves hay que escribirlas una vez en cada uno.
Si el servicio no tiene claves puestas, todo está disponible desde el principio y no se pide nada.

## Horarios: requiere el servicio 0.15.0

Hasta la 0.14.x solo un administrador veía y creaba programaciones. **Desde la 0.15.0** el usuario de confianza puede ver y
gestionar las de **encender y apagar** (`action: "switch"`) y nada más: el resto de órdenes (brillo, color, persianas,
escenas…), probar una programación y el lugar del amanecer siguen siendo del administrador. Con un servicio anterior, la
pestaña Horarios lo explica en vez de fallar. Los horarios que crea la app son de hora fija («a las 22:30»); los que el
administrador cree con amanecer o anochecer se ven y se activan o desactivan aquí, pero se cambian en TeleHome Pro.

Los horarios funcionan con la app cerrada: los ejecuta el servicio. Sin días marcados, el horario se hace **una sola vez**.

## Despliegue en Apache (como el resto de apps)

1. El servicio TeleHome (0.15.0 o posterior para los horarios) publicado en `/rafa/telehome/`.
2. `instalar-todo` copia el repo `apps` al webroot: esta carpeta queda publicada sin más.
3. En el móvil: *Compartir → Añadir a pantalla de inicio*; se abre a pantalla completa, como una app.

La API se busca en la URL guardada en *Ajustes*, luego en `/rafa/telehome/api/` y, por último, en `api/` relativa a la página.

## Probar en local

```bash
cd ../../../code/telemetria/home/telehome-servicio && python3 -m telehome serve --simulate 3 --no-browser
cd - && python3 servir.py                   # app en http://127.0.0.1:8080/
```

`servir.py` solo usa la biblioteca estándar: sirve esta carpeta y reenvía `/rafa/telehome/*` al servicio, como Apache.

## Contenido

| Fichero | Para qué |
|---|---|
| `index.html` | La app completa (HTML, CSS y JavaScript); el pie muestra la última modificación |
| `apple-touch-icon.png` | Icono de 180×180 para la pantalla de inicio |
| `servir.py` | Servidor de pruebas |

El núcleo (catálogo, cliente de la API, luces) viene de `telehome-iphone`; lo que se corrija allí en las luces o en el
cliente conviene revisarlo aquí.

Probada con navegador emulado (móvil, 390×844) contra un servicio 0.15.0 simulado con clave de servidor y de usuario:
primer arranque, clave incorrecta, rechazo de la de administrador, entrada automática con sesión caducada, aviso al
cambiar la clave y alta, edición, activación y borrado de horarios. No se ha probado en un iPhone físico ni con dispositivos reales.

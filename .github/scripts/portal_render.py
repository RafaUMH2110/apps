"""
Lógica compartida para el portal de artifacts de IAC.

Este archivo se usa de dos formas:
  1. Importado localmente por generate_portal.py (vía la API de GitHub).
  2. Copiado tal cual a .github/scripts/portal_render.py en el repo ORIGEN,
     donde lo importa el script de CI que corre en cada push (ver
     setup_cross_repo_sync.py).

Por eso no depende de nada más que la librería estándar de Python.

Este módulo expone DOS generadores de portal, pensados para dos archivos
de salida distintos (ver generate_index.py):

  - render_portal_html(...)       -> appindex/index.html (PRINCIPAL)
      Rediseño de octubre de 2026: rail de categorías fijo a la
      izquierda (chips horizontales en móvil) y las apps agrupadas por
      familia de proyecto (GROUP_INFO: consultar, pdfs, moda,
      telemetria -> la carpeta de nivel superior de cada app), en vez
      de una cuadrícula plana. Tipografía Fraunces + Figtree +
      JetBrains Mono vía Google Fonts, iconos Lucide (CDN) y modo
      oscuro. Es la versión que se usa en producción / la que se
      enlaza en el README. El diseño plano anterior se conserva a mano
      en appindex/index-anterior.html, que este generador nunca toca.

  - render_portal_html_temas(...) -> appindex/temas/index.html (ALTERNATIVO)
      Mismo catálogo de apps, pero agrupado en contenedores por tema (la
      carpeta de nivel superior de cada app: moda, telemetría, pdfs,
      consultar), con estilo "forja" (paleta y tipografía de la app
      ClarIA: Bricolage Grotesque + Instrument Sans + JetBrains Mono,
      tinta/acero/brasa/forjado) e iconos SVG propios embebidos (sin
      CDN). El filtro de categorías existente se mantiene intacto y
      sigue aplicándose de forma transversal a todos los contenedores.
      Es un punto de acceso adicional, no sustituye a la versión
      principal.
"""

import datetime
import html
import json
import re


def extract_app_metadata(html_text):
    """
    Busca la etiqueta <body ...> y extrae sus atributos data-app-title,
    data-app-description, data-categories, data-tags y data-client-only.
    Devuelve None si el archivo no tiene data-app-title (se ignora: no todo
    HTML en la carpeta tiene por qué ser una app catalogada).
    """
    m = re.search(r"<body\b([^>]*)>", html_text, re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    attrs_blob = m.group(1)

    def get_attr(name):
        am = re.search(rf'{name}\s*=\s*"([^"]*)"', attrs_blob)
        return am.group(1) if am else None

    title = get_attr("data-app-title")
    if not title:
        return None
    title = html.unescape(title)

    description = html.unescape(get_attr("data-app-description") or "")
    categories = [c.strip() for c in html.unescape(get_attr("data-categories") or "").split(",") if c.strip()]
    tags = [html.unescape(t.strip()) for t in (get_attr("data-tags") or "").split(",") if t.strip()]
    client_only = (get_attr("data-client-only") or "").strip().lower() == "true"
    clase = (get_attr("data-app-class") or "").strip().lower()

    return {
        "title": title,
        "description": description,
        "categories": categories,
        "tags": tags,
        "client_only": client_only,
        "clase": clase,
    }


_MESES_ES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


def _fecha_es(dt):
    # Convierte a hora de Madrid (CET/CEST) cuando hay datos de zona horaria
    # disponibles; si no (por ejemplo, un runner sin tzdata instalado), se
    # deja en UTC en vez de fallar o de aplicar un desfase fijo incorrecto
    # la mitad del año por el cambio de horario de verano.
    try:
        from zoneinfo import ZoneInfo
        dt = dt.astimezone(ZoneInfo("Europe/Madrid"))
    except Exception:
        pass
    return f"{dt.day} de {_MESES_ES[dt.month - 1]} de {dt.year}, {dt.hour:02d}:{dt.minute:02d}"


# ============================================================================
# PIE DE PÁGINA COMÚN — el mismo en la página de entrada (index.html de la
# raíz), en el catálogo completo y en la versión agrupada por tema.
# ============================================================================

PIE_ENLACES = [
    ("inicio", "Inicio", ""),
    ("catalogo", "Catálogo completo", "appindex/"),
    ("temas", "Agrupado por tema", "appindex/temas/"),
    ("anterior", "Versión anterior", "appindex/index-anterior.html"),
]


def render_footer_html(actual, raiz, contact_name, contact_email, department="", university="", repo_url="", fecha=None):
    """Contenido interior del <footer> común. `actual` es la página en la que
    se inserta (inicio, catalogo o temas) y `raiz` la ruta relativa hasta la
    raíz del sitio ("", "../" o "../../")."""
    esc = html.escape
    enlaces = []
    for clave, texto, ruta in PIE_ENLACES:
        cur = ' aria-current="page"' if clave == actual else ""
        keep = " data-keep-state" if clave in ("catalogo", "temas") else ""
        enlaces.append(f'<a href="{esc(raiz + ruta) or "./"}"{cur}{keep}>{esc(texto)}</a>')
    if repo_url:
        enlaces.append(f'<a href="{esc(repo_url)}" target="_blank" rel="noopener">GitHub</a>')
    nav = '<span aria-hidden="true">·</span>'.join(enlaces)
    autor = " · ".join(esc(x) for x in (contact_name, department, university) if x)
    correo = f' · <a href="mailto:{esc(contact_email)}">{esc(contact_email)}</a>' if contact_email else ""
    fecha = fecha or _fecha_es(datetime.datetime.now(datetime.timezone.utc))
    return (
        f'<nav class="foot-nav" aria-label="Páginas del portal">{nav}</nav>\n'
        f'    <p class="foot-autor">{autor}{correo}</p>\n'
        f'    <p class="foot-meta">Generado con IA · Revisado por el autor · Última actualización: {esc(fecha)}</p>'
    )


# ============================================================================
# VERSIÓN PRINCIPAL — appindex/index.html
# Rail de categorías + apps agrupadas por familia (GROUP_INFO), iconos
# Lucide vía CDN, tipografía Fraunces/Figtree/JetBrains Mono, modo oscuro.
# ============================================================================

# Catálogo de categorías conocidas: slug -> (etiqueta legible, icono de Lucide).
# Si aparece un slug nuevo que no esté aquí, se genera una etiqueta a partir
# del propio slug y se usa un icono genérico ("tag"), para que el sistema no
# se rompa cuando se añadan categorías nuevas en el futuro.
CATEGORY_INFO = {
    "ia": {"label": "Inteligencia Artificial", "icon": "brain-circuit"},
    "diseno-creatividad": {"label": "Diseño y creatividad", "icon": "palette"},
    "generacion-contenido": {"label": "Generación de contenido", "icon": "sparkles"},
    "docencia": {"label": "Docencia", "icon": "graduation-cap"},
    "automatizacion": {"label": "Automatización", "icon": "cog"},
    "evaluacion": {"label": "Evaluación", "icon": "clipboard-check"},
    "investigacion": {"label": "Investigación", "icon": "microscope"},
    "analisis-datos": {"label": "Análisis de datos", "icon": "bar-chart-3"},
    "programacion": {"label": "Programación", "icon": "code"},
    "productividad": {"label": "Productividad", "icon": "wrench"},
    "telemetria": {"label": "Telemetría", "icon": "radio-tower"},
    "meteo": {"label": "Meteo", "icon": "cloud-sun"},
    "hogar": {"label": "Hogar", "icon": "plug-zap"},
    "moda": {"label": "Moda", "icon": "shirt"},
}

# Áreas: categorías que corresponden a carpetas del repo (moda/, telemetria/,
# telemetria/meteo/, telemetria/home/). Se muestran primero y en este orden,
# con las subáreas sangradas bajo su área; el resto de categorías va después,
# por orden alfabético. Ambos portales usan esta misma lista.
AREA_ORDER = ["moda", "telemetria", "meteo", "hogar"]
AREA_PARENT = {"meteo": "telemetria", "hogar": "telemetria"}

# Subgrupos de un tema (segundo nivel de carpeta, ver generate_index.py).
SUBGROUP_INFO = {
    "meteo": {"label": "Estación meteorológica", "icon": "cloud-sun", "icon_temas": "sun"},
    "home": {"label": "Hogar · enchufes inteligentes", "icon": "plug-zap", "icon_temas": "plug"},
}


def _con_area(meta, slug):
    meta = dict(meta)
    if slug in AREA_ORDER:
        meta["area"] = AREA_ORDER.index(slug)
        if slug in AREA_PARENT:
            meta["parent"] = AREA_PARENT[slug]
    return meta


def category_info(slug):
    if slug in CATEGORY_INFO:
        return _con_area(CATEGORY_INFO[slug], slug)
    label = slug.replace("-", " ").replace("_", " ").strip().title() or slug
    return {"label": label, "icon": "tag"}


# Catálogo de "familias" de proyecto (contenedores): slug de la carpeta de
# nivel superior de cada app -> etiqueta, icono de Lucide y una línea de
# contexto. Una familia nueva que no esté aquí recibe una etiqueta derivada
# del slug y el icono genérico ("folder"), para que el portal no se rompa al
# añadir una carpeta de apps nueva.
GROUP_INFO = {
    "consultar": {
        "label": "Consulta general",
        "icon": "message-square-text",
        "blurb": "Un punto de entrada rápido para lanzar cualquier consulta a Claude y recibir una respuesta lista para exportar.",
    },
    "pdfs": {
        "label": "Detección de IA en PDF",
        "icon": "file-search",
        "blurb": "Informes forenses sobre indicios de redacción asistida por IA en trabajos entregados en PDF.",
    },
    "moda": {
        "label": "Diseño y producción de moda",
        "icon": "shirt",
        "blurb": "Generación de imágenes, outfits y patrones de corte, además de consulta de logística de la industria.",
    },
    "telemetria": {
        "label": "Telemetría",
        "icon": "radio-tower",
        "blurb": "Monitorización en vivo de la estación meteorológica personal y de los enchufes inteligentes del hogar, con histórico, gráficos y exportación.",
    },
    "sctr": {
        "label": "Sistemas de Control en Tiempo Real",
        "icon": "cpu",
        "blurb": "Simuladores y herramientas de apoyo para la asignatura Sistemas de Control en Tiempo Real.",
    },
}

# Orden fijo en el que se muestran las secciones de familia cuando existen;
# cualquier familia nueva que no esté en esta lista se añade al final, por
# orden alfabético de su etiqueta (ver _group_order_for, más abajo).
GROUP_ORDER_DEFAULT = ["consultar", "pdfs", "moda", "telemetria", "sctr"]

# Clases de app: el portal principal agrupa las fichas por clase, en este
# orden. La clase sale del atributo data-app-class de la propia app y, si no
# lo lleva, se deduce de su ruta y de su título (ver clase_de_app).
CLASE_ORDER = ["normal", "lite", "pro", "promax", "alumnos"]
CLASE_INFO = {
    "normal": {
        "label": "Normales",
        "icon": "layout-grid",
        "blurb": "Versiones de referencia de cada herramienta, con todas sus opciones a la vista.",
    },
    "lite": {
        "label": "Lite",
        "icon": "feather",
        "icon_temas": "feather",
        "blurb": "Versiones reducidas: solo lo esencial, menos opciones y menor consumo (de datos o de tokens).",
    },
    "pro": {
        "label": "Pro",
        "icon": "zap",
        "blurb": "Versiones ampliadas: caché de resultados y de prompts, modo por lotes y catálogo de modelos más amplio.",
    },
    "promax": {
        "label": "ProMax",
        "icon": "rocket",
        "blurb": "Sobre las Pro: configuración plegable, zona de trabajo a dos columnas y control del encuadre y de lo explícito del prompt.",
    },
    "alumnos": {
        "label": "Para el aula",
        "icon": "graduation-cap",
        "blurb": "Versiones para alumnos, con modelos y parámetros acotados por el profesor.",
    },
}


def clase_info(slug):
    return CLASE_INFO.get(slug, {"label": slug.title() or "Otras", "icon": "folder", "blurb": ""})


def clase_de_app(rel, meta):
    """Clase de una app: primero lo que declare data-app-class; si no, la
    carpeta pro/ o promax/ de su ruta; si no, el sufijo de su título; y por
    último, una pista de que es la versión para el aula."""
    declarada = (meta.get("clase") or "").strip().lower()
    if declarada in CLASE_INFO:
        return declarada
    partes = [p.lower() for p in rel.split("/")]
    if "promax" in partes:
        return "promax"
    if "pro" in partes:
        return "pro"
    if "lite" in partes:
        return "lite"
    titulo = meta.get("title", "").strip().lower()
    if titulo.endswith("promax"):
        return "promax"
    if titulo.endswith(" pro"):
        return "pro"
    if titulo.endswith("lite"):
        return "lite"
    texto = titulo + " " + meta.get("description", "").lower()
    if "alumno" in texto or "para el aula" in texto:
        return "alumnos"
    return "normal"


def group_info(slug):
    if slug in GROUP_INFO:
        return GROUP_INFO[slug]
    label = slug.replace("-", " ").replace("_", " ").strip().title() or slug
    return {"label": label, "icon": "folder", "blurb": ""}



PORTAL_TEMPLATE = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__TITLE__</title>
<link rel="icon" type="image/svg+xml" href="favicon.svg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@700;800&family=Fraunces:ital,wght@0,400;0,600;0,700;1,500&family=Figtree:wght@400;500;600;700&family=JetBrains+Mono:wght@500;700&display=swap">
<script src="https://unpkg.com/lucide@0.400.0"></script>
<style>
  :root {
    --bg: #eff5fc;
    --surface: #ffffff;
    --surface-sunk: #f4f9ff;
    --ink: #0f1f35;
    --muted: #5c6c82;
    --border: #d9e4f3;
    --border-strong: #c3d6ee;
    --navy-950: #081b33;
    --blue-800: #123a6b;
    --blue-700: #1656a3;
    --blue-600: #1d6fd1;
    --blue-500: #3b82f6;
    --accent: #c98a1f;
    --accent-soft: #fbead0;
    --shadow: 0 4px 22px rgba(15, 45, 90, 0.08);
    --shadow-lift: 0 14px 34px rgba(15, 45, 90, 0.14);
    color-scheme: light;
    --font-display: "Fraunces", Georgia, "Times New Roman", serif;
    --font-body: "Figtree", "Segoe UI", system-ui, -apple-system, sans-serif;
    --font-mono: "JetBrains Mono", ui-monospace, "SFMono-Regular", Menlo, monospace;
    --font-hero: "Plus Jakarta Sans", "Segoe UI", system-ui, -apple-system, sans-serif;
    --radius: 16px;
    --radius-sm: 10px;
  }
  @media (prefers-color-scheme: dark) {
    :root:not([data-theme="light"]) {
      --bg: #0a1526;
      --surface: #111f36;
      --surface-sunk: #0d1a2e;
      --ink: #e9eef8;
      --muted: #93a4bf;
      --border: #203454;
      --border-strong: #2b4367;
      --navy-950: #050f1e;
      --blue-800: #1c3f72;
      --blue-700: #2f6bc4;
      --blue-600: #4a85e6;
      --blue-500: #6fa3f4;
      --accent: #e6b35c;
      --accent-soft: #3a2c15;
      --shadow: 0 4px 24px rgba(0, 0, 0, 0.4);
      --shadow-lift: 0 16px 38px rgba(0, 0, 0, 0.5);
      color-scheme: dark;
    }
  }
  :root[data-theme="dark"] {
    --bg: #0a1526;
    --surface: #111f36;
    --surface-sunk: #0d1a2e;
    --ink: #e9eef8;
    --muted: #93a4bf;
    --border: #203454;
    --border-strong: #2b4367;
    --navy-950: #050f1e;
    --blue-800: #1c3f72;
    --blue-700: #2f6bc4;
    --blue-600: #4a85e6;
    --blue-500: #6fa3f4;
    --accent: #e6b35c;
    --accent-soft: #3a2c15;
    --shadow: 0 4px 24px rgba(0, 0, 0, 0.4);
    --shadow-lift: 0 16px 38px rgba(0, 0, 0, 0.5);
    color-scheme: dark;
  }
  * { box-sizing: border-box; }
  [hidden] { display: none !important; }
  body { margin: 0; font-family: var(--font-body); background: var(--bg); color: var(--ink); -webkit-font-smoothing: antialiased; }
  h1, h2, h3 { font-family: var(--font-display); margin: 0; }
  .gutter { padding-left: 16px; padding-right: 16px; }
  .hero { background: linear-gradient(135deg, var(--navy-950), var(--blue-700)); color: #fff; padding: 34px 32px 64px; border-radius: 0 0 24px 24px; }
  .hero-inner { max-width: 100%; margin: 0 auto; display: flex; align-items: center; gap: 26px; flex-wrap: wrap; }
  .hero-logo { flex-shrink: 0; filter: drop-shadow(0 4px 14px rgba(0,0,0,.2)); }
  .hero-text { flex: 1; min-width: 260px; }
  .eyebrow { font-family: var(--font-mono); font-size: .72rem; letter-spacing: .09em; text-transform: uppercase; opacity: .78; margin-bottom: 10px; }
  .hero h1 { font-family: var(--font-hero); font-size: 2.15rem; font-weight: 800; line-height: 1.1; letter-spacing: -.025em; margin-bottom: 10px; }
  .hero h1 .hl { color: #fbd38d; }
  .hero p.lede { max-width: 54ch; margin: 0; opacity: .88; line-height: 1.55; font-size: .98rem; }
  .hero-stats { display: flex; gap: 28px; flex-shrink: 0; flex-wrap: wrap; }
  .hero-stat { text-align: left; }
  .hero-stat .num { font-family: var(--font-mono); font-size: 1.5rem; font-weight: 700; line-height: 1; }
  .hero-stat .label { font-size: .72rem; opacity: .78; margin-top: 4px; }
  .viewnav { display: inline-flex; flex-wrap: wrap; gap: 4px; margin-top: 18px; background: rgba(255,255,255,.10); border: 1px solid rgba(255,255,255,.22); border-radius: 12px; padding: 4px; }
  .viewnav a { color: #fff; text-decoration: none; font-size: .86rem; font-weight: 600; padding: 7px 14px; border-radius: 9px; min-height: 36px; display: inline-flex; align-items: center; gap: 6px; opacity: .85; }
  .viewnav a:hover { background: rgba(255,255,255,.12); opacity: 1; }
  .viewnav a[aria-current="page"] { background: #fff; color: var(--blue-800); opacity: 1; }
  .viewnav svg { width: 15px; height: 15px; }
  .shell { max-width: 1180px; margin: 0 auto; padding-bottom: 60px; }
  .layout { margin-top: -28px; display: grid; grid-template-columns: 234px 1fr; gap: 28px; align-items: start; }
  .sidebar { position: sticky; top: 20px; background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); box-shadow: var(--shadow); padding: 16px; display: flex; flex-direction: column; gap: 4px; }
  .sidebar-label { font-family: var(--font-mono); font-size: .68rem; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); padding: 4px 10px 10px; }
  .cat-btn { display: flex; align-items: center; gap: 10px; width: 100%; text-align: left; border: none; background: transparent; cursor: pointer; padding: 9px 10px; border-radius: var(--radius-sm); color: var(--ink); font-family: var(--font-body); font-size: .88rem; transition: background .12s ease, color .12s ease; }
  .cat-btn svg { width: 16px; height: 16px; flex-shrink: 0; color: var(--blue-600); }
  .cat-btn .cname { flex: 1; }
  .cat-btn .ccount { font-family: var(--font-mono); font-size: .74rem; color: var(--muted); background: var(--surface-sunk); border-radius: 999px; padding: 1px 7px; }
  .cat-btn:hover { background: var(--surface-sunk); }
  .cat-btn.active { background: var(--blue-700); color: #fff; }
  .cat-btn.active svg { color: #fff; }
  .cat-btn.active .ccount { background: rgba(255,255,255,.22); color: #fff; }
  .cat-btn.sub { padding-left: 30px; font-size: .84rem; }
  .sidebar-label.sep { margin-top: 10px; border-top: 1px solid var(--border); padding-top: 14px; }
  .searchbar button.clear { border: none; background: transparent; color: var(--muted); cursor: pointer; width: 40px; height: 40px; border-radius: 10px; display: none; align-items: center; justify-content: center; }
  .searchbar button.clear:hover { background: var(--surface-sunk); color: var(--ink); }
  .searchbar.has-text button.clear { display: inline-flex; }
  .content { min-width: 0; display: flex; flex-direction: column; gap: 30px; }
  .searchbar { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); box-shadow: var(--shadow); padding: 4px 4px 4px 16px; display: flex; align-items: center; gap: 10px; }
  .searchbar svg { color: var(--muted); flex-shrink: 0; }
  .searchbar input { flex: 1; border: none; outline: none; font-size: .98rem; font-family: var(--font-body); padding: 12px 4px; color: var(--ink); background: transparent; min-width: 0; }
  .results-line { font-family: var(--font-mono); font-size: .78rem; color: var(--muted); }
  .toolbar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: -14px; }
  .toolbar .results-line { flex: 1; min-width: 160px; }
  .tbtn { display: inline-flex; align-items: center; gap: 6px; min-height: 34px; padding: 0 12px; border-radius: 9px; border: 1px solid var(--border); background: var(--surface); color: var(--ink); font: 600 .8rem var(--font-body); cursor: pointer; }
  .tbtn:hover { border-color: var(--blue-600); color: var(--blue-700); }
  .tbtn[aria-pressed="true"] { background: var(--blue-700); border-color: var(--blue-700); color: #fff; }
  .tbtn svg { width: 15px; height: 15px; }
  .tbtn.reset { color: var(--accent); border-color: var(--accent-soft); background: var(--accent-soft); }
  .fhead { display: flex; align-items: center; justify-content: space-between; padding: 0 2px 6px 10px; }
  .fhead b { font-family: var(--font-display); font-size: 1rem; }
  .fhead button { border: none; background: transparent; color: var(--blue-700); font: 600 .78rem var(--font-body); cursor: pointer; padding: 6px 8px; border-radius: 8px; }
  .fhead button:hover { background: var(--surface-sunk); }
  .fg-toggle { display: flex; align-items: center; justify-content: space-between; width: 100%; border: none; background: transparent; cursor: pointer; font-family: var(--font-mono); font-size: .68rem; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); padding: 8px 10px; border-radius: 8px; }
  .fg-toggle:hover { background: var(--surface-sunk); color: var(--ink); }
  .fg-toggle .chev { width: 14px; height: 14px; transition: transform .15s; }
  .fgroup + .fgroup { border-top: 1px solid var(--border); margin-top: 6px; padding-top: 6px; }
  .fgroup.folded .fg-body { display: none; }
  .fgroup.folded .chev { transform: rotate(-90deg); }
  .fg-body { display: flex; flex-direction: column; gap: 2px; }
  .cat-btn:disabled { opacity: .4; cursor: default; }
  .cat-btn:disabled:hover { background: transparent; }
  .layout.no-filters { grid-template-columns: 1fr; }
  .layout.no-filters .sidebar, .layout.no-filters .filter-row { display: none !important; }
  .group-head { width: 100%; border: none; background: transparent; padding: 0; cursor: pointer; color: inherit; text-align: left; align-items: center !important; }
  .group-head .chev { width: 18px; height: 18px; color: var(--muted); margin-left: auto; transition: transform .15s; }
  .group-section.folded .chev { transform: rotate(-90deg); }
  .group-section.folded .group-blurb, .group-section.folded .grid { display: none; }
  .group-head:hover h2 { color: var(--blue-700); }
  .badge.ver { background: var(--blue-700); color: #fff; border-color: var(--blue-700); font-weight: 700; }
  .filter-row { display: none; }
  .group-section { display: flex; flex-direction: column; gap: 14px; }
  .group-head { display: flex; align-items: baseline; gap: 10px; }
  .group-head .gicon { width: 30px; height: 30px; border-radius: 9px; background: var(--accent-soft); color: var(--accent); display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
  .group-head .gicon svg { width: 16px; height: 16px; }
  .group-head h2 { font-size: 1.22rem; font-weight: 600; }
  .group-head .gcount { font-family: var(--font-mono); font-size: .76rem; color: var(--muted); }
  .group-blurb { font-size: .86rem; color: var(--muted); margin: -8px 0 0; max-width: 62ch; line-height: 1.5; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(252px, 1fr)); gap: 16px; }
  .badge.fam { background: var(--accent-soft); color: var(--accent); font-weight: 600; }
  .card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 18px; box-shadow: var(--shadow); display: flex; flex-direction: column; gap: 11px; transition: transform .14s ease, box-shadow .14s ease, border-color .14s ease; }
  .card:hover { transform: translateY(-2px); box-shadow: var(--shadow-lift); border-color: var(--border-strong); }
  .card-top { display: flex; align-items: flex-start; gap: 11px; }
  .card-icon { width: 36px; height: 36px; border-radius: 9px; background: var(--surface-sunk); color: var(--blue-700); display: flex; align-items: center; justify-content: center; flex-shrink: 0; border: 1px solid var(--border); }
  .card-icon svg { width: 17px; height: 17px; }
  .card h3 { font-size: 1rem; font-weight: 600; line-height: 1.3; min-height: 2.6em; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  .card p.desc {
    margin: 0; color: var(--muted); font-size: .85rem; line-height: 1.55; flex: none;
    height: 10.85em; overflow-y: auto; padding-right: 6px; overscroll-behavior: contain;
    scrollbar-width: thin; scrollbar-color: var(--border-strong) transparent;
  }
  .card p.desc::-webkit-scrollbar { width: 6px; }
  .card p.desc::-webkit-scrollbar-track { background: transparent; }
  .card p.desc::-webkit-scrollbar-thumb { background: var(--border-strong); border-radius: 999px; }
  .card p.desc::-webkit-scrollbar-thumb:hover { background: var(--muted); }
  .badges {
    display: flex; flex-wrap: wrap; align-content: flex-start; gap: 6px;
    height: 48px; flex: none; overflow-y: auto; padding-right: 6px;
    scrollbar-width: thin; scrollbar-color: var(--border-strong) transparent;
  }
  .badges::-webkit-scrollbar { width: 6px; }
  .badges::-webkit-scrollbar-track { background: transparent; }
  .badges::-webkit-scrollbar-thumb { background: var(--border-strong); border-radius: 999px; }
  .badges::-webkit-scrollbar-thumb:hover { background: var(--muted); }
  .badge { font-family: var(--font-mono); font-size: .68rem; padding: 3px 9px; border-radius: 999px; background: var(--surface-sunk); color: var(--blue-700); border: 1px solid var(--border); }
  .card a.open { margin-top: 2px; text-decoration: none; background: var(--blue-700); color: #fff; text-align: center; padding: 10px; border-radius: var(--radius-sm); font-size: .86rem; font-weight: 600; transition: background .14s ease; }
  .card a.open:hover { background: var(--blue-800); }
  .empty-state { text-align: center; color: var(--muted); padding: 60px 0; font-size: .95rem; }
  .empty-state svg { color: var(--border-strong); margin-bottom: 10px; }
  footer.site-foot { text-align: center; color: var(--muted); font-size: .82rem; padding: 34px 24px 12px; line-height: 1.7; border-top: 1px solid var(--border); margin-top: 10px; }
  footer.site-foot p { margin: 2px 0; }
  footer.site-foot a { color: var(--blue-700); }
  .foot-nav { display: flex; flex-wrap: wrap; justify-content: center; align-items: center; gap: 4px 10px; margin-bottom: 10px; font-weight: 600; }
  .foot-nav a { text-decoration: none; padding: 4px 2px; }
  .foot-nav a:hover { text-decoration: underline; }
  .foot-nav a[aria-current="page"] { color: var(--ink); text-decoration: underline; text-underline-offset: 4px; text-decoration-color: var(--accent); }
  .foot-nav span { color: var(--border-strong); }
  @media (prefers-reduced-motion: reduce) { .card, .card:hover { transition: none; transform: none; } }
  @media (max-width: 880px) {
    .hero { padding: 26px 18px 48px; border-radius: 0 0 18px 18px; }
    .hero h1 { font-size: 1.5rem; }
    .layout { grid-template-columns: 1fr; margin-top: -24px; }
    .sidebar { display: none; }
    .filter-row { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 2px; scrollbar-width: none; }
    .filter-row::-webkit-scrollbar { display: none; }
    .filter-row .cat-btn { width: auto; white-space: nowrap; background: var(--surface); border: 1px solid var(--border); box-shadow: var(--shadow); }
    .filter-row .cat-btn.active { background: var(--blue-700); border-color: var(--blue-700); color: #fff; }
    .viewnav { display: grid; grid-template-columns: repeat(3, auto); width: 100%; }
    .viewnav a { justify-content: center; padding: 7px 8px; font-size: .8rem; }
    .filter-row .cat-btn.sub { padding-left: 10px; }
    .filter-row .fsep { flex: none; width: 1px; background: var(--border-strong); margin: 6px 2px; }
    .filter-row .flabel { flex: none; align-self: center; font-family: var(--font-mono); font-size: .64rem; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }
  }
</style>
</head>
<body>
<div class="shell">
  <header class="hero gutter">
    <div class="hero-inner">
      <svg class="hero-logo" width="78" height="78" viewBox="0 0 120 120" aria-hidden="true">
        <defs>
          <linearGradient id="hiadCapGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#ffffff"/>
            <stop offset="100%" stop-color="#E0E7FF"/>
          </linearGradient>
        </defs>
        <circle cx="60" cy="60" r="56" fill="rgba(255,255,255,0.10)" stroke="rgba(255,255,255,0.32)" stroke-width="2"/>
        <path d="M 38 66 L 38 80 C 38 88 82 88 82 80 L 82 66 L 60 76 Z" fill="#E0E7FF"/>
        <line x1="94" y1="48" x2="94" y2="72" stroke="#FDE68A" stroke-width="2.4"/>
        <circle cx="94" cy="75" r="4" fill="#FDE68A"/>
        <polygon points="60,34 100,50 60,66 20,50" fill="url(#hiadCapGrad)"/>
        <g stroke="#4F46E5" stroke-width="1.6" stroke-linecap="round" fill="none" opacity="0.85">
          <path d="M38 50 L50 50 L54 44 L60 50 L66 44 L70 50 L82 50"/>
          <path d="M50 50 L50 56 L44 60"/>
          <path d="M70 50 L70 56 L76 60"/>
          <path d="M60 50 L60 58"/>
        </g>
        <g fill="#4F46E5">
          <circle cx="38" cy="50" r="2.1"/>
          <circle cx="82" cy="50" r="2.1"/>
          <circle cx="54" cy="44" r="1.8"/>
          <circle cx="66" cy="44" r="1.8"/>
          <circle cx="44" cy="60" r="1.8"/>
          <circle cx="76" cy="60" r="1.8"/>
          <circle cx="60" cy="58" r="2.1"/>
        </g>
        <g transform="translate(92,30)" fill="#FDE68A">
          <path d="M0 -9 L2.4 -1.6 L10 0 L2.4 1.6 L0 9 L-2.4 1.6 L-10 0 L-2.4 -1.6 Z"/>
        </g>
      </svg>
      <div class="hero-text">
        <div class="eyebrow">__EYEBROW__</div>
        <h1>__TITLE_HTML__</h1>
        <p class="lede">__SUBTITLE__</p>
        <nav class="viewnav" aria-label="Vistas del portal">
          <a href="../"><i data-lucide="house"></i>Inicio</a>
          <a href="./" aria-current="page" data-keep-state><i data-lucide="layout-grid"></i>Catálogo completo</a>
          <a href="temas/" data-keep-state><i data-lucide="layers"></i>Agrupado por tema</a>
        </nav>
      </div>
      <div class="hero-stats">
        <div class="hero-stat"><div class="num">__STAT_TOTAL__</div><div class="label">Herramientas</div></div>
        <div class="hero-stat"><div class="num">__STAT_CATEGORIES__</div><div class="label">Categorías</div></div>
        <div class="hero-stat"><div class="num">__STAT_PCT__</div><div class="label">__STAT_PCT_LABEL__</div></div>
      </div>
    </div>
  </header>

  <div class="layout gutter">
    <aside class="sidebar" id="sidebar"></aside>

    <main class="content">
      <div class="searchbar">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>
        <input id="search" type="search" placeholder="Buscar por nombre, descripción, categoría o etiqueta..." aria-label="Buscar aplicaciones">
        <button class="clear" id="clear" type="button" aria-label="Borrar búsqueda"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M18 6 6 18M6 6l12 12"/></svg></button>
      </div>

      <div class="filter-row" id="filter-row"></div>

      <div class="toolbar">
        <div class="results-line" id="results-line" role="status"></div>
        <button class="tbtn reset" id="btn-reset" type="button" hidden>Quitar filtros</button>
        <button class="tbtn" id="btn-filtros" type="button" aria-pressed="true"><i data-lucide="sliders-horizontal"></i><span>Filtros</span></button>
        <button class="tbtn" id="btn-plegar" type="button"><i data-lucide="chevrons-down-up"></i><span>Plegar todo</span></button>
      </div>

      <div id="sections"></div>

      <div id="empty" class="empty-state" style="display:none;">
        <svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>
        <div>No se encontraron aplicaciones con ese criterio.</div>
      </div>
    </main>
  </div>

  <footer class="site-foot gutter">
    __FOOTER__
  </footer>
</div>

<script id="catalog-data" type="application/json">__CATALOG_JSON__</script>
<script id="category-meta" type="application/json">__CATEGORY_META_JSON__</script>
<script id="group-meta" type="application/json">__GROUP_META_JSON__</script>
<script id="group-order" type="application/json">__GROUP_ORDER_JSON__</script>
<script id="clase-meta" type="application/json">__CLASE_META_JSON__</script>
<script id="clase-order" type="application/json">__CLASE_ORDER_JSON__</script>
<script>
  const CATALOG = JSON.parse(document.getElementById('catalog-data').textContent);
  const CATEGORY_META = JSON.parse(document.getElementById('category-meta').textContent);
  const GROUP_META = JSON.parse(document.getElementById('group-meta').textContent);
  const GROUP_ORDER = JSON.parse(document.getElementById('group-order').textContent);
  const CLASE_META = JSON.parse(document.getElementById('clase-meta').textContent);
  const CLASE_ORDER = JSON.parse(document.getElementById('clase-order').textContent);

  // ---------- estado ----------
  let activeCategory = 'all';   // área o categoría
  let activeClase = 'all';      // versión: normal, lite, pro, promax, alumnos
  let query = '';
  const store = {
    get(k, d) { try { const v = localStorage.getItem('hiad.' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem('hiad.' + k, JSON.stringify(v)); } catch (e) {} },
  };
  // Grupos de filtros y secciones plegados, y panel de filtros oculto (se recuerdan en este navegador).
  const plegados = new Set(store.get('plegados', []));
  let filtrosVisibles = store.get('filtrosVisibles', true);
  const guardarPlegados = () => store.set('plegados', [...plegados]);

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  }
  const norm = (s) => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
  const CHEV = '<svg class="chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>';

  // Estado en la URL (#cat=...&v=...&q=...): se conserva al recargar, al volver
  // atrás y al cambiar entre «Catálogo completo» y «Agrupado por tema».
  function leerEstado() {
    const h = new URLSearchParams(location.hash.slice(1));
    const cat = h.get('cat'), v = h.get('v');
    activeCategory = cat && CATALOG.some(a => a.categories.includes(cat)) ? cat : 'all';
    activeClase = v && CATALOG.some(a => a.clase_app === v) ? v : 'all';
    const input = document.getElementById('search');
    input.value = h.get('q') || '';
    query = norm(input.value.trim());
    input.parentElement.classList.toggle('has-text', !!input.value);
  }
  function guardarEstado() {
    const h = new URLSearchParams();
    if (activeCategory !== 'all') h.set('cat', activeCategory);
    if (activeClase !== 'all') h.set('v', activeClase);
    const q = document.getElementById('search').value.trim();
    if (q) h.set('q', q);
    const hash = h.toString();
    history.replaceState(null, '', hash ? '#' + hash : location.pathname + location.search);
    document.querySelectorAll('a[data-keep-state]').forEach(a => {
      a.href = a.getAttribute('href').split('#')[0] + (hash ? '#' + hash : '');
    });
  }

  const okCat = (app, cat = activeCategory) => cat === 'all' || app.categories.includes(cat);
  const okClase = (app, v = activeClase) => v === 'all' || app.clase_app === v;
  function okQuery(app) {
    if (!query) return true;
    return norm([
      app.title, app.description,
      ...app.categories.map(c => (CATEGORY_META[c] || {}).label || c),
      ((CLASE_META[app.clase_app] || {}).label || ''),
      ...app.tags,
    ].join(' ')).includes(query);
  }
  const matches = (app) => okCat(app) && okClase(app) && okQuery(app);

  // ---------- filtros ----------
  function renderFilters(targetId, variant) {
    // Los contadores tienen en cuenta los demás filtros activos.
    const baseCat = CATALOG.filter(a => okClase(a) && okQuery(a));
    const baseVer = CATALOG.filter(a => okCat(a) && okQuery(a));
    const counts = {};
    baseCat.forEach(app => app.categories.forEach(c => { counts[c] = (counts[c] || 0) + 1; }));
    CATALOG.forEach(app => app.categories.forEach(c => { counts[c] = counts[c] || 0; }));
    const vcounts = {};
    CLASE_ORDER.forEach(c => { vcounts[c] = baseVer.filter(a => a.clase_app === c).length; });

    const label = (s) => (CATEGORY_META[s] || {}).label || s;
    const isArea = (s) => CATEGORY_META[s] && CATEGORY_META[s].area !== undefined;
    const areas = Object.keys(counts).filter(isArea).sort((a, b) => CATEGORY_META[a].area - CATEGORY_META[b].area);
    const resto = Object.keys(counts).filter(s => !isArea(s)).sort((a, b) => label(a).localeCompare(label(b), 'es'));

    const btn = (attr, val, meta, count, activo) => {
      const sub = meta.parent ? ' sub' : '';
      const dis = !count && !activo ? ' disabled' : '';
      return `<button class="cat-btn${sub} ${activo ? 'active' : ''}" data-${attr}="${val}" aria-pressed="${activo}"${dis}>
          <i data-lucide="${meta.icon}"></i><span class="cname">${escapeHtml(meta.label)}</span><span class="ccount">${count}</span>
        </button>`;
    };
    const catBtn = (s) => btn('cat', s, CATEGORY_META[s] || { label: s, icon: 'tag' }, counts[s], activeCategory === s);
    const htmlAreas = btn('cat', 'all', { label: 'Todas', icon: 'layout-grid' }, baseCat.length, activeCategory === 'all') + areas.map(catBtn).join('');
    const htmlVers = btn('ver', 'all', { label: 'Todas', icon: 'layers' }, baseVer.length, activeClase === 'all') +
      CLASE_ORDER.map(c => btn('ver', c, CLASE_META[c] || { label: c, icon: 'folder' }, vcounts[c], activeClase === c)).join('');
    const htmlCats = resto.map(catBtn).join('');

    const el = document.getElementById(targetId);
    if (variant === 'sidebar') {
      const grupo = (key, titulo, cuerpo) => {
        const pleg = plegados.has('f:' + key);
        return `<div class="fgroup${pleg ? ' folded' : ''}">
            <button class="fg-toggle" type="button" data-fold="f:${key}" aria-expanded="${!pleg}">${titulo}${CHEV}</button>
            <div class="fg-body">${cuerpo}</div>
          </div>`;
      };
      el.innerHTML = `<div class="fhead"><b>Filtros</b><button type="button" data-hide-filters>Ocultar</button></div>` +
        grupo('areas', 'Áreas', htmlAreas) + grupo('versiones', 'Versiones', htmlVers) + grupo('categorias', 'Categorías', htmlCats);
    } else {
      const sep = '<span class="fsep" aria-hidden="true"></span>';
      el.innerHTML = htmlAreas + sep + '<span class="flabel">Versión</span>' + htmlVers + sep + htmlCats;
    }
    el.querySelectorAll('[data-cat]').forEach(b => b.addEventListener('click', () => { activeCategory = b.dataset.cat; renderAll(); }));
    el.querySelectorAll('[data-ver]').forEach(b => b.addEventListener('click', () => { activeClase = b.dataset.ver; renderAll(); }));
    el.querySelectorAll('[data-fold]').forEach(b => b.addEventListener('click', () => alternarPliegue(b.dataset.fold)));
    el.querySelectorAll('[data-hide-filters]').forEach(b => b.addEventListener('click', () => { filtrosVisibles = false; store.set('filtrosVisibles', false); renderAll(); document.getElementById('btn-filtros').focus(); }));
  }

  function alternarPliegue(key) {
    plegados.has(key) ? plegados.delete(key) : plegados.add(key);
    guardarPlegados(); renderAll();
  }

  function cardHtml(app) {
    const primaryCat = app.categories[0];
    const meta = CATEGORY_META[primaryCat] || { label: primaryCat, icon: 'sparkles' };
    const fam = GROUP_META[app.group];
    const ver = app.clase_app && app.clase_app !== 'normal' ? CLASE_META[app.clase_app] : null;
    const badges = (ver ? `<span class="badge ver">${escapeHtml(ver.label)}</span>` : '') +
      (fam ? `<span class="badge fam">${escapeHtml(fam.label)}</span>` : '') +
      app.categories.map(c => {
        const m = CATEGORY_META[c] || { label: c };
        return `<span class="badge">${escapeHtml(m.label)}</span>`;
      }).join('');
    return `<div class="card">
        <div class="card-top">
          <div class="card-icon"><i data-lucide="${meta.icon}"></i></div>
          <h3>${escapeHtml(app.title)}</h3>
        </div>
        <p class="desc" tabindex="0" aria-label="Descripción de ${escapeHtml(app.title)}">${escapeHtml(app.description)}</p>
        <div class="badges">${badges}</div>
        <a class="open" href="${app.url}" target="_blank" rel="noopener">Abrir aplicación</a>
      </div>`;
  }

  let clasesVisibles = [];
  function renderSections() {
    const filtered = CATALOG.filter(matches);
    const sectionsEl = document.getElementById('sections');
    const emptyEl = document.getElementById('empty');
    const resultsLine = document.getElementById('results-line');

    resultsLine.textContent = filtered.length === CATALOG.length
      ? `${CATALOG.length} herramienta${CATALOG.length === 1 ? '' : 's'} disponible${CATALOG.length === 1 ? '' : 's'}`
      : `${filtered.length} de ${CATALOG.length} herramientas`;

    if (filtered.length === 0) {
      sectionsEl.innerHTML = '';
      emptyEl.style.display = 'block';
      clasesVisibles = [];
      return;
    }
    emptyEl.style.display = 'none';

    // Las fichas se agrupan por versión (normales, lite, pro, promax y las
    // del aula). Dentro de cada versión van por familia y título.
    const porClase = {};
    filtered.forEach(app => {
      const c = app.clase_app || 'normal';
      (porClase[c] = porClase[c] || []).push(app);
    });
    const posFamilia = (app) => {
      const i = GROUP_ORDER.indexOf(app.group);
      return i === -1 ? GROUP_ORDER.length : i;
    };
    Object.keys(porClase).forEach(c => porClase[c].sort((a, b) =>
      posFamilia(a) - posFamilia(b) || a.title.localeCompare(b.title, 'es')));

    clasesVisibles = CLASE_ORDER.filter(c => porClase[c] && porClase[c].length);
    sectionsEl.innerHTML = `<div style="display:flex;flex-direction:column;gap:34px;">` +
      clasesVisibles.map(c => {
        const meta = CLASE_META[c] || { label: c, icon: 'folder', blurb: '' };
        const apps = porClase[c];
        // Con una búsqueda activa se muestran todas las secciones aunque estén plegadas.
        const pleg = plegados.has('s:' + c) && !query;
        return `<section class="group-section${pleg ? ' folded' : ''}">
            <button class="group-head" type="button" data-fold="s:${c}" aria-expanded="${!pleg}">
              <div class="gicon"><i data-lucide="${meta.icon}"></i></div>
              <h2>${escapeHtml(meta.label)}</h2>
              <span class="gcount">${apps.length}</span>
              ${CHEV}
            </button>
            <p class="group-blurb">${escapeHtml(meta.blurb)}</p>
            <div class="grid">${apps.map(cardHtml).join('')}</div>
          </section>`;
      }).join('') + `</div>`;
    sectionsEl.querySelectorAll('[data-fold]').forEach(b => b.addEventListener('click', () => alternarPliegue(b.dataset.fold)));
  }

  function renderToolbar() {
    const hayFiltro = activeCategory !== 'all' || activeClase !== 'all' || !!query;
    document.getElementById('btn-reset').hidden = !hayFiltro;
    const bf = document.getElementById('btn-filtros');
    bf.setAttribute('aria-pressed', String(filtrosVisibles));
    bf.querySelector('span').textContent = filtrosVisibles ? 'Ocultar filtros' : 'Mostrar filtros';
    document.querySelector('.layout').classList.toggle('no-filters', !filtrosVisibles);
    const todasPlegadas = clasesVisibles.length && clasesVisibles.every(c => plegados.has('s:' + c));
    const bp = document.getElementById('btn-plegar');
    bp.hidden = !clasesVisibles.length;
    bp.querySelector('span').textContent = todasPlegadas ? 'Desplegar todo' : 'Plegar todo';
    bp.dataset.accion = todasPlegadas ? 'desplegar' : 'plegar';
  }

  function renderAll() {
    renderFilters('sidebar', 'sidebar');
    renderFilters('filter-row', 'row');
    renderSections();
    renderToolbar();
    guardarEstado();
    if (window.lucide) lucide.createIcons();
  }

  const searchEl = document.getElementById('search');
  searchEl.addEventListener('input', (e) => {
    query = norm(e.target.value.trim());
    e.target.parentElement.classList.toggle('has-text', !!e.target.value);
    renderAll();
  });
  searchEl.addEventListener('keydown', (e) => { if (e.key === 'Escape') { searchEl.value = ''; searchEl.dispatchEvent(new Event('input')); } });
  document.getElementById('clear').addEventListener('click', () => { searchEl.value = ''; searchEl.dispatchEvent(new Event('input')); searchEl.focus(); });
  document.getElementById('btn-reset').addEventListener('click', () => {
    activeCategory = 'all'; activeClase = 'all'; searchEl.value = ''; query = '';
    searchEl.parentElement.classList.remove('has-text'); renderAll();
  });
  document.getElementById('btn-filtros').addEventListener('click', () => {
    filtrosVisibles = !filtrosVisibles; store.set('filtrosVisibles', filtrosVisibles); renderAll();
  });
  document.getElementById('btn-plegar').addEventListener('click', (e) => {
    const plegar = e.currentTarget.dataset.accion === 'plegar';
    clasesVisibles.forEach(c => plegar ? plegados.add('s:' + c) : plegados.delete('s:' + c));
    guardarPlegados(); renderAll();
  });
  addEventListener('hashchange', () => { leerEstado(); renderAll(); });

  leerEstado();
  renderAll();
</script>
</body>
</html>
"""


def _group_order_for(catalog):
    """Orden de las secciones de familia: GROUP_ORDER_DEFAULT primero (solo
    las que de verdad tienen apps), seguido de cualquier familia nueva no
    contemplada en GROUP_ORDER_DEFAULT, por orden alfabético de su etiqueta."""
    present = {app["group"] for app in catalog if app.get("group")}
    ordered = [slug for slug in GROUP_ORDER_DEFAULT if slug in present]
    extra = sorted(
        (slug for slug in present if slug not in GROUP_ORDER_DEFAULT),
        key=lambda slug: group_info(slug)["label"].casefold(),
    )
    return ordered + extra


def render_portal_html(catalog, title, subtitle, eyebrow, contact_name="", contact_email="", department="", university="", repo_url="", fecha=None):
    """
    catalog: lista de dicts {title, description, categories, tags, client_only, url}
    Devuelve el HTML completo del portal (versión principal) como string.
    """
    total = len(catalog)
    all_categories = sorted({c for app in catalog for c in app["categories"]})
    category_meta = {slug: category_info(slug) for slug in all_categories}

    group_order = _group_order_for(catalog)
    group_meta = {slug: group_info(slug) for slug in group_order}
    clase_order = [c for c in CLASE_ORDER if any(app.get("clase_app") == c for app in catalog)]
    clase_order += sorted({app.get("clase_app", "normal") for app in catalog} - set(CLASE_ORDER))
    clase_meta = {slug: clase_info(slug) for slug in clase_order}

    client_only_count = sum(1 for app in catalog if app.get("client_only"))
    if total > 0 and client_only_count == total:
        stat_pct = "100%"
        stat_pct_label = "En el navegador"
    elif total > 0:
        stat_pct = f"{round(100 * client_only_count / total)}%"
        stat_pct_label = "En el navegador"
    else:
        stat_pct = "0"
        stat_pct_label = "Herramientas sin backend"

    out = PORTAL_TEMPLATE
    out = out.replace("__TITLE_HTML__", html.escape(title).replace(" IA ", ' <span class="hl">IA</span> ', 1))
    out = out.replace("__TITLE__", html.escape(title))
    out = out.replace("__SUBTITLE__", html.escape(subtitle))
    out = out.replace("__EYEBROW__", html.escape(eyebrow))
    out = out.replace("__STAT_TOTAL__", str(total))
    out = out.replace("__STAT_CATEGORIES__", str(len(all_categories)))
    out = out.replace("__STAT_PCT_LABEL__", stat_pct_label)
    out = out.replace("__STAT_PCT__", stat_pct)
    out = out.replace("__CATALOG_JSON__", json.dumps(catalog, ensure_ascii=False))
    out = out.replace("__CATEGORY_META_JSON__", json.dumps(category_meta, ensure_ascii=False))
    out = out.replace("__GROUP_META_JSON__", json.dumps(group_meta, ensure_ascii=False))
    out = out.replace("__GROUP_ORDER_JSON__", json.dumps(group_order, ensure_ascii=False))
    out = out.replace("__CLASE_META_JSON__", json.dumps(clase_meta, ensure_ascii=False))
    out = out.replace("__CLASE_ORDER_JSON__", json.dumps(clase_order, ensure_ascii=False))
    out = out.replace("__FOOTER__", render_footer_html("catalogo", "../", contact_name, contact_email, department, university, repo_url, fecha))
    return out


# ============================================================================
# VERSIÓN ALTERNATIVA — appindex/temas/index.html
# Agrupada en contenedores por tema (carpeta raíz de cada app), estilo
# "forja" (ClarIA), iconos SVG propios embebidos (sin CDN).
# ============================================================================

# Catálogo de categorías para esta versión: mismos slugs/etiquetas que
# CATEGORY_INFO, pero el icono referencia un <symbol id="i-<icon>"> del
# sprite SVG propio (ICON_SPRITE más abajo) en vez de un nombre de Lucide.
CATEGORY_INFO_TEMAS = {
    "ia": {"label": "Inteligencia Artificial", "icon": "cpu"},
    "diseno-creatividad": {"label": "Diseño y creatividad", "icon": "palette"},
    "generacion-contenido": {"label": "Generación de contenido", "icon": "sparkles"},
    "docencia": {"label": "Docencia", "icon": "cap"},
    "automatizacion": {"label": "Automatización", "icon": "cog"},
    "evaluacion": {"label": "Evaluación", "icon": "clipcheck"},
    "investigacion": {"label": "Investigación", "icon": "flask"},
    "analisis-datos": {"label": "Análisis de datos", "icon": "barchart"},
    "programacion": {"label": "Programación", "icon": "code"},
    "productividad": {"label": "Productividad", "icon": "wrench"},
    "telemetria": {"label": "Telemetría", "icon": "radio"},
    "meteo": {"label": "Meteo", "icon": "sun"},
    "hogar": {"label": "Hogar", "icon": "plug"},
    "moda": {"label": "Moda", "icon": "shirt"},
}


def category_info_temas(slug):
    if slug in CATEGORY_INFO_TEMAS:
        return _con_area(CATEGORY_INFO_TEMAS[slug], slug)
    label = slug.replace("-", " ").replace("_", " ").strip().title() or slug
    return {"label": label, "icon": "tag"}


# Catálogo de "temas" (contenedores): slug de la carpeta de nivel superior
# -> etiqueta, icono, color de acento (uno de los tonos de categoría de
# ClarIA) y una línea de contexto. Un tema nuevo que no esté aquí recibe una
# etiqueta derivada del slug, el icono genérico y el tono de acero, para que
# el portal no se rompa al añadir una carpeta de apps nueva.
THEME_INFO = {
    "moda": {
        "label": "Moda",
        "icon": "shirt",
        "color": "#6B4FD8",
        "lede": "Generación de imágenes y patrones de moda, e investigación de logística del sector, con IA generativa.",
    },
    "telemetria": {
        "label": "Telemetría",
        "icon": "radio",
        "color": "#0E8C7A",
        "lede": "Monitorización en vivo de una estación meteorológica personal y de los enchufes inteligentes del hogar: sondeo continuo, histórico, gráficas y paneles instalables.",
    },
    "pdfs": {
        "label": "Evaluación de PDF",
        "icon": "doc",
        "color": "#C98200",
        "lede": "Detección de indicios de uso de IA en documentos PDF entregados por el alumnado.",
    },
    "consultar": {
        "label": "General",
        "icon": "chat",
        "color": "#1F6FB2",
        "lede": "Consulta asistida por IA de uso general.",
    },
    "sctr": {
        "label": "Sistemas de Control en Tiempo Real",
        "icon": "code",
        "color": "#2E4B6B",
        "lede": "Simuladores y herramientas de apoyo para la asignatura Sistemas de Control en Tiempo Real.",
    },
}

# Orden fijo en el que se muestran los contenedores de tema cuando existen;
# cualquier tema nuevo que no esté en esta lista se añade al final, por
# orden alfabético de su etiqueta.
THEME_ORDER = ["moda", "telemetria", "sctr", "pdfs", "consultar"]

# Iconos del sprite propio para cada versión (clase) de app.
CLASE_ICON_TEMAS = {"normal": "grid", "lite": "feather", "pro": "zap", "promax": "rocket", "alumnos": "cap"}


def theme_info(slug):
    if slug in THEME_INFO:
        return THEME_INFO[slug]
    label = slug.replace("-", " ").replace("_", " ").strip().title() or slug
    return {"label": label, "icon": "tag", "color": "#2E4B6B", "lede": ""}


# Sprite de iconos en línea (sin dependencias externas), estilo trazo
# Feather/Lucide: viewBox 24x24, stroke-width 2, extremos redondeados. Cubre
# todas las categorías e iconos de tema conocidos, más unos pocos de uso
# general (buscar, cerrar, enlace externo, cuadrícula "Todas").
ICON_SPRITE = """<svg style="display:none" aria-hidden="true">
<symbol id="i-anvil" viewBox="0 0 24 24"><path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"></path></symbol>
<symbol id="i-grid" viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7" rx="1.5"></rect><rect x="14" y="3" width="7" height="7" rx="1.5"></rect><rect x="3" y="14" width="7" height="7" rx="1.5"></rect><rect x="14" y="14" width="7" height="7" rx="1.5"></rect></symbol>
<symbol id="i-search" viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"></circle><path d="m21 21-4.3-4.3"></path></symbol>
<symbol id="i-ext" viewBox="0 0 24 24"><path d="M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path></symbol>
<symbol id="i-tag" viewBox="0 0 24 24"><path d="M20.59 13.41 13.42 20.6a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82Z"></path><circle cx="7" cy="7" r="1.3"></circle></symbol>
<symbol id="i-cpu" viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="2"></rect><rect x="9" y="9" width="6" height="6"></rect><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"></path></symbol>
<symbol id="i-palette" viewBox="0 0 24 24"><path d="M12 22a10 10 0 1 1 0-20 8 8 0 0 1 0 16h-1.5a1.5 1.5 0 0 0-1 2.6c.3.3.5.7.5 1.1a1.3 1.3 0 0 1-1.3 1.3Z"></path><circle cx="6.5" cy="11.5" r="1.3"></circle><circle cx="9.5" cy="7.5" r="1.3"></circle><circle cx="14.5" cy="7.5" r="1.3"></circle><circle cx="17.5" cy="11.5" r="1.3"></circle></symbol>
<symbol id="i-sparkles" viewBox="0 0 24 24"><path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"></path><path d="M19 3v4M17 5h4M5 17v4M3 19h4"></path></symbol>
<symbol id="i-cap" viewBox="0 0 24 24"><path d="M22 10 12 5 2 10l10 5 10-5Z"></path><path d="M6 12.5V17c0 1.5 2.7 3 6 3s6-1.5 6-3v-4.5"></path><path d="M22 10v6"></path></symbol>
<symbol id="i-cog" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"></circle><path d="M19.4 13a7.6 7.6 0 0 0 0-2l2-1.5-2-3.5-2.3.9a7.6 7.6 0 0 0-1.7-1l-.4-2.4h-4l-.4 2.4a7.6 7.6 0 0 0-1.7 1l-2.3-.9-2 3.5 2 1.5a7.6 7.6 0 0 0 0 2l-2 1.5 2 3.5 2.3-.9a7.6 7.6 0 0 0 1.7 1l.4 2.4h4l.4-2.4a7.6 7.6 0 0 0 1.7-1l2.3.9 2-3.5-2-1.5Z"></path></symbol>
<symbol id="i-clipcheck" viewBox="0 0 24 24"><rect x="6" y="4" width="12" height="18" rx="2"></rect><path d="M9 4V2.6A1.6 1.6 0 0 1 10.6 1h2.8A1.6 1.6 0 0 1 15 2.6V4"></path><path d="m9.5 13.5 2 2 4-4.5"></path></symbol>
<symbol id="i-flask" viewBox="0 0 24 24"><path d="M9 2h6M10 2v6.3L4.6 18a2 2 0 0 0 1.7 3h11.4a2 2 0 0 0 1.7-3L14 8.3V2"></path></symbol>
<symbol id="i-barchart" viewBox="0 0 24 24"><path d="M3 3v18h18"></path><rect x="7" y="13" width="3" height="5"></rect><rect x="12" y="9" width="3" height="9"></rect><rect x="17" y="5" width="3" height="13"></rect></symbol>
<symbol id="i-code" viewBox="0 0 24 24"><path d="m16 18 6-6-6-6"></path><path d="m8 6-6 6 6 6"></path></symbol>
<symbol id="i-wrench" viewBox="0 0 24 24"><path d="M14.7 6.3a4 4 0 0 0-5.1 5.1L2 19l3 3 7.6-7.6a4 4 0 0 0 5.1-5.1l-2.8 2.8-2-2Z"></path></symbol>
<symbol id="i-radio" viewBox="0 0 24 24"><path d="M12 2v4"></path><path d="M8.5 5.5a6 6 0 0 1 7 0"></path><path d="M6 8a9 9 0 0 1 12 0"></path><circle cx="12" cy="12" r="2"></circle><path d="m12 14-3 8h6l-3-8Z"></path></symbol>
<symbol id="i-shirt" viewBox="0 0 24 24"><path d="M16 3 12 6 8 3 2 7l3 4 2-1v9a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1v-9l2 1 3-4Z"></path></symbol>
<symbol id="i-doc" viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><path d="M14 2v6h6M16 13H8M16 17H8M10 9H8"></path></symbol>
<symbol id="i-chat" viewBox="0 0 24 24"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path><path d="M8 9h8M8 13h5"></path></symbol>
<symbol id="i-sun" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"></circle><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"></path></symbol>
<symbol id="i-plug" viewBox="0 0 24 24"><path d="M12 22v-5"></path><path d="M9 8V2M15 8V2"></path><path d="M18 8v5a6 6 0 0 1-12 0V8z"></path></symbol>
<symbol id="i-home" viewBox="0 0 24 24"><path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"></path></symbol>
<symbol id="i-layers" viewBox="0 0 24 24"><path d="m12 2 10 5-10 5L2 7z"></path><path d="m2 17 10 5 10-5M2 12l10 5 10-5"></path></symbol>
<symbol id="i-x" viewBox="0 0 24 24"><path d="M18 6 6 18M6 6l12 12"></path></symbol>
<symbol id="i-feather" viewBox="0 0 24 24"><path d="M20.2 12.2A6 6 0 0 0 11.8 3.8L5 10.6V19h8.4z"></path><path d="M16 8 2 22M17.5 15H9"></path></symbol>
<symbol id="i-zap" viewBox="0 0 24 24"><path d="M13 2 3 14h9l-1 8 10-12h-9z"></path></symbol>
<symbol id="i-rocket" viewBox="0 0 24 24"><path d="M4.5 16.5c-1.5 1.3-2 5-2 5s3.7-.5 5-2c.7-.8.7-2.1-.1-2.9a2.2 2.2 0 0 0-2.9-.1z"></path><path d="m12 15-3-3a22 22 0 0 1 2-3.9A12.9 12.9 0 0 1 22 2c0 2.7-.8 7.5-6 11a22.4 22.4 0 0 1-4 2z"></path><path d="M9 12H4s.6-3 2-4c1.6-1.1 5 0 5 0M12 15v5s3-.6 4-2c1.1-1.6 0-5 0-5"></path></symbol>
<symbol id="i-chev" viewBox="0 0 24 24"><path d="m6 9 6 6 6-6"></path></symbol>
<symbol id="i-sliders" viewBox="0 0 24 24"><path d="M21 4h-7M10 4H3M21 12h-9M8 12H3M21 20h-5M12 20H3M14 2v4M8 10v4M16 18v4"></path></symbol>
<symbol id="i-fold" viewBox="0 0 24 24"><path d="m7 20 5-5 5 5M7 4l5 5 5-5"></path></symbol>
<symbol id="i-github" viewBox="0 0 24 24"><path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77 5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.38 13.38 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22"></path></symbol>
</svg>"""


PORTAL_TEMPLATE_TEMAS = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__TITLE__</title>
<meta name="theme-color" content="#0F2237">
<meta name="color-scheme" content="light dark">
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Cdefs%3E%3ClinearGradient id='g' x1='0' y1='0' x2='1' y2='1'%3E%3Cstop offset='0' stop-color='%23E4572E'/%3E%3Cstop offset='1' stop-color='%230E7C6B'/%3E%3C/linearGradient%3E%3C/defs%3E%3Crect width='32' height='32' rx='8' fill='%230F2237'/%3E%3Crect x='4' y='4' width='24' height='24' rx='6' fill='url(%23g)'/%3E%3Cpath d='M20 9 11 14l9 5 9-5Z' fill='none' stroke='white' stroke-width='1.6' stroke-linejoin='round'/%3E%3Cpath d='M14 16v4c0 1.3 2.7 2.3 6 2.3s6-1 6-2.3v-4' fill='none' stroke='white' stroke-width='1.6'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@700;800&family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700;12..96,800&family=Instrument+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{
  --tinta:#0F2237; --acero:#2E4B6B; --acero-claro:#7C93AC; --gris:#5D7691;
  --papel:#F3F6FA; --blanco:#FFFFFF; --linea:#D8E0E9; --linea-2:#E8EEF4;
  --brasa:#E4572E; --brasa-osc:#C9441F; --brasa-suave:#FDEBE4;
  --forjado:#0E7C6B; --forjado-suave:#E0F3EE; --aviso:#8A3617;
  --sombra:0 1px 0 rgba(15,34,55,.05), 0 14px 34px -22px rgba(15,34,55,.45);
  --sombra-alta:0 2px 0 rgba(15,34,55,.04), 0 22px 50px -24px rgba(15,34,55,.55);
  --r:14px;
  --display:"Bricolage Grotesque",Georgia,serif;
  --texto:"Instrument Sans",system-ui,-apple-system,"Segoe UI",sans-serif;
  --mono:"JetBrains Mono",ui-monospace,monospace;
  --chip:#FFFFFF; --chip-on:#0F2237;
}
@media (prefers-color-scheme: dark){
  :root{
    --tinta:#E8EEF5; --acero:#A9C0D8; --acero-claro:#7C93AC; --gris:#9CB0C4;
    --papel:#0B1624; --blanco:#13233A; --linea:#24384F; --linea-2:#1C2E44;
    --brasa:#EE6A43; --brasa-osc:#D9552F; --brasa-suave:#3A2018;
    --sombra:0 1px 0 rgba(0,0,0,.3), 0 14px 34px -22px rgba(0,0,0,.8);
    --sombra-alta:0 2px 0 rgba(0,0,0,.3), 0 22px 50px -24px rgba(0,0,0,.9);
    --chip:#13233A; --chip-on:#E8EEF5; --forjado-suave:#0F3029;
  }
  .topbar,.hero{background:#081320 !important}
  .hero{border:1px solid var(--linea)}
  .chip[aria-pressed="true"]{color:#0B1624 !important}
  .chip .count{background:rgba(255,255,255,.08) !important}
  .chip[aria-pressed="true"] .count{background:rgba(11,22,36,.15) !important}
}
*{box-sizing:border-box}
[hidden]{display:none!important}
html,body{margin:0;padding:0}
body{background:var(--papel);color:var(--tinta);font-family:var(--texto);font-size:16px;line-height:1.55;-webkit-font-smoothing:antialiased}
a{color:var(--acero)}
:focus-visible{outline:3px solid var(--brasa);outline-offset:2px;border-radius:6px}
svg.i{width:1.15em;height:1.15em;vertical-align:-.2em;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}

.topbar{position:sticky;top:0;z-index:40;background:var(--tinta);color:#EAF1F7;box-shadow:0 6px 24px -14px rgba(0,0,0,.6)}
.tb-in{max-width:1180px;margin:0 auto;padding:12px 16px;display:flex;align-items:center;gap:14px}
.logo{background:none;border:0;color:#fff;font-family:var(--display);font-weight:800;font-size:21px;letter-spacing:-.02em;display:flex;align-items:center;gap:10px}
.logo .anv{width:32px;height:32px;border-radius:9px;background:linear-gradient(135deg,var(--brasa),var(--forjado));display:grid;place-items:center;color:#fff;flex:none}
.logo em{font-style:normal;color:var(--brasa)}
.tb-sub{flex:1;min-width:0;font-size:12.5px;color:#8FA7BE;font-family:var(--mono)}
.tb-btn{background:transparent;border:1px solid #3E5C7D;color:#C9D8E6;border-radius:9px;padding:7px 12px;font:600 13px var(--texto);cursor:pointer;display:flex;align-items:center;gap:6px;text-decoration:none}
.tb-btn:hover{border-color:var(--brasa);color:#fff}
.viewnav{display:inline-flex;gap:3px;background:rgba(255,255,255,.06);border:1px solid #3E5C7D;border-radius:11px;padding:3px}
.viewnav a{color:#C9D8E6;text-decoration:none;font:600 13px var(--texto);padding:6px 11px;border-radius:8px;display:inline-flex;align-items:center;gap:6px;min-height:34px;white-space:nowrap}
.viewnav a:hover{background:rgba(255,255,255,.08);color:#fff}
.viewnav a[aria-current="page"]{background:var(--brasa);color:#fff}
@media(max-width:760px){.viewnav a span{display:none}.viewnav a{padding:6px 9px}}
@media(max-width:600px){.tb-sub{display:none}}

main{max-width:1180px;margin:0 auto;padding:26px 16px 50px}

.hero{background:var(--tinta);color:#EAF1F7;border-radius:22px;padding:44px 40px;position:relative;overflow:hidden;margin-bottom:0;box-shadow:var(--sombra-alta);text-align:center}
.hero::before{content:"";position:absolute;right:-80px;top:-80px;width:360px;height:360px;border-radius:50%;background:radial-gradient(circle,rgba(228,87,46,.5),transparent 65%)}
.hero::after{content:"";position:absolute;left:30%;bottom:-140px;width:420px;height:280px;border-radius:50%;background:radial-gradient(circle,rgba(14,140,122,.32),transparent 65%)}
.hero>*{position:relative;z-index:1}
@media(max-width:600px){.hero{padding:30px 22px;border-radius:18px}}
.eyebrow{font:600 11.5px var(--mono);letter-spacing:.16em;text-transform:uppercase;color:#8FA7BE;margin:0 0 14px}
.hero h1{font-family:"Plus Jakarta Sans",system-ui,-apple-system,"Segoe UI",sans-serif;font-weight:800;font-size:clamp(30px,4.6vw,48px);line-height:1.06;letter-spacing:-.035em;margin:0 auto 16px;max-width:22ch}
.hero h1 em{font-style:normal;color:var(--brasa)}
.hero p.lede{max-width:62ch;font-size:17px;color:#C3D3E2;margin:0 auto 26px}
.draft{display:inline-flex;gap:22px;flex-wrap:wrap;justify-content:center;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.18);border-radius:14px;padding:14px 26px}
.draft .stat{text-align:center}
.draft .stat b{display:block;font:800 26px var(--display);letter-spacing:-.02em;color:#fff}
.draft .stat span{display:block;font:600 11px var(--mono);letter-spacing:.08em;text-transform:uppercase;color:#A9C0D4;margin-top:2px}

.searchwrap{background:var(--blanco);border:1px solid var(--linea);border-radius:16px;box-shadow:var(--sombra-alta);padding:5px 5px 5px 18px;display:flex;align-items:center;gap:10px;margin:-26px auto 0;max-width:680px;position:relative;z-index:2}
.searchwrap svg{color:var(--gris);flex:none}
.searchwrap input{flex:1;border:none;outline:none;font:16px var(--texto);padding:13px 0;color:var(--tinta);background:transparent}
.searchwrap input::placeholder{color:#9DB0C2}
.searchwrap input::-webkit-search-cancel-button{display:none}
.searchwrap .clear{border:0;background:transparent;color:var(--gris);width:42px;height:42px;border-radius:11px;cursor:pointer;display:none;place-items:center}
.searchwrap .clear:hover{background:var(--papel);color:var(--tinta)}
.searchwrap.has-text .clear{display:grid}

.chips{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;margin:26px 0 6px}

.chip{background:var(--chip);border:1.5px solid var(--linea);border-radius:999px;padding:8px 15px;font-size:13.5px;font-weight:600;color:var(--acero);cursor:pointer;display:inline-flex;align-items:center;gap:7px;line-height:1.25}
.chip:hover{border-color:var(--acero-claro)}
.chip[aria-pressed="true"]{background:var(--chip-on);border-color:var(--chip-on);color:#fff}
.chip.sub{border-style:dashed}
.chip .count{background:rgba(15,34,55,.08);border-radius:999px;padding:1px 8px;font-size:11.5px}
.chip[aria-pressed="true"] .count{background:rgba(255,255,255,.22)}

.results-line{text-align:center;color:var(--gris);font-size:13.5px}
.toolbar{display:flex;align-items:center;justify-content:center;gap:8px;flex-wrap:wrap;margin:14px 0 30px}
.tbtn{display:inline-flex;align-items:center;gap:6px;min-height:36px;padding:0 13px;border-radius:10px;border:1.5px solid var(--linea);background:var(--chip);color:var(--acero);font:600 13px var(--texto);cursor:pointer}
.tbtn:hover{border-color:var(--acero-claro)}
.tbtn[aria-pressed="true"]{border-color:var(--acero)}
.tbtn.reset{color:var(--brasa);border-color:var(--brasa)}
.filters.is-hidden{display:none}
.cgroup{margin:10px 0 4px}
.cgroup .chips{margin:8px 0 0}
.cg-toggle{display:flex;align-items:center;justify-content:center;gap:6px;margin:0 auto;border:0;background:transparent;cursor:pointer;font:600 11px var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--acero-claro);padding:6px 10px;border-radius:8px}
.cg-toggle:hover{color:var(--tinta);background:var(--linea-2)}
.cg-toggle svg{width:14px;height:14px;transition:transform .15s}
.cgroup.folded .chips{display:none}
.cgroup.folded .cg-toggle svg{transform:rotate(-90deg)}
.chip:disabled{opacity:.4;cursor:default}
.sh-fold{margin-left:auto;align-self:center;border:1.5px solid var(--linea);background:var(--chip);color:var(--acero);width:40px;height:40px;border-radius:11px;display:grid;place-items:center;cursor:pointer;flex:none}
.sh-fold:hover{border-color:var(--acero-claro)}
.sh-fold svg{width:18px;height:18px;transition:transform .15s}
.theme-block.folded .sh-fold svg{transform:rotate(-90deg)}
.theme-block.folded .tb-body{display:none}
.ver-badge{flex:none;margin-left:auto;align-self:flex-start;font:700 10.5px var(--mono);letter-spacing:.06em;text-transform:uppercase;padding:3px 8px;border-radius:7px;background:var(--brasa-suave);color:var(--brasa)}
.ver-badge.alumnos{background:var(--forjado-suave);color:var(--forjado)}
.ver-badge.lite{background:var(--linea-2);color:var(--acero)}

.theme-block{margin-bottom:40px}
.theme-block.is-hidden{display:none}
.sh{display:flex;gap:16px;align-items:flex-start;margin:4px 0 18px}
.sh-ico{width:52px;height:52px;border-radius:15px;background:var(--c,var(--brasa));color:#fff;display:grid;place-items:center;flex:none;box-shadow:0 12px 24px -14px var(--c,var(--brasa))}
.sh-ico svg{width:26px;height:26px}
.sh-step{font:600 11.5px var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--acero-claro);margin:2px 0}
.sh h2{font-family:var(--display);font-weight:800;font-size:clamp(21px,2.6vw,28px);letter-spacing:-.02em;line-height:1.1;margin:0 0 5px}
.sh-lede{margin:0;color:var(--gris);font-size:15px;max-width:72ch}
@media(max-width:600px){.sh-ico{width:42px;height:42px;border-radius:12px}.sh-ico svg{width:21px;height:21px}}

.app-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:16px}
.app-card{background:var(--blanco);border:1px solid var(--linea);border-radius:var(--r);box-shadow:var(--sombra);padding:20px;display:flex;flex-direction:column;gap:12px;transition:transform .15s ease,box-shadow .15s ease}
.app-card:hover{transform:translateY(-3px);box-shadow:var(--sombra-alta)}
.app-card-top{display:flex;align-items:center;gap:12px}
.app-icon{width:40px;height:40px;border-radius:11px;background:var(--papel);color:var(--acero);display:grid;place-items:center;flex:none}
.app-icon svg{width:19px;height:19px}
.app-card h3{font-family:var(--display);font-weight:700;font-size:16.5px;margin:0;letter-spacing:-.01em;line-height:1.3;min-height:2.6em;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
/* Altura fija: si la descripción no cabe, aparece una barra de desplazamiento */
.app-card p.desc{margin:0;color:var(--gris);font-size:13.5px;line-height:1.55;flex:none;height:9.3em;overflow-y:auto;padding-right:6px;overscroll-behavior:contain;scrollbar-width:thin;scrollbar-color:var(--linea) transparent}
.app-card p.desc::-webkit-scrollbar,.app-badges::-webkit-scrollbar{width:6px}
.app-card p.desc::-webkit-scrollbar-thumb,.app-badges::-webkit-scrollbar-thumb{background:var(--linea);border-radius:999px}
.app-card p.desc:hover::-webkit-scrollbar-thumb,.app-badges:hover::-webkit-scrollbar-thumb{background:var(--acero-claro)}
.app-badges{display:flex;flex-wrap:wrap;align-content:flex-start;gap:6px;height:54px;flex:none;overflow-y:auto;padding-right:6px;scrollbar-width:thin;scrollbar-color:var(--linea) transparent}
.app-badge{font-size:11.3px;font-weight:600;padding:3px 10px;border-radius:999px;background:var(--linea-2);color:var(--acero)}
.app-open{margin-top:auto;text-decoration:none;display:flex;align-items:center;justify-content:center;gap:7px;background:var(--brasa);color:#fff;text-align:center;padding:11px;border-radius:11px;font-size:14px;font-weight:700;box-shadow:0 8px 18px -10px var(--brasa);transition:background .15s ease}
.app-open:hover{background:var(--brasa-osc)}
.app-open svg{width:15px;height:15px}

.subhead{display:flex;align-items:center;gap:10px;margin:22px 0 12px;font:700 15px var(--display);color:var(--acero)}
.subhead:first-of-type{margin-top:4px}
.subhead .si{width:30px;height:30px;border-radius:9px;background:var(--linea-2);display:grid;place-items:center;color:var(--c,var(--acero))}
.subhead .sn{font:600 12px var(--mono);color:var(--acero-claro)}
.subhead::after{content:"";flex:1;height:1px;background:var(--linea)}
@media (prefers-reduced-motion:reduce){.app-card,.app-card:hover{transition:none;transform:none}}
.empty-state{text-align:center;color:var(--gris);padding:70px 10px;font-size:15px}

footer.site-foot{max-width:1180px;margin:10px auto 0;padding:26px 16px 40px;font-size:13px;color:var(--gris);text-align:center;line-height:1.7;border-top:1px solid var(--linea)}
footer.site-foot p{margin:2px 0}
footer.site-foot a{color:var(--acero)}
.foot-nav{display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:4px 10px;margin-bottom:10px;font-weight:600}
.foot-nav a{text-decoration:none;padding:4px 2px}
.foot-nav a:hover{text-decoration:underline}
.foot-nav a[aria-current="page"]{color:var(--tinta);text-decoration:underline;text-underline-offset:4px;text-decoration-color:var(--brasa)}
.foot-nav span{color:var(--linea)}
</style>
</head>
<body>
__ICON_SPRITE__

<div class="topbar">
  <div class="tb-in">
    <span class="logo"><span class="anv"><svg class="i"><use href="#i-anvil"></use></svg></span><span>HIAD</span></span>
    <span class="tb-sub">__EYEBROW__ · agrupado por tema</span>
    <nav class="viewnav" aria-label="Vistas del portal">
      <a href="../../" title="Inicio" aria-label="Inicio"><svg class="i"><use href="#i-home"></use></svg><span>Inicio</span></a>
      <a href="../" data-keep-state title="Catálogo completo" aria-label="Catálogo completo"><svg class="i"><use href="#i-grid"></use></svg><span>Catálogo completo</span></a>
      <a href="./" aria-current="page" data-keep-state title="Agrupado por tema" aria-label="Agrupado por tema"><svg class="i"><use href="#i-layers"></use></svg><span>Agrupado por tema</span></a>
    </nav>
    <a class="tb-btn" href="https://github.com/RafaUMH2110/apps" target="_blank" rel="noopener"><svg class="i"><use href="#i-github"></use></svg><span>GitHub</span></a>
  </div>
</div>

<main>
  <div class="hero">
    <p class="eyebrow">Catálogo de aplicaciones · versión agrupada por tema</p>
    <h1>Herramientas de IA <em>para la Docencia</em></h1>
    <p class="lede">__SUBTITLE__</p>
    <div class="draft">
      <div class="stat"><b>__STAT_TOTAL__</b><span>Herramientas</span></div>
      <div class="stat"><b>__STAT_THEMES__</b><span>Temas</span></div>
      <div class="stat"><b>__STAT_CATEGORIES__</b><span>Categorías</span></div>
      <div class="stat"><b>__STAT_PCT__</b><span>__STAT_PCT_LABEL__</span></div>
    </div>
  </div>

  <div class="searchwrap">
    <svg class="i"><use href="#i-search"></use></svg>
    <input id="search" type="search" placeholder="Buscar por nombre, descripción, categoría o etiqueta..." aria-label="Buscar aplicaciones">
    <button class="clear" id="clear" type="button" aria-label="Borrar búsqueda"><svg class="i"><use href="#i-x"></use></svg></button>
  </div>

  <div id="filters" class="filters"></div>
  <div class="toolbar">
    <span id="results-line" class="results-line" role="status"></span>
    <button class="tbtn reset" id="btn-reset" type="button" hidden>Quitar filtros</button>
    <button class="tbtn" id="btn-filtros" type="button" aria-pressed="true"><svg class="i"><use href="#i-sliders"></use></svg><span>Ocultar filtros</span></button>
    <button class="tbtn" id="btn-plegar" type="button"><svg class="i"><use href="#i-fold"></use></svg><span>Plegar todo</span></button>
  </div>
  <div id="groups"></div>
  <div id="empty" class="empty-state" style="display:none;">No se encontraron aplicaciones con ese criterio.</div>
</main>

<footer class="site-foot">
    __FOOTER__
</footer>

<script id="catalog-data" type="application/json">__CATALOG_JSON__</script>
<script id="category-meta" type="application/json">__CATEGORY_META_JSON__</script>
<script id="theme-meta" type="application/json">__THEME_META_JSON__</script>
<script id="theme-order" type="application/json">__THEME_ORDER_JSON__</script>
<script id="subgroup-meta" type="application/json">__SUBGROUP_META_JSON__</script>
<script id="clase-meta" type="application/json">__CLASE_META_JSON__</script>
<script id="clase-order" type="application/json">__CLASE_ORDER_JSON__</script>
<script>
  const CATALOG = JSON.parse(document.getElementById('catalog-data').textContent);
  const CATEGORY_META = JSON.parse(document.getElementById('category-meta').textContent);
  const THEME_META = JSON.parse(document.getElementById('theme-meta').textContent);
  const THEME_ORDER = JSON.parse(document.getElementById('theme-order').textContent);
  const SUBGROUP_META = JSON.parse(document.getElementById('subgroup-meta').textContent);
  const CLASE_META = JSON.parse(document.getElementById('clase-meta').textContent);
  const CLASE_ORDER = JSON.parse(document.getElementById('clase-order').textContent);

  // ---------- estado ----------
  let activeCategory = 'all', activeClase = 'all', query = '';
  const store = {
    get(k, d) { try { const v = localStorage.getItem('hiad.' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem('hiad.' + k, JSON.stringify(v)); } catch (e) {} },
  };
  const plegados = new Set(store.get('plegados', []));        // compartido con el catálogo completo
  let filtrosVisibles = store.get('filtrosVisibles', true);
  const guardarPlegados = () => store.set('plegados', [...plegados]);
  const norm = (s) => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  }
  function iconSymbol(name) {
    return '<svg class="i"><use href="#i-' + name + '"></use></svg>';
  }

  // Estado en la URL (#cat=...&v=...&q=...), compartido con el catálogo completo.
  function leerEstado() {
    const h = new URLSearchParams(location.hash.slice(1));
    const cat = h.get('cat'), v = h.get('v');
    activeCategory = cat && CATALOG.some(a => a.categories.includes(cat)) ? cat : 'all';
    activeClase = v && CATALOG.some(a => a.clase_app === v) ? v : 'all';
    const input = document.getElementById('search');
    input.value = h.get('q') || '';
    query = norm(input.value.trim());
    input.parentElement.classList.toggle('has-text', !!input.value);
  }
  function guardarEstado() {
    const h = new URLSearchParams();
    if (activeCategory !== 'all') h.set('cat', activeCategory);
    if (activeClase !== 'all') h.set('v', activeClase);
    const q = document.getElementById('search').value.trim();
    if (q) h.set('q', q);
    const hash = h.toString();
    history.replaceState(null, '', hash ? '#' + hash : location.pathname + location.search);
    document.querySelectorAll('a[data-keep-state]').forEach(a => {
      a.href = a.getAttribute('href').split('#')[0] + (hash ? '#' + hash : '');
    });
  }

  const okCat = (app) => activeCategory === 'all' || app.categories.includes(activeCategory);
  const okClase = (app) => activeClase === 'all' || app.clase_app === activeClase;
  function okQuery(app) {
    if (!query) return true;
    return norm([
      app.title, app.description,
      ...app.categories.map(c => (CATEGORY_META[c] || {}).label || c),
      ((CLASE_META[app.clase_app] || {}).label || ''),
      ...app.tags,
    ].join(' ')).includes(query);
  }
  const matches = (app) => okCat(app) && okClase(app) && okQuery(app);

  // ---------- filtros: áreas, versiones y categorías (cada grupo se puede plegar) ----------
  function renderFilters() {
    const baseCat = CATALOG.filter(a => okClase(a) && okQuery(a));
    const baseVer = CATALOG.filter(a => okCat(a) && okQuery(a));
    const counts = {};
    CATALOG.forEach(app => app.categories.forEach(c => { counts[c] = 0; }));
    baseCat.forEach(app => app.categories.forEach(c => { counts[c]++; }));
    const label = (s) => (CATEGORY_META[s] || {}).label || s;
    const isArea = (s) => CATEGORY_META[s] && CATEGORY_META[s].area !== undefined;
    const areas = Object.keys(counts).filter(isArea).sort((a, b) => CATEGORY_META[a].area - CATEGORY_META[b].area);
    const resto = Object.keys(counts).filter(s => !isArea(s)).sort((a, b) => label(a).localeCompare(label(b), 'es'));

    const chip = (attr, val, meta, count, activo) => `<button class="chip${meta.parent ? ' sub' : ''}" data-${attr}="${val}" aria-pressed="${activo}"${!count && !activo ? ' disabled' : ''}>
          ${iconSymbol(meta.icon)} ${escapeHtml(meta.label)} <span class="count">${count}</span>
        </button>`;
    const catChip = (s) => chip('cat', s, CATEGORY_META[s] || { label: s, icon: 'tag' }, counts[s], activeCategory === s);
    const grupo = (key, titulo, cuerpo) => {
      const pleg = plegados.has('f:' + key);
      return `<div class="cgroup${pleg ? ' folded' : ''}">
          <button class="cg-toggle" type="button" data-fold="f:${key}" aria-expanded="${!pleg}">${titulo} ${iconSymbol('chev')}</button>
          <div class="chips">${cuerpo}</div>
        </div>`;
    };
    const el = document.getElementById('filters');
    el.classList.toggle('is-hidden', !filtrosVisibles);
    el.innerHTML =
      grupo('areas', 'Áreas', chip('cat', 'all', { label: 'Todas', icon: 'grid' }, baseCat.length, activeCategory === 'all') + areas.map(catChip).join('')) +
      grupo('versiones', 'Versiones', chip('ver', 'all', { label: 'Todas', icon: 'layers' }, baseVer.length, activeClase === 'all') +
        CLASE_ORDER.map(c => chip('ver', c, { label: CLASE_META[c].label, icon: CLASE_META[c].icon_temas }, baseVer.filter(a => a.clase_app === c).length, activeClase === c)).join('')) +
      grupo('categorias', 'Categorías', resto.map(catChip).join(''));
    el.querySelectorAll('[data-cat]').forEach(b => b.addEventListener('click', () => { activeCategory = b.dataset.cat; renderAll(); }));
    el.querySelectorAll('[data-ver]').forEach(b => b.addEventListener('click', () => { activeClase = b.dataset.ver; renderAll(); }));
    el.querySelectorAll('[data-fold]').forEach(b => b.addEventListener('click', () => alternarPliegue(b.dataset.fold)));
  }
  function alternarPliegue(key) {
    plegados.has(key) ? plegados.delete(key) : plegados.add(key);
    guardarPlegados(); renderAll();
  }

  function appCardHtml(app) {
    const primaryCat = app.categories[0];
    const meta = CATEGORY_META[primaryCat] || { label: primaryCat, icon: 'tag' };
    const ver = app.clase_app && app.clase_app !== 'normal' ? CLASE_META[app.clase_app] : null;
    const badges = app.categories.map(c => {
      const m = CATEGORY_META[c] || { label: c };
      return `<span class="app-badge">${escapeHtml(m.label)}</span>`;
    }).join('');
    return `<div class="app-card">
        <div class="app-card-top">
          <div class="app-icon">${iconSymbol(meta.icon)}</div>
          <h3>${escapeHtml(app.title)}</h3>
          ${ver ? `<span class="ver-badge ${app.clase_app}">${escapeHtml(ver.label)}</span>` : ''}
        </div>
        <p class="desc" tabindex="0" aria-label="Descripción de ${escapeHtml(app.title)}">${escapeHtml(app.description)}</p>
        <div class="app-badges">${badges}</div>
        <a class="app-open" href="${app.url}" target="_blank" rel="noopener">Abrir aplicación ${iconSymbol('ext')}</a>
      </div>`;
  }

  // Dentro de cada (sub)sección, las fichas van agrupadas por versión
  // (normales, lite, pro, promax, aula) y, dentro de cada versión, por título.
  const posClase = (a) => { const i = CLASE_ORDER.indexOf(a.clase_app); return i === -1 ? 99 : i; };
  const ordenar = (lista) => lista.slice().sort((a, b) => posClase(a) - posClase(b) || a.title.localeCompare(b.title, 'es'));

  function gridConSubgrupos(apps, meta) {
    const subs = [...new Set(apps.map(a => a.subgroup || ''))];
    if (subs.length === 1 && !subs[0]) return `<div class="app-grid">${ordenar(apps).map(appCardHtml).join('')}</div>`;
    const orden = Object.keys(SUBGROUP_META);
    subs.sort((a, b) => (orden.indexOf(a) + 1 || 99) - (orden.indexOf(b) + 1 || 99));
    return subs.map(sg => {
      const lista = apps.filter(a => (a.subgroup || '') === sg);
      const sm = SUBGROUP_META[sg] || { label: sg || 'Otras', icon_temas: 'tag' };
      return `<h3 class="subhead" style="--c:${meta.color}"><span class="si">${iconSymbol(sm.icon_temas)}</span>${escapeHtml(sm.label)} <span class="sn">${lista.length}</span></h3>
        <div class="app-grid">${ordenar(lista).map(appCardHtml).join('')}</div>`;
    }).join('');
  }

  let temasVisibles = [];
  function renderGroups() {
    const groups = document.getElementById('groups');
    let totalFiltered = 0;
    let html = '';
    temasVisibles = [];

    THEME_ORDER.forEach(slug => {
      const apps = CATALOG.filter(app => app.group === slug && matches(app));
      if (apps.length === 0) return;
      totalFiltered += apps.length;
      temasVisibles.push(slug);
      const meta = THEME_META[slug] || { label: slug, icon: 'tag', color: '#2E4B6B', lede: '' };
      const pleg = plegados.has('t:' + slug) && !query;
      html += `<section class="theme-block${pleg ? ' folded' : ''}">
          <header class="sh" style="--c:${meta.color}">
            <div class="sh-ico">${iconSymbol(meta.icon)}</div>
            <div>
              <p class="sh-step">Tema · ${apps.length} herramienta${apps.length === 1 ? '' : 's'}</p>
              <h2>${escapeHtml(meta.label)}</h2>
              ${meta.lede ? `<p class="sh-lede">${escapeHtml(meta.lede)}</p>` : ''}
            </div>
            <button class="sh-fold" type="button" data-fold="t:${slug}" aria-expanded="${!pleg}" aria-label="${pleg ? 'Desplegar' : 'Plegar'} ${escapeHtml(meta.label)}" title="${pleg ? 'Desplegar' : 'Plegar'}">${iconSymbol('chev')}</button>
          </header>
          <div class="tb-body">${gridConSubgrupos(apps, meta)}</div>
        </section>`;
    });

    groups.innerHTML = html;
    groups.querySelectorAll('[data-fold]').forEach(b => b.addEventListener('click', () => alternarPliegue(b.dataset.fold)));

    const resultsLine = document.getElementById('results-line');
    const empty = document.getElementById('empty');
    resultsLine.textContent = totalFiltered === CATALOG.length
      ? `${CATALOG.length} herramientas en ${THEME_ORDER.length} temas`
      : `${totalFiltered} de ${CATALOG.length} herramientas`;
    empty.style.display = totalFiltered === 0 ? 'block' : 'none';
  }

  function renderToolbar() {
    document.getElementById('btn-reset').hidden = !(activeCategory !== 'all' || activeClase !== 'all' || query);
    const bf = document.getElementById('btn-filtros');
    bf.setAttribute('aria-pressed', String(filtrosVisibles));
    bf.querySelector('span').textContent = filtrosVisibles ? 'Ocultar filtros' : 'Mostrar filtros';
    const todas = temasVisibles.length && temasVisibles.every(t => plegados.has('t:' + t));
    const bp = document.getElementById('btn-plegar');
    bp.hidden = !temasVisibles.length;
    bp.querySelector('span').textContent = todas ? 'Desplegar todo' : 'Plegar todo';
    bp.dataset.accion = todas ? 'desplegar' : 'plegar';
  }

  function renderAll() {
    renderFilters();
    renderGroups();
    renderToolbar();
    guardarEstado();
  }

  const searchEl = document.getElementById('search');
  searchEl.addEventListener('input', (e) => {
    query = norm(e.target.value.trim());
    e.target.parentElement.classList.toggle('has-text', !!e.target.value);
    renderAll();
  });
  searchEl.addEventListener('keydown', (e) => { if (e.key === 'Escape') { searchEl.value = ''; searchEl.dispatchEvent(new Event('input')); } });
  document.getElementById('clear').addEventListener('click', () => { searchEl.value = ''; searchEl.dispatchEvent(new Event('input')); searchEl.focus(); });
  document.getElementById('btn-reset').addEventListener('click', () => {
    activeCategory = 'all'; activeClase = 'all'; searchEl.value = ''; query = '';
    searchEl.parentElement.classList.remove('has-text'); renderAll();
  });
  document.getElementById('btn-filtros').addEventListener('click', () => {
    filtrosVisibles = !filtrosVisibles; store.set('filtrosVisibles', filtrosVisibles); renderAll();
  });
  document.getElementById('btn-plegar').addEventListener('click', (e) => {
    const plegar = e.currentTarget.dataset.accion === 'plegar';
    temasVisibles.forEach(t => plegar ? plegados.add('t:' + t) : plegados.delete('t:' + t));
    guardarPlegados(); renderAll();
  });
  addEventListener('hashchange', () => { leerEstado(); renderAll(); });

  leerEstado();
  renderAll();
</script>
</body>
</html>
"""


def _theme_order_for(catalog):
    """Orden de los contenedores de tema: THEME_ORDER primero (solo los que
    de verdad tienen apps), seguido de cualquier tema nuevo no contemplado
    en THEME_ORDER, por orden alfabético de su etiqueta."""
    present = {app["group"] for app in catalog if app.get("group")}
    ordered = [slug for slug in THEME_ORDER if slug in present]
    extra = sorted(
        (slug for slug in present if slug not in THEME_ORDER),
        key=lambda slug: theme_info(slug)["label"].casefold(),
    )
    return ordered + extra


def render_portal_html_temas(catalog, title, subtitle, eyebrow, contact_name="", contact_email="", department="", university="", repo_url="", fecha=None):
    """
    catalog: lista de dicts {title, description, categories, tags,
    client_only, url, group} (group = carpeta de nivel superior de la app,
    usada para agrupar en contenedores por tema).
    Devuelve el HTML completo del portal (versión agrupada por tema), como
    string. Punto de acceso alternativo a render_portal_html(), no la
    versión principal.
    """
    total = len(catalog)
    all_categories = sorted({c for app in catalog for c in app["categories"]})
    category_meta = {slug: category_info_temas(slug) for slug in all_categories}

    theme_order = _theme_order_for(catalog)
    theme_meta = {slug: theme_info(slug) for slug in theme_order}

    client_only_count = sum(1 for app in catalog if app.get("client_only"))
    if total > 0 and client_only_count == total:
        stat_pct = "100%"
        stat_pct_label = "En el navegador"
    elif total > 0:
        stat_pct = f"{round(100 * client_only_count / total)}%"
        stat_pct_label = "En el navegador"
    else:
        stat_pct = "0"
        stat_pct_label = "Herramientas sin backend"

    out = PORTAL_TEMPLATE_TEMAS
    out = out.replace("__TITLE__", html.escape(title))
    out = out.replace("__SUBTITLE__", html.escape(subtitle))
    out = out.replace("__EYEBROW__", html.escape(eyebrow))
    out = out.replace("__STAT_TOTAL__", str(total))
    out = out.replace("__STAT_THEMES__", str(len(theme_order)))
    out = out.replace("__STAT_CATEGORIES__", str(len(all_categories)))
    out = out.replace("__STAT_PCT_LABEL__", stat_pct_label)
    out = out.replace("__STAT_PCT__", stat_pct)
    out = out.replace("__CATALOG_JSON__", json.dumps(catalog, ensure_ascii=False))
    out = out.replace("__CATEGORY_META_JSON__", json.dumps(category_meta, ensure_ascii=False))
    out = out.replace("__THEME_META_JSON__", json.dumps(theme_meta, ensure_ascii=False))
    out = out.replace("__THEME_ORDER_JSON__", json.dumps(theme_order, ensure_ascii=False))
    out = out.replace("__SUBGROUP_META_JSON__", json.dumps(SUBGROUP_INFO, ensure_ascii=False))
    clase_order = [c for c in CLASE_ORDER if any(app.get("clase_app") == c for app in catalog)]
    clase_meta = {c: dict(clase_info(c), icon_temas=CLASE_ICON_TEMAS.get(c, "tag")) for c in clase_order}
    out = out.replace("__CLASE_META_JSON__", json.dumps(clase_meta, ensure_ascii=False))
    out = out.replace("__CLASE_ORDER_JSON__", json.dumps(clase_order, ensure_ascii=False))
    out = out.replace("__FOOTER__", render_footer_html("temas", "../../", contact_name, contact_email, department, university, repo_url, fecha))
    out = out.replace("__ICON_SPRITE__", ICON_SPRITE)
    return out

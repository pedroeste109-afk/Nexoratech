#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_site.py - genera la web completa a partir de los datos.

    python tools/build_site.py

Lee   datos/esquema.json   (categorias, datos tecnicos, ejes del radar, guias)
      datos/productos.json (un registro por producto)
      fotos/<id>-1.jpg ... (fotos propias; opcional)
Crea  sitio/               (la web lista para publicar; se borra y se rehace)

Regla de oro: un producto es un REGISTRO, no una pagina. Nunca se edita HTML
de un producto a mano: se cambia el JSON y se vuelve a ejecutar este script.
"""
import datetime as _dt
import html
import json
import math
import re
import shutil
import sys
import unicodedata
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
FOTOS = RAIZ / "fotos"
PLANTILLA = RAIZ / "plantilla"
SALIDA = RAIZ / "sitio"

VER = _dt.datetime.now().strftime("%Y%m%d%H%M")   # cache-buster, cambia en cada build
AVISOS = []                                          # problemas a revisar (se imprimen al final)


def avisar(msg):
    AVISOS.append(msg)


# --------------------------------------------------------------------------- #
# Utilidades de formato
# --------------------------------------------------------------------------- #

def e(txt):
    """Escapa texto para HTML."""
    return html.escape("" if txt is None else str(txt), quote=True)


def euros(valor):
    """1066.36 -> '1.066,36 €' ; 618 -> '618 €'."""
    if valor is None:
        return None
    entero = int(math.floor(valor))
    cent = int(round((valor - entero) * 100))
    if cent == 100:
        entero, cent = entero + 1, 0
    miles = f"{entero:,}".replace(",", ".")
    return f"{miles} €" if cent == 0 else f"{miles},{cent:02d} €"


def fecha_es(iso):
    if not iso:
        return ""
    try:
        d = _dt.date.fromisoformat(iso)
        return d.strftime("%d/%m/%Y")
    except ValueError:
        return iso


def num(v):
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).replace(".", ",")


def valor_campo(campo, valor):
    if valor is None or valor == "":
        return "—"
    if valor is False:  # confirmado que no lo tiene
        return "No tiene"
    if campo.get("tipo") == "numero":
        u = campo.get("unidad", "")
        sep = "" if u in ('"',) else " "
        return f"{num(valor)}{sep}{u}".strip()
    return str(valor)


# --------------------------------------------------------------------------- #
# Carga y validacion de datos
# --------------------------------------------------------------------------- #

def cargar():
    esquema = json.loads((DATOS / "esquema.json").read_text(encoding="utf-8"))
    productos = json.loads((DATOS / "productos.json").read_text(encoding="utf-8"))
    cats = {c["id"]: c for c in esquema["categorias"]}
    tag = esquema["sitio"].get("etiqueta_afiliado")
    ids = set()
    for p in productos:
        if p["id"] in ids:
            sys.exit(f"ERROR: id repetido {p['id']}")
        ids.add(p["id"])
        if p["categoria"] not in cats:
            sys.exit(f"ERROR: {p['id']} tiene una categoria desconocida: {p['categoria']}")
        url = p.get("affiliate_url") or ""
        if not url:
            avisar(f"{p['id']}: sin enlace de afiliado (el boton saldra desactivado)")
        elif "amzn.to/" not in url and tag and f"tag={tag}" not in url:
            avisar(f"{p['id']}: el enlace NO lleva la etiqueta {tag} -> no genera comision")
        # Campos tecnicos desconocidos
        conocidos = {c["id"] for g in cats[p["categoria"]]["grupos"] for c in g["campos"]}
        for k in (p.get("specs") or {}):
            if k not in conocidos:
                avisar(f"{p['id']}: dato tecnico '{k}' no esta en el esquema (muevelo a specs_extra)")
    # "oculto": true -> el producto se guarda pero no se publica (ni página, ni listas, ni sitemap)
    ocultos = [p["id"] for p in productos if p.get("oculto")]
    if ocultos:
        avisar(f"Productos ocultos (no se publican): {', '.join(ocultos)}")
    productos = [p for p in productos if not p.get("oculto")]
    return esquema, productos, cats


def revisar_contradicciones(p, cat):
    """Avisa si un pro/contra habla de un dato que en la ficha está sin confirmar («—»)."""
    specs = p.get("specs") or {}
    textos = " ".join(p.get("pros", []) + p.get("contras", [])).lower()
    for g in cat.get("grupos", []):
        for c in g.get("campos", []):
            if specs.get(c["id"]) is None:
                clave = c["etiqueta"].split()[0].lower()
                # Solo afirmaciones tajantes («no es sumergible», «sin cámara»), no opiniones («brillo limitado»).
                if re.search(rf"\b(no es|no tiene|sin)\s+{re.escape(clave)}", textos):
                    avisar(f'{p["id"]}: pros/contras hablan de «{c["etiqueta"]}», pero ese dato está sin confirmar («—»).')


def puntuaciones(p, cat):
    """Devuelve {eje: 0-10 o None}. Los ejes 'dato' salen de la ficha tecnica con
    un rango fijo por categoria (estable al anadir productos); los 'editor' son
    juicio editorial. 'ajustes' permite +-1 sobre los de dato."""
    out = {}
    specs = p.get("specs") or {}
    edit = p.get("puntuaciones_editor") or {}
    ajustes = p.get("ajustes") or {}
    no_aplica = set(p.get("no_aplica") or [])
    for eje in cat["ejes"]:
        if eje["id"] in no_aplica:
            # Criterio sin sentido para este producto: «No aplica», fuera de la media.
            out[eje["id"]] = None
            continue
        if eje["id"] == "calidad_precio" and p.get("precio") is None:
            # Sin precio confirmado no se puede valorar la relación calidad-precio.
            out[eje["id"]] = None
            continue
        if eje["tipo"] == "dato":
            v = specs.get(eje["campo"])
            if v is None or v is False:
                out[eje["id"]] = None
                continue
            r = (v - eje["min"]) / (eje["max"] - eje["min"])
            if eje.get("invertir"):
                r = 1 - r
            # Mínimo 1: si hay dato, el producto lo hace (el 0 queda para «no lo hace»).
            s = max(1, min(10, round(r * 10)))
            s = max(1, min(10, s + int(ajustes.get(eje["id"], 0))))
            out[eje["id"]] = s
        else:
            v = edit.get(eje["id"])
            out[eje["id"]] = None if v is None else max(0, min(10, v))
    return out


def nota_txt(n):
    """Nota general siempre con un decimal: 8 -> '8,0', 8.66 -> '8,7'."""
    return "—" if n is None else f"{n:.1f}".replace(".", ",")


def media(punt):
    vals = [v for v in punt.values() if v is not None]
    return round(sum(vals) / len(vals), 1) if vals else None


# --------------------------------------------------------------------------- #
# Apartados y gamas. Una categoría puede tener "subcategorias" en esquema.json:
#   {"id": "robots", "nombre": "Robots aspiradores", "intro": "...", "gamas": [250, 500]}
# "gamas" son los cortes de precio: menos de 250 € = Económico, de 250 a 500 € =
# Gama media, 500 € o más = Gama alta. Cada producto dice su "subcategoria".
# --------------------------------------------------------------------------- #
GAMAS = [("alta", "Gama alta"), ("media", "Gama media"), ("economica", "Económico")]
NOMBRE_GAMA = dict(GAMAS)
RENTA_MIN = 8  # «Barato que renta»: el mejor económico de cada apartado, si su calidad-precio llega a 8


def apartados_de(cat):
    """Los apartados de una categoría; sin "subcategorias", la categoría entera es un apartado."""
    if cat.get("subcategorias"):
        return cat["subcategorias"]
    if "_apartado" not in cat:  # siempre el mismo objeto, para poder compararlo
        cat["_apartado"] = {"id": cat["id"], "nombre": cat["corto"], "gamas": cat.get("gamas")}
    return [cat["_apartado"]]


def subcat_de(p, cat):
    """El apartado del producto (del esquema) o None."""
    if not cat.get("subcategorias"):
        return apartados_de(cat)[0]
    return next((s for s in cat["subcategorias"] if s["id"] == p.get("subcategoria")), None)


# --------------------------------------------------------------------------- #
# Secciones: lo que sale en el menú. Cada sección junta una o varias categorías
# (esquema.json > "secciones"); sus apartados son los de esas categorías.
# Las categorías siguen teniendo sus datos técnicos y criterios propios.
# --------------------------------------------------------------------------- #
SECCIONES = []
SECCION_DE = {}  # id de categoría -> sección


def preparar_secciones(esquema, cats):
    SECCIONES.clear(); SECCION_DE.clear()
    for s in esquema.get("secciones") or []:
        for cid in s["categorias"]:
            if cid not in cats:
                sys.exit(f"ERROR: la sección {s['id']} nombra una categoría que no existe: {cid}")
            if cid in SECCION_DE:
                sys.exit(f"ERROR: la categoría {cid} está en dos secciones")
            SECCION_DE[cid] = s
        SECCIONES.append(s)
    for c in cats.values():  # categorías sin sección: son su propia sección
        if c["id"] not in SECCION_DE:
            s = {"id": c["id"], "nombre": c["nombre"], "corto": c["corto"], "intro": c["intro"], "categorias": [c["id"]]}
            SECCIONES.append(s); SECCION_DE[c["id"]] = s


def secciones_con_productos():
    return [s for s in SECCIONES if s.get("_n")]


def gama_de(p, cat):
    """'alta', 'media', 'economica' o None. Sale del precio confirmado y de los cortes
    del apartado; si no hay precio, del campo "gama" del producto (si lo tiene)."""
    s = subcat_de(p, cat)
    precio = p.get("precio")
    if s and s.get("gamas") and precio is not None:
        corte1, corte2 = s["gamas"]
        return "economica" if precio < corte1 else ("media" if precio < corte2 else "alta")
    return p.get("gama") if p.get("gama") in NOMBRE_GAMA else None


def marcar_renta(productos, cats):
    """Pone «Barato que renta» al mejor económico de cada apartado: más calidad-precio,
    luego mejor nota media y, si empatan, el más barato."""
    for c in cats.values():
        for s in apartados_de(c):
            baratos = [p for p in productos if p["categoria"] == c["id"] and subcat_de(p, c) is s
                       and p.get("_gama") == "economica" and (p["_punt"].get("calidad_precio") or 0) >= RENTA_MIN]
            if baratos:
                max(baratos, key=lambda p: (p["_punt"]["calidad_precio"], media(p["_punt"]) or 0, -p["precio"]))["_renta"] = True


def renta(p):
    return bool(p.get("_renta"))


def rango_gama(s, g):
    """Texto del precio de cada gama: '500 € o más', 'de 250 a 500 €', 'menos de 250 €'."""
    if not s.get("gamas"):
        return ""
    a, b = (euros(x).replace(" €", "") for x in s["gamas"])
    return {"alta": f"{b} € o más", "media": f"de {a} a {b} €", "economica": f"menos de {a} €"}[g]


# --------------------------------------------------------------------------- #
# Fotos: fotos/<id>-N.(jpg|png|webp) -> sitio/assets/img/<id>-N.webp
# --------------------------------------------------------------------------- #

def procesar_fotos(p, cat):
    destino = SALIDA / "assets" / "img"
    destino.mkdir(parents=True, exist_ok=True)
    ext = (".jpg", ".jpeg", ".png", ".webp")
    origenes = sorted(
        [f for f in FOTOS.glob(f"{p['id']}-*") if f.suffix.lower() in ext],
        key=lambda f: int(re.sub(r"\D", "", f.stem.rsplit("-", 1)[-1]) or 0),
    )
    # También vale una carpeta por producto (fotos/<id>/) con fotos de cualquier nombre
    carpeta = FOTOS / p["id"]
    if carpeta.is_dir():
        origenes += sorted(f for f in carpeta.iterdir() if f.is_file() and f.suffix.lower() in ext)
    rutas = []
    for i, f in enumerate(origenes, 1):
        out = destino / f"{p['id']}-{i}.webp"
        try:
            from PIL import Image  # opcional
            with Image.open(f) as im:
                im = im.convert("RGB")
                im.thumbnail((1600, 1600))
                im.save(out, "WEBP", quality=82)
        except ImportError:
            out = destino / f"{p['id']}-{i}{f.suffix.lower()}"
            shutil.copyfile(f, out)
            avisar("Pillow no esta instalado: las fotos se copian sin convertir a WebP")
        rutas.append(f"assets/img/{out.name}")
    if not rutas:
        out = destino / f"{p['id']}-pendiente.svg"
        out.write_text(svg_pendiente(p, cat), encoding="utf-8")
        # Versión pequeña (solo el dibujo) para tarjetas y miniaturas: el texto no se leería.
        (destino / "pendiente-mini.svg").write_text(SVG_PENDIENTE_MINI, encoding="utf-8")
        rutas.append(f"assets/img/{out.name}")
        avisar(f"{p['id']}: sin fotos (pon fotos en la carpeta fotos/{p['id']}/)")
    return rutas


SVG_PENDIENTE_MINI = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600" role="img" aria-label="Foto pendiente">
<g fill="none" stroke="#aeaeb2" stroke-width="10" stroke-linejoin="round" transform="translate(290 190)">
<rect x="0" y="40" width="220" height="156" rx="28"/><circle cx="110" cy="118" r="44"/><path d="M66 40 l18 -30 h52 l18 30"/></g>
</svg>"""


def img_tarjeta(p):
    """Foto para tamaños pequeños: sin foto propia, el dibujo sin texto."""
    img = p["_imgs"][0]
    return "assets/img/pendiente-mini.svg" if img.endswith("-pendiente.svg") else img


def svg_pendiente(p, cat):
    marca = e(p.get("marca", ""))
    nombre = e(p["nombre"])
    if len(nombre) > 34:
        nombre = nombre[:33] + "…"
    # Sin fondo propio: toma el gris o el blanco del hueco donde se coloca.
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600" role="img" aria-label="Foto pendiente">
<g fill="none" stroke="#aeaeb2" stroke-width="4" stroke-linejoin="round" transform="translate(345 200)">
<rect x="0" y="22" width="110" height="78" rx="14"/><circle cx="55" cy="61" r="22"/><path d="M33 22 l9 -15 h26 l9 15"/></g>
<text x="400" y="372" text-anchor="middle" font-family="Geist,system-ui,sans-serif" font-size="24" fill="#6e6e73">{marca}</text>
<text x="400" y="412" text-anchor="middle" font-family="Geist,system-ui,sans-serif" font-size="32" font-weight="600" fill="#1d1d1f">{nombre}</text>
<text x="400" y="456" text-anchor="middle" font-family="Geist,system-ui,sans-serif" font-size="22" fill="#6e6e73">Foto pendiente</text>
</svg>"""


# --------------------------------------------------------------------------- #
# Radar (SVG generado en el build: se ve sin JavaScript)
# --------------------------------------------------------------------------- #

# Colores para distinguir productos en los gráficos (el primero es el azul de la web)
COLORES = ["#0066cc", "#d9480f", "#2b8a3e", "#ae3ec9", "#0c8599", "#5c5f66"]


def radar_svg(ejes, series, tam=320, etiquetas=True):
    """series: lista de (nombre, {eje: valor}, color)."""
    n = len(ejes)
    cx = cy = tam / 2
    r = tam / 2 - 58
    def punto(i, v):
        ang = -math.pi / 2 + 2 * math.pi * i / n
        return cx + r * v / 10 * math.cos(ang), cy + r * v / 10 * math.sin(ang)
    partes = [f'<svg class="radar" viewBox="0 0 {tam} {tam}" role="img" aria-label="Gráfico radar de valoraciones">']
    for nivel in (2, 4, 6, 8, 10):
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (punto(i, nivel) for i in range(n)))
        partes.append(f'<polygon class="radar-grid" points="{pts}"/>')
    for i in range(n):
        x, y = punto(i, 10)
        partes.append(f'<line class="radar-eje" x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}"/>')
        if etiquetas:
            lx, ly = punto(i, 12.6)
            anchor = "middle" if abs(lx - cx) < 8 else ("start" if lx > cx else "end")
            partes.append(f'<text class="radar-label" x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="{anchor}">{e(ejes[i]["etiqueta"])}</text>')
    for nombre, vals, color in series:
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (punto(i, vals.get(ej["id"]) or 0) for i, ej in enumerate(ejes)))
        partes.append(f'<polygon class="radar-serie" points="{pts}" style="--c:{color}"><title>{e(nombre)}</title></polygon>')
        for i, ej in enumerate(ejes):
            v = vals.get(ej["id"])
            if v is not None:
                x, y = punto(i, v)
                partes.append(f'<circle class="radar-punto" cx="{x:.1f}" cy="{y:.1f}" r="3.5" style="--c:{color}"/>')
    partes.append("</svg>")
    return "".join(partes)


# --------------------------------------------------------------------------- #
# Piezas comunes (cabecera, pie, tarjeta, boton de compra)
# --------------------------------------------------------------------------- #

ICONO_LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#1d1d1f"/>'
              '<path d="M10 22.5V9.5l12 13V9.5" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round" '
              'stroke-linejoin="round"/></svg>')

# Flecha de «se abre en otra web» (dibujada, no un signo de texto)
ICONO_EXT = ('<svg class="icono-ext" viewBox="0 0 12 12" aria-hidden="true" fill="none" stroke="currentColor" '
             'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 2.5h5.5V8M9.5 2.5 2.5 9.5"/></svg>')


NOINDEX = '<meta name="robots" content="noindex">\n'

# --------------------------------------------------------------------------- #
# Rebajas y temporada (Navidad)
# --------------------------------------------------------------------------- #
HOY = _dt.date.today()
DIAS_OFERTA = 7    # una rebaja solo se enseña si su precio se revisó hace 7 días o menos
TEMPORADA = None   # la pone main() si hoy cae entre sitio.temporada.desde y .hasta
RANGOS_REGALO = [  # (desde, hasta sin incluir, botón, título, ancla)
    (0, 30, "Menos de 30 €", "Regalos de menos de 30 €", "regalos-30"),
    (30, 50, "De 30 a 50 €", "Regalos de 30 a 50 €", "regalos-50"),
    (50, 100, "De 50 a 100 €", "Regalos de 50 a 100 €", "regalos-100"),
    (100, 200, "De 100 a 200 €", "Regalos de 100 a 200 €", "regalos-200"),
]
ICONO_REGALO = ('<svg class="icono-temporada" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" '
                'stroke-width="1.8" stroke-linejoin="round"><rect x="3" y="9" width="18" height="4" rx="1"/>'
                '<path d="M5 13v7h14v-7M12 9v11M12 9c-1.5-3-5-4-5-1.5S10 9 12 9zm0 0c1.5-3 5-4 5-1.5S14 9 12 9z"/></svg>')
ICONO_ESTRELLA = ('<svg class="icono-temporada" viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">'
                  '<path d="M12 2.5l2.7 6.1 6.6.6-5 4.4 1.5 6.5L12 16.8 6.2 20.1l1.5-6.5-5-4.4 6.6-.6z"/></svg>')


def en_oferta(p):
    """Rebaja visible: precio de antes mayor que el de hoy y precio revisado hace poco."""
    precio, antes = p.get("precio"), p.get("precio_antes")
    if not precio or not antes or antes <= precio:
        return False
    try:
        return (HOY - _dt.date.fromisoformat(p.get("precio_fecha") or "")).days <= DIAS_OFERTA
    except ValueError:
        return False


def leer_temporada(sitio):
    t = sitio.get("temporada")
    if not t:
        return None
    try:
        if _dt.date.fromisoformat(t["desde"]) <= HOY <= _dt.date.fromisoformat(t["hasta"]):
            return t
    except (KeyError, ValueError):
        avisar("sitio.temporada: faltan o están mal las fechas 'desde' y 'hasta' (AAAA-MM-DD)")
    return None


def regalos(prods, lo, hi, n=6):
    """Ideas de regalo en un rango de precio: los mejor valorados, uno por apartado si se puede."""
    cand = sorted((p for p in prods if p.get("precio") and lo <= p["precio"] < hi),
                  key=lambda p: (media(p["_punt"]) or 0, p["_punt"].get("calidad_precio") or 0), reverse=True)
    elegidos, aps = [], set()
    for p in cand:
        if p["_ap"] not in aps:
            elegidos.append(p)
            aps.add(p["_ap"])
        if len(elegidos) == n:
            return elegidos
    return (elegidos + [p for p in cand if p not in elegidos])[:n]


def con_productos(cats):
    """Categorías que ya tienen al menos un producto (las vacías no salen en menús)."""
    return [c for c in cats.values() if c.get("_n")]


def mientras_tanto(cats):
    """Salida para páginas vacías: lo que sí hay ya analizado."""
    enlaces = [f'<a href="categoria-{s["id"]}.html">{e(s["nombre"])}</a>' for s in secciones_con_productos()]
    if not enlaces:
        return ""
    return (f'<p>Mientras tanto, puedes ver lo que ya hemos analizado: {" · ".join(enlaces)}'
            f' · <a href="comparador.html">abrir el comparador</a>.</p>')


def pagina(titulo, descripcion, cuerpo, sitio, cats, canonical="", activo="", jsonld=None, extra_head=""):
    activo = SECCION_DE[activo]["id"] if activo in SECCION_DE else activo  # una categoría marca su sección
    nav = "".join(
        f'<a href="categoria-{s["id"]}.html"{" aria-current=page" if activo == s["id"] else ""}>{e(s["corto"])}</a>'
        for s in secciones_con_productos()
    )
    actual = " aria-current=page" if activo == "ofertas" else ""
    ofertas = (f'<a class="menu-temporada" href="ofertas.html"{actual}>{e(TEMPORADA.get("menu") or "Rebajas")}</a>' if TEMPORADA
               else f'<a href="ofertas.html"{actual}>Ofertas</a>' if sitio.get("_hay_ofertas") else "")
    cuerpo_attr, cinta = "", ""
    if TEMPORADA:
        cuerpo_attr = f' class="{e(TEMPORADA.get("estilo") or "navidad")}" data-temporada-hasta="{e(TEMPORADA["hasta"])}"'
        n = sitio.get("_n_ofertas", 0)
        txt = (f'<b>{e(TEMPORADA["titulo"])}</b> · {n} producto{"s" if n != 1 else ""} rebajado{"s" if n != 1 else ""} en Amazon'
               if n else f'<b>{e(TEMPORADA["nombre"])}</b> · Ideas de regalo por precio, con datos comprobados')
        cinta = (f'<div class="cinta-temporada" data-temporada><div class="envoltura">{ICONO_REGALO}<p>{txt} '
                 f'<a href="ofertas.html">{"Ver rebajas" if n else "Ver regalos"}&nbsp;<span aria-hidden="true">→</span></a></p></div></div>')
    ld = ""
    if jsonld:
        ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>'
    canon = f'<link rel="canonical" href="{e(sitio["url_base"].rstrip("/") + "/" + canonical)}">' if sitio.get("url_base") and canonical else ""
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(titulo)}</title>
<meta name="description" content="{e(descripcion)}">
<meta name="theme-color" content="#ffffff">
{canon}
<meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(descripcion)}">
<meta property="og:type" content="website">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="assets/styles.css?v={VER}">
{extra_head}{ld}
</head>
<body{cuerpo_attr}>
<a class="saltar" href="#contenido">Saltar al contenido</a>
<header class="cabecera">
  <div class="envoltura cabecera-fila">
    <a class="logo" href="index.html">{ICONO_LOGO}<span>{e(sitio["nombre"])}</span></a>
    <a class="comparar-movil" href="comparador.html" data-comparar-movil hidden><svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><rect x="3" y="4" width="7" height="16" rx="1.5"/><rect x="14" y="4" width="7" height="16" rx="1.5"/></svg><span class="comparar-texto">Comparador</span> <span class="contador" data-contador hidden></span></a>
    <button class="menu-btn" type="button" aria-expanded="false" aria-controls="menu" data-menu>Menú</button>
    <nav class="menu" id="menu" aria-label="Principal">
      {nav}
      {ofertas}
      <a class="menu-comparar" href="comparador.html"{" aria-current=page" if activo == "comparador" else ""}>Comparador <span class="contador" data-contador hidden></span></a>
    </nav>
  </div>
</header>
{cinta}
<main id="contenido">
{cuerpo}
</main>
<footer class="pie">
  <div class="envoltura">
    <p class="aviso-afiliados"><strong>Aviso de afiliados:</strong> como Afiliado de Amazon, {e(sitio["nombre"])} obtiene ingresos por las compras adscritas que cumplen los requisitos aplicables. Los botones «Ver en Amazon» son enlaces de afiliado: a ti no te cuesta nada más.</p>
    <nav class="pie-enlaces" aria-label="Legal">
      <a href="como-elegimos.html">Cómo elegimos</a>
      <a href="aviso-legal.html">Aviso legal y afiliados</a>
      <a href="privacidad.html">Privacidad y cookies</a>
    </nav>
    <p class="pie-marca">Amazon y el logotipo de Amazon son marcas registradas de Amazon.com, Inc. o sus afiliados. Precios orientativos: el precio válido es el que muestra Amazon en el momento de la compra.</p>
  </div>
</footer>
<script defer src="assets/db.js?v={VER}"></script>
<script defer src="assets/app.js?v={VER}"></script>
</body>
</html>
"""


def boton_amazon(p, clase="btn btn-amazon", texto="Ver en Amazon"):
    url = p.get("affiliate_url")
    if not url:
        return f'<span class="{clase} btn-off" aria-disabled="true">Enlace pendiente</span>'
    return (f'<a class="{clase}" href="{e(url)}" target="_blank" rel="sponsored nofollow noopener">'
            f'{e(texto)}{ICONO_EXT}</a>')


def bloque_versiones(p):
    """Varias versiones del mismo producto en Amazon (color, tamaño, pack)."""
    vs = p.get("versiones") or []
    aviso = p.get("aviso_versiones")
    if len(vs) < 2 and not aviso:
        return ""
    base = p.get("affiliate_url") or ""
    items = "".join(
        f'<li><a class="version" href="{e(base.replace(p["asin"], v["asin"]))}" target="_blank" rel="sponsored nofollow noopener">'
        f'{e(v["nombre"])}{" <small>(la que analizamos)</small>" if i == 0 else ""} {ICONO_EXT}</a></li>'
        for i, v in enumerate(vs)) if len(vs) >= 2 and base else ""
    titulo = '<p class="versiones-titulo">Hay varias versiones en Amazon. Elige la tuya:</p>' if items else ""
    return (f'<div class="versiones">{titulo}{"<ul>" + items + "</ul>" if items else ""}'
            f'{f"<p class=versiones-aviso>{e(aviso)}</p>" if aviso else ""}</div>')


def bloque_precio(p, grande=False):
    precio, antes = p.get("precio"), p.get("precio_antes")
    if precio is None:
        return '<p class="precio precio-sin">Precio sin confirmar</p>'
    oferta = en_oferta(p)
    pct = f'<span class="chapa chapa-oferta">−{round(100 * (antes - precio) / antes)} %</span>' if oferta else ""
    tach = f'<s class="precio-antes">{euros(antes)}</s>' if oferta else ""
    nota = f'<span class="precio-nota">Orientativo · {fecha_es(p.get("precio_fecha"))}</span>'
    return (f'<p class="precio{" precio-grande" if grande else ""}"><span class="precio-actual">{euros(precio)}</span>'
            f'{tach}{pct}{nota}</p>')


def texto_criterio(p, ej, v):
    """Cómo se lee una nota de criterio: número, «No aplica», «No lo hace» o «—»."""
    if ej["id"] in (p.get("no_aplica") or []):
        return "No aplica"
    if v is None:
        return "—"
    return "No lo hace" if v == 0 else num(v)


GLOSARIO = {}  # se rellena en main() con datos/esquema.json > glosario


def glosario_html(p):
    """Explica las palabras técnicas que salen en esta ficha (APS-C, LDAC, IP68…)."""
    partes = [p.get("resumen", ""), p.get("destacado_editorial", ""), p.get("para_que", ""),
              " ".join(p.get("cuerpo_editorial", [])), " ".join(p.get("pros", [])), " ".join(p.get("contras", [])),
              " ".join(str(v) for v in (p.get("specs") or {}).values()),
              " ".join(str(v) for v in (p.get("specs_extra") or {}).values())]
    texto = " ".join(partes)
    usadas = [t for t in GLOSARIO if re.search(r"(?<![\w-])" + re.escape(t) + r"(?!\w)", texto)]
    if not usadas:
        return ""
    filas = "".join(f"<dt>{e(t)}</dt><dd>{e(GLOSARIO[t])}</dd>" for t in sorted(usadas, key=str.lower))
    return (f'<details class="specs-extra glosario"><summary>Palabras técnicas de esta ficha ({len(usadas)})</summary>'
            f'<dl class="criterios">{filas}</dl></details>')


def criterios_html(cat):
    """Qué mide cada criterio; en los calculados con un dato, también el rango."""
    campos = {c["id"]: c for g in cat["grupos"] for c in g["campos"]}
    filas = []
    for ej in cat["ejes"]:
        txt = e(ej.get("mide", ""))
        if ej["tipo"] == "dato":
            c = campos.get(ej["campo"], {})
            u = c.get("unidad", "")
            bajo, alto = (10, 1) if ej.get("invertir") else (1, 10)
            txt += (f' Se calcula con el dato oficial: {num(ej["min"])} {e(u)} o menos = {bajo}; '
                    f'{num(ej["max"])} {e(u)} o más = {alto}.')
        filas.append(f"<dt>{e(ej['etiqueta'])}</dt><dd>{txt}</dd>")
    return '<dl class="criterios">' + "".join(filas) + "</dl>"


def leyenda_html(cat, punt, p=None):
    """Barras de valoración por criterio (lo que sí está comprobado)."""
    p = p or {}
    filas = []
    for ej in cat["ejes"]:
        v = punt[ej["id"]]
        t = texto_criterio(p, ej, v)
        barra = f'<i style="--v:{v * 10}%"></i>' if v is not None else '<i class="sin-barra"></i>'
        filas.append(f'<li{" class=no-aplica" if t == "No aplica" else ""}><span>{e(ej["etiqueta"])}</span><b>{t}</b>{barra}</li>')
    return "".join(filas)


def escaparate(p, cat, alterna=False):
    """Un producto a todo el ancho, como en el escaparate de una tienda."""
    nota = media(p["_punt"])
    url = f"producto-{e(p['id'])}.html"
    datos = []
    if nota is not None:
        datos.append(f'<span class="nota">{nota_txt(nota)}<small>/10</small></span> nota del editor')
    if p.get("precio") is not None:
        fecha = fecha_es(p.get("precio_fecha"))
        # Mismo formato que en las tarjetas: «Orientativo · fecha».
        datos.append(f'{euros(p["precio"])} <small class="precio-nota">Orientativo{" · " + fecha if fecha else ""}</small>')
    datos_html = "".join(f"<span>{d}</span>" for d in datos)
    img = p["_imgs"][0]
    if img.endswith(".svg"):
        # Sin foto propia: enseñamos su valoración, que sí está comprobada.
        media_html = (f'<div class="escaparate-valoracion"><ul class="radar-leyenda">{leyenda_html(cat, p["_punt"], p)}</ul>'
                      f'<p>Valoración del editor de 0 a 10, con los mismos criterios para toda la categoría de {e(cat["corto"].lower())}. <a href="como-elegimos.html#criterios">Qué mide cada criterio</a>.</p></div>')
    else:
        media_html = (f'<a class="escaparate-media" href="{url}" tabindex="-1" aria-hidden="true">'
                      f'<img src="{e(img)}" alt="" loading="lazy" width="800" height="600"></a>')
    return f"""<section class="escaparate{' alterna' if alterna else ''}">
  <div class="envoltura">
    <h2><a href="{url}">{e(p['nombre'])}</a></h2>
    {f'<p class="escaparate-uso">{e(p["para_que"])}</p>' if p.get('para_que') else ''}
    {f'<p class="escaparate-datos">{datos_html}</p>' if datos else ''}
    <div class="escaparate-para">
      {f'<p><strong>Ideal para:</strong> {e(p["ideal_para"])}</p>' if p.get('ideal_para') else ''}
      {f'<p><strong>No es para ti si:</strong> {e(p["no_ideal_para"])}</p>' if p.get('no_ideal_para') else ''}
    </div>
    <div class="escaparate-acciones"><a class="btn btn-prim btn-grande" href="{url}">Ver el análisis</a>{boton_amazon(p, "btn btn-sec btn-grande")}</div>
    {media_html}
  </div>
</section>"""


def tarjeta(p, cat, extra=None):
    nota = media(extra["punt"]) if extra else None
    img = img_tarjeta(p)
    marca = p.get("marca", "")
    # La marca solo se repite si no va ya en el nombre.
    marca_html = f"<span>{e(marca)}</span>" if marca and marca.lower() not in p["nombre"].lower() else ""
    chapa_ej = '<span class="chapa chapa-ejemplo">Ejemplo</span>' if p.get("ejemplo") else ""
    if len(p.get("versiones") or []) >= 2:
        chapa_ej += f'<span class="chapa chapa-versiones">{len(p["versiones"])} versiones</span>'
    if renta(p):
        chapa_ej += '<span class="chapa chapa-renta">Barato que renta</span>'
    nota_html = f'<span class="nota" title="Nota media del editor">{nota_txt(nota)}<small>/10</small></span>' if nota is not None else ""
    meta = f'<p class="tarjeta-meta">{marca_html}{chapa_ej}{nota_html}</p>' if (marca_html or chapa_ej or nota_html) else ""
    sin_foto = img.endswith("-pendiente.svg") or img.endswith("pendiente-mini.svg")
    foto = "" if sin_foto else f'<a class="tarjeta-img" href="producto-{e(p["id"])}.html" tabindex="-1" aria-hidden="true"><img src="{e(img)}" alt="" loading="lazy" width="800" height="600"></a>'
    return f"""<article class="tarjeta{' sin-foto' if sin_foto else ''}" data-producto="{e(p['id'])}" data-precio="{p.get('precio') or ''}" data-nota="{nota or ''}" data-nombre="{e(p['nombre'].lower())} {e(marca.lower())}">
  {foto}
  <div class="tarjeta-cuerpo">
    <h3 class="tarjeta-titulo"><a href="producto-{e(p['id'])}.html">{e(p['nombre'])}</a></h3>
    {meta}
    {f'<p class="tarjeta-paraque">{e(p["para_que"])}</p>' if p.get('para_que') else f'<p class="tarjeta-resumen">{e(p.get("resumen",""))}</p>'}
    {bloque_precio(p)}
    <div class="tarjeta-acciones">
      {boton_amazon(p, "btn btn-amazon btn-peq")}
      <a class="btn btn-sec btn-peq" href="comparador.html#c={e(p['id'])}" data-comparar="{e(p['id'])}" data-cat="{e(cat['id'])}">Comparar</a>
    </div>
  </div>
</article>"""


# --------------------------------------------------------------------------- #
# Paginas
# --------------------------------------------------------------------------- #

def pag_producto(p, cat, sitio, cats, similares):
    punt = p["_punt"]
    nota = media(punt)
    imgs = p["_imgs"]
    galeria_main = f'<img class="galeria-main" src="{e(imgs[0])}" alt="{e(p.get("alt") or p["nombre"])}" width="800" height="600" fetchpriority="high" data-galeria-main>'
    thumbs = ""
    if len(imgs) > 1:
        thumbs = '<ul class="galeria-mini">' + "".join(
            f'<li><button type="button" data-galeria-src="{e(src)}" aria-label="Ver foto {i}"><img src="{e(src)}" alt="" loading="lazy" width="160" height="120"></button></li>'
            for i, src in enumerate(imgs, 1)) + "</ul>"
    filas = []
    specs = p.get("specs") or {}
    for g in cat["grupos"]:
        filas.append(f'<tr class="grupo"><th colspan="2" scope="colgroup">{e(g["nombre"])}</th></tr>')
        for c in g["campos"]:
            filas.append(f'<tr><th scope="row">{e(c["etiqueta"])}</th><td>{e(valor_campo(c, specs.get(c["id"])))}</td></tr>')
    extra = p.get("specs_extra") or {}
    extra_html = ""
    if extra:
        extra_html = '<details class="specs-extra"><summary>Otros datos</summary><dl>' + "".join(
            f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in extra.items()) + "</dl></details>"
    leyenda = leyenda_html(cat, punt, p)
    aviso_na = ""
    if p.get("no_aplica"):
        aviso_na = " «No aplica»: criterio que no tiene sentido para este producto; no cuenta en la nota."
    if punt.get("calidad_precio") is None and p.get("precio") is None:
        aviso_na += " Sin precio confirmado no valoramos la calidad-precio."
    cuerpo_ed = "".join(f"<p>{e(par)}</p>" for par in p.get("cuerpo_editorial", []))
    pros = "".join(f"<li>{e(x)}</li>" for x in p.get("pros", []))
    contras = "".join(f"<li>{e(x)}</li>" for x in p.get("contras", []))
    fuentes = "".join(f'<li><a href="{e(f["url"])}" target="_blank" rel="noopener">{e(f["titulo"])}</a></li>' for f in p.get("fuentes", []))
    sim_html = "".join(tarjeta(s, cat, {"punt": s["_punt"]}) for s in similares)
    aviso_ej = ('<p class="aviso-ejemplo">Producto de ejemplo para enseñar cómo queda la web. Revisa los datos antes de publicarla.</p>'
                if p.get("ejemplo") else "")
    video = ""
    if p.get("video_url"):
        video = f'<p><a class="btn btn-sec" href="{e(p["video_url"])}" target="_blank" rel="noopener">Ver nuestro vídeo{ICONO_EXT}</a></p>'
    ld = {
        "@context": "https://schema.org", "@type": "Product",
        "name": p["nombre"], "brand": {"@type": "Brand", "name": p.get("marca", "")},
        "image": imgs[0] if not imgs[0].endswith(".svg") else None, "sku": p.get("asin"),
        "review": {"@type": "Review", "author": {"@type": "Organization", "name": sitio["nombre"]},
                   "reviewRating": {"@type": "Rating", "ratingValue": nota, "bestRating": 10, "worstRating": 0}} if nota is not None else None,
    }
    ld = {k: v for k, v in ld.items() if v is not None}
    cuerpo = f"""
<nav class="migas envoltura" aria-label="Estás en"><a href="index.html">Inicio</a> › <a href="categoria-{SECCION_DE[cat['id']]['id']}.html">{e(SECCION_DE[cat['id']]['corto'])}</a> › {migas_apartado(p, cat)}<span>{e(p['nombre'])}</span></nav>
<article class="ficha envoltura" data-ficha="{e(p['id'])}">
  <div class="ficha-top">
    <section class="galeria" aria-label="Fotos">{galeria_main}{thumbs}</section>
    <header class="ficha-cabecera">
      <h1>{e(p['nombre'])}</h1>
      <p class="ficha-marca">{e(p.get('marca',''))}{' · ' + e(p['variante']) if p.get('variante') else ''}</p>
      {aviso_ej}
      <p class="ficha-destacado">{e(p.get('destacado_editorial',''))}</p>
      {f'<p class="ficha-paraque"><strong>Para qué sirve:</strong> {e(p["para_que"])}</p>' if p.get('para_que') else ''}
      <div class="ficha-nota"><span class="nota nota-grande">{nota_txt(nota)}<small>/10</small></span><span>Nota del editor</span></div>
      {bloque_precio(p, grande=True)}
      <div class="ficha-acciones">
        {boton_amazon(p, "btn btn-amazon btn-grande")}
        <a class="btn btn-sec" href="comparador.html#c={e(p['id'])}" data-comparar="{e(p['id'])}" data-cat="{e(cat['id'])}">+ Añadir al comparador</a>
      </div>
      {bloque_versiones(p)}
      <p class="mini-aviso">Enlace de afiliado: si compras, ganamos una pequeña comisión sin coste extra para ti.</p>
      {video}
    </header>
  </div>

  <div class="ficha-cuerpo">
    <section class="bloque bloque-radar">
      <h2>Valoración del editor</h2>
      <ul class="radar-leyenda leyenda-ficha">{leyenda}</ul>
      <p class="nota-pie">Puntuaciones de 0 a 10, comparables entre productos de la misma categoría.{aviso_na} <a href="como-elegimos.html">Cómo puntuamos</a>.</p>
      <details class="specs-extra criterios-det"><summary>¿Qué mide cada criterio?</summary>{criterios_html(cat)}</details>
    </section>

    <section class="bloque">
      <h2>Para quién es</h2>
      <p class="ideal"><strong>Ideal para:</strong> {e(p.get('ideal_para',''))}</p>
      {f'<p class="no-ideal"><strong>No es para ti si:</strong> {e(p["no_ideal_para"])}</p>' if p.get('no_ideal_para') else ''}
    </section>

    <section class="bloque">
      <h2>Nuestro análisis</h2>
      <div class="editorial">{cuerpo_ed}</div>
      <div class="pros-contras">
        <div class="pros"><h3>A favor</h3><ul>{pros}</ul></div>
        <div class="contras"><h3>En contra</h3><ul>{contras}</ul></div>
      </div>
    </section>

    <section class="bloque">
      <h2>Ficha técnica</h2>
      <div class="tabla-scroll"><table class="tabla-specs">{''.join(filas)}</table></div>
      {extra_html}
      {glosario_html(p)}
      <p class="nota-pie">«—» significa que no hemos podido confirmar ese dato en una fuente fiable.</p>
    </section>

    <section class="bloque">
      <h2>Qué dicen los análisis</h2>
      <p>{e(p.get('resenas_resumen','Todavía no hemos reunido opiniones de análisis independientes.'))}</p>
      {f'<p class="nota-pie">Fuentes consultadas:</p><ul class="fuentes">{fuentes}</ul>' if fuentes else ''}
    </section>

    <div class="cta-final">
      <div><strong>{e(p['nombre'])}</strong>{bloque_precio(p)}</div>
      {boton_amazon(p, "btn btn-amazon btn-grande")}
    </div>
  </div>
</article>
{f'<section class="envoltura bloque-similares"><h2>Otras opciones de {e(cat["corto"].lower())}</h2><div class="rejilla">{sim_html}</div></section>' if sim_html else ''}
<div class="barra-movil">{bloque_precio(p)}{boton_amazon(p, "btn btn-amazon")}</div>
"""
    desc = f"{p['nombre']}: análisis, ficha técnica, gráfico de valoración, pros y contras. {p.get('resumen','')}"[:158]
    return pagina(f"{p['nombre']}: análisis y ficha técnica | {sitio['nombre']}", desc, cuerpo, sitio, cats,
                  canonical=f"producto-{p['id']}.html", activo=cat["id"], jsonld=ld)


def migas_apartado(p, cat):
    s = subcat_de(p, cat)
    sec = SECCION_DE[cat["id"]]
    # Si la sección es solo este apartado, no se repite en la ruta.
    if not s or (len(sec["categorias"]) == 1 and len(apartados_de(cat)) == 1):
        return ""
    return f'<a href="categoria-{sec["id"]}.html#ap-{e(s["id"])}">{e(s["nombre"])}</a> › '


def controles_orden(prods=None, ordenar=True):
    # Filtro «solo con precio» solo si hay productos con y sin precio.
    con = sum(1 for p in (prods or []) if p.get("precio") is not None)
    filtro = (f'<label class="interruptor"><input type="checkbox" data-solo-precio> Solo con precio confirmado ({con})</label>'
              if prods and 0 < con < len(prods) else "")
    if not ordenar:  # categorías con apartados: el orden es fijo (de más caro a más barato)
        return f'<div class="controles">{filtro}</div>' if filtro else ""
    return f"""<div class="controles">
  {filtro}
  <label>Ordenar por
    <select data-ordenar>
      <option value="nota">Mejor nota</option>
      <option value="precio-asc">Precio: menor a mayor</option>
      <option value="precio-desc">Precio: mayor a menor</option>
    </select>
  </label>
</div>"""


def por_precio_desc(prods):
    """De más caro a más barato; sin precio, al final (por nota)."""
    return sorted(prods, key=lambda p: (p.get("precio") is None, -(p.get("precio") or 0), -(media(p["_punt"]) or 0)))


def apartados_html(sec, prods, cats):
    """Productos por apartado y, dentro de cada uno, por gama: alta, media, económico."""
    subs = []  # (apartado, sus productos), en el orden de las categorías de la sección
    for cid in sec["categorias"]:
        cat = cats[cid]
        de_cat = [p for p in prods if p["categoria"] == cid]
        for s in apartados_de(cat):
            subs.append((s, [p for p in de_cat if subcat_de(p, cat) is s]))
    sueltos = [p for p in prods if not subcat_de(p, cats[p["categoria"]])]
    if sueltos:
        subs.append(({"id": "otros", "nombre": "Otros"}, sueltos))
    nav, bloques = [], []
    for s, suyos in subs:
        if not suyos:
            continue
        nav.append(f'<a class="chip" href="#ap-{e(s["id"])}">{e(s["nombre"])} <span class="cuenta">{len(suyos)}</span></a>')
        grupos = [(NOMBRE_GAMA[g], rango_gama(s, g), [p for p in suyos if p["_gama"] == g]) for g, _ in GAMAS]
        grupos.append(("Precio sin confirmar", "", [p for p in suyos if not p["_gama"]]))
        gamas = "".join(f"""
  <div class="gama" data-grupo>
    <h3 class="gama-titulo">{e(nombre)}{f' <span>{e(rango)}</span>' if rango else ''}</h3>
    <div class="rejilla" data-rejilla>{"".join(tarjeta(p, cats[p["categoria"]], {"punt": p["_punt"]}) for p in por_precio_desc(lista))}</div>
  </div>""" for nombre, rango, lista in grupos if lista)
        bloques.append(f"""
<section class="apartado" id="ap-{e(s['id'])}" data-grupo>
  <h2>{e(s['nombre'])}</h2>
  {f'<p class="apartado-intro">{e(s["intro"])}</p>' if s.get('intro') else ''}{gamas}
</section>""")
    return f'<nav class="apartados" aria-label="Apartados">{"".join(nav)}</nav>', "".join(bloques)


def pag_seccion(sec, prods, sitio, cats, guias):
    """Página de una sección del menú: sus apartados y, en cada uno, las gamas de precio."""
    g_html = "".join(f'<a class="guia-enlace mas" href="guia-{e(g["slug"])}.html">Leer la guía: {e(g["titulo"])}</a>'
                     for g in guias if g["categoria"] in sec["categorias"])
    titulo = f"{sec['nombre']}: comparativa y análisis | {sitio['nombre']}"
    if not prods:
        cuerpo = f"""
<section class="cabeza-pagina envoltura">
  <h1>{e(sec['nombre'])}</h1>
  <p class="entradilla">{e(sec['intro'])}</p>
</section>
<section class="envoltura">
  <div class="vacia"><p>Estamos preparando esta sección. Muy pronto tendrás aquí las primeras comparativas.</p>{mientras_tanto(cats)}</div>
</section>"""
        return pagina(titulo, sec["intro"][:158], cuerpo, sitio, cats, canonical=f"categoria-{sec['id']}.html",
                      activo=sec["id"], extra_head=NOINDEX)  # vacía: que Google no la muestre aún
    nav, bloques = apartados_html(sec, prods, cats)
    if nav.count('class="chip"') < 2:
        nav = ""  # un solo apartado: los botones sobran
    comparar = f"comparador.html#sec={sec['id']}"
    cuerpo = f"""
<section class="cabeza-pagina envoltura">
  <h1>{e(sec['nombre'])}</h1>
  <p class="entradilla">{e(sec['intro'])}</p>
  {g_html}
  {nav}
</section>
<section class="envoltura">
  {controles_orden(prods, ordenar=False)}
  {bloques}
  <p class="centrado"><a class="btn btn-sec" href="{comparar}">Comparar lado a lado</a></p>
</section>"""
    return pagina(titulo, sec["intro"][:158], cuerpo, sitio, cats, canonical=f"categoria-{sec['id']}.html", activo=sec["id"])


def pag_redireccion(cid, sec, sitio, cats):
    """Las categorías que ahora viven dentro de otra sección: la dirección antigua lleva a la nueva."""
    destino = f"categoria-{sec['id']}.html#ap-{apartados_de(cats[cid])[0]['id']}"
    cuerpo = f'<section class="envoltura texto"><h1>Esta sección se ha movido</h1><p><a class="btn btn-prim" href="{destino}">Ir a {e(sec["nombre"])}</a></p></section>'
    return pagina(f"{sec['nombre']} | {sitio['nombre']}", sec["intro"][:158], cuerpo, sitio, cats,
                  canonical=f"categoria-{sec['id']}.html", activo=sec["id"],
                  extra_head=NOINDEX + f'<meta http-equiv="refresh" content="0; url={destino}">\n')


# Atajos de búsqueda por uso: cada botón escribe su palabra en el buscador.
USOS = ["Viajes", "Deporte", "Videollamadas", "Vlogs"]  # «Casa», «Estudiar» y «Música» ya son categorías


def botones_uso(prods, cats):
    """Botones que lanzan una búsqueda. Solo salen los que encuentran al menos 2 productos."""
    def plano(t):
        return "".join(ch for ch in unicodedata.normalize("NFD", (t or "").lower()) if not unicodedata.combining(ch))
    textos = [plano(" ".join([p["nombre"], p.get("marca", ""), p.get("resumen", ""), p.get("para_que", ""),
                              cats[p["categoria"]]["nombre"]])) for p in prods]
    botones = "".join(f'<button type="button" aria-pressed="false" data-uso>{e(t)}</button>'
                      for t in USOS if sum(plano(t) in x for x in textos) >= 2)
    return f'<div class="usos" role="group" aria-label="Buscar por uso" data-usos hidden>{botones}</div>' if botones else ""


def pag_inicio(prods, sitio, cats, guias):
    dest = [p for p in prods if p.get("destacado")] or prods[:3]
    # Solo se enlazan las categorías con productos; las demás van en una línea aparte.
    cat_cards = [f'<a class="cat-card" href="categoria-{s["id"]}.html"><b>{e(s["corto"])}</b><span>{e(s.get("resumen") or s["nombre"])}</span>'
                 f'<small>{s["_n"]} producto{"s" if s["_n"] != 1 else ""}</small></a>' for s in secciones_con_productos()]
    futuras = [s["corto"].lower() for s in SECCIONES if not s.get("_n")]
    lista_futuras = futuras[0] if len(futuras) == 1 else ", ".join(futuras[:-1]) + " y " + futuras[-1] if futuras else ""
    proximamente = f'<p class="proximamente">Próximamente: {e(lista_futuras)}.</p>' if futuras else ""
    g_html = "".join(f'<a class="guia-card" href="guia-{e(g["slug"])}.html"><b>{e(g["titulo"])}</b><span class="mas">Leer la guía</span></a>' for g in guias)
    def tarj(p):
        return tarjeta(p, cats[p["categoria"]], {"punt": p["_punt"]})
    # Un destacado por sección (el primero que marcó el editor; si no hay, el mejor valorado).
    uno_por_cat = []
    for s in secciones_con_productos():
        de_sec = [p for p in prods if p["categoria"] in s["categorias"]]
        elegido = next((p for p in dest if p["categoria"] in s["categorias"]), None) or max(de_sec, key=lambda p: media(p["_punt"]) or 0)
        uno_por_cat.append(elegido)
    # Escaparate: tres secciones distintas a todo el ancho; el resto, en tarjetas.
    vitrina = uno_por_cat[:3]
    recientes = uno_por_cat[3:]
    bandas = "".join(escaparate(p, cats[p["categoria"]], alterna=i % 2 == 1) for i, p in enumerate(vitrina))
    antetitulo, regalos_portada = "", ""
    if TEMPORADA:
        antetitulo = f'<p class="antetitulo" data-temporada>{ICONO_ESTRELLA} {e(TEMPORADA["nombre"])}</p>\n    '
        rangos = []
        for lo, hi, boton, _, ancla in RANGOS_REGALO:
            lista = regalos(prods, lo, hi)
            if lista:
                ej = ", ".join(p["nombre"] for p in lista[:2])
                rangos.append(f'<a class="cat-card" href="ofertas.html#{ancla}"><b>{e(boton)}</b><span>Por ejemplo: {e(ej)}</span>'
                              f'<small>{len(lista)} ideas</small></a>')
        if rangos:
            regalos_portada = f"""<section class="envoltura regalos-portada" data-temporada>
  <div class="titulo-seccion"><h2>{ICONO_REGALO} Ideas de regalo por precio</h2><a class="mas" href="ofertas.html">Ver todas</a></div>
  <div class="cats">{"".join(rangos)}</div>
</section>"""
    cuerpo = f"""
<section class="intro">
  <div class="envoltura">
    {antetitulo}<h1>Elige tu próxima compra con datos, no con anuncios.</h1>
    <p class="entradilla">Fichas técnicas con datos comprobados, gráficos de valoración y un comparador para enfrentar modelos lado a lado. Te decimos para quién es cada uno y para quién no.</p>
    <form class="buscador" role="search" hidden>
      <label class="sr" for="q">Buscar productos</label>
      <input id="q" type="search" placeholder="Busca una marca, un modelo o un uso…" autocomplete="off" enterkeyhint="search" maxlength="80" data-buscar>
    </form>
    {botones_uso(prods, cats)}
    <p class="confianza-linea"><span>Datos oficiales y fuentes citadas</span> <span>«—» si un dato no está confirmado</span> <span>Precios con fecha</span> <span>Comisión de Amazon, sin coste para ti</span> <a class="mas" href="como-elegimos.html">Cómo elegimos</a></p>
  </div>
</section>
<section class="envoltura" data-resultados hidden><h2>Resultados <small class="resultados-cuenta" data-resultados-cuenta aria-live="polite"></small></h2><div class="rejilla" data-rejilla-busqueda></div></section>
<section class="envoltura categorias-portada" id="categorias">
  <h2 class="sr">Categorías</h2>
  <div class="cats">{''.join(cat_cards)}</div>
  {proximamente}
</section>
{regalos_portada}
{bandas}
<section class="envoltura">
  <div class="titulo-seccion"><h2>Destacados de cada categoría</h2></div>
  <div class="rejilla rejilla-3">{''.join(tarj(p) for p in recientes)}</div>
</section>
{f'<section class="envoltura"><div class="titulo-seccion"><h2>Guías de compra</h2></div><div class="guias">{g_html}</div></section>' if g_html else ''}
<section class="envoltura confianza">
  <h2>Cómo elegimos</h2>
  <div class="confianza-fila">
    <div><b>Datos oficiales</b><p>Sacamos las características de la web del fabricante y de análisis independientes. Si un dato no está confirmado, lo dejamos en blanco.</p></div>
    <div><b>Nota comparable</b><p>Cada categoría tiene los mismos criterios de 0 a 10, así que puedes comparar modelos de verdad.</p></div>
    <div><b>Sin letra pequeña</b><p>Ganamos una comisión si compras en Amazon desde aquí. No cambia lo que pagas ni lo que opinamos.</p></div>
  </div>
</section>"""
    return pagina(f"{sitio['nombre']} · {sitio['lema']}",
                  "Comparativas de tecnología para Amazon España: fichas técnicas, gráficos de valoración y comparador lado a lado.",
                  cuerpo, sitio, cats, canonical="index.html")


def pag_comparador(sitio, cats):
    # Pestañas: las secciones del menú; debajo, los apartados de la elegida (los pinta app.js).
    utiles = secciones_con_productos()
    pestanas = "".join(f'<button type="button" aria-pressed="false" data-sec-tab="{s["id"]}">{e(s["corto"])}</button>' for s in utiles)
    pestanas = f'<div class="pestanas" role="group" aria-label="Sección">{pestanas}</div>' if len(utiles) > 1 else ""
    cuerpo = f"""
<section class="cabeza-pagina envoltura">
  <h1>Comparador</h1>
  <p class="entradilla">Elige una sección y un apartado, marca dos o más productos y míralos lado a lado: características, valoraciones superpuestas y el mejor dato de cada fila resaltado.</p>
</section>
<section class="envoltura comparador" data-comparador>
  {pestanas}
  <div class="pestanas pestanas-ap" role="group" aria-label="Apartado" data-ap-tabs hidden></div>
  <fieldset class="selector"><legend>Productos a comparar</legend><div data-selector></div></fieldset>
  <div class="comparador-res" data-comparador-res>
    <p class="vacia">Marca al menos dos productos para ver la comparación.</p>
  </div>
  <p class="nota-pie">Las notas son nuestra opinión, de 0 a 10, con los mismos criterios para todos los productos de la categoría. <a href="como-elegimos.html#criterios">Qué mide cada criterio</a>. <button type="button" class="enlace" data-copiar>Copiar enlace de esta comparación</button></p>
</section>
<noscript><p class="envoltura">El comparador necesita JavaScript. Puedes ver cada ficha por separado desde las categorías.</p></noscript>"""
    return pagina(f"Comparador de tecnología lado a lado | {sitio['nombre']}",
                  "Compara cámaras y otros productos de tecnología lado a lado: tabla de características y gráficos superpuestos.",
                  cuerpo, sitio, cats, canonical="comparador.html", activo="comparador")


def pag_guia(g, cat, prods, sitio, cats):
    lista = [p for p in prods if p["categoria"] == cat["id"]]
    lista.sort(key=lambda p: media(p["_punt"]) or 0, reverse=True)
    items = []
    for i, p in enumerate(lista, 1):
        items.append(f"""<li class="guia-item">
  <a class="guia-img" href="producto-{e(p['id'])}.html"><img src="{e(img_tarjeta(p))}" alt="{e(p['nombre'])}" loading="lazy" width="800" height="600"></a>
  <div>
    <p class="guia-pos">#{i} · {e(p.get('destacado_editorial',''))}</p>
    <h3><a href="producto-{e(p['id'])}.html">{e(p['nombre'])}</a> <span class="nota">{nota_txt(media(p['_punt']))}<small>/10</small></span></h3>
    <p>{e(p.get('resumen',''))}</p>
    <p class="ideal"><strong>Ideal para:</strong> {e(p.get('ideal_para',''))}</p>
    {bloque_precio(p)}
    <div class="tarjeta-acciones">{boton_amazon(p, "btn btn-amazon btn-peq")}<a class="btn btn-sec btn-peq" href="producto-{e(p['id'])}.html">Ver el análisis</a></div>
  </div>
</li>""")
    # Fecha real: la que ponga la guía («actualizada» en esquema.json) o la de los precios más recientes.
    # Nunca la fecha del día en que se genera la web.
    fechas = [p["precio_fecha"] for p in lista if p.get("precio_fecha")]
    if g.get("actualizada"):
        linea_fecha = f'<p class="fecha">Guía actualizada el {fecha_es(g["actualizada"])}</p>'
    elif fechas:
        linea_fecha = f'<p class="fecha">Guía de compra · precios revisados el {fecha_es(max(fechas))}</p>'
    else:
        linea_fecha = ""
    faq = "".join(f"<details><summary>{e(f['p'])}</summary><p>{e(f['r'])}</p></details>" for f in g.get("faq", []))
    ids = ",".join(p["id"] for p in lista[:4])
    ld = [
        {"@context": "https://schema.org", "@type": "ItemList", "name": g["titulo"],
         "itemListElement": [{"@type": "ListItem", "position": i, "name": p["nombre"], "url": f"producto-{p['id']}.html"} for i, p in enumerate(lista, 1)]},
    ]
    if g.get("faq"):
        ld.append({"@context": "https://schema.org", "@type": "FAQPage",
                   "mainEntity": [{"@type": "Question", "name": f["p"], "acceptedAnswer": {"@type": "Answer", "text": f["r"]}} for f in g["faq"]]})
    cuerpo = f"""
<article class="envoltura guia">
  <header class="cabeza-pagina">
    <h1>{e(g['titulo'])}</h1>
    {linea_fecha}
    <p class="entradilla">{e(g['intro'])}</p>
  </header>
  <section class="bloque"><h2>Comparación rápida</h2>
    <div class="radar-caja">{radar_svg(cat['ejes'], [(p['nombre'], p['_punt'], COLORES[i % len(COLORES)]) for i, p in enumerate(lista[:4])])}
      <div><ul class="radar-series">{''.join(f'<li style="--c:{COLORES[i % len(COLORES)]}">{e(p["nombre"])}</li>' for i, p in enumerate(lista[:4]))}</ul><p class="nota-pie radar-explica">Nota del editor de 0 a 10 en cada criterio: cuanto más lejos del centro llega la forma, mejor.</p></div></div>
    <p><a class="btn btn-sec" href="comparador.html#c={ids}">Abrir esta comparación en el comparador</a></p>
  </section>
  <section class="bloque"><h2>Nuestra selección</h2><ol class="guia-lista">{''.join(items)}</ol></section>
  {f'<section class="bloque faq"><h2>Preguntas frecuentes</h2>{faq}</section>' if faq else ''}
</article>"""
    return pagina(f"{g['titulo']} | {sitio['nombre']}", g["intro"][:158], cuerpo, sitio, cats,
                  canonical=f"guia-{g['slug']}.html", activo=cat["id"], jsonld=ld)


def pag_ofertas(prods, sitio, cats):
    of = [p for p in prods if en_oferta(p)]
    of.sort(key=lambda p: (p["precio_antes"] - p["precio"]) / p["precio_antes"], reverse=True)
    tarjetas = "".join(tarjeta(p, cats[p["categoria"]], {"punt": p["_punt"]}) for p in of)
    if TEMPORADA:
        return pag_rebajas_temporada(of, tarjetas, prods, sitio, cats)
    cuerpo = f"""
<section class="cabeza-pagina envoltura">
  <h1>Ofertas en tecnología</h1>
  <p class="entradilla">Productos analizados que tenían un precio rebajado la última vez que lo revisamos. Las ofertas cambian rápido: confirma siempre el precio en Amazon.</p>
</section>
<section class="envoltura"><div class="rejilla">{tarjetas or f'<div class="vacia"><p>Ahora mismo no hay ofertas registradas en los productos analizados. Vuelve pronto.</p>{mientras_tanto(cats)}</div>'}</div></section>"""
    return pagina(f"Ofertas en tecnología | {sitio['nombre']}", "Ofertas de tecnología en Amazon España en productos que hemos analizado.",
                  cuerpo, sitio, cats, canonical="ofertas.html", activo="ofertas", extra_head="" if of else NOINDEX)


def pag_rebajas_temporada(of, tarjetas, prods, sitio, cats):
    """Página de rebajas en temporada (Navidad): rebajados por % de descuento e ideas de regalo por precio."""
    t = TEMPORADA
    grupos = [(boton, titulo, ancla, regalos(prods, lo, hi)) for lo, hi, boton, titulo, ancla in RANGOS_REGALO]
    chips = ([f'<a class="chip" href="#rebajados">Rebajados <span class="cuenta">{len(of)}</span></a>'] if of else []) + [
        f'<a class="chip" href="#{ancla}">{e(boton)}</a>' for boton, _, ancla, lista in grupos if lista]
    vacio = ('<div class="vacia"><p>Aún no hay rebajas registradas en los productos analizados. '
             'Las añadimos en cuanto las vemos en Amazon. Mientras tanto, mira las ideas de regalo de abajo.</p></div>')
    bloques = "".join(f"""
<section class="envoltura" id="{ancla}">
  <div class="titulo-seccion"><h2>{ICONO_REGALO} {e(titulo)}</h2></div>
  <p class="regalos-nota">Los mejor valorados de la web en este precio, uno por apartado.</p>
  <div class="rejilla rejilla-3">{"".join(tarjeta(p, cats[p["categoria"]], {"punt": p["_punt"]}) for p in lista)}</div>
</section>""" for _, titulo, ancla, lista in grupos if lista)
    cuerpo = f"""
<section class="cabeza-pagina envoltura">
  <p class="antetitulo">{ICONO_ESTRELLA} {e(t["nombre"])}</p>
  <h1>{e(t["titulo"])}</h1>
  <p class="entradilla">Productos analizados con el precio rebajado en Amazon la última vez que lo revisamos, e ideas de regalo por precio. Los precios cambian rápido: confírmalo siempre en Amazon antes de comprar.</p>
  <nav class="apartados" aria-label="Ir a">{"".join(chips)}</nav>
</section>
<section class="envoltura" id="rebajados">
  <div class="titulo-seccion"><h2>Rebajados ahora</h2></div>
  <div class="rejilla">{tarjetas or vacio}</div>
</section>{bloques}"""
    return pagina(f"{t['titulo']}: rebajas e ideas de regalo de tecnología | {sitio['nombre']}",
                  "Rebajas de tecnología en Amazon España e ideas de regalo por precio, en productos analizados con datos comprobados.",
                  cuerpo, sitio, cats, canonical="ofertas.html", activo="ofertas")


def pag_texto(slug, titulo, html_cuerpo, sitio, cats, desc):
    cuerpo = f'<article class="envoltura texto"><h1>{e(titulo)}</h1>{html_cuerpo}</article>'
    return pagina(f"{titulo} | {sitio['nombre']}", desc, cuerpo, sitio, cats, canonical=f"{slug}.html")


def legales(sitio, cats):
    t = sitio.get("titular") or {}
    def dato(k, nombre):
        v = t.get(k)
        if not v:
            avisar(f"Aviso legal: falta '{k}' en datos/esquema.json > sitio > titular")
            return f'<mark>Pendiente: {nombre}</mark>'
        return e(v)
    como = """
<p>Queremos que elijas bien, no que compres más. Así trabajamos:</p>
<h2>De dónde salen los datos</h2>
<p>Las características técnicas salen de la web oficial de cada fabricante y de análisis independientes que citamos en cada ficha. No copiamos textos, fotos ni reseñas de Amazon. Si no podemos confirmar un dato, aparece «—»: preferimos un hueco a un dato inventado.</p>
<h2>Cómo puntuamos</h2>
<p>Cada categoría tiene entre 5 y 6 criterios puntuados de 0 a 10. Algunos se calculan directamente con un dato técnico y un rango fijo (por ejemplo, la autonomía en minutos o el peso en gramos), así que dos productos con el mismo dato reciben la misma nota. Otros, como la calidad de imagen o la relación calidad-precio, son valoraciones del editor basadas en las especificaciones y los análisis publicados. La nota media es la media de esos criterios. Si un criterio no tiene sentido para un producto (por ejemplo, la batería de una webcam que va enchufada al ordenador), sale «No aplica» y no cuenta en la media. La relación calidad-precio solo se valora cuando hay un precio confirmado; si no, sale «—» y tampoco cuenta.</p>
<h2>Precios</h2>
<p>Los precios son orientativos y llevan la fecha en que los revisamos. Amazon cambia los precios a menudo: el que vale es el que ves en Amazon al comprar.</p>
<h2>Cómo ganamos dinero</h2>
<p>Si compras en Amazon a través de nuestros enlaces, Amazon nos paga una pequeña comisión. A ti no te cuesta nada más y no influye en las notas.</p>
<h2 id="criterios">Qué mide cada criterio</h2>"""
    como += "".join(f"<h3>{e(c['nombre'])}</h3>{criterios_html(c)}" for c in cats.values())
    legal = f"""
<h2>Titular de la web</h2>
<p>Nombre: {dato('nombre', 'nombre y apellidos o empresa')}<br>NIF: {dato('nif', 'NIF')}<br>Domicilio: {dato('domicilio', 'domicilio')}<br>Correo de contacto: {dato('email', 'correo de contacto')}</p>
<h2>Programa de afiliados de Amazon</h2>
<p>{e(sitio['nombre'])} participa en el Programa de Afiliados de Amazon EU, un programa de publicidad para afiliados diseñado para ofrecer a sitios web un modo de obtener comisiones por publicidad, publicitando e incluyendo enlaces a Amazon.es. Como Afiliado de Amazon, obtenemos ingresos por las compras adscritas que cumplen los requisitos aplicables.</p>
<p>Los enlaces «Ver en Amazon» son enlaces de afiliado. Las compras se realizan en Amazon, que es responsable de la venta, el envío y las devoluciones. Amazon y el logotipo de Amazon son marcas registradas de Amazon.com, Inc. o sus afiliados.</p>
<h2>Contenido</h2>
<p>Las valoraciones son opiniones editoriales. Los datos técnicos se revisan en fuentes oficiales, pero pueden contener errores o cambiar: si ves uno, escríbenos y lo corregimos.</p>"""
    priv = f"""
<h2>Qué datos recogemos</h2>
<p>Esta web no tiene formularios, no pide registro y no usa cookies propias de publicidad ni de analítica. Solo guarda en tu navegador (almacenamiento local) los productos que añades al comparador, para recordarlos; no sale de tu dispositivo.</p>
<h2>Al pulsar «Ver en Amazon»</h2>
<p>Pasas a Amazon.es, que puede usar sus propias cookies para atribuir la compra a nuestro enlace de afiliado. Consulta la política de privacidad y de cookies de Amazon.</p>
<h2>Alojamiento</h2>
<p>La web se sirve desde GitHub Pages (GitHub, Inc.), que puede registrar datos técnicos de la conexión, como la dirección IP, por seguridad.</p>
<h2>Contacto</h2>
<p>Para cualquier duda sobre privacidad: {dato('email', 'correo de contacto')}.</p>"""
    return [
        ("como-elegimos", "Cómo elegimos y puntuamos", como, "Cómo elegimos los productos, de dónde salen los datos y cómo calculamos las notas."),
        ("aviso-legal", "Aviso legal y aviso de afiliados", legal, "Aviso legal, titular de la web y aviso del Programa de Afiliados de Amazon."),
        ("privacidad", "Privacidad y cookies", priv, "Política de privacidad y cookies."),
    ]


# --------------------------------------------------------------------------- #
# Construccion
# --------------------------------------------------------------------------- #

def main():
    esquema, productos, cats = cargar()
    preparar_secciones(esquema, cats)
    GLOSARIO.update(esquema.get("glosario") or {})
    sitio = esquema["sitio"]
    global TEMPORADA
    TEMPORADA = leer_temporada(sitio)
    guias = esquema.get("guias", [])

    if SALIDA.exists():
        shutil.rmtree(SALIDA)
    (SALIDA / "assets").mkdir(parents=True)

    for p in productos:
        cat = cats[p["categoria"]]
        p["_punt"] = puntuaciones(p, cat)
        revisar_contradicciones(p, cat)
        p["_imgs"] = procesar_fotos(p, cat)
        p["_gama"] = gama_de(p, cat)
        if cat.get("subcategorias") and not subcat_de(p, cat):
            avisar(f"{p['id']}: falta 'subcategoria' (o no existe en esquema.json); sale en «Otros»")
    marcar_renta(productos, cats)
    # Cada apartado tiene un id único en toda la web (el comparador los usa).
    vistos = {}
    for c in cats.values():
        for a in apartados_de(c):
            if a["id"] in vistos and vistos[a["id"]] != c["id"]:
                sys.exit(f"ERROR: el apartado '{a['id']}' está repetido en {vistos[a['id']]} y {c['id']}")
            vistos[a["id"]] = c["id"]
    for p in productos:
        s = subcat_de(p, cats[p["categoria"]])
        p["_ap"] = s["id"] if s else p["categoria"]

    # Cuántos productos tiene cada categoría y si hay ofertas: decide qué sale en el menú.
    for c in cats.values():
        c["_n"] = sum(1 for p in productos if p["categoria"] == c["id"])
    for s in SECCIONES:
        s["_n"] = sum(cats[cid]["_n"] for cid in s["categorias"])
    sitio["_n_ofertas"] = sum(1 for p in productos if en_oferta(p))
    sitio["_hay_ofertas"] = sitio["_n_ofertas"] > 0
    caducadas = [p["id"] for p in productos if p.get("precio_antes") and not en_oferta(p)]
    if caducadas:
        avisar(f"Rebajas que no salen (precio de más de {DIAS_OFERTA} días o ya no más barato): {', '.join(caducadas)}")

    escribir = lambda nombre, txt: (SALIDA / nombre).write_text(txt, encoding="utf-8")

    for p in productos:
        cat = cats[p["categoria"]]
        mismos = [s for s in productos if s["categoria"] == p["categoria"] and s["id"] != p["id"]]
        if p.get("precio"):
            mismos.sort(key=lambda s: abs((s.get("precio") or 1e9) - p["precio"]))
        if p.get("subcategoria"):  # primero, los del mismo apartado
            mismos.sort(key=lambda s: s.get("subcategoria") != p["subcategoria"])
        escribir(f"producto-{p['id']}.html", pag_producto(p, cat, sitio, cats, mismos[:3]))

    for s in SECCIONES:
        lista = [p for p in productos if p["categoria"] in s["categorias"]]
        escribir(f"categoria-{s['id']}.html", pag_seccion(s, lista, sitio, cats, guias))
    ids_sec = {s["id"] for s in SECCIONES}
    for cid, s in SECCION_DE.items():
        if cid not in ids_sec:  # dirección antigua de una categoría que ahora está dentro de una sección
            escribir(f"categoria-{cid}.html", pag_redireccion(cid, s, sitio, cats))

    for g in guias:
        escribir(f"guia-{g['slug']}.html", pag_guia(g, cats[g["categoria"]], productos, sitio, cats))

    escribir("index.html", pag_inicio(productos, sitio, cats, guias))
    escribir("comparador.html", pag_comparador(sitio, cats))
    escribir("ofertas.html", pag_ofertas(productos, sitio, cats))
    for slug, titulo, cuerpo, desc in legales(sitio, cats):
        escribir(f"{slug}.html", pag_texto(slug, titulo, cuerpo, sitio, cats, desc))
    escribir("404.html", pagina(f"Página no encontrada | {sitio['nombre']}", "Página no encontrada",
                                '<section class="envoltura texto"><h1>Esta página no existe</h1><p><a class="btn btn-prim" href="index.html">Volver al inicio</a></p></section>',
                                sitio, cats))

    # Datos para el JavaScript (comparador, buscador, ordenar)
    db = {
        "version": VER,
        "categorias": [{"id": c["id"], "nombre": c["nombre"], "corto": c["corto"], "grupos": c["grupos"], "ejes": [{"id": x["id"], "etiqueta": x["etiqueta"]} for x in c["ejes"]]} for c in cats.values()],
        # Secciones y apartados con productos: el comparador compara dentro de un apartado.
        "secciones": [{"id": s["id"], "corto": s["corto"], "apartados": [
            {"id": a["id"], "nombre": a["nombre"], "cat": cid}
            for cid in s["categorias"] for a in apartados_de(cats[cid])
            if any(p["_ap"] == a["id"] for p in productos)]} for s in secciones_con_productos()],
        "productos": [{
            "id": p["id"], "categoria": p["categoria"], "ap": p["_ap"], "nombre": p["nombre"], "marca": p.get("marca", ""),
            "img": p["_imgs"][0], "url": p.get("affiliate_url") or "", "precio": p.get("precio"),
            "precio_antes": p.get("precio_antes"), "precio_fecha": p.get("precio_fecha"), "specs": p.get("specs") or {},
            "punt": p["_punt"], "nota": media(p["_punt"]), "resumen": p.get("resumen", ""), "para_que": p.get("para_que", ""), "ejemplo": bool(p.get("ejemplo")), "nver": len(p.get("versiones") or []), "na": p.get("no_aplica") or [],
        } for p in productos],
    }
    (SALIDA / "assets" / "db.js").write_text(
        "(function(){\"use strict\";window.__DB__=" + json.dumps(db, ensure_ascii=False) + ";})();\n", encoding="utf-8")

    for f in PLANTILLA.iterdir():
        if f.is_file():
            shutil.copyfile(f, SALIDA / "assets" / f.name)
    (SALIDA / ".nojekyll").write_text("", encoding="utf-8")

    base = (sitio.get("url_base") or "").rstrip("/")
    paginas = sorted(x.name for x in SALIDA.glob("*.html")
                     if x.name != "404.html" and NOINDEX.strip() not in x.read_text(encoding="utf-8"))
    if base:
        hoy = _dt.date.today().isoformat()
        escribir("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
                 "".join(f"<url><loc>{base}/{n}</loc><lastmod>{hoy}</lastmod></url>\n" for n in paginas) + "</urlset>\n")
        escribir("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")
    else:
        avisar("Sin url_base en esquema.json: no se genera sitemap.xml (se rellena al publicar)")

    print(f"Web generada en {SALIDA} · {len(paginas)} páginas · {len(productos)} productos · versión {VER}")
    if AVISOS:
        print("\nRevisar:")
        for a in dict.fromkeys(AVISOS):
            print("  -", a)


if __name__ == "__main__":
    main()

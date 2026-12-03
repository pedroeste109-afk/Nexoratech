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


def puntuaciones(p, cat):
    """Devuelve {eje: 0-10 o None}. Los ejes 'dato' salen de la ficha tecnica con
    un rango fijo por categoria (estable al anadir productos); los 'editor' son
    juicio editorial. 'ajustes' permite +-1 sobre los de dato."""
    out = {}
    specs = p.get("specs") or {}
    edit = p.get("puntuaciones_editor") or {}
    ajustes = p.get("ajustes") or {}
    for eje in cat["ejes"]:
        if eje["tipo"] == "dato":
            v = specs.get(eje["campo"])
            if v is None:
                out[eje["id"]] = None
                continue
            r = (v - eje["min"]) / (eje["max"] - eje["min"])
            if eje.get("invertir"):
                r = 1 - r
            s = max(0, min(10, round(r * 10)))
            s = max(0, min(10, s + int(ajustes.get(eje["id"], 0))))
            out[eje["id"]] = s
        else:
            v = edit.get(eje["id"])
            out[eje["id"]] = None if v is None else max(0, min(10, v))
    return out


def media(punt):
    vals = [v for v in punt.values() if v is not None]
    return round(sum(vals) / len(vals), 1) if vals else None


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
        rutas.append(f"assets/img/{out.name}")
        avisar(f"{p['id']}: sin fotos (pon fotos en la carpeta fotos/{p['id']}/)")
    return rutas


def svg_pendiente(p, cat):
    marca = e(p.get("marca", ""))
    nombre = e(p["nombre"])
    if len(nombre) > 34:
        nombre = nombre[:33] + "…"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600" role="img" aria-label="Foto pendiente">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#eef0ff"/><stop offset="1" stop-color="#f5ecff"/></linearGradient></defs>
<rect width="800" height="600" fill="url(#g)"/>
<g fill="none" stroke="#6d5dfc" stroke-width="6" opacity=".55" transform="translate(330 190)">
<rect x="0" y="30" width="140" height="100" rx="18"/><circle cx="70" cy="80" r="30"/><path d="M40 30 l12 -20 h36 l12 20"/></g>
<text x="400" y="390" text-anchor="middle" font-family="system-ui,sans-serif" font-size="22" fill="#5b5f7a">{marca}</text>
<text x="400" y="428" text-anchor="middle" font-family="system-ui,sans-serif" font-size="28" font-weight="700" fill="#1d1f33">{nombre}</text>
<text x="400" y="472" text-anchor="middle" font-family="system-ui,sans-serif" font-size="18" fill="#8a8ea8">Foto pendiente</text>
</svg>"""


# --------------------------------------------------------------------------- #
# Radar (SVG generado en el build: se ve sin JavaScript)
# --------------------------------------------------------------------------- #

COLORES = ["#6d5dfc", "#00a8a8", "#f0663a", "#d43f8d", "#3b82f6", "#16a34a"]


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

ICONO_LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">'
              '<stop offset="0" stop-color="#3b82f6"/><stop offset="1" stop-color="#8b5cf6"/></linearGradient></defs>'
              '<rect width="32" height="32" rx="9" fill="url(#lg)"/><path d="M9 23V9l14 14V9" fill="none" stroke="#fff" '
              'stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def pagina(titulo, descripcion, cuerpo, sitio, cats, canonical="", activo="", jsonld=None, extra_head=""):
    nav = "".join(
        f'<a href="categoria-{c["id"]}.html"{" aria-current=page" if activo == c["id"] else ""}>{e(c["corto"])}</a>'
        for c in cats.values()
    )
    ld = ""
    if jsonld:
        ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>'
    canon = f'<link rel="canonical" href="{e(sitio["url_base"].rstrip("/") + "/" + canonical)}">' if sitio.get("url_base") and canonical else ""
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titulo)}</title>
<meta name="description" content="{e(descripcion)}">
<meta name="theme-color" content="#6d5dfc">
{canon}
<meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(descripcion)}">
<meta property="og:type" content="website">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="assets/styles.css?v={VER}">
{extra_head}{ld}
</head>
<body>
<a class="saltar" href="#contenido">Saltar al contenido</a>
<header class="cabecera">
  <div class="envoltura cabecera-fila">
    <a class="logo" href="index.html">{ICONO_LOGO}<span>{e(sitio["nombre"])}</span></a>
    <button class="menu-btn" type="button" aria-expanded="false" aria-controls="menu" data-menu>Menú</button>
    <nav class="menu" id="menu" aria-label="Principal">
      {nav}
      <a href="ofertas.html"{" aria-current=page" if activo == "ofertas" else ""}>Ofertas</a>
      <a class="menu-comparar" href="comparador.html"{" aria-current=page" if activo == "comparador" else ""}>Comparador <span class="contador" data-contador hidden></span></a>
    </nav>
  </div>
</header>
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
            f'{e(texto)} <span aria-hidden="true">↗</span></a>')


def bloque_versiones(p):
    """Varias versiones del mismo producto en Amazon (color, tamaño, pack)."""
    vs = p.get("versiones") or []
    aviso = p.get("aviso_versiones")
    if len(vs) < 2 and not aviso:
        return ""
    base = p.get("affiliate_url") or ""
    items = "".join(
        f'<li><a class="version" href="{e(base.replace(p["asin"], v["asin"]))}" target="_blank" rel="sponsored nofollow noopener">'
        f'{e(v["nombre"])}{" <small>(la que analizamos)</small>" if i == 0 else ""} <span aria-hidden="true">↗</span></a></li>'
        for i, v in enumerate(vs)) if len(vs) >= 2 and base else ""
    titulo = '<p class="versiones-titulo">Hay varias versiones en Amazon. Elige la tuya:</p>' if items else ""
    return (f'<div class="versiones">{titulo}{"<ul>" + items + "</ul>" if items else ""}'
            f'{f"<p class=versiones-aviso>{e(aviso)}</p>" if aviso else ""}</div>')


def bloque_precio(p, grande=False):
    precio, antes = p.get("precio"), p.get("precio_antes")
    if precio is None:
        return '<p class="precio"><span class="precio-actual">Consultar precio</span></p>'
    oferta = antes and antes > precio
    pct = f'<span class="chapa chapa-oferta">−{round(100 * (antes - precio) / antes)} %</span>' if oferta else ""
    tach = f'<s class="precio-antes">{euros(antes)}</s>' if oferta else ""
    nota = f'<span class="precio-nota">Orientativo · {fecha_es(p.get("precio_fecha"))}</span>'
    return (f'<p class="precio{" precio-grande" if grande else ""}"><span class="precio-actual">{euros(precio)}</span>'
            f'{tach}{pct}{nota}</p>')


def tarjeta(p, cat, extra=None):
    nota = media(extra["punt"]) if extra else None
    img = p["_imgs"][0]
    chapa_ej = '<span class="chapa chapa-ejemplo">Ejemplo</span>' if p.get("ejemplo") else ""
    if len(p.get("versiones") or []) >= 2:
        chapa_ej += f'<span class="chapa chapa-versiones">{len(p["versiones"])} versiones</span>'
    nota_html = f'<span class="nota" title="Nota media del editor">{num(nota)}</span>' if nota is not None else ""
    return f"""<article class="tarjeta" data-producto="{e(p['id'])}" data-precio="{p.get('precio') or ''}" data-nota="{nota or ''}" data-nombre="{e(p['nombre'].lower())} {e(p.get('marca','').lower())}">
  <a class="tarjeta-img" href="producto-{e(p['id'])}.html" tabindex="-1" aria-hidden="true"><img src="{e(img)}" alt="" loading="lazy" width="800" height="600"></a>
  <div class="tarjeta-cuerpo">
    <p class="tarjeta-meta"><span>{e(p.get('marca',''))}</span>{chapa_ej}{nota_html}</p>
    <h3 class="tarjeta-titulo"><a href="producto-{e(p['id'])}.html">{e(p['nombre'])}</a></h3>
    {f'<p class="tarjeta-paraque">{e(p["para_que"])}</p>' if p.get('para_que') else ''}
    <p class="tarjeta-resumen">{e(p.get('resumen',''))}</p>
    {bloque_precio(p)}
    <div class="tarjeta-acciones">
      {boton_amazon(p, "btn btn-amazon btn-peq")}
      <a class="btn btn-sec btn-peq" href="comparador.html#c={e(p['id'])}" data-comparar="{e(p['id'])}" data-cat="{e(cat['id'])}">+ Comparar</a>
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
    leyenda = "".join(
        f'<li><span>{e(ej["etiqueta"])}</span><b>{"—" if punt[ej["id"]] is None else punt[ej["id"]]}</b>'
        f'<i style="--v:{(punt[ej["id"]] or 0) * 10}%"></i></li>' for ej in cat["ejes"])
    cuerpo_ed = "".join(f"<p>{e(par)}</p>" for par in p.get("cuerpo_editorial", []))
    pros = "".join(f"<li>{e(x)}</li>" for x in p.get("pros", []))
    contras = "".join(f"<li>{e(x)}</li>" for x in p.get("contras", []))
    fuentes = "".join(f'<li><a href="{e(f["url"])}" target="_blank" rel="noopener">{e(f["titulo"])}</a></li>' for f in p.get("fuentes", []))
    sim_html = "".join(tarjeta(s, cat, {"punt": s["_punt"]}) for s in similares)
    aviso_ej = ('<p class="aviso-ejemplo">Producto de ejemplo para enseñar cómo queda la web. Revisa los datos antes de publicarla.</p>'
                if p.get("ejemplo") else "")
    video = ""
    if p.get("video_url"):
        video = f'<p><a class="btn btn-sec" href="{e(p["video_url"])}" target="_blank" rel="noopener">Ver nuestro vídeo ▶</a></p>'
    ld = {
        "@context": "https://schema.org", "@type": "Product",
        "name": p["nombre"], "brand": {"@type": "Brand", "name": p.get("marca", "")},
        "image": imgs[0] if not imgs[0].endswith(".svg") else None, "sku": p.get("asin"),
        "review": {"@type": "Review", "author": {"@type": "Organization", "name": sitio["nombre"]},
                   "reviewRating": {"@type": "Rating", "ratingValue": nota, "bestRating": 10, "worstRating": 0}} if nota is not None else None,
    }
    ld = {k: v for k, v in ld.items() if v is not None}
    cuerpo = f"""
<nav class="migas envoltura" aria-label="Estás en"><a href="index.html">Inicio</a> › <a href="categoria-{cat['id']}.html">{e(cat['corto'])}</a> › <span>{e(p['nombre'])}</span></nav>
<article class="ficha envoltura" data-ficha="{e(p['id'])}">
  <div class="ficha-top">
    <section class="galeria" aria-label="Fotos">{galeria_main}{thumbs}</section>
    <header class="ficha-cabecera">
      <p class="ficha-marca">{e(p.get('marca',''))}{' · ' + e(p['variante']) if p.get('variante') else ''}</p>
      <h1>{e(p['nombre'])}</h1>
      {aviso_ej}
      <p class="ficha-destacado">{e(p.get('destacado_editorial',''))}</p>
      {f'<p class="ficha-paraque"><strong>Para qué sirve:</strong> {e(p["para_que"])}</p>' if p.get('para_que') else ''}
      <div class="ficha-nota"><span class="nota nota-grande">{num(nota) if nota is not None else '—'}</span><span>Nota del editor<br><small>sobre 10</small></span></div>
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
      <div class="radar-caja">{radar_svg(cat['ejes'], [(p['nombre'], punt, COLORES[0])])}<ul class="radar-leyenda">{leyenda}</ul></div>
      <p class="nota-pie">Puntuaciones de 0 a 10, comparables entre productos de la misma categoría. <a href="como-elegimos.html">Cómo puntuamos</a>.</p>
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


def controles_orden():
    return """<div class="controles">
  <label>Ordenar por
    <select data-ordenar>
      <option value="nota">Mejor nota</option>
      <option value="precio-asc">Precio: menor a mayor</option>
      <option value="precio-desc">Precio: mayor a menor</option>
    </select>
  </label>
</div>"""


def pag_categoria(cat, prods, sitio, cats, guias):
    tarjetas = "".join(tarjeta(p, cat, {"punt": p["_punt"]}) for p in prods)
    vacia = '<p class="vacia">Estamos preparando esta categoría. Muy pronto tendrás aquí las primeras comparativas.</p>'
    g_html = "".join(f'<a class="guia-enlace" href="guia-{e(g["slug"])}.html">📘 {e(g["titulo"])}</a>' for g in guias if g["categoria"] == cat["id"])
    cuerpo = f"""
<section class="cabeza-pagina envoltura">
  <p class="antetitulo">Categoría</p>
  <h1>{e(cat['nombre'])}</h1>
  <p class="entradilla">{e(cat['intro'])}</p>
  {g_html}
</section>
<section class="envoltura">
  {controles_orden() if len(prods) > 1 else ''}
  <div class="rejilla" data-rejilla>{tarjetas or vacia}</div>
  {f'<p class="centrado"><a class="btn btn-sec" href="comparador.html#cat={cat["id"]}">Comparar {e(cat["corto"].lower())} lado a lado</a></p>' if len(prods) > 1 else ''}
</section>"""
    return pagina(f"{cat['nombre']}: comparativa y análisis | {sitio['nombre']}", cat["intro"][:158], cuerpo, sitio, cats,
                  canonical=f"categoria-{cat['id']}.html", activo=cat["id"])


def pag_inicio(prods, sitio, cats, guias):
    dest = [p for p in prods if p.get("destacado")] or prods[:3]
    recientes = sorted(prods, key=lambda p: p.get("alta", ""), reverse=True)[:6]
    cat_cards = []
    for c in cats.values():
        n = sum(1 for p in prods if p["categoria"] == c["id"])
        etiqueta = f"{n} producto{'s' if n != 1 else ''}" if n else "Próximamente"
        cat_cards.append(f'<a class="cat-card" href="categoria-{c["id"]}.html"><b>{e(c["corto"])}</b><span>{e(c["nombre"])}</span><small>{etiqueta}</small></a>')
    g_html = "".join(f'<a class="guia-card" href="guia-{e(g["slug"])}.html"><small>Guía de compra</small><b>{e(g["titulo"])}</b><span>Leer la guía →</span></a>' for g in guias)
    def tarj(p):
        return tarjeta(p, cats[p["categoria"]], {"punt": p["_punt"]})
    cuerpo = f"""
<section class="heroe">
  <div class="envoltura heroe-fila">
    <div>
      <p class="antetitulo">Comparativas de tecnología · Amazon España</p>
      <h1>Elige tu próxima compra <span class="degradado">con datos, no con anuncios</span>.</h1>
      <p class="entradilla">Fichas técnicas completas, gráficos de valoración y un comparador para enfrentar modelos lado a lado. Te decimos para quién es cada uno y para quién no.</p>
      <form class="buscador" role="search" onsubmit="return false">
        <label class="sr" for="q">Buscar productos</label>
        <input id="q" type="search" placeholder="Busca una marca o modelo…" autocomplete="off" data-buscar>
      </form>
      <div class="heroe-acciones"><a class="btn btn-prim" href="comparador.html">Abrir el comparador</a><a class="btn btn-sec" href="como-elegimos.html">Cómo elegimos</a></div>
    </div>
    <div class="heroe-visual" aria-hidden="true">{radar_svg(cats[dest[0]['categoria']]['ejes'], [(x['nombre'], x['_punt'], COLORES[i]) for i, x in enumerate(dest[:3]) if x['categoria'] == dest[0]['categoria']], tam=340)}</div>
  </div>
</section>
<section class="envoltura" data-resultados hidden><h2>Resultados</h2><div class="rejilla" data-rejilla-busqueda></div></section>
<section class="envoltura">
  <div class="titulo-seccion"><h2>Destacados</h2><a href="comparador.html">Comparar →</a></div>
  <div class="rejilla">{''.join(tarj(p) for p in dest)}</div>
</section>
<section class="envoltura">
  <div class="titulo-seccion"><h2>Categorías</h2></div>
  <div class="cats">{''.join(cat_cards)}</div>
</section>
{f'<section class="envoltura"><div class="titulo-seccion"><h2>Guías de compra</h2></div><div class="guias">{g_html}</div></section>' if g_html else ''}
<section class="envoltura confianza">
  <h2>Cómo elegimos</h2>
  <div class="confianza-fila">
    <div><b>1. Datos oficiales</b><p>Sacamos las características de la web del fabricante y de análisis independientes. Si un dato no está confirmado, lo dejamos en blanco.</p></div>
    <div><b>2. Nota comparable</b><p>Cada categoría tiene los mismos criterios de 0 a 10, así que puedes comparar modelos de verdad.</p></div>
    <div><b>3. Sin letra pequeña</b><p>Ganamos una comisión si compras en Amazon desde aquí. No cambia lo que pagas ni lo que opinamos.</p></div>
  </div>
</section>
<section class="envoltura">
  <div class="titulo-seccion"><h2>Últimos análisis</h2></div>
  <div class="rejilla">{''.join(tarj(p) for p in recientes)}</div>
</section>"""
    return pagina(f"{sitio['nombre']} · {sitio['lema']}",
                  "Comparativas de tecnología para Amazon España: fichas técnicas, gráficos de valoración y comparador lado a lado.",
                  cuerpo, sitio, cats, canonical="index.html")


def pag_comparador(sitio, cats):
    pestanas = "".join(f'<button type="button" role="tab" data-cat-tab="{c["id"]}">{e(c["corto"])}</button>' for c in cats.values())
    cuerpo = f"""
<section class="cabeza-pagina envoltura">
  <p class="antetitulo">La herramienta estrella</p>
  <h1>Comparador</h1>
  <p class="entradilla">Elige dos o más productos de la misma categoría y míralos lado a lado: características, valoraciones superpuestas y el mejor dato de cada fila resaltado.</p>
</section>
<section class="envoltura comparador" data-comparador>
  <div class="pestanas" role="tablist" aria-label="Categoría">{pestanas}</div>
  <fieldset class="selector"><legend>Productos a comparar</legend><div data-selector></div></fieldset>
  <div class="comparador-res" data-comparador-res>
    <p class="vacia">Marca al menos dos productos para ver la comparación.</p>
  </div>
  <p class="nota-pie">El mejor valor de cada fila sale en verde. «—» significa que la marca no publica ese dato. Las notas son nuestra opinión, de 0 a 10. <button type="button" class="enlace" data-copiar>Copiar enlace de esta comparación</button></p>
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
  <a class="guia-img" href="producto-{e(p['id'])}.html"><img src="{e(p['_imgs'][0])}" alt="{e(p['nombre'])}" loading="lazy" width="800" height="600"></a>
  <div>
    <p class="guia-pos">#{i} · {e(p.get('destacado_editorial',''))}</p>
    <h3><a href="producto-{e(p['id'])}.html">{e(p['nombre'])}</a> <span class="nota">{num(media(p['_punt']))}</span></h3>
    <p>{e(p.get('resumen',''))}</p>
    <p class="ideal"><strong>Ideal para:</strong> {e(p.get('ideal_para',''))}</p>
    {bloque_precio(p)}
    <div class="tarjeta-acciones">{boton_amazon(p, "btn btn-amazon btn-peq")}<a class="btn btn-sec btn-peq" href="producto-{e(p['id'])}.html">Ver análisis</a></div>
  </div>
</li>""")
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
    <p class="antetitulo">Guía de compra · actualizada {fecha_es(_dt.date.today().isoformat())}</p>
    <h1>{e(g['titulo'])}</h1>
    <p class="entradilla">{e(g['intro'])}</p>
  </header>
  <section class="bloque"><h2>Comparación rápida</h2>
    <div class="radar-caja">{radar_svg(cat['ejes'], [(p['nombre'], p['_punt'], COLORES[i % len(COLORES)]) for i, p in enumerate(lista[:4])])}
      <ul class="radar-series">{''.join(f'<li style="--c:{COLORES[i % len(COLORES)]}">{e(p["nombre"])}</li>' for i, p in enumerate(lista[:4]))}</ul></div>
    <p><a class="btn btn-sec" href="comparador.html#c={ids}">Abrir esta comparación en el comparador</a></p>
  </section>
  <section class="bloque"><h2>Nuestra selección</h2><ol class="guia-lista">{''.join(items)}</ol></section>
  {f'<section class="bloque faq"><h2>Preguntas frecuentes</h2>{faq}</section>' if faq else ''}
</article>"""
    return pagina(f"{g['titulo']} | {sitio['nombre']}", g["intro"][:158], cuerpo, sitio, cats,
                  canonical=f"guia-{g['slug']}.html", activo=cat["id"], jsonld=ld)


def pag_ofertas(prods, sitio, cats):
    of = [p for p in prods if p.get("precio") and p.get("precio_antes") and p["precio_antes"] > p["precio"]]
    of.sort(key=lambda p: (p["precio_antes"] - p["precio"]) / p["precio_antes"], reverse=True)
    tarjetas = "".join(tarjeta(p, cats[p["categoria"]], {"punt": p["_punt"]}) for p in of)
    cuerpo = f"""
<section class="cabeza-pagina envoltura">
  <p class="antetitulo">Ofertas</p>
  <h1>Ofertas en tecnología</h1>
  <p class="entradilla">Productos analizados que tenían un precio rebajado la última vez que lo revisamos. Las ofertas cambian rápido: confirma siempre el precio en Amazon.</p>
</section>
<section class="envoltura"><div class="rejilla">{tarjetas or '<p class="vacia">Ahora mismo no hay ofertas registradas en los productos analizados. Vuelve pronto.</p>'}</div></section>"""
    return pagina(f"Ofertas en tecnología | {sitio['nombre']}", "Ofertas de tecnología en Amazon España en productos que hemos analizado.",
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
<p>Cada categoría tiene entre 5 y 6 criterios puntuados de 0 a 10. Algunos se calculan directamente con un dato técnico y un rango fijo (por ejemplo, la autonomía en minutos o el peso en gramos), así que dos productos con el mismo dato reciben la misma nota. Otros, como la calidad de imagen o la relación calidad-precio, son valoraciones del editor basadas en las especificaciones y los análisis publicados. La nota media es la media de esos criterios.</p>
<h2>Precios</h2>
<p>Los precios son orientativos y llevan la fecha en que los revisamos. Amazon cambia los precios a menudo: el que vale es el que ves en Amazon al comprar.</p>
<h2>Cómo ganamos dinero</h2>
<p>Si compras en Amazon a través de nuestros enlaces, Amazon nos paga una pequeña comisión. A ti no te cuesta nada más y no influye en las notas.</p>"""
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
    sitio = esquema["sitio"]
    guias = esquema.get("guias", [])

    if SALIDA.exists():
        shutil.rmtree(SALIDA)
    (SALIDA / "assets").mkdir(parents=True)

    for p in productos:
        cat = cats[p["categoria"]]
        p["_punt"] = puntuaciones(p, cat)
        p["_imgs"] = procesar_fotos(p, cat)

    escribir = lambda nombre, txt: (SALIDA / nombre).write_text(txt, encoding="utf-8")

    for p in productos:
        cat = cats[p["categoria"]]
        mismos = [s for s in productos if s["categoria"] == p["categoria"] and s["id"] != p["id"]]
        if p.get("precio"):
            mismos.sort(key=lambda s: abs((s.get("precio") or 1e9) - p["precio"]))
        escribir(f"producto-{p['id']}.html", pag_producto(p, cat, sitio, cats, mismos[:3]))

    for c in cats.values():
        lista = sorted([p for p in productos if p["categoria"] == c["id"]], key=lambda p: media(p["_punt"]) or 0, reverse=True)
        escribir(f"categoria-{c['id']}.html", pag_categoria(c, lista, sitio, cats, guias))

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
        "productos": [{
            "id": p["id"], "categoria": p["categoria"], "nombre": p["nombre"], "marca": p.get("marca", ""),
            "img": p["_imgs"][0], "url": p.get("affiliate_url") or "", "precio": p.get("precio"),
            "precio_antes": p.get("precio_antes"), "precio_fecha": p.get("precio_fecha"), "specs": p.get("specs") or {},
            "punt": p["_punt"], "nota": media(p["_punt"]), "resumen": p.get("resumen", ""), "para_que": p.get("para_que", ""), "ejemplo": bool(p.get("ejemplo")),
        } for p in productos],
    }
    (SALIDA / "assets" / "db.js").write_text(
        "(function(){\"use strict\";window.__DB__=" + json.dumps(db, ensure_ascii=False) + ";})();\n", encoding="utf-8")

    for f in PLANTILLA.iterdir():
        if f.is_file():
            shutil.copyfile(f, SALIDA / "assets" / f.name)
    (SALIDA / ".nojekyll").write_text("", encoding="utf-8")

    base = (sitio.get("url_base") or "").rstrip("/")
    paginas = sorted(x.name for x in SALIDA.glob("*.html") if x.name != "404.html")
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

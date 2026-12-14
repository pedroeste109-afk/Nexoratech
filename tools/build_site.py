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
# Las anotaciones («str | None») no se evalúan: así también funciona con un Python anterior a 3.10, como el «py»
# del sistema que puede usar el panel (6/12/2026).
from __future__ import annotations

import collections
import datetime as _dt
import html
import itertools
import json
import math
import re
import shutil
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # con «python -I» no se mira la carpeta del script
import catalogo  # noqa: E402  (las reglas de los productos, compartidas con anadir_lote.py y el panel)
from catalogo import apartados_de, campos_de, grupos_de, subcat_de  # noqa: E402
from urllib.parse import quote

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


def texto_parrafo(par):
    """Un párrafo de «cuerpo_editorial»: texto suelto o {"titulo", "texto"} (apartado con título)."""
    if isinstance(par, dict):
        return " ".join(x for x in (par.get("titulo"), par.get("texto")) if x)
    return par


def parrafo_html(par):
    # Sin emojis desde el 7/12/2026 (REGLAS-DEL-PROYECTO, «Tono»): si un dato viejo trae «emoji», no se pinta.
    if isinstance(par, dict):
        tit = par.get("titulo") or ""
        return (f'<h3 class="editorial-titulo">{e(tit)}</h3>' if tit else "") + f'<p>{e(par.get("texto", ""))}</p>'
    return f"<p>{e(par)}</p>"


def valor_campo(campo, valor):
    if valor is None or valor == "":
        return "—"
    if valor is False:  # confirmado que no lo tiene
        return "No tiene"
    if valor is True:  # dato sí/no (p. ej. «Vaciado automático»)
        return "Sí"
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
    revisar_seguridad_esquema(esquema)
    ids = set()
    for p in productos:
        if not catalogo.id_valido(p.get("id")):  # va en nombres de archivo: nada de «/», «\» ni «..»
            sys.exit(f"ERROR: id de producto no válido: {p.get('id')!r} (solo minúsculas, números y guiones)")
        if p["id"] in ids:
            sys.exit(f"ERROR: id repetido {p['id']}")
        ids.add(p["id"])
        if p["categoria"] not in cats:
            sys.exit(f"ERROR: {p['id']} tiene una categoria desconocida: {p['categoria']}")
        revisar_enlaces(p)
        url = p.get("affiliate_url") or ""
        if not url:
            avisar(f"{p['id']}: sin enlace de afiliado (el boton saldra desactivado)")
        elif "amzn.to/" not in url and tag and f"tag={tag}" not in url:
            avisar(f"{p['id']}: el enlace NO lleva la etiqueta {tag} -> no genera comision")
        # Campos tecnicos desconocidos
        conocidos = set(campos_de(cats[p["categoria"]], p))  # los de su apartado, si los tiene
        for k in (p.get("specs") or {}):
            if k not in conocidos:
                avisar(f"{p['id']}: dato tecnico '{k}' no esta en el esquema (muevelo a specs_extra)")
    # "oculto": true -> el producto se guarda pero no se publica (ni página, ni listas, ni sitemap)
    ocultos = [p["id"] for p in productos if p.get("oculto")]
    if ocultos:
        avisar(f"Productos ocultos (no se publican): {', '.join(ocultos)}")
    productos = [p for p in productos if not p.get("oculto")]
    return esquema, productos, cats


# Seguridad (6/12/2026, revisión de seguridad). Un texto mal copiado (de una investigación con IA o de un lote)
# no puede meter código en la web: los enlaces que no son https (o, los de compra, que no son de Amazon) no se
# publican, y los ids que van en nombres de archivo no pueden salirse de sitio/. Se avisa de cada uno.
NOMBRE_SEGURO = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


def revisar_seguridad_esquema(esquema):
    nombres = ([("categoría", c.get("id")) for c in esquema.get("categorias", [])]
               + [("apartado", s.get("id")) for c in esquema.get("categorias", []) for s in c.get("subcategorias", [])]
               + [("sección", s.get("id")) for s in esquema.get("secciones", [])]
               + [("guía", g.get("slug")) for g in esquema.get("guias", [])])
    for tipo, x in nombres:
        if not (isinstance(x, str) and NOMBRE_SEGURO.fullmatch(x)):
            sys.exit(f"ERROR: esquema.json: {tipo} con un id no válido: {x!r} (solo letras, números, - y _)")
    t = esquema.get("sitio", {}).get("temporada") or {}
    if t.get("enlace_amazon") and not catalogo.es_amazon(t["enlace_amazon"]):
        avisar(f"sitio.temporada.enlace_amazon: «{t['enlace_amazon']}» no es un enlace https de Amazon.es; no sale.")
        t["enlace_amazon"] = None


def revisar_enlaces(p):
    pid = p["id"]
    if p.get("affiliate_url") and not catalogo.es_amazon(p["affiliate_url"]):
        avisar(f"{pid}: el enlace de compra no es un enlace https de Amazon.es; no se publica.")
        p["affiliate_url"] = None
    if p.get("video_url") and not catalogo.es_https(p["video_url"]):
        avisar(f"{pid}: el enlace del vídeo no es https; no se publica.")
        p["video_url"] = None
    fuentes = [f for f in (p.get("fuentes") or []) if isinstance(f, dict)]
    buenas = [f for f in fuentes if catalogo.es_https(f.get("url"))]
    if len(buenas) < len(p.get("fuentes") or []):
        avisar(f"{pid}: {len(p['fuentes']) - len(buenas)} fuente(s) sin enlace https; no se publican.")
        p["fuentes"] = buenas
    vs = p.get("versiones") or []
    if any(not catalogo.asin_valido((v or {}).get("asin")) for v in vs):
        avisar(f"{pid}: alguna versión tiene un ASIN no válido; no salen las versiones.")
        p["versiones"] = []


SVG_PELIGROSO = re.compile(r"<script|\son[a-z]+\s*=|<foreignObject|javascript:|(?:href|src)\s*=\s*[\"']?\s*(?:https?:)?//", re.I)


def revisar_svg(f):
    """Un SVG puede llevar código. Si un logo o un dibujo de plantilla/ (bajado de internet, por ejemplo) trae
    <script>, «on…=», <foreignObject> o enlaces de fuera, la web no se genera: así no se publica sin mirarlo."""
    if f.suffix.lower() == ".svg" and SVG_PELIGROSO.search(f.read_text(encoding="utf-8", errors="replace")):
        sys.exit(f"ERROR: {f.name} lleva código o enlaces de fuera (SVG). Quítalo o límpialo antes de publicar.")


def json_en_script(dato):
    """JSON para meterlo dentro de <script>: «<» va como \\u003c (sigue siendo el mismo JSON), así ningún texto
    puede cerrar la etiqueta con «</script>» ni abrir un comentario «<!--»."""
    return json.dumps(dato, ensure_ascii=False).replace("<", "\\u003c")


def revisar_contradicciones(p, cat):
    """Avisa si un pro/contra habla de un dato que en la ficha está sin confirmar («—»)."""
    specs = p.get("specs") or {}
    textos = " ".join(p.get("pros", []) + p.get("contras", [])).lower()
    for g in grupos_de(cat, p):  # los de su apartado, si tiene propios (mejora 3, 5/12/2026)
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


MIN_DATOS_CLAVE = 2  # con menos datos clave confirmados (de los 4 de la tarjeta), el producto sale «Sin valorar»
SIN_VALORAR = "Sin valorar: faltan datos confirmados"


def faltan_datos(p, cat):
    """True si el producto no tiene datos suficientes para ponerle nota (regla de honestidad:
    sin datos no hay nota, ni ranking, ni guía, ni escaparate)."""
    specs = p.get("specs") or {}
    return sum(1 for k in claves_de(p, cat) if specs.get(k) is not None) < MIN_DATOS_CLAVE


def textos_de(p):
    """Los textos en los que el producto habla de sí mismo (no «No es para ti si…» ni los contras,
    que describen lo que NO es), para revisar sus afirmaciones."""
    for k in ("resumen", "destacado_editorial", "para_que", "ideal_para", "resenas_resumen"):
        if isinstance(p.get(k), str):
            yield p[k]
    yield from (x for x in (p.get("pros") or []) if isinstance(x, str))
    for par in p.get("cuerpo_editorial") or []:
        yield texto_parrafo(par) if not isinstance(par, str) else par


def afirma(p, patron):
    """True si algún texto del producto dice «la/el … más X» sin acotarlo a una marca o gama
    («el más barato de XGIMI», «de la gama RS») ni compararlo con otro («mucho más barato»)."""
    for t in textos_de(p):
        for m in re.finditer(r"\b(la|el|lo)( \w+){0,4} m[aá]s " + patron + r"\b", t, re.I):
            resto = t[m.end():]
            if re.match(r"\s+(de|del)\s+(la gama\b|[A-Z])", resto) or re.search(r"\bmucho m[aá]s", m.group(0), re.I):
                continue
            return True
    return False


def revisar_superlativos(productos, cats):
    """Avisa si un texto dice «la más ligera», «la más barata» o «la mejor calidad-precio» y otro
    producto publicado del mismo apartado lo desmiente con sus propios datos."""
    vis = [p for p in productos if not p.get("oculto")]
    for p in vis:
        cat = cats[p["categoria"]]
        s = subcat_de(p, cat)
        hermanos = [h for h in vis if h is not p and h["categoria"] == p["categoria"] and subcat_de(h, cat) is s]
        texto = " ".join(textos_de(p)).lower()
        peso = (p.get("specs") or {}).get("peso_g")
        if afirma(p, r"liger[oa]") and isinstance(peso, (int, float)):
            menos = [h for h in hermanos if isinstance((h.get("specs") or {}).get("peso_g"), (int, float)) and h["specs"]["peso_g"] < peso]
            if menos:
                avisar(f'{p["id"]}: el texto dice «la más ligera», pero {menos[0]["id"]} pesa {menos[0]["specs"]["peso_g"]} g (este, {peso} g).')
        cp = p["_punt"].get("calidad_precio")
        if re.search(r"\b(la|el) (que )?mejor relaci[oó]n calidad[- ]precio", texto) and cp is not None:
            mejor = [h for h in hermanos if (h["_punt"].get("calidad_precio") or -1) > cp]
            if mejor:
                avisar(f'{p["id"]}: el texto dice «la mejor calidad-precio», pero {mejor[0]["id"]} tiene más nota en calidad-precio.')
        precio = p.get("precio")
        if afirma(p, r"barat[oa]") and isinstance(precio, (int, float)):
            menos = [h for h in hermanos if isinstance(h.get("precio"), (int, float)) and h["precio"] < precio]
            if menos:
                avisar(f'{p["id"]}: el texto dice «la más barata», pero {menos[0]["id"]} cuesta {euros(menos[0]["precio"])} (este, {euros(precio)}).')


# --------------------------------------------------------------------------- #
# Apartados y gamas. Una categoría puede tener "subcategorias" en esquema.json:
#   {"id": "robots", "nombre": "Robots aspiradores", "intro": "...", "gamas": [250, 500]}
# "gamas" son los cortes de precio: menos de 250 € = Económico, de 250 a 500 € =
# Gama media, 500 € o más = Gama alta. Cada producto dice su "subcategoria".
# --------------------------------------------------------------------------- #
GAMAS = [("alta", "Gama alta"), ("media", "Gama media"), ("economica", "Económico")]
NOMBRE_GAMA = dict(GAMAS)
RENTA_MIN = 8  # «Barato que renta»: el mejor económico de cada apartado, si su calidad-precio llega a 8


# apartados_de() y subcat_de() están en catalogo.py (mejora 3, 5/12/2026).


# --------------------------------------------------------------------------- #
# Secciones: las categorías del menú (5/12/2026, 12; plan en 03-guia/plan-categorias-2026-12-05.md).
# Cada sección lista sus subcategorías (esquema.json > secciones[].apartados), en orden:
#   "moviles" o {"ap": "moviles", "nombre": "…"}  -> un apartado de verdad (con sus datos y filtros);
#   {"id", "nombre", "proximamente": true}         -> vacía, con «Próximamente»;
#   {"id", "nombre", "zona": [ids de producto]}    -> productos elegidos a mano (siguen en su apartado);
#   {"id", "nombre", "por": {"apartado", "dato"}}  -> los de un apartado, en bloques por un dato o por marca;
#   {"enlace": "id"}                               -> la misma subcategoría de otra sección;
#   {"grupo": "Hogar inteligente"}                 -> un título dentro del menú.
# Las categorías de datos (esquema.json > categorias) siguen con sus datos técnicos y criterios.
# --------------------------------------------------------------------------- #
SECCIONES = []
SECCION_DE = {}   # id de apartado de verdad -> sección
SECCION_CAT = {}  # id de categoría de datos -> sección de su primer apartado (guías, direcciones viejas)
APARTADO = {}     # id de apartado de verdad -> (apartado, categoría)
EXTRAS = {}       # id de zona, «por X» o «Próximamente» -> (entrada, sección)


def preparar_secciones(esquema, cats):
    for d in (SECCION_DE, SECCION_CAT, APARTADO, EXTRAS):
        d.clear()
    SECCIONES.clear()
    for c in cats.values():
        for a in apartados_de(c):
            APARTADO[a["id"]] = (a, c)
    for s in esquema.get("secciones") or []:
        s["_entradas"] = []
        for x in s.get("apartados") or []:
            x = {"ap": x} if isinstance(x, str) else x
            if "ap" in x:
                if x["ap"] not in APARTADO:
                    sys.exit(f"ERROR: la sección {s['id']} nombra un apartado que no existe: {x['ap']}")
                if x["ap"] in SECCION_DE:
                    sys.exit(f"ERROR: el apartado {x['ap']} está en dos secciones")
                SECCION_DE[x["ap"]] = s
            elif "id" in x:
                if x["id"] in APARTADO or x["id"] in EXTRAS:
                    sys.exit(f"ERROR: la subcategoría {x['id']} está repetida")
                EXTRAS[x["id"]] = (x, s)
            elif "enlace" not in x and "grupo" not in x:
                sys.exit(f"ERROR: entrada sin id en la sección {s['id']}: {x}")
            s["_entradas"].append(x)
        SECCIONES.append(s)
    sueltos = [a for a in APARTADO if a not in SECCION_DE]
    if sueltos:  # que ningún producto se quede fuera del menú sin avisar
        sys.exit(f"ERROR: apartados que no están en ninguna sección de esquema.json: {', '.join(sueltos)}")
    for s in SECCIONES:
        for x in s["_entradas"]:
            if "enlace" in x and x["enlace"] not in APARTADO and x["enlace"] not in EXTRAS:
                sys.exit(f"ERROR: la sección {s['id']} enlaza a una subcategoría que no existe: {x['enlace']}")
            if "por" in x and x["por"].get("apartado") not in APARTADO:
                sys.exit(f"ERROR: «{x['nombre']}» agrupa un apartado que no existe: {x['por'].get('apartado')}")
    for c in cats.values():
        SECCION_CAT[c["id"]] = SECCION_DE[apartados_de(c)[0]["id"]]


def seccion_de(p):
    """La sección (categoría del menú) de un producto: la de su apartado, si es un apartado de su categoría. Si no
    (apartado borrado, renombrado o mal escrito, o el grupo «Otros de …»), la del primer apartado de su categoría.
    Es la regla de catalogo.seccion_de(), la del panel; test_catalogo.py comprueba que dan lo mismo."""
    ap = p.get("_ap") or p.get("subcategoria")
    if ap in APARTADO and APARTADO[ap][1]["id"] == p["categoria"] and ap in SECCION_DE:
        return SECCION_DE[ap]
    return SECCION_CAT[p["categoria"]]


def ap_de(p, cat):
    """El apartado de un producto para agruparlo (p["_ap"]): el suyo; si no tiene (o ya no existe en el esquema),
    «<categoría>-otros», el mismo id que el grupo «Otros de …» de apartados_con_productos(). Antes era el id de la
    categoría, que puede ser también el de un apartado de otra (la categoría «camaras» y el apartado «camaras» de
    Hogar): el producto se contaba en Hogar y no salía en ningún listado (2.ª revisión del 5/12/2026)."""
    s = subcat_de(p, cat)
    return s["id"] if s else f"{cat['id']}-otros"


def entradas_ap(sec):
    """[(apartado, categoría)] de verdad de una sección, en su orden."""
    return [APARTADO[x["ap"]] for x in sec["_entradas"] if "ap" in x]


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


# Gama que se ve en la web (10/12/2026). El propietario: «pon gama alta , gama media , gama baja» y
# «gama alta mas de 200 , gama media 50 200 y gama baja 50». Sale del precio guardado en productos.json;
# la web solo pone las palabras, nunca las cifras. Va aparte de gama_de() (la de antes, por apartados).
GAMA_WEB = {"baja": ("Gama baja", 1), "media": ("Gama media", 2), "alta": ("Gama alta", 3)}  # nombre y barritas


def gama_web(p):
    """'baja' (menos de 50 €), 'media' (de 50 a 200 €), 'alta' (más de 200 €) o None si no hay precio.
    main() la guarda en «_gama_web» antes de quitar los precios apagados."""
    if "_gama_web" in p:
        return p["_gama_web"]
    precio = p.get("precio")
    if not precio:
        return None
    return "baja" if precio < 50 else "media" if precio <= 200 else "alta"


def chapa_gama(p):
    """Etiqueta de la tarjeta: tres barritas (1, 2 o 3 encendidas) y «Gama …». Opción B del dibujo
    .superpowers/brainstorm/gama-2026-12-10/dibujo.html; el propietario: «me gusta la b»."""
    g = gama_web(p)
    if not g:
        return ""
    nombre, n = GAMA_WEB[g]
    barras = "".join(f'<i{" class=on" if i < n else ""}></i>' for i in range(3))
    return f'<span class="chapa chapa-gama" data-gama="{g}"><span class="gama-barras" aria-hidden="true">{barras}</span>{nombre}</span>'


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
    origenes = catalogo.fotos(FOTOS, p["id"])  # <id>-N y luego la carpeta fotos/<id>/ (el mismo orden que el panel)
    rutas = []
    for i, f in enumerate(origenes, 1):
        out = destino / f"{p['id']}-{i}.webp"
        try:
            from PIL import Image  # opcional
            # Solo los formatos de las fotos de productos (MPO es el JPG de varias imágenes de algunos móviles):
            # sin «formats», Pillow prueba todos los que conoce, se llame como se llame el archivo.
            # Image.init() carga los lectores antes de elegir: si no, Pillow 12 da KeyError con un nombre que aún no
            # conoce (comprobado el 7/12/2026); y solo se piden los que existen en esta versión.
            Image.init()
            with Image.open(f, formats=[x for x in ("JPEG", "MPO", "PNG", "WEBP", "AVIF") if x in Image.OPEN]) as im:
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
    nombre = p["nombre"]
    if len(nombre) > 34:
        nombre = nombre[:33] + "…"
    nombre = e(nombre)  # se corta antes de escapar: así nunca queda un «&amp;» partido que rompa el SVG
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
              'stroke-linejoin="round"/>'
              # Gorro de Navidad: solo se ve con <body class="navidad"> (styles.css)
              '<g class="gorro" transform="rotate(22 25 3)"><path d="M16.5 3Q23-11 35-6.5 30.5-3.5 32.5 3z" fill="#b3261e"/>'
              '<rect x="15" y="1.5" width="19" height="5.5" rx="2.75" fill="#fff" stroke="#d2d2d7" stroke-width=".8"/>'
              '<circle cx="35.5" cy="-6.5" r="2.8" fill="#fff" stroke="#d2d2d7" stroke-width=".8"/></g></svg>')

# Logo de la marca (la nutria) para la cabecera y el pie. Original: 02-identidad/nutria/ (aprobado por el propietario: «Sí, ponla», 9/12)
LOGO_MARCA = f'<img class="logo-img" src="assets/logo-nutria.png?v={VER}" alt="" width="118" height="128">'

# Flecha de «se abre en otra web» (dibujada, no un signo de texto)
ICONO_EXT = ('<svg class="icono-ext" viewBox="0 0 12 12" aria-hidden="true" fill="none" stroke="currentColor" '
             'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 2.5h5.5V8M9.5 2.5 2.5 9.5"/></svg>')


# --------------------------------------------------------------------------- #
# Iconos propios (dibujados a mano, trazo fino de 24 × 24). Se meten una vez en
# cada página como «sprite» y se usan con <svg><use href="#i-nombre"/></svg>.
# --------------------------------------------------------------------------- #
ICONOS = {
    "camara": '<rect x="3" y="6.5" width="18" height="13" rx="3"/><circle cx="12" cy="13" r="3.6"/><path d="M8.5 6.5 10 4h4l1.5 2.5"/>',
    "foto": '<rect x="3" y="5" width="18" height="14" rx="2.5"/><circle cx="9" cy="10" r="1.6"/><path d="m4 17.5 5-5 4 4 3-3 4 4"/>',
    "video": '<rect x="3" y="6" width="12.5" height="12" rx="2.5"/><path d="m15.5 10.2 5.5-3.2v10l-5.5-3.2z"/>',
    "velocidad": '<path d="M4 17a8 8 0 1 1 16 0"/><path d="m12 17 4.2-5"/><path d="M6.5 13.2 8 14M12 9v1.6M17.5 13.2 16 14"/>',
    "color": '<path d="M12 3.5s6 6.3 6 10.6a6 6 0 0 1-12 0C6 9.8 12 3.5 12 3.5z"/><path d="M12 20.1V8"/>',
    "estabilidad": '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h5M15.5 12h5"/><circle cx="12" cy="12" r="2.2"/>',
    "agua": '<path d="M12 3s5.5 6 5.5 10a5.5 5.5 0 0 1-11 0C6.5 9 12 3 12 3z"/><path d="M9.3 13.5a2.8 2.8 0 0 0 2.7 2.8"/>',
    "bateria": '<rect x="3" y="7" width="16" height="10" rx="2.5"/><path d="M21 10.5v3M6.5 10.5v3M9.5 10.5v3M12.5 10.5v3"/>',
    "rayo": '<path d="M13.5 3 5.5 13.5h6L10.5 21l8-10.5h-6z"/>',
    "reloj": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    "peso": '<path d="M9 8.5a3 3 0 1 1 6 0"/><path d="M6.6 8.5h10.8l2.1 11.5H4.5z"/>',
    "pantalla": '<rect x="3" y="4" width="18" height="12.5" rx="2"/><path d="M9 20.5h6M12 16.5v4"/>',
    "memoria": '<path d="M7.5 3H15l4 4v13.5a.5.5 0 0 1-.5.5h-11a.5.5 0 0 1-.5-.5V3.5z"/><path d="M10.5 6v3M13.5 6v3M10 15h4"/>',
    "grabar": '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="3.4" fill="currentColor" stroke="none"/>',
    "wifi": '<path d="M3 9.6a13 13 0 0 1 18 0M6.4 13a8 8 0 0 1 11.2 0M9.8 16.4a3.2 3.2 0 0 1 4.4 0"/><circle cx="12" cy="19.4" r=".9" fill="currentColor" stroke="none"/>',
    "cable": '<path d="M9 3v4M15 3v4"/><path d="M7 7h10v3.5a5 5 0 0 1-10 0z"/><path d="M12 15.5V21"/>',
    "multi": '<rect x="3" y="4" width="7" height="11" rx="1.6"/><rect x="14" y="9" width="7" height="11" rx="1.6"/><path d="M10 9.5h2.5a1.5 1.5 0 0 1 1.5 1.5v1"/>',
    "antena": '<path d="M12 12v9"/><circle cx="12" cy="10" r="2"/><path d="M7.8 5.8a6 6 0 0 0 0 8.4M16.2 5.8a6 6 0 0 1 0 8.4M5 3a10 10 0 0 0 0 14M19 3a10 10 0 0 1 0 14"/>',
    "gps": '<path d="M12 21s-7-6.4-7-11.8a7 7 0 0 1 14 0C19 14.6 12 21 12 21z"/><circle cx="12" cy="9.2" r="2.5"/>',
    "tipo": '<path d="M3.5 11.6V4.5a1 1 0 0 1 1-1h7.1l9 9a1 1 0 0 1 0 1.4l-7.1 7.1a1 1 0 0 1-1.4 0z"/><circle cx="8" cy="8" r="1.4"/>',
    "estrella": '<path d="m12 3.6 2.5 5.2 5.7.8-4.1 4 1 5.7-5.1-2.7-5.1 2.7 1-5.7-4.1-4 5.7-.8z"/>',
    "apps": '<rect x="4" y="4" width="6.5" height="6.5" rx="1.6"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.6"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.6"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.6"/>',
    "chip": '<rect x="5.5" y="5.5" width="13" height="13" rx="2"/><rect x="9.3" y="9.3" width="5.4" height="5.4" rx=".8"/><path d="M9.5 2.5v3M14.5 2.5v3M9.5 18.5v3M14.5 18.5v3M2.5 9.5h3M2.5 14.5h3M18.5 9.5h3M18.5 14.5h3"/>',
    "movil": '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M10.8 18.5h2.4"/>',
    "voz": '<path d="M4 5.5a1.5 1.5 0 0 1 1.5-1.5h13A1.5 1.5 0 0 1 20 5.5v9a1.5 1.5 0 0 1-1.5 1.5H10l-5 4.2V16h0a1 1 0 0 1-1-1z"/><path d="M8.5 9v2M12 7.5v5M15.5 9v2"/>',
    "hub": '<circle cx="12" cy="12" r="2.6"/><circle cx="5" cy="5.5" r="1.9"/><circle cx="19" cy="5.5" r="1.9"/><circle cx="12" cy="20.3" r="1.9"/><path d="m6.4 6.9 3.7 3.4M17.6 6.9l-3.7 3.4M12 14.6v3.8"/>',
    "calendario": '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4M8.5 14.5h3"/>',
    "carpeta": '<path d="M3 7.5A2 2 0 0 1 5 5.5h4l2 2.2h8a2 2 0 0 1 2 2v8.3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "escudo": '<path d="M12 3.2 19 6v5.6c0 4.4-3 7.9-7 9.3-4-1.4-7-4.9-7-9.3V6z"/><path d="m9 12 2.1 2.1L15.2 10"/>',
    "documento": '<path d="M6.5 3h8.5l3.5 3.5v14a.5.5 0 0 1-.5.5H6.5a.5.5 0 0 1-.5-.5v-17A.5.5 0 0 1 6.5 3z"/><path d="M9 11.5h6.5M9 15.5h4.5"/>',
    "gafas": '<circle cx="6.5" cy="14.5" r="3.5"/><circle cx="17.5" cy="14.5" r="3.5"/><path d="M10 14.5c1.2-1 2.8-1 4 0M3.2 13.5 5 7.5M20.8 13.5 19 7.5"/>',
    "altavoz": '<path d="M4 9.5h3.5L12 6v12l-4.5-3.5H4z"/><path d="M15.5 9.2a4 4 0 0 1 0 5.6M18.2 6.5a7.8 7.8 0 0 1 0 11"/>',
    "auriculares": '<path d="M4 15.5V12a8 8 0 0 1 16 0v3.5"/><rect x="3" y="14" width="4.2" height="6.5" rx="1.6"/><rect x="16.8" y="14" width="4.2" height="6.5" rx="1.6"/>',
    "onda": '<path d="M3 12h1.5M7 8.5v7M10.5 5v14M14 9v6M17.5 7v10M21 12h-.5"/>',
    "lapiz": '<path d="M4 20l1.1-4.3L16.2 4.6a1.4 1.4 0 0 1 2 0l1.2 1.2a1.4 1.4 0 0 1 0 2L8.3 18.9z"/><path d="m14.5 6.3 3.2 3.2"/>',
    "salud": '<path d="M12 20s-8-4.6-8-10.4A4.4 4.4 0 0 1 12 7a4.4 4.4 0 0 1 8 2.6C20 15.4 12 20 12 20z"/><path d="M7 12h2.8l1.4-2.4 2 4 1.4-1.6H17"/>',
    "barras": '<path d="M3 20.5h18M6 20.5v-7M10 20.5V7M14 20.5v-10M18 20.5V4"/>',
    "electrodos": '<rect x="3.5" y="3.5" width="17" height="17" rx="4"/><path d="M8.5 7.5v4M15.5 7.5v4M8.5 14v2.5M15.5 14v2.5"/>',
    "personas": '<circle cx="9" cy="8" r="3"/><path d="M3.5 19.5a5.5 5.5 0 0 1 11 0"/><circle cx="17" cy="9" r="2.3"/><path d="M16 14.2a4.5 4.5 0 0 1 5 4.6"/>',
    "bascula": '<rect x="3.5" y="3.5" width="17" height="17" rx="4"/><path d="M8 10a4 4 0 0 1 8 0"/><path d="m12 10 1.6-2"/>',
    "resolucion": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 12V9h3M17 12v3h-3"/>',
    "sol": '<circle cx="12" cy="12" r="3.8"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/>',
    "hdr": '<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5v17"/><path d="M12 7h5.6M12 10.5h8.2M12 14h8M12 17.5h5"/>',
    "info": '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5"/><circle cx="12" cy="8" r=".9" fill="currentColor" stroke="none"/>',
    # Iconos de la interfaz (filtros)
    "filtros": '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
    "euro": '<circle cx="12" cy="12" r="8.5"/><path d="M15.4 8.6a4.2 4.2 0 1 0 0 6.8M7.3 11h6.2M7.3 13.4h5"/>',
    "ordenar": '<path d="M7 4v16M3.5 16.5 7 20l3.5-3.5M17 20V4M13.5 7.5 17 4l3.5 3.5"/>',
    "gama": '<path d="M5 20v-5M10 20v-9M15 20V7M20 20V4"/>',
    "cerrar": '<path d="M6 6l12 12M18 6 6 18"/>',
    "lupa": '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
    "abajo": '<path d="M6 9.5l6 6 6-6"/>',
    "enlace": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1.2 1.2"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1.2-1.2"/>',
    "vs": '<rect x="3" y="5" width="7" height="14" rx="1.6"/><rect x="14" y="5" width="7" height="14" rx="1.6"/><path d="M12 8v8"/>',
}


def sprite_html():
    """Todos los iconos en un <svg> oculto, al principio de cada página."""
    simbolos = "".join(f'<symbol id="i-{n}" viewBox="0 0 24 24">{d}</symbol>' for n, d in ICONOS.items())
    return (f'<svg class="sprite" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{simbolos}</svg>')


def icono(nombre, clase="ico"):
    if nombre not in ICONOS:
        nombre = "info"
    return f'<svg class="{clase}" aria-hidden="true" focusable="false"><use href="#i-{nombre}"/></svg>'


# Temas de la ficha técnica: cada dato del esquema cae en uno, según su id.
TEMAS = [
    ("basico", "Lo básico", "tipo"),
    ("imagen", "Imagen y pantalla", "pantalla"),
    ("sonido", "Sonido", "altavoz"),
    ("energia", "Batería y carga", "bateria"),
    ("conexion", "Conexiones", "wifi"),
    ("inteligente", "Asistentes y funciones", "voz"),
    ("salud", "Salud y medidas", "salud"),
    ("resistencia", "Estabilidad y resistencia", "escudo"),
    ("memoria", "Memoria y grabación", "memoria"),
    ("diseno", "Peso y diseño", "peso"),
    ("otros", "Más datos", "info"),
]
NOMBRE_TEMA = {t: (n, i) for t, n, i in TEMAS}

# id del dato -> (icono, tema). Un dato nuevo sin entrada sale en «Más datos» con el icono de información.
CAMPOS_INFO = {
    "tipo": ("tipo", "basico"), "destacado": ("estrella", "basico"), "sistema": ("apps", "basico"),
    "procesador": ("chip", "basico"), "compatibilidad": ("movil", "basico"), "apps": ("movil", "basico"),
    "lapiz": ("lapiz", "basico"),
    "sensor": ("camara", "imagen"), "foto_mp": ("foto", "imagen"), "video_max": ("video", "imagen"),
    "video_4k_fps_max": ("velocidad", "imagen"), "color_log": ("color", "imagen"), "pantalla": ("pantalla", "imagen"),
    "camara_mp": ("camara", "imagen"), "camara": ("camara", "imagen"), "resolucion": ("resolucion", "imagen"),
    "brillo": ("sol", "imagen"), "hdr": ("hdr", "imagen"),
    "audio": ("altavoz", "sonido"), "sonido": ("altavoz", "sonido"), "cancelacion": ("auriculares", "sonido"),
    "codecs": ("onda", "sonido"),
    "bateria_min": ("bateria", "energia"), "bateria_h": ("bateria", "energia"), "bateria_dias": ("bateria", "energia"),
    "autonomia": ("bateria", "energia"), "capacidad_mah": ("bateria", "energia"), "potencia_w": ("rayo", "energia"),
    "alimentacion": ("bateria", "energia"), "tiempo_vuelo_min": ("reloj", "energia"),
    "conexiones": ("cable", "conexion"), "conexion": ("wifi", "conexion"), "protocolo": ("wifi", "conexion"),
    "multipunto": ("multi", "conexion"), "alcance_km": ("antena", "conexion"), "alcance_m": ("antena", "conexion"),
    "gps": ("gps", "conexion"),
    "asistente": ("voz", "inteligente"), "asistentes": ("voz", "inteligente"), "necesita_hub": ("hub", "inteligente"),
    "suscripcion": ("calendario", "inteligente"),
    "salud": ("salud", "salud"), "medidas": ("barras", "salud"), "num_medidas": ("barras", "salud"),
    "electrodos": ("electrodos", "salud"), "usuarios": ("personas", "salud"), "peso_max_kg": ("bascula", "salud"),
    "estabilizacion": ("estabilidad", "resistencia"), "sumergible_m": ("agua", "resistencia"),
    "resistencia": ("agua", "resistencia"), "obstaculos": ("escudo", "resistencia"),
    "almacenamiento": ("memoria", "memoria"), "almacenamiento_gb": ("memoria", "memoria"),
    "grabacion_interna": ("grabar", "memoria"), "guardado_local": ("carpeta", "memoria"),
    "peso_g": ("peso", "diseno"), "graduables": ("gafas", "diseno"), "clase_ue": ("documento", "diseno"),
    # Móviles y gaming (4/12/2026)
    "pulgadas": ("pantalla", "imagen"), "camaras": ("camara", "imagen"), "panel": ("pantalla", "imagen"),
    "frecuencia_hz": ("velocidad", "imagen"), "tiempo_respuesta_ms": ("reloj", "imagen"), "sincronizacion": ("multi", "imagen"),
    "ram_gb": ("chip", "memoria"), "lector_discos": ("grabar", "memoria"), "grafica": ("chip", "basico"),
    "actualizaciones": ("calendario", "basico"), "joysticks": ("estabilidad", "basico"), "extras": ("estrella", "basico"),
    "dpi": ("velocidad", "basico"), "interruptores": ("tipo", "basico"),
    "bateria_mah": ("bateria", "energia"), "cinco_g": ("antena", "conexion"),
    "iluminacion": ("sol", "diseno"), "material": ("tipo", "diseno"), "carga_max_kg": ("peso", "diseno"),
    "altura_usuario": ("personas", "diseno"), "reclinable": ("tipo", "diseno"), "reposabrazos": ("tipo", "diseno"),
    "soporte_lumbar": ("salud", "diseno"), "juegos": ("velocidad", "imagen"),
    # Robots aspiradores y barras de sonido: datos propios del apartado (4/12/2026)
    "succion_pa": ("velocidad", "basico"), "vaciado_auto": ("hub", "basico"), "lavado_mopas": ("agua", "basico"),
    "secado_mopas": ("sol", "basico"), "altura_cm": ("barras", "diseno"), "autonomia_min": ("bateria", "energia"),
    "canales": ("altavoz", "sonido"), "dolby_atmos": ("onda", "sonido"), "subwoofer": ("altavoz", "sonido"),
    "potencia_audio_w": ("rayo", "sonido"), "hdmi_earc": ("cable", "conexion"),
}

# Nombre corto de un dato en las tarjetas (si el del esquema es largo o es una pregunta).
ETIQUETA_CORTA = {
    "video_4k_fps_max": "4K, fps máx.", "graduables": "Gafas graduadas", "sumergible_m": "Sumergible",
    "pantalla": "Pantalla", "bateria_min": "Autonomía", "tiempo_vuelo_min": "Vuelo", "alcance_km": "Alcance",
    "alcance_m": "Alcance", "color_log": "Perfil de color", "capacidad_mah": "Capacidad", "potencia_w": "Carga",
    "necesita_hub": "Centralita", "asistentes": "Asistentes", "num_medidas": "Medidas", "peso_max_kg": "Peso máx.",
    "almacenamiento_gb": "Memoria", "grabacion_interna": "Graba dentro", "guardado_local": "Guardado",
    "resistencia": "Agua", "camara_mp": "Cámara", "cancelacion": "Cancelación",
    "bateria_mah": "Batería", "ram_gb": "RAM", "frecuencia_hz": "Frecuencia", "tiempo_respuesta_ms": "Respuesta",
    "carga_max_kg": "Peso máx.", "soporte_lumbar": "Lumbar", "cinco_g": "5G", "lector_discos": "Discos", "pulgadas": "Tamaño",
    "compatibilidad": "Para", "grafica": "Gráfica",
    "succion_pa": "Succión", "vaciado_auto": "Vaciado", "lavado_mopas": "Lava mopas", "secado_mopas": "Seca mopas",
    "altura_cm": "Altura", "autonomia_min": "Autonomía", "dolby_atmos": "Atmos", "potencia_audio_w": "Potencia",
    "hdmi_earc": "eARC",
}

# Datos clave de la tarjeta (3 o 4), por apartado; si no hay, por categoría; si no, los 4 primeros datos.
# Una categoría puede cambiarlos en esquema.json con "datos_clave": ["campo1", "campo2", ...] (también en un apartado).
DATOS_CLAVE = {
    "accion": ["video_max", "sumergible_m", "bateria_min", "peso_g"],
    "vlog": ["sensor", "video_max", "pantalla", "peso_g"],
    "webcams": ["video_max", "foto_mp", "conexiones", "peso_g"],
    "gafas": ["tipo", "pantalla", "bateria_h", "peso_g"],
    "gafas-camara": ["camara_mp", "asistente", "bateria_h", "peso_g"],
    "diadema": ["cancelacion", "bateria_h", "codecs", "peso_g"],
    "boton": ["cancelacion", "bateria_h", "resistencia", "multipunto"],
    "audio": ["tipo", "bateria_h", "resistencia", "peso_g"],
    "gaming": ["tipo", "bateria_h", "multipunto", "peso_g"],
    "tabletas": ["pantalla", "procesador", "almacenamiento_gb", "peso_g"],
    "lectores": ["pantalla", "almacenamiento_gb", "autonomia", "peso_g"],
    "teclados": ["tipo", "conexion", "autonomia", "peso_g"],
    "energia": ["capacidad_mah", "potencia_w", "conexion", "peso_g"],
    "monitores": ["pantalla", "conexion", "tipo", "peso_g"],
    "hogar": ["tipo", "protocolo", "asistentes", "necesita_hub"],
    "robots": ["succion_pa", "vaciado_auto", "lavado_mopas", "altura_cm"],
    "barras": ["canales", "dolby_atmos", "subwoofer", "potencia_audio_w"],
    "camaras": ["video_max", "sumergible_m", "bateria_min", "peso_g"],
    "drones": ["camara", "video_max", "tiempo_vuelo_min", "peso_g"],
    "relojes": ["pantalla", "bateria_dias", "gps", "resistencia"],
    "anillos": ["bateria_dias", "salud", "resistencia", "peso_g"],
    "basculas": ["num_medidas", "conexion", "usuarios", "peso_max_kg"],
    "microfonos": ["tipo", "alcance_m", "bateria_h", "grabacion_interna"],
    "creadores": ["tipo", "destacado", "bateria_h", "peso_g"],
    "proyectores": ["resolucion", "brillo", "hdr", "peso_g"],
    "streaming": ["resolucion", "hdr", "sistema", "conexiones"],
    "cine": ["tipo", "sonido", "conexiones", "peso_g"],
}
# Apartados de «hogar» con el mismo id que una categoría: la cámara de vigilancia no es una cámara de vídeo.
DATOS_CLAVE_HOGAR_CAMARAS = ["tipo", "guardado_local", "suscripcion", "protocolo"]


# grupos_de() y campos_de() están en catalogo.py (mejora 3, 5/12/2026).


def claves_de(p, cat):
    """Ids de los datos clave para la tarjeta de este producto."""
    s = subcat_de(p, cat)
    campos = campos_de(cat, p)
    lista = (s or {}).get("datos_clave") or cat.get("datos_clave")
    if not lista:
        if cat["id"] == "hogar" and s and s["id"] == "camaras":
            lista = DATOS_CLAVE_HOGAR_CAMARAS
        else:
            lista = DATOS_CLAVE.get(s["id"] if s else "") or DATOS_CLAVE.get(cat["id"])
    lista = [x for x in (lista or []) if x in campos] or list(campos)[:4]
    return lista[:4]


def valor_corto(texto, largo=20):
    """Acorta un texto para la tarjeta, cortando por la primera pausa natural; el texto entero va en el «title»."""
    if texto == "—" or len(texto) <= largo:
        return texto
    pausas = [i for i in (texto.find(sep) for sep in ("; ", " (", ", ", " y ", " + ")) if 2 < i <= largo]
    if pausas:
        return texto[:min(pausas)].rstrip(" ,;") + "…"
    i = texto.rfind(" ", 0, largo)
    return (texto[:i] if i > 8 else texto[:largo]).rstrip(" ,;") + "…"


def datos_clave(p, cat):
    """[(icono, etiqueta corta, valor corto, valor entero)] para la tarjeta. Sin dato: «—»."""
    campos = campos_de(cat, p)
    specs = p.get("specs") or {}
    out = []
    for cid in claves_de(p, cat):
        c = campos[cid]
        entero = valor_campo(c, specs.get(cid))
        etq = ETIQUETA_CORTA.get(cid) or c["etiqueta"].strip("¿?")
        out.append((CAMPOS_INFO.get(cid, ("info",))[0], etq, valor_corto(entero), entero, c["etiqueta"].strip("¿?")))
    return out


def datos_clave_html(p, cat):
    filas = "".join(
        f'<li title="{e(largo)}: {e(entero)}">{icono(ic)}<span><b{" class=sin-dato" if entero == "—" else ""}>{e(corto)}</b>'
        f'<small>{e(etq)}</small></span></li>'
        for ic, etq, corto, entero, largo in datos_clave(p, cat))
    return f'<ul class="tarjeta-datos">{filas}</ul>'


NOINDEX ='<meta name="robots" content="noindex">\n'

# --------------------------------------------------------------------------- #
# Rebajas y temporada (Navidad)
# --------------------------------------------------------------------------- #
HOY = _dt.date.today()
DIAS_OFERTA = catalogo.DIAS_OFERTA  # para los textos («7 días»); el plazo se cambia en tools/catalogo.py, no aquí
TEMPORADA = None   # la pone main() si hoy cae entre sitio.temporada.desde y .hasta
PRECIOS = True     # la pone main(): sitio.mostrar_precios. false = la web no enseña precios (propietario, 4/12/2026: hasta tener la API de Amazon)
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
ICONO_ACEBO = ('<svg class="icono-temporada" viewBox="0 0 24 24" aria-hidden="true">'
               '<path d="M12 13C9 9 4 10 2.5 7.5c2.5-.2 3-2.2 2.2-4 2.6 1.2 5.6 2.4 7.3 9.5zM12 13c3-4 8-3 9.5-5.5-2.5-.2-3-2.2-2.2-4-2.6 1.2-5.6 2.4-7.3 9.5z" '
               'fill="#1a7f37"/><circle cx="10" cy="16" r="2.6" fill="#b3261e"/><circle cx="14.4" cy="16.6" r="2.6" fill="#b3261e"/>'
               '<circle cx="12.2" cy="19.8" r="2.6" fill="#b3261e"/></svg>')


# El botón de la franja de temporada ya no lleva un logo de Amazon dibujado: Amazon no deja imitar su logo.
# Lleva el texto «Ver regalos en Amazon» (opción A del propietario, 8/12/2026; dibujo en
# .superpowers/brainstorm/logo-navidad-2026-12-08/dibujo.html).


def luces_html(n=56, clase="luces"):
    """Tira de bombillas de colores (los colores y el parpadeo, en styles.css). En la franja de temporada,
    «luces luces-mini» cuelga encima de la palabra «Navidad»."""
    return f'<span class="{clase}" aria-hidden="true">{"<i></i>" * n}</span>'


def consejo_amigo(clave):
    """Un «consejo de amigo» de sitio.temporada.consejos, siempre el mismo para cada página."""
    consejos = (TEMPORADA or {}).get("consejos") or []
    if not consejos:
        return ""
    txt = consejos[sum(map(ord, clave)) % len(consejos)]
    return f'<p class="consejo-amigo" data-temporada>{ICONO_ACEBO}<span><b>Consejo de amigo:</b> {e(txt)}</span></p>'


MOSTRAR_CHAPA_REGALO = False  # 10/12/2026, el propietario: «quitar de mientras lo de idea de regalo». True la devuelve.
MOSTRAR_REDES = False  # «Visto en TikTok y Reels» de la portada. 10/12/2026, el propietario: «no podemos subir ahora
#   el apartado de los videos de tiktok y reels, luego si». True la enciende (y salen los marcados con "destacado_redes").


def chapa_regalo(p):
    if not (MOSTRAR_CHAPA_REGALO and TEMPORADA and p.get("_regalo")):
        return ""
    return f'<span class="chapa chapa-regalo" data-temporada>{ICONO_REGALO}{e(TEMPORADA.get("regalo") or "Idea de regalo")}</span>'


def marcar_regalo(productos, cats):
    """En temporada, «Idea de regalo» para el producto con mejor nota de cada apartado (con precio confirmado)."""
    if not TEMPORADA:
        return
    for c in cats.values():
        for s in apartados_de(c):
            cand = [p for p in productos if p["categoria"] == c["id"] and subcat_de(p, c) is s
                    and p.get("precio") and media(p["_punt"]) is not None]
            if cand:
                max(cand, key=lambda p: (media(p["_punt"]), p["_punt"].get("calidad_precio") or 0, -p["precio"]))["_regalo"] = True


def en_oferta(p):
    """Rebaja visible: precio de antes mayor que el de hoy y, si tiene «oferta_hasta», hasta ese día
    (incluido); si no, precio revisado hace 7 días o menos."""
    return catalogo.en_oferta(p, HOY)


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


def imagen_compartir(sitio):
    """assets/compartir.png (1200x630): la imagen que sale al compartir un enlace en WhatsApp, TikTok,
    Instagram, YouTube o X. Se dibuja con la letra Geist de la web; sin fotos de nadie."""
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(im)
    def letra(tam, peso):
        fnt = ImageFont.truetype(str(PLANTILLA / "geist-latin.woff2"), tam)
        try:
            fnt.set_variation_by_axes([peso])
        except Exception:
            pass
        return fnt
    # Logo: cuadrado oscuro con la «N» blanca (el mismo dibujo que ICONO_LOGO, a escala 5)
    x0, y0, k = 96, 120, 5
    d.rounded_rectangle([x0, y0, x0 + 32 * k, y0 + 32 * k], radius=8 * k, fill="#1d1d1f")
    pts = [(x0 + 10 * k, y0 + 22.5 * k), (x0 + 10 * k, y0 + 9.5 * k), (x0 + 22 * k, y0 + 22.5 * k), (x0 + 22 * k, y0 + 9.5 * k)]
    d.line(pts, fill="#ffffff", width=13, joint="curve")
    for px, py in (pts[0], pts[-1]):
        d.ellipse([px - 6.5, py - 6.5, px + 6.5, py + 6.5], fill="#ffffff")
    d.text((96, 330), sitio["nombre"], font=letra(92, 600), fill="#1d1d1f")
    d.text((96, 450), sitio.get("lema", ""), font=letra(40, 400), fill="#424245")
    d.rectangle([0, H - 64, W, H], fill="#f5f5f7")
    pie = (sitio.get("url_base") or "").replace("https://", "")
    d.text((96, H - 47), pie, font=letra(26, 500), fill="#6e6e73")
    im.save(SALIDA / "assets" / "compartir.png", optimize=True)


def ids_redes(sitio):
    """IDs de seguimiento de Amazon por red social (esquema.json > sitio > ids_seguimiento).
    Solo los rellenados y con forma válida («algo-21»)."""
    out = {}
    for red, tag in (sitio.get("ids_seguimiento") or {}).items():
        if red.startswith("_") or not tag:
            continue
        if re.fullmatch(r"[a-z0-9][a-z0-9-]*-21", str(tag)):
            out[red] = tag
        else:
            avisar(f"ids_seguimiento.{red}: «{tag}» no parece un ID de seguimiento de Amazon.es (termina en -21).")
    return out


CIFRAS = {}  # la rellena main(): productos, marcas y apartados, para el pie de todas las páginas

# Redes del pie oscuro (5/12/2026, dibujo aprobado): círculos blancos que se llenan del color de cada red y su nombre encima.
# Idea: Uiverse.io, wilsondesouza (MIT; aviso en styles.css). Dibujos: Bootstrap Icons (MIT). Enlaces: esquema.json > sitio > redes.
REDES = {
    "tiktok": ("TikTok", '<svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M9 0h1.98c.144.715.54 1.617 '
                         '1.235 2.512C12.895 3.389 13.797 4 15 4v2c-1.753 0-3.07-.814-4-1.829V11a5 5 0 1 1-5-5v2a3 3 0 1 0 3 3z"/></svg>'),
    "instagram": ("Instagram", '<svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M8 0C5.829 0 5.556.01 4.703.048 '
                               '3.85.088 3.269.222 2.76.42a3.9 3.9 0 0 0-1.417.923A3.9 3.9 0 0 0 .42 2.76C.222 3.268.087 3.85.048 4.7.01 '
                               '5.555 0 5.827 0 8.001c0 2.172.01 2.444.048 3.297.04.852.174 1.433.372 1.942.205.526.478.972.923 1.417.444.445'
                               '.89.719 1.416.923.51.198 1.09.333 1.942.372C5.555 15.99 5.827 16 8 16s2.444-.01 3.298-.048c.851-.04 1.434-.174 '
                               '1.943-.372a3.9 3.9 0 0 0 1.416-.923c.445-.445.718-.891.923-1.417.197-.509.332-1.09.372-1.942C15.99 10.445 16 '
                               '10.173 16 8s-.01-2.445-.048-3.299c-.04-.851-.175-1.433-.372-1.941a3.9 3.9 0 0 0-.923-1.417A3.9 3.9 0 0 0 13.24'
                               '.42c-.51-.198-1.092-.333-1.943-.372C10.443.01 10.172 0 7.998 0zm-.717 1.442h.718c2.136 0 2.389.007 3.232.046.78'
                               '.035 1.204.166 1.486.275.373.145.64.319.92.599s.453.546.598.92c.11.281.24.705.275 1.485.039.843.047 1.096.047 '
                               '3.231s-.008 2.389-.047 3.232c-.035.78-.166 1.203-.275 1.485a2.5 2.5 0 0 1-.599.919c-.28.28-.546.453-.92.598-.28'
                               '.11-.704.24-1.485.276-.843.038-1.096.047-3.232.047s-2.39-.009-3.233-.047c-.78-.036-1.203-.166-1.485-.276a2.5 '
                               '2.5 0 0 1-.92-.598 2.5 2.5 0 0 1-.6-.92c-.109-.281-.24-.705-.275-1.485-.038-.843-.046-1.096-.046-3.233s.008-'
                               '2.388.046-3.231c.036-.78.166-1.204.276-1.486.145-.373.319-.64.599-.92s.546-.453.92-.598c.282-.11.705-.24 '
                               '1.485-.276.738-.034 1.024-.044 2.515-.045zm4.988 1.328a.96.96 0 1 0 0 1.92.96.96 0 0 0 0-1.92m-4.27 1.122a4.109 '
                               '4.109 0 1 0 0 8.217 4.109 4.109 0 0 0 0-8.217m0 1.441a2.667 2.667 0 1 1 0 5.334 2.667 2.667 0 0 1 0-5.334"/></svg>'),
    "youtube": ("YouTube", '<svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M8.051 1.999h.089c.822.003 4.987.033 '
                           '6.11.335a2.01 2.01 0 0 1 1.415 1.42c.101.38.172.883.22 1.402l.01.104.022.26.008.104c.065.914.073 1.77.074 '
                           '1.957v.075c-.001.194-.01 1.108-.082 2.06l-.008.105-.009.104c-.05.572-.124 1.14-.235 1.558a2.01 2.01 0 0 1-1.415 '
                           '1.42c-1.16.312-5.569.334-6.18.335h-.142c-.309 0-1.587-.006-2.927-.052l-.17-.006-.087-.004-.171-.007-.171-.007c'
                           '-1.11-.049-2.167-.128-2.654-.26a2.01 2.01 0 0 1-1.415-1.419c-.111-.417-.185-.986-.235-1.558L.09 9.82l-.008-.104A31 '
                           '31 0 0 1 0 7.68v-.123c.002-.215.01-.958.064-1.778l.007-.103.003-.052.008-.104.022-.26.01-.104c.048-.519.119-1.023'
                           '.22-1.402a2.01 2.01 0 0 1 1.415-1.42c.487-.13 1.544-.21 2.654-.26l.17-.007.172-.006.086-.003.171-.007A100 100 0 0 '
                           '1 7.858 2zM6.4 5.209v4.818l4.157-2.408z"/></svg>'),
}


def url_red(redes, red):
    """Enlace https de una red, o "" (las vacías no salen; las que no son https avisan)."""
    url = ((redes or {}).get(red) or "").strip()
    if url and not url.startswith("https://"):
        avisar(f"redes.{red}: «{url}» no empieza por https://; no sale en el pie.")
        return ""
    return url


def redes_html(redes, nombre):
    """Las redes del pie, en círculos (las vacías no salen)."""
    items = []
    for red, (titulo, icono_red) in REDES.items():
        url = url_red(redes, red)
        if url:
            items.append(f'<li><a class="red-circulo" href="{e(url)}" target="_blank" rel="me noopener" data-red="{red}" '
                         f'aria-label="{titulo} de {e(nombre)} (se abre en otra pestaña)"><span class="red-lleno"></span>{icono_red}</a>'
                         f'<span class="red-globo" aria-hidden="true">{titulo}</span></li>')
    return f'<ul class="redes-circulos" aria-label="Redes sociales">{"".join(items)}</ul>' if items else ""


def metal_html(redes):
    """Botón de metal líquido del pie (5/12/2026, dibujo aprobado: «uno para cada cosa»): solo aquí, «Síguenos en TikTok».
    Lo enciende assets/metal.js (WebGL2; ThreeUI, MIT), que app.js carga al acercarse al pie. Sin él, es un botón negro normal."""
    url = url_red(redes, "tiktok")
    if not url:
        return ""
    return ('<div class="metal" data-metal><span class="metal-placa" aria-hidden="true"></span>'
            '<canvas class="metal-luz" aria-hidden="true"></canvas>'
            f'<a class="metal-btn" href="{e(url)}" target="_blank" rel="me noopener">'
            '<span>Síguenos en TikTok</span><span class="sr"> (se abre en otra pestaña)</span></a></div>')


def pie_html(sitio):
    """Pie oscuro de todas las páginas (5/12/2026, dibujo aprobado; idea de la receta «Footer» del propietario):
    frase y botón de metal; logo, lema y redes; Categorías, Nexora y Legal; cifras y ©; avisos de Amazon.
    data-sube: las filas aparecen una tras otra al llegar (app.js, safe("pie"))."""
    nombre = e(sitio["nombre"])
    redes = sitio.get("redes")
    metal = metal_html(redes)
    arriba = (f'<div class="pie-arriba" data-sube><p class="pie-frase">Las comparativas, también en vídeo'
              f'<small>Síguenos para no perderte ninguna.</small></p>{metal}</div>\n    <div class="pie-raya" data-sube></div>') if metal else ""
    cats_pie = "".join(f'<li><a href="categoria-{e(s["id"])}.html">{e(s["nombre"])}</a></li>' for s in secciones_con_productos())
    aviso_precios = " Precios orientativos: el precio válido es el que muestra Amazon en el momento de la compra." if PRECIOS else ""
    return f"""<footer class="pie">
  <div class="envoltura">
    {arriba}
    <div class="pie-medio" data-sube>
      <div class="pie-marca-col">
        <a class="logo pie-logo" href="index.html">{LOGO_MARCA}<span>{nombre}</span></a>
        <p class="pie-lema">{e(sitio.get("lema", ""))}</p>
        {redes_html(redes, sitio["nombre"])}
      </div>
      <nav class="pie-cols" aria-label="Más de {nombre}">
        <div><h4>Categorías</h4><ul class="pie-lista pie-lista-dos">{cats_pie}</ul></div>
        <div><h4>Nexora</h4><ul class="pie-lista"><li><a href="comparador.html">Comparador</a></li><li><a href="como-elegimos.html">Cómo elegimos</a></li><li><a href="contacto.html">Contacto</a></li></ul></div>
        <div><h4>Legal</h4><ul class="pie-lista"><li><a href="aviso-legal.html">Aviso legal y afiliados</a></li><li><a href="privacidad.html">Privacidad y cookies</a></li></ul></div>
      </nav>
    </div>
    <div class="pie-raya pie-raya-corta" data-sube></div>
    <div class="pie-abajo" data-sube>
      <p class="pie-numeros">{pie_numeros()}</p>
      <span class="pie-copy">© {_dt.date.today().year} {nombre}</span>
    </div>
    <div class="pie-avisos" data-sube>
      <p class="aviso-afiliados"><strong>Aviso de afiliados:</strong> En calidad de Afiliado de Amazon, obtengo ingresos por las compras adscritas que cumplen los requisitos aplicables. Los botones «{texto_boton_amazon()}» son enlaces de afiliado: a ti no te cuesta nada más.</p>
      <p class="pie-marca">Amazon y el logotipo de Amazon son marcas registradas de Amazon.com, Inc. o sus afiliados.{aviso_precios}</p>
    </div>
  </div>
</footer>"""


# Buscador con etiqueta que sube (5/12/2026, dibujo aprobado; idea de Uiverse.io, Li-Deheng, MIT; aviso en styles.css).
LUPA_BUSCA = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true">'
              '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L20 20"/></svg>')
CRUZ_BUSCA = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true">'
              '<path d="M6 6l12 12M18 6L6 18"/></svg>')


def buscador(id_, etiqueta, atributos, clase="", enviar=False):
    """Buscador de la web (todos, 5/12/2026): al escribir, la etiqueta sube en una pastilla azul, entra la lupa y sale la ✕.
    placeholder=" " hace falta para :placeholder-shown (styles.css). La ✕ borra y avisa a quien escucha el campo (app.js)."""
    return (f'<div class="busca{" " + clase if clase else ""}">'
            f'<input class="busca-campo" id="{id_}" type="search" placeholder=" " autocomplete="off" {atributos}>'
            f'<label class="busca-etiqueta" for="{id_}">{e(etiqueta)}</label>'
            f'<button class="busca-lupa" type="{"submit" if enviar else "button"}" aria-label="Buscar" tabindex="-1">{LUPA_BUSCA}</button>'
            f'<button class="busca-borrar" type="button" aria-label="Borrar la búsqueda">{CRUZ_BUSCA}</button></div>')


def pie_numeros():
    """Cifras del pie: antes eran una banda propia en la portada (pie_cifras); desde el 5/12/2026, en el pie de todas."""
    if not CIFRAS:
        return ""
    return (f'<span><b>{CIFRAS["productos"]}</b> productos</span><span><b>{CIFRAS["marcas"]}</b> marcas</span>'
            f'<span><b>{CIFRAS["apartados"]}</b> apartados</span>{"<span>Precios con fecha</span>" if PRECIOS else ""}'
            '<span>Comisión de Amazon, sin coste para ti</span>')


TITULO_MAX = 60  # Google corta los títulos más largos (auditoría SEO de la fábrica, 14/12/2026)
TITULO_PASOS = (
    # (buscar, poner): se aplican en orden y solo mientras el título pase de TITULO_MAX.
    (": análisis y ficha técnica |", ": análisis |"),
    (": comparativa con filtros |", ": comparativa |"),
    (": comparativa y análisis |", ": comparativa |"),
    (" | Nexora Tech", " | Nexora"),
    (": análisis |", " |"),
    (": comparativa |", " |"),
)


def titulo_corto(titulo, maximo=TITULO_MAX):
    """Acorta el <title> por reglas, sin perder el nombre de la página: primero el añadido
    («análisis y ficha técnica» → «análisis»), luego la marca («Nexora Tech» → «Nexora»), luego
    el añadido entero y, al final, el modelo entre paréntesis. Lo visible en la página no cambia."""
    for buscar, poner in TITULO_PASOS:
        if len(titulo) <= maximo:
            return titulo
        titulo = titulo.replace(buscar, poner, 1)
    if len(titulo) > maximo:
        titulo = re.sub(r" \([^()]*\)(?= \|)", "", titulo, count=1)
    return titulo


DESCRIPCION_MIN = 70  # Google rellena por su cuenta las descripciones muy cortas (auditoría SEO, 14/12/2026)
DESCRIPCION_COLA = "Comparados con las notas del editor de Nexora Tech."


def descripcion_completa(descripcion):
    """Alarga las descripciones cortas con una frase fija y cierta, sin pasar de 158 letras."""
    descripcion = (descripcion or "").strip()
    if len(descripcion) >= DESCRIPCION_MIN:
        return descripcion
    if descripcion and descripcion[-1] not in ".!?…":
        descripcion += "."
    return f"{descripcion} {DESCRIPCION_COLA}".strip()[:158]


def pagina(titulo, descripcion, cuerpo, sitio, cats, canonical="", activo="", jsonld=None, extra_head=""):
    titulo = titulo_corto(titulo)
    descripcion = descripcion_completa(descripcion)
    activo = SECCION_CAT[activo]["id"] if activo in SECCION_CAT and activo not in {s["id"] for s in SECCIONES} else activo  # una categoría marca su sección
    actual = " aria-current=page" if activo == "ofertas" else ""
    ofertas = ("" if not PRECIOS  # sin precios no hay rebajas: el botón del menú no sale
               else f'<a class="menu-temporada" href="ofertas.html"{actual}>{e(TEMPORADA.get("menu") or "Rebajas")}</a>' if TEMPORADA
               else f'<a href="ofertas.html"{actual}>Ofertas</a>' if sitio.get("_hay_ofertas") else "")
    # Menú de categorías: igual en todas las páginas; marca la categoría de la página y, en el móvil,
    # lleva debajo Ofertas/Rebajas y el Comparador (la fila de arriba no sale en el móvil).
    extra_movil = "".join(f'<li class="mega-extra">{x}</li>' for x in (
        ofertas, f'<a href="comparador.html"{" aria-current=page" if activo == "comparador" else ""}>Comparador</a>') if x)
    mega = MEGA[0].replace('data-activa=""', f'data-activa="{e(activo)}"', 1).replace("{extra}", extra_movil, 1)
    cuerpo_attr, cinta = "", ""
    if TEMPORADA:
        cuerpo_attr = f' class="{e(TEMPORADA.get("estilo") or "navidad")}" data-temporada-hasta="{e(TEMPORADA["hasta"])}"'
        n = sitio.get("_n_ofertas", 0)
        saludo = TEMPORADA.get("saludo")
        # Franja de temporada (4/12/2026, a partir de capturas del propietario): blanca y arriba del todo. Regalo,
        # «Navidad» con lucecitas encima, texto y botón. Desde el 10/12/2026 (encargo de mejoras, dibujo aprobado)
        # el texto y el botón llevan a nuestra página ideas-regalo.html, ya no a una búsqueda de Amazon
        # (sitio.temporada.enlace_amazon se queda en esquema.json, sin usar). Con rebajas, llevan a ofertas.html.
        if n:
            etiqueta, frase, boton = TEMPORADA["titulo"], f'{n} producto{"s" if n != 1 else ""} rebajado{"s" if n != 1 else ""} en Amazon', "Ver rebajas"
        else:
            # «¡Feliz Navidad! ¿No sabes qué regalar?…» -> sin el «¡Feliz Navidad!», que ya lo dice la palabra grande
            frase = saludo.split("! ", 1)[-1] if saludo and saludo.startswith("¡") else (saludo or "La mejor nota de cada apartado")
            etiqueta, boton = "Ideas de regalo", "Ver ideas"
        # «Navidad» letra a letra, para que se mueva como una ola (styles.css); el lector de pantalla lee la palabra entera.
        palabra = TEMPORADA.get("palabra") or "Navidad"
        letras = "".join(f'<span class="letra" style="--i:{i}">{e(c)}</span>' for i, c in enumerate(palabra))
        destino = "ofertas.html" if n else "ideas-regalo.html"
        if n:
            boton_html = f'<a class="cinta-boton" href="ofertas.html">{boton} <span aria-hidden="true">→</span></a>'
        else:
            boton_html = (f'<a class="cinta-boton" href="ideas-regalo.html"><span class="boton-texto">{boton}'
                          f'<span class="solo-ancho"> de regalo</span></span> <span aria-hidden="true">→</span></a>')
        cinta = (f'<div class="cinta-temporada" data-temporada><div class="envoltura cinta-dentro">'
                 f'<span class="cinta-emoji cinta-regalo" aria-hidden="true">🎁</span>'
                 f'<span class="cinta-palabra">{luces_html(14, "luces luces-mini")}<span class="sr">{e(palabra)}</span>'
                 f'<span aria-hidden="true">{letras}</span></span>'
                 f'<span class="cinta-emoji cinta-arbol" aria-hidden="true">🎄</span>'
                 f'<span class="cinta-raya" aria-hidden="true"></span>'
                 f'<a class="cinta-texto" href="{destino}"><small>{e(etiqueta)}</small><b>{e(frase)}</b></a>'
                 f'{boton_html}</div></div>')
    ld = ""
    if jsonld:
        ld = f'<script type="application/ld+json">{json_en_script(jsonld)}</script>'
    base = (sitio.get("url_base") or "").rstrip("/")
    canon = f'<link rel="canonical" href="{e(base + "/" + canonical)}">' if base and canonical else ""
    # Para redes sociales y WhatsApp: dirección de la página e imagen al compartir
    redes = (f'<meta property="og:url" content="{e(base + "/" + canonical)}">\n' if base and canonical else "") + (
        f'<meta property="og:image" content="{e(base)}/assets/compartir.png">\n'
        '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
        f'<meta property="og:image:alt" content="{e(sitio["nombre"])}: {e(sitio.get("lema", ""))}">\n'
        '<meta name="twitter:card" content="summary_large_image">\n' if base else "")
    # Contador de visitas (Cloudflare Web Analytics, sin cookies): solo si hay código en esquema.json
    cf = ((sitio.get("analitica") or {}).get("cloudflare") or "").strip()
    contador = (f"<script defer src=\"https://static.cloudflareinsights.com/beacon.min.js\" "
                f"data-cf-beacon='{{\"token\": \"{e(cf)}\"}}'></script>\n" if re.fullmatch(r"[A-Za-z0-9]{16,64}", cf) else "")
    ids = ids_redes(sitio)
    meta_ids = f"<meta name=\"nexora-ids\" content='{e(json.dumps(ids))}'>\n" if ids else ""
    # Google Search Console (6/12/2026): código público de verificación (método «Etiqueta HTML»), en esquema.json.
    gsc = ((sitio.get("google_search_console") or {}).get("codigo") or "").strip()
    meta_google = (f"<meta name=\"google-site-verification\" content=\"{e(gsc)}\">\n"
                   if re.fullmatch(r"[A-Za-z0-9_-]{20,100}", gsc) else "")
    if gsc and not meta_google:
        avisar(f"google_search_console.codigo: «{gsc}» no parece un código de verificación de Google.")
    # Lista de permitidos (6/12/2026, revisión de seguridad): la página solo carga sus propios archivos, y el
    # contador de Cloudflare si está puesto. Si algún día se colara un script ajeno, el navegador no lo ejecuta.
    # GitHub Pages no deja poner cabeceras: va en una meta, lo primero del <head>.
    cf_js, cf_red = (" https://static.cloudflareinsights.com", " https://cloudflareinsights.com") if contador else ("", "")
    csp = (f"default-src 'self'; script-src 'self'{cf_js}; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
           f"font-src 'self'; connect-src 'self'{cf_red}; object-src 'none'; base-uri 'none'; form-action 'self'")
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(titulo)}</title>
<meta name="description" content="{e(descripcion)}">
<meta name="theme-color" content="#ffffff">
{canon}
<meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(descripcion)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(sitio["nombre"])}">
<meta property="og:locale" content="es_ES">
{redes}{meta_ids}{meta_google}<link rel="icon" href="assets/favicon.png?v={VER}" type="image/png" sizes="64x64">
<link rel="apple-touch-icon" href="assets/apple-touch-icon.png?v={VER}">
<link rel="stylesheet" href="assets/styles.css?v={VER}">
{extra_head}{ld}
</head>
<body{cuerpo_attr}>
{sprite_html()}
<a class="saltar" href="#contenido">Saltar al contenido</a>
{cinta}
<header class="cabecera">
  <div class="envoltura cabecera-fila">
    <a class="logo" href="index.html">{LOGO_MARCA}<span>{e(sitio["nombre"])}</span></a>
    <button class="btn-categorias" type="button" aria-expanded="false" aria-controls="categorias" data-mega-btn>{ICONO_MENU}Categorías</button>
    <a class="comparar-movil" href="comparador.html" data-comparar-movil hidden><svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><rect x="3" y="4" width="7" height="16" rx="1.5"/><rect x="14" y="4" width="7" height="16" rx="1.5"/></svg><span class="comparar-texto">Comparador</span> <span class="contador" data-contador hidden></span></a>
    <button class="menu-btn" type="button" aria-expanded="false" aria-controls="categorias" data-menu>Menú</button>
    <nav class="menu" id="menu" aria-label="Principal">
      {ofertas}
      <a class="menu-comparar" href="comparador.html"{" aria-current=page" if activo == "comparador" else ""}>Comparador <span class="contador" data-contador hidden></span></a>
    </nav>
  </div>
  {mega}
</header>
<main id="contenido">
{cuerpo}
</main>
{pie_html(sitio)}
<script defer src="assets/db.js?v={VER}"></script>
<script defer src="assets/app.js?v={VER}"></script>
{contador}</body>
</html>
"""


def texto_boton_amazon():
    """Nombre real del botón de compra: depende de si la web enseña precios (PRECIOS)."""
    return "Ver en Amazon" if PRECIOS else "Ver precio en Amazon"


def boton_amazon(p, clase="btn btn-amazon", texto=None):
    texto = texto or texto_boton_amazon()
    url = p.get("affiliate_url")
    if not url:
        return f'<span class="{clase} btn-off" aria-disabled="true">Enlace pendiente</span>'
    return (f'<a class="{clase}" href="{e(url)}" target="_blank" rel="sponsored nofollow noopener">'
            f'{e(texto)}{ICONO_EXT}</a>')


def boton_amazon_gotas(p):
    """«Ver precio en Amazon» de la ficha con gotas al pasar el ratón (5/12/2026, dibujo aprobado: «uno para cada cosa»;
    idea de Uiverse.io, Spacious74, MIT; aviso en styles.css). El filtro que funde las gotas va una vez por ficha (FILTRO_GOTAS)."""
    b = boton_amazon(p, "btn btn-amazon btn-grande btn-gotas")
    if "btn-off" in b:
        return boton_amazon(p, "btn btn-amazon btn-grande")
    return f'<span class="gotas-env">{b}<span class="gotas" aria-hidden="true"><i></i><i></i><i></i></span></span>'


FILTRO_GOTAS = ('<svg class="filtro-gotas" width="0" height="0" aria-hidden="true" focusable="false"><filter id="gotas-liquido">'
                '<feGaussianBlur in="SourceGraphic" stdDeviation="10" result="blur"/><feColorMatrix in="blur" mode="matrix" '
                'values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 18 -7"/></filter></svg>')


def bloque_versiones(p):
    """Varias versiones del mismo producto en Amazon (color, tamaño, pack)."""
    vs = p.get("versiones") or []
    aviso = p.get("aviso_versiones")
    if len(vs) < 2 and not aviso:
        return ""
    base = p.get("affiliate_url") or ""
    items = "".join(
        f'<li><a class="version" href="{e(base.replace(p["asin"], v["asin"]))}" target="_blank" rel="sponsored nofollow noopener">'
        f'{e(v["nombre"])}{" <small>(la versión de esta ficha)</small>" if i == 0 else ""} {ICONO_EXT}</a></li>'
        for i, v in enumerate(vs)) if len(vs) >= 2 and base else ""
    titulo = '<p class="versiones-titulo">Hay varias versiones en Amazon. Elige la tuya:</p>' if items else ""
    return (f'<div class="versiones">{titulo}{"<ul>" + items + "</ul>" if items else ""}'
            f'{f"<p class=versiones-aviso>{e(aviso)}</p>" if aviso else ""}</div>')


def bloque_precio(p, grande=False):
    if not PRECIOS:
        return ""
    precio, antes = p.get("precio"), p.get("precio_antes")
    if precio is None:
        return '<p class="precio precio-sin">Precio sin confirmar</p>'
    oferta = en_oferta(p)
    pct = f'<span class="chapa chapa-oferta">−{pct_rebaja(p)} %</span>' if oferta else ""
    tach = f'<s class="precio-antes">{euros(antes)}</s>' if oferta else ""
    hasta = p.get("oferta_hasta") if oferta else None
    fin = f'<span class="oferta-hasta">Oferta hasta el {fecha_es(hasta)}</span>' if hasta else ""
    nota = f'<span class="precio-nota">Orientativo · {fecha_es(p.get("precio_fecha"))}</span>'
    # data-oferta-hasta: app.js quita el tachado al día siguiente aunque la web no se haya vuelto a generar
    attr = f' data-oferta-hasta="{e(hasta)}"' if hasta else ""
    return (f'<p class="precio{" precio-grande" if grande else ""}"{attr}><span class="precio-actual">{euros(precio)}</span>'
            f'{tach}{pct}{fin}{nota}</p>')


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
              " ".join(texto_parrafo(x) for x in p.get("cuerpo_editorial", [])), " ".join(p.get("pros", [])), " ".join(p.get("contras", [])),
              " ".join(str(v) for v in (p.get("specs") or {}).values()),
              " ".join(str(v) for v in (p.get("specs_extra") or {}).values())]
    texto = " ".join(partes)
    usadas = [t for t in GLOSARIO if re.search(r"(?<![\w-])" + re.escape(t) + r"(?!\w)", texto)]
    if not usadas:
        return ""
    filas = "".join(f"<dt>{e(t)}</dt><dd>{e(GLOSARIO[t])}</dd>" for t in sorted(usadas, key=str.lower))
    return (f'<details class="specs-extra glosario"><summary>Palabras técnicas de esta ficha ({len(usadas)})</summary>'
            f'<dl class="criterios">{filas}</dl></details>')


def terminos_en(texto, etiqueta=""):
    """Palabras del glosario que salen en un dato (en su valor o en su nombre)."""
    out = []
    donde = [texto, etiqueta, etiqueta[:1].lower() + etiqueta[1:]]
    for t in GLOSARIO:
        patron = r"(?<![\w-])" + re.escape(t) + r"(?!\w)"
        if any(re.search(patron, x) for x in donde if x):
            out.append(t)
    # Si una palabra está dentro de otra más larga (HDR dentro de HDR10), basta con la larga.
    return [t for t in out if not any(t != o and t in o for o in out)]


def temas_html(p, cat):
    """Ficha técnica agrupada por temas: cada tema con su icono; cada dato con su icono y,
    si su texto usa una palabra técnica del glosario, la explicación corta debajo."""
    specs = p.get("specs") or {}
    por_tema = {}
    for g in grupos_de(cat, p):
        for c in g["campos"]:
            ic, tema = CAMPOS_INFO.get(c["id"], ("info", "otros"))
            por_tema.setdefault(tema, []).append((c, ic))
    bloques = []
    vistos = set()  # cada palabra técnica se explica una sola vez, la primera vez que sale
    for tid, nombre, ic_tema in TEMAS:
        if tid not in por_tema:
            continue
        filas = []
        for c, ic in por_tema[tid]:
            v = valor_campo(c, specs.get(c["id"]))
            nuevos = [t for t in terminos_en(v if v != "—" else "", c["etiqueta"]) if t not in vistos][:3]
            vistos.update(nuevos)
            expl = "".join(f'<p class="dato-explica"><b>{e(t)}:</b> {e(GLOSARIO[t])}</p>' for t in nuevos)
            filas.append(f'<div class="dato"><dt>{icono(ic)}<span>{e(c["etiqueta"])}</span></dt>'
                         f'<dd><span class="dato-valor{" sin-dato" if v == "—" else ""}">{e(v)}</span>{expl}</dd></div>')
        bloques.append(f'<section class="tema" id="tema-{tid}"><h3 class="tema-titulo">{icono(ic_tema, "ico ico-tema")}{e(nombre)}</h3>'
                       f'<dl class="tema-datos">{"".join(filas)}</dl></section>')
    return f'<div class="temas">{"".join(bloques)}</div>'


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


def tarjeta(p, cat, extra=None, linea: str | None = None):
    """Tarjeta compacta de un listado. Con `linea` (páginas de marca, 6/12/2026: el tipo de producto), ese texto
    va debajo del nombre en vez de la marca, que ya está arriba en la página."""
    nota = media(extra["punt"]) if extra else None
    img = img_tarjeta(p)
    marca = p.get("marca", "")
    # La marca solo se repite si no va ya en el nombre.
    marca_html = f"<span>{e(marca)}</span>" if marca and marca.lower() not in p["nombre"].lower() else ""
    if linea is not None:
        marca_html = f"<span>{e(linea)}</span>"
    chapa_ej = '<span class="chapa chapa-ejemplo">Ejemplo</span>' if p.get("ejemplo") else ""
    if len(p.get("versiones") or []) >= 2:
        chapa_ej += f'<span class="chapa chapa-versiones">{len(p["versiones"])} versiones</span>'
    # Sin «barato/caro/económico» (4/12/2026); la gama, con palabras, sí (10/12/2026, ver gama_web).
    chapa_ej = chapa_gama(p) + chapa_ej + chapa_regalo(p)
    nota_html = (f'<span class="nota tarjeta-nota" title="Nota media del editor">{nota_txt(nota)}<small>/10</small></span>' if nota is not None
                 else f'<span class="nota tarjeta-nota sin-dato" title="{SIN_VALORAR if p.get("_sin_valorar") else "Sin nota todavía"}">—</span>')
    meta = f'<p class="tarjeta-meta">{marca_html}{chapa_ej}</p>' if (marca_html or chapa_ej) else ""
    sin_foto = img.endswith("-pendiente.svg") or img.endswith("pendiente-mini.svg")
    # Siempre hay foto: la propia o, mientras falta, el dibujo gris de «foto pendiente».
    foto = (f'<a class="tarjeta-img{" foto-pendiente" if sin_foto else ""}" href="producto-{e(p["id"])}.html" tabindex="-1" aria-hidden="true">'
            f'<img src="{e(img)}" alt="" loading="lazy" width="800" height="600"></a>')
    return f"""<article class="tarjeta{' sin-foto' if sin_foto else ''}" data-producto="{e(p['id'])}" data-precio="{p.get('precio') or ''}" data-nota="{nota or ''}" data-nombre="{e(p['nombre'].lower())} {e(marca.lower())}">
  {foto}
  <div class="tarjeta-cuerpo">
    <div class="tarjeta-cabeza">
      <h3 class="tarjeta-titulo"><a href="producto-{e(p['id'])}.html">{e(p['nombre'])}</a></h3>
      {nota_html}
    </div>
    {meta}
    {datos_clave_html(p, cat)}
    {bloque_precio(p)}
    <div class="tarjeta-acciones">
      <a class="btn btn-sec btn-peq" href="comparador.html#c={e(p['id'])}" data-comparar="{e(p['id'])}" data-cat="{e(cat['id'])}">Comparar</a>
      {boton_amazon(p, "btn btn-amazon btn-peq")}
    </div>
  </div>
</article>"""


# --------------------------------------------------------------------------- #
# Paginas
# --------------------------------------------------------------------------- #

def resumen_datos(p, cat, n=8):
    """Celdas del resumen: los datos clave y, detrás, otros datos confirmados (hasta n). Sin dato: «—»."""
    campos = campos_de(cat, p)
    specs = p.get("specs") or {}
    ids = claves_de(p, cat)
    ids += [c for c in campos if c not in ids and valor_campo(campos[c], specs.get(c)) != "—"]
    out = []
    for cid in ids[:n]:
        c = campos[cid]
        out.append((CAMPOS_INFO.get(cid, ("info",))[0], c["etiqueta"].strip("¿?"), valor_campo(c, specs.get(cid))))
    return out


def comparar_con_html(p, hermanos, clase="bloque"):
    """«Comparar»: este producto fijo y un buscador para añadir otros del mismo apartado.
    Sin JavaScript, cada sugerencia es un enlace directo al comparador."""
    if not hermanos:
        return ""
    sug = "".join(
        f'<li><a href="comparador.html#c={e(p["id"])},{e(h["id"])}" data-sugerencia="{e(h["id"])}" data-nombre="{e(h["nombre"].lower())} {e((h.get("marca") or "").lower())}">'
        f'<img src="{e(img_tarjeta(h))}" alt="" loading="lazy" width="40" height="40"><span>{e(h["nombre"])}</span>'
        f'<small>{nota_txt(media(h["_punt"]))}/10{(" · " + (e(euros(h["precio"])) if h.get("precio") else "—")) if PRECIOS else ""}</small></a></li>'
        for h in por_nota(hermanos))
    return f"""<section class="{clase}" id="comparar">
      <h2{' class="bx-t"' if clase != "bloque" else ""}>Comparar</h2>
      <p class="nota-pie">Añade otros del mismo apartado (hasta 3) y míralos lado a lado.</p>
      <div class="comparar-con" data-comparar-con="{e(p['id'])}">
        <div class="comparar-con-caja">
          <span class="chip chip-fijo">{e(p['nombre'])}</span>
          <span class="comparar-con-elegidos" data-comparar-elegidos></span>
          {buscador("busca-comparar", "Escribe para añadir", "data-comparar-buscar", clase="busca-en-caja")}
          <a class="btn btn-prim btn-peq" href="comparador.html#c={e(p['id'])}" data-comparar-ir aria-disabled="true">Comparar</a>
        </div>
        <ul class="comparar-con-lista" data-comparar-lista>{sug}</ul>
      </div>
    </section>"""


# --------------------------------------------------------------------------- #
# Ficha de producto, diseño «Bento vivo» (dibujo B, elegido por el propietario el 7/12/2026: «me gusta la b»).
# Las explicaciones largas (para qué sirve, para quién es, análisis, glosario…) van en un desplegable cerrado
# «Más detalles»; el JS (app.js, bloque «ficha-bento») solo añade animación y nunca esconde nada sin JS.
# --------------------------------------------------------------------------- #

BX_NUM = re.compile(r"^(\d+(?:,\d+)?)(?:\s+((?!.*(?: y | \+ |[,;/]))[^\d()]{1,22}))?$")  # sin «2,4 GHz y cable USB-C»
BX_PRECIO = re.compile(r"\b(barat\w*|car[oa]s?|económic\w*|gama (alta|media|baja)|precios?|asequibles?|dinero|gast(?:ar|o|os|ando)|"
                       r"rebaj\w*|coste\w*|costar|euros?|descuent\w*|ofertas?|ahorr\w*|pagar|pagas?)\b|€|\$", re.I)  # la web no habla de precio


def bx_corto(texto, largo):
    """Para un chip: texto entero si cabe; si no, corta en una pausa natural (coma, «y»…) SIN «…». El chip pasa a 2 líneas."""
    if len(texto) <= largo:
        return texto
    pausas = [i for i in (texto.rfind(sep, 0, largo) for sep in ("; ", ", ", " y ", " + ", " (")) if i > 8]
    return texto[:max(pausas)].rstrip(" ,;") if pausas else texto
BX_CHECK = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>'
BX_MENOS = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 12h12"/></svg>'


def bx_rev(k):
    """Retraso de entrada (escalonado) de lo que se ve nada más abrir la ficha."""
    return f' style="--d:{min(k * 85, 680)}ms"'


def bx_dec(texto):
    """Número con coma -> (valor para data-cifra, decimales)."""
    t = str(texto).replace(",", ".")
    return t, (len(t.split(".")[1]) if "." in t else 0)


def bx_cifras(p, cat):
    """Hasta 4 tarjetas de cifras grandes con los datos clave. Las que empiezan por número cuentan hasta su valor;
    si hay pocas, se completan con datos cortos de texto (hasta 3 en total)."""
    nums, textos = [], []
    for ic, etq, v in resumen_datos(p, cat, n=14):
        if v == "—":
            continue
        m = BX_NUM.match(v)
        if m:
            nums.append((ic, etq, m))
        elif len(v) <= 28:
            textos.append((ic, etq, v))
    lista = [(ic, etq, m, None) for ic, etq, m in nums[:4]]
    for ic, etq, v in textos:
        if len(lista) >= 3:
            break
        lista.append((ic, etq, None, v))
    out = []
    for i, (ic, etq, m, texto) in enumerate(lista):
        ic = ic if ic in ICONOS else "info"
        deco = f'<svg class="bx-deco" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><use href="#i-{ic}"/></svg>'
        if m:
            valor, dec = bx_dec(m.group(1))
            unidad = (m.group(2) or "").strip()
            peq = '<small class="bx-largo">' if len(unidad) > 6 else "<small>"
            cifra = (f'<p class="bx-cifra"><b data-cifra="{e(valor)}" data-dec="{dec}">{e(m.group(1))}</b>'
                     f'{peq + e(unidad) + "</small>" if unidad else ""}</p>')
        else:
            cifra = f'<p class="bx-cifra bx-texto"><b>{e(texto)}</b></p>'
        impar = " bx-impar" if i == len(lista) - 1 and len(lista) % 2 else ""
        out.append(f'<section class="bx-card bx-tile{impar} rev"{bx_rev(3 + i)}>{deco}<p class="bx-etiq">{e(etq)}</p>{cifra}'
                   f'<span class="bx-barra-fina" aria-hidden="true"></span></section>')
    return out


def bx_nota(nota):
    """Anillo de la nota: con nota, el arco llega hasta ella; sin nota, «—» y el motivo."""
    if nota is not None:
        desc = round(326.73 * (1 - nota / 10), 2)
        num_ = f'<b data-cifra="{nota:.1f}" data-dec="1">{nota_txt(nota)}</b><small>sobre 10</small>'
        pie = ""
    else:
        desc = 326.73
        num_ = '<b class="sin-dato">—</b>'
        pie = f'<p class="bx-sin">{e(SIN_VALORAR)}</p>'
    return (f'<section class="bx-card bx-nota rev"{bx_rev(2)} aria-label="Nota del editor"><h2 class="bx-t">Nota del editor</h2>'
            f'<div class="bx-anillo"><svg viewBox="0 0 120 120" aria-hidden="true"><defs><linearGradient id="bx-grad" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="#4da3ff"/><stop offset="1" stop-color="#0066cc"/></linearGradient></defs>'
            f'<circle class="bx-pista" cx="60" cy="60" r="52"/><circle class="bx-arco" cx="60" cy="60" r="52" style="--off:{desc}"/></svg>'
            f'<p class="bx-nota-num">{num_}</p></div>{pie}</section>')


def bx_criterios(cat, punt, p):
    """Barras de los criterios, con las mismas reglas que leyenda_html: «No aplica», «—» (sin valorar), «No lo hace»."""
    filas = []
    for k, ej in enumerate(cat["ejes"]):
        v = punt[ej["id"]]
        t = texto_criterio(p, ej, v)
        if t in ("No aplica", "—"):
            filas.append(f'<li class="{"no-aplica" if t == "No aplica" else "sin-nota"}" style="--k:{k}"><span>{e(ej["etiqueta"])}</span>'
                         f'<b class="txt">{t}</b><i class="sin-barra" aria-hidden="true"></i></li>')
        elif v == 0:
            filas.append(f'<li style="--k:{k}"><span>{e(ej["etiqueta"])}</span><b class="txt">{t}</b><i style="--v:0" aria-hidden="true"></i></li>')
        else:
            valor, dec = bx_dec(v)
            filas.append(f'<li style="--k:{k}"><span>{e(ej["etiqueta"])}</span><b data-cifra="{e(valor)}" data-dec="{dec}">{t}</b>'
                         f'<i style="--v:{v / 10:.3f}" aria-hidden="true"></i></li>')
    return (f'<section class="bx-card bx-crit rev"{bx_rev(2)} aria-label="Criterios"><h2 class="bx-t">Criterios</h2>'
            f'<ul class="bx-barras">{"".join(filas)}</ul></section>')


def bx_datos(p, cat):
    """La ficha técnica completa en tabla limpia: (HTML de la tarjeta, ¿es corta?). Sin las explicaciones de cada palabra
    técnica (van en «Más detalles»). Dato sin confirmar: «—»."""
    specs = p.get("specs") or {}
    por_tema = {}
    for g in grupos_de(cat, p):
        for c in g["campos"]:
            por_tema.setdefault(CAMPOS_INFO.get(c["id"], ("info", "otros"))[1], []).append(c)
    bloques, total = [], 0
    for tid, nombre, _ic in TEMAS:
        if tid not in por_tema:
            continue
        filas = []
        for c in por_tema[tid]:
            v = valor_campo(c, specs.get(c["id"]))
            if BX_PRECIO.search(v) or BX_PRECIO.search(c["etiqueta"]):  # un importe o un dato de precio: solo en «Más detalles»
                continue
            filas.append(f'<div><dt>{e(c["etiqueta"])}</dt><dd{" class=sin-dato" if v == "—" else ""}>{e(v)}</dd></div>')
        total += len(filas)
        bloques.append((nombre, "".join(filas)))
    if not bloques:
        return "", True
    corta = total <= 8
    if corta:
        cuerpo = '<dl class="bx-datos">' + "".join(f for _n, f in bloques) + "</dl>"
    else:
        cuerpo = '<div class="bx-temas">' + "".join(
            f'<div class="bx-tema"><h3>{e(n)}</h3><dl class="bx-datos">{f}</dl></div>' for n, f in bloques) + "</div>"
    return (f'<section class="bx-card bx-ficha-t{"" if corta else " bx-ancho"} rev" aria-label="Datos"><h2 class="bx-t">Datos</h2>{cuerpo}</section>'), corta


def bx_pros_contras(p, corta):
    def chips(lista, clase, ico, k0):
        return (f'<ul class="bx-chips {clase}">' + "".join(f'<li style="--k:{k0 + i}">{ico}{e(x)}</li>' for i, x in enumerate(lista)) + "</ul>")
    pros = [x for x in (p.get("pros") or []) if not BX_PRECIO.search(x)]
    contras = [x for x in (p.get("contras") or []) if not BX_PRECIO.search(x)]
    if not pros and not contras:
        return ""
    cols = ""
    if pros:
        cols += f'<div><h2 class="bx-t">A favor</h2>{chips(pros, "bx-pro", BX_CHECK, 0)}</div>'
    if contras:
        cols += f'<div><h2 class="bx-t">En contra</h2>{chips(contras, "bx-con", BX_MENOS, len(pros))}</div>'
    return (f'<section class="bx-card bx-pc{"" if corta else " bx-ancho"} rev" aria-label="A favor y en contra">'
            f'<div class="bx-pc-dentro">{cols}</div></section>')


def bx_parecido(s, etiqueta, p, cat, k):
    nota_s = media(s["_punt"])
    img = img_tarjeta(s)
    chips = "".join(f'<li title="{e(largo)}: {e(entero)}">{e(bx_corto(entero, 30))}</li>'
                    for _ic, _etq, _corto, entero, largo in datos_clave(s, cat) if entero != "—" and not BX_PRECIO.search(entero))
    chips = "".join(re.findall(r"<li .*?</li>", chips)[:2])
    nota_html = (f'<span class="bx-par-nota">{nota_txt(nota_s)}<small>/10</small></span>' if nota_s is not None
                 else '<span class="bx-par-nota sin-dato" title="Sin nota todavía">—</span>')
    vs = (f'<a class="bx-par-vs" href="comparador.html#c={e(p["id"])},{e(s["id"])}">Comparar con este</a>'
          if s.get("subcategoria") == p.get("subcategoria") else "")
    return (f'<article class="bx-card bx-par rev"><div class="bx-par-img"><img src="{e(img)}" alt="" loading="lazy" width="760" height="760">'
            f'<span class="bx-par-etq">{e(etiqueta)}</span></div>'
            f'<div class="bx-par-cuerpo"><div class="bx-par-cab"><h3>{e(s["nombre"])}</h3>{nota_html}</div>'
            f'{f"<ul class=bx-par-chips>{chips}</ul>" if chips else ""}'
            f'<p class="bx-par-ir"><a class="bx-par-enlace" href="producto-{e(s["id"])}.html">Ver ficha <span class="bx-flecha" aria-hidden="true">→</span></a>{vs}</p>'
            f'</div></article>')


def glosario_filas(p):
    """Palabras técnicas de esta ficha: [(palabra, explicación)] por orden alfabético."""
    partes = [p.get("resumen", ""), p.get("destacado_editorial", ""), p.get("para_que", ""),
              " ".join(texto_parrafo(x) for x in p.get("cuerpo_editorial", [])), " ".join(p.get("pros", [])), " ".join(p.get("contras", [])),
              " ".join(str(v) for v in (p.get("specs") or {}).values()),
              " ".join(str(v) for v in (p.get("specs_extra") or {}).values())]
    texto = " ".join(partes)
    usadas = [t for t in GLOSARIO if re.search(r"(?<![\w-])" + re.escape(t) + r"(?!\w)", texto)]
    return [(t, GLOSARIO[t]) for t in sorted(usadas, key=str.lower)]


ETIQUETA_AFILIADO = ""   # la pone main(): sitio.etiqueta_afiliado


def url_fuente(url):
    """Un enlace de fuente a una página de compra de Amazon.es lleva la etiqueta de afiliado, como los botones de compra
    (app.js la cambia por la de la red cuando la visita llega con ?de=). aboutamazon.com y otras webs no se tocan."""
    u = str(url)
    if ETIQUETA_AFILIADO and re.match(r"https://([a-z0-9-]+\.)*amazon\.es/", u) and "tag=" not in u:
        return u + ("&" if "?" in u else "?") + "tag=" + ETIQUETA_AFILIADO
    return u


def rel_fuente(url):
    """Un enlace de fuente a Amazon lleva el mismo «rel» que los botones de compra."""
    return "sponsored nofollow noopener" if re.match(r"https://([a-z0-9-]+\.)*amazon\.es/", str(url)) else "noopener"


def bx_mas_detalles(p, cat, punt):
    """Desplegable CERRADO con todos los textos largos (para que Amazon y Google vean contenido propio)."""
    sec = []
    if p.get("para_que"):
        sec.append(("Para qué sirve", f'<p>{e(p["para_que"])}</p>'))
    if p.get("ideal_para") or p.get("no_ideal_para"):
        sec.append(("Para quién es",
                    (f'<p class="ideal"><strong>Ideal para:</strong> {e(p["ideal_para"])}</p>' if p.get("ideal_para") else "")
                    + (f'<p class="no-ideal"><strong>No es para ti si:</strong> {e(p["no_ideal_para"])}</p>' if p.get("no_ideal_para") else "")))
    if p.get("cuerpo_editorial"):
        cuerpo = "".join(parrafo_html(par) for par in p["cuerpo_editorial"]).replace('<h3 class="editorial-titulo">', '<h4 class="editorial-titulo">').replace("</h3>", "</h4>")
        sec.append(("Nuestro análisis", f'<div class="editorial">{cuerpo}</div>'))
    extra = p.get("specs_extra") or {}
    if extra:
        sec.append(("Otros datos", "<dl>" + "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in extra.items()) + "</dl>"))
    gl = glosario_filas(p)
    if gl:
        sec.append(("Explicación de palabras técnicas", '<dl class="criterios">' + "".join(f"<dt>{e(t)}</dt><dd>{e(x)}</dd>" for t, x in gl) + "</dl>"))
    aviso_na = ""
    if p.get("no_aplica"):
        aviso_na += " «No aplica»: criterio que no tiene sentido para este producto; no cuenta en la nota."
    if punt.get("calidad_precio") is None and p.get("precio") is None:
        aviso_na += " Mientras no esté confirmado lo que cuesta, la calidad-precio no se puntúa."
    sec.append(("¿Qué mide cada criterio?",
                f'{criterios_html(cat)}<p class="nota-pie">Puntuaciones de 0 a 10, comparables entre productos de la misma categoría.{e(aviso_na)} '
                f'<a href="como-elegimos.html">Cómo puntuamos</a>.</p>'))
    sec.append(("Datos que faltan", '<p class="nota-pie">«—» significa que no hemos podido confirmar ese dato en una fuente fiable.</p>'))
    fuentes = "".join(
        f'<li><a href="{e(url_fuente(f["url"]))}" target="_blank" rel="{rel_fuente(f["url"])}">{e(f["titulo"])}</a></li>' for f in p.get("fuentes", []))
    if fuentes:
        sec.append(("De dónde salen los datos", f'<ul class="fuentes">{fuentes}</ul>'))
    cuerpo = "".join(f'<section class="bx-mas-sec"><h3>{e(t)}</h3>{c}</section>' for t, c in sec)
    # Va dentro de la rejilla, justo después de «A favor / En contra» y antes de «Comparar» (propietario, 7/12/2026).
    return (f'<details class="bx-card bx-mas" data-mas><summary>Más detalles'
            f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9.5l6 6 6-6"/></svg></summary>'
            f'<div class="bx-mas-cuerpo">{cuerpo}</div></details>')


def pag_producto(p, cat, sitio, cats, similares, hermanos=None):
    punt = p["_punt"]
    nota = media(punt)
    imgs = p["_imgs"]
    specs = p.get("specs") or {}
    alt = e(p.get("alt") or p["nombre"])
    thumbs = ""
    if len(imgs) > 1:
        thumbs = '<ul class="galeria-mini">' + "".join(
            f'<li><button type="button" data-galeria-src="{e(src)}" aria-label="Ver foto {i}"><img src="{e(src)}" alt="" loading="lazy" width="160" height="120"></button></li>'
            for i, src in enumerate(imgs, 1)) + "</ul>"
    tipo = specs.get("tipo")
    tipo = bx_corto(tipo.strip(), 34) if isinstance(tipo, str) and tipo.strip() and tipo != "—" else ""
    ic_tipo = CAMPOS_INFO.get("tipo", ("tipo",))[0]
    destacado = (p.get("destacado_editorial") or "").strip()
    if BX_PRECIO.search(destacado):  # «El más barato…»: la web no habla de precio; el chip se omite (el dato no se toca)
        destacado = ""
    chips_foto = (f'<span class="bx-flota bx-f1"><b aria-hidden="true"></b>{e(destacado)}</span>' if destacado else "") + (
        f'<span class="bx-flota bx-f2">{icono(ic_tipo)}{e(tipo)}</span>' if tipo else "")
    foto = (f'<section class="bx-card bx-foto{" bx-con-mini" if thumbs else ""} rev"{bx_rev(2)} data-foto aria-label="Fotos del producto">'
            f'<div class="bx-plato" data-plato><span class="bx-malla" aria-hidden="true"></span>'
            f'<img class="bx-img" src="{e(imgs[0])}" alt="{alt}" width="760" height="760" fetchpriority="high" data-galeria-main>'
            f'<span class="bx-brillo" aria-hidden="true"></span></div><span class="bx-sombra" aria-hidden="true"></span>'
            f'{chips_foto}{thumbs}</section>')

    aviso_ej = ('<p class="aviso-ejemplo">Producto de ejemplo para enseñar cómo queda la web. Revisa los datos antes de publicarla.</p>'
                if p.get("ejemplo") else "")
    video = ""
    if p.get("video_url"):
        video = f'<p class="bx-video"><a class="btn btn-sec" href="{e(p["video_url"])}" target="_blank" rel="noopener">Ver nuestro vídeo{ICONO_EXT}</a></p>'
    marca, variante = p.get("marca", ""), p.get("variante")
    linea_marca = " · ".join(x for x in (marca, variante) if x)
    marca_html = (f'<p class="bx-marca rev">{e(marca)}{f"<i aria-hidden=true></i><span>{e(variante)}</span>" if marca and variante else (e(variante) if variante else "")}</p>'
                  if linea_marca else "")
    regalo = chapa_regalo(p)
    largo = len(p["nombre"])
    tam = "" if largo <= 18 else " bx-h1-m" if largo <= 28 else " bx-h1-l"
    h1 = f'<h1 class="bx-h1{tam}">{bx_palabras(p["nombre"])}</h1>'
    sec_comparar = f'<a class="btn btn-sec btn-grande bx-btn-sec" href="comparador.html#c={e(p["id"])}" data-comparar="{e(p["id"])}" data-cat="{e(cat["id"])}">+ Añadir al comparador</a>'
    cabecera = f"""<header class="bx-cab">
    <div>
      {marca_html}
      {h1}
      {aviso_ej}
      {f'<p class="bx-regalo">{regalo}</p>' if regalo else ''}
    </div>
    <div class="bx-acc rev"{bx_rev(1)}>
      <div class="bx-acc-fila">{boton_amazon_gotas(p)}{sec_comparar}</div>
      {bloque_versiones(p)}
      <p class="bx-aviso">Enlace de afiliado: si compras, ganamos una pequeña comisión sin coste extra para ti.</p>
      {video}
    </div>
  </header>"""

    cifras = "".join(bx_cifras(p, cat))
    n_cifras = cifras.count("bx-card bx-tile")
    datos, corta = bx_datos(p, cat)
    comparar = comparar_con_html(p, hermanos, clase="bx-card bx-comp bx-ancho rev")
    # Sin la bola azul que flotaba (el revisor la marcaba como adorno) y con el nombre como título h2:
    # se ve igual y el revisor no pide más interlineado (propietario, 8/12/2026: «Sí, aplícalos»).
    cta = (f'<section class="bx-card bx-cta rev" aria-label="Ver precio en Amazon">'
           f'<h2 class="bx-cta-t">{f"<small>{e(linea_marca)}</small>" if linea_marca else ""}{e(p["nombre"])}</h2>'
           f'<div class="bx-acc-fila">{boton_amazon_gotas(p)}{sec_comparar}</div></section>')
    grid = f"""<div class="bx-grid bx-n{n_cifras}">
    {foto}
    {bx_nota(nota)}
    {bx_criterios(cat, punt, p)}
    {cifras}
    {datos}
    {bx_pros_contras(p, corta)}
    {bx_mas_detalles(p, cat, punt)}
    {comparar}
    {cta}
  </div>"""
    sim = "".join(bx_parecido(s, etq, p, cat, i) for i, (s, etq, _motivo) in enumerate(similares))
    sim_html = (f'<section class="envoltura bx-sim" aria-labelledby="bx-sim-t"><h2 id="bx-sim-t">Parecidos</h2>'
                f'<div class="bx-sim-grid">{sim}</div></section>' if sim else "")
    ld = {
        "@context": "https://schema.org", "@type": "Product",
        "name": p["nombre"], "brand": {"@type": "Brand", "name": p.get("marca", "")},
        "image": imgs[0] if not imgs[0].endswith(".svg") else None, "sku": p.get("asin"),
        "description": p.get("resumen") or None,
        "review": {"@type": "Review", "author": {"@type": "Organization", "name": sitio["nombre"]},
                   "reviewRating": {"@type": "Rating", "ratingValue": nota, "bestRating": 10, "worstRating": 0},
                   # Pros y contras: Google los puede enseñar en el resultado de búsqueda.
                   **{clave: {"@type": "ItemList", "itemListElement": [
                       {"@type": "ListItem", "position": i, "name": x} for i, x in enumerate(p[campo], 1)]}
                      for clave, campo in (("positiveNotes", "pros"), ("negativeNotes", "contras")) if p.get(campo)},
                   } if nota is not None else None,
    }
    ld = {k: v for k, v in ld.items() if v is not None}
    cuerpo = f"""
<div class="bx" data-bx>
<div class="bx-progreso" data-bx-progreso aria-hidden="true"></div>
<nav class="migas envoltura" aria-label="Estás en"><a href="index.html">Inicio</a> › <a href="categoria-{seccion_de(p)['id']}.html">{e(seccion_de(p)['corto'])}</a> › {migas_apartado(p, cat)}<span>{e(p['nombre'])}</span></nav>
<article class="ficha envoltura bx-ficha" data-ficha="{e(p['id'])}">
  {cabecera}
  {grid}
  {FILTRO_GOTAS}
</article>
{sim_html}
<div class="barra-movil bx-barra">{boton_amazon(p, "btn btn-amazon btn-grande")}</div>
</div>
"""
    desc = f"{p['nombre']}: análisis, ficha técnica, gráfico de valoración, pros y contras. {p.get('resumen','')}"[:158]
    return pagina(f"{p['nombre']}: análisis y ficha técnica | {sitio['nombre']}", desc, cuerpo, sitio, cats,
                  canonical=f"producto-{p['id']}.html", activo=seccion_de(p)["id"], jsonld=ld)


def bx_palabras(texto):
    """El título, palabra a palabra, para que entren una tras otra."""
    return " ".join(f'<span class="pal" style="--w:{i}">{e(w)}</span>' for i, w in enumerate(texto.split()))


def alternativas(p, mismos, n=3):
    """Hasta 3 alternativas con motivo: mejor nota, más barata y de precio parecido
    (del mismo apartado). Si faltan datos, se completa con los más parecidos.
    `mismos` ya viene ordenado: primero su apartado y, dentro, por precio cercano."""
    nota_p, precio_p = media(p["_punt"]), p.get("precio")
    hermanos = [s for s in mismos if p.get("subcategoria") and s.get("subcategoria") == p["subcategoria"]]
    out, usados = [], set()

    def poner(s, etiqueta, motivo):
        out.append((s, etiqueta, motivo))
        usados.add(s["id"])

    # Mejor nota: el de nota más alta, si supera a este.
    con_nota = [s for s in hermanos if media(s["_punt"]) is not None]
    if nota_p is not None and con_nota:
        s = max(con_nota, key=lambda x: (media(x["_punt"]), -(x.get("precio") or 1e9)))
        if media(s["_punt"]) > nota_p:
            poner(s, "Mejor nota", f"{nota_txt(media(s['_punt']))} frente a {nota_txt(nota_p)}")
    # Más barata: entre las que cuestan menos, la de mejor nota.
    if precio_p is not None:
        baratas = [s for s in hermanos if s["id"] not in usados and s.get("precio") is not None and s["precio"] < precio_p]
        if baratas:
            s = max(baratas, key=lambda x: (media(x["_punt"]) if media(x["_punt"]) is not None else -1, -x["precio"]))
            poner(s, "Cuesta menos", f"{euros(precio_p - s['precio'])} menos")
    # Precio parecido: la más cercana en precio que no haya salido ya.
    if precio_p is not None:
        cerca = [s for s in hermanos if s["id"] not in usados and s.get("precio") is not None]
        if cerca:
            s = min(cerca, key=lambda x: abs(x["precio"] - precio_p))
            dif = abs(s["precio"] - precio_p)
            poner(s, "Precio parecido", "Mismo precio" if dif < 1 else f"{euros(dif)} de diferencia")
    for s in mismos:
        if len(out) >= n:
            break
        if s["id"] not in usados:
            poner(s, "Del mismo apartado" if s in hermanos else "Parecido", "")
    return out[:n]


AP_URL = {}  # id de apartado -> su página (la pone main())


def url_apartado(ap_id, sec):
    return AP_URL.get(ap_id) or f"categoria-{sec['id']}.html#ap-{ap_id}"


def migas_apartado(p, cat):
    s = subcat_de(p, cat)
    sec = seccion_de(p)
    # Si la sección es solo este apartado, no se repite en la ruta.
    if not s or AP_URL.get(s["id"]) == f"categoria-{sec['id']}.html":
        return ""
    return f'<a href="{e(url_apartado(s["id"], sec))}">{e(s["nombre"])}</a> › '


def por_nota(prods):
    """Mejor nota primero; a igual nota, el más barato y, al final, por id (orden estable); sin nota, al final."""
    return sorted(prods, key=lambda p: (-(media(p["_punt"]) or -1), p.get("precio") is None, p.get("precio") or 0, p.get("id") or ""))


def apartados_con_productos(sec, prods, cats):
    """[(apartado, categoría, sus productos)] en el orden de la sección; solo los que tienen productos."""
    out = []
    for s, cat in entradas_ap(sec):
        suyos = [p for p in prods if p["categoria"] == cat["id"] and subcat_de(p, cat) is s]
        if suyos:
            out.append((s, cat, suyos))
    for cid, cat in cats.items():
        if SECCION_CAT.get(cid) is sec:
            sueltos = [p for p in prods if p["categoria"] == cid and not subcat_de(p, cat)]
            if sueltos:
                out.append(({"id": f"{cid}-otros", "nombre": f"Otros de {cat['corto'].lower()}"}, cat, sueltos))
    return out


# --------------------------------------------------------------------------- #
# Filtros de cada apartado (columna de la izquierda). Todo sale de los datos:
# precio, gama, marca y los datos técnicos del apartado que sirven para filtrar.
# --------------------------------------------------------------------------- #
FILTRO_MAX_OPCIONES = 8  # un dato de texto con más opciones distintas no se ofrece como filtro
SI_NO = {"Sí", "No", "Opcional"}


def opcion_texto(v):
    """Valor de un dato de texto convertido en opción de filtro («Sí», «No», el texto corto) o None."""
    if v is None or v == "":
        return None
    if v is False:
        return "No"
    if v is True:
        return "Sí"
    t = str(v).strip()
    tl = t.lower()
    if tl.startswith("no aplica"):
        return None
    if re.match(r"^sí\b", tl):
        return "Sí"
    if re.match(r"^no\b", tl):
        return "No"
    if tl.startswith("opcional"):
        return "Opcional"
    return t[:1].upper() + t[1:] if len(t) <= 40 else None


def es_numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def fecha_nuevo(p):
    """Para «Más nuevo»: la fecha de lanzamiento si algún día se añade («lanzamiento»), si no, la de alta en la web."""
    return str(p.get("lanzamiento") or p.get("alta") or "")


def num_es(v):
    """Número en español: coma decimal y punto de miles (6,3 · 5.000 · 12)."""
    t = f"{round(float(v), 2):,.2f}".rstrip("0").rstrip(".")
    return t.replace(",", "·").replace(".", ",").replace("·", ".")


def con_unidad(texto, unidad):
    """«8 GB», «5.000 mAh», pero «6,3″» (las pulgadas van pegadas)."""
    if not unidad:
        return texto
    return f"{texto}{unidad}" if unidad in ('"', "″") else f"{texto} {unidad}"


VALORES_EN_CASILLAS = 5          # un dato de número con 5 valores distintos o menos: una casilla por valor
PASOS_REDONDOS = (5, 2.5, 2, 1)  # los cortes de los tramos caen en múltiplos de estos × 10ⁿ


def _cuentas_tramos(vals, cortes):
    lims = [None] + list(cortes) + [None]
    return [sum(1 for v in vals if (lo is None or v > lo) and (hi is None or v <= hi)) for lo, hi in zip(lims, lims[1:])]


def tramos_de(valores, unidad="", cortes=None):
    """Tramos de un dato de número: [(etiqueta, desde sin incluir o None, hasta incluido o None)].
    Sin `cortes`: 3 tramos (4 con 12 valores distintos o más), partidos por el número de productos
    y con cortes redondos (múltiplos de 5, 2,5, 2 o 1 × 10ⁿ): de todos los pasos que no dejan tramos vacíos,
    el que deja el tramo más lleno lo más pequeño posible; a igualdad, el paso más grande (el más redondo).
    Los tramos no se pisan: el del medio empieza en su primer valor real («Hasta 6,5″ · De 6,7 a 6,8″»)."""
    vals = sorted(float(v) for v in valores if es_numero(v))
    if cortes is None:
        distintos = sorted(set(vals))
        if len(distintos) < 2:
            return []
        k = 4 if len(distintos) >= 12 else 3
        crudos = [vals[math.ceil(i * len(vals) / k) - 1] for i in range(1, k)]
        # Cada corte, justo detrás de su valor o justo delante (si muchos productos comparten ese valor, cambia mucho)
        pos = {v: i for i, v in enumerate(distintos)}
        candidatos = [sorted({c} | ({distintos[pos[c] - 1]} if pos[c] else set())) for c in crudos]
        rango = distintos[-1] - distintos[0]
        exp = math.floor(math.log10(rango))
        mejor, nota_mejor = [], None
        for n in range(exp, exp - 4, -1):
            for m in PASOS_REDONDOS:
                paso = m * 10 ** n
                if paso > rango / 2:
                    continue
                for combo in itertools.product(*candidatos):
                    cs = sorted({round(round(c / paso) * paso, 6) for c in combo})
                    cs = [c for c in cs if distintos[0] <= c < distintos[-1]]
                    cuentas = _cuentas_tramos(vals, cs) if cs else [0]
                    if 0 in cuentas:
                        continue
                    nota = (-len(cs), max(cuentas))  # más tramos y, luego, el más lleno lo menos lleno posible
                    if nota_mejor is None or nota < nota_mejor:
                        mejor, nota_mejor = cs, nota
        cortes = mejor or [distintos[-2]]
    cortes = sorted(cortes)

    def medio(a, b):
        desde = next((v for v in vals if a < v <= b), a)
        return con_unidad(num_es(b), unidad) if desde == b else f"De {num_es(desde)} a {con_unidad(num_es(b), unidad)}"
    etiquetas = ([f"Hasta {con_unidad(num_es(cortes[0]), unidad)}"]
                 + [medio(a, b) for a, b in zip(cortes, cortes[1:])]
                 + [f"Más de {con_unidad(num_es(cortes[-1]), unidad)}"])
    lims = [None] + cortes + [None]
    return [(et, lo, hi) for et, lo, hi in zip(etiquetas, lims, lims[1:])]


# Familias de procesador que se reconocen (lo demás no entra en el filtro «Procesador»)
FAMILIAS_PROCESADOR = [(r"snapdragon", "Snapdragon"), (r"exynos", "Exynos"), (r"\bapple\b", "Apple"),
                       (r"tensor", "Google Tensor"), (r"mediatek|dimensity|helio", "MediaTek"),
                       (r"\bintel\b", "Intel"), (r"\bamd\b|ryzen", "AMD"), (r"nvidia|tegra", "NVIDIA")]


def agrupar_opcion(campo_id, valor):
    """La opción de filtro de un valor. Sistema: Android / iOS (iPhone) / iPadOS / Google TV o la
    primera palabra; procesador: su familia (Snapdragon, Exynos, Apple…). Lo demás, como `opcion_texto`."""
    if campo_id == "sistema" and isinstance(valor, str) and valor.strip():
        t = valor.strip()
        tl = t.lower()
        if "ipados" in tl:
            return "iPadOS"
        if re.search(r"\bios\b", tl):
            return "iOS (iPhone)"
        if "google tv" in tl:
            return "Google TV"
        if re.search(r"android|one ui|hyperos", tl):
            return "Android"
        if "windows" in tl:
            return "Windows"
        # Textos largos (descripciones de altavoces y barras de sonido) no son un sistema
        return t.split()[0] if len(t) <= 20 else None
    if campo_id == "procesador" and isinstance(valor, str):
        tl = valor.lower()
        return next((nombre for patron, nombre in FAMILIAS_PROCESADOR if re.search(patron, tl)), None)
    return opcion_texto(valor)


def filtro_campo(c, prods):
    """Un dato técnico convertido en filtro de casillas, o None si no sirve para filtrar.
    {"clave", "etiqueta", "id", "opciones": [(valor, n)], "valor_de": {id de producto: valor}, "si_no"}.
    Claves: v:<id> (número con pocos valores: una casilla por valor), r:<id> (número con muchos: tramos),
    t:<id> (texto o sí/no, agrupado con `agrupar_opcion`)."""
    cid = c["id"]
    vals = {p["id"]: (p.get("specs") or {}).get(cid) for p in prods}
    base = {"etiqueta": c["etiqueta"], "id": cid, "si_no": False}
    if c.get("tipo") == "numero":
        unidad = "″" if c.get("unidad") == '"' else (c.get("unidad") or "")
        nums = {pid: float(v) for pid, v in vals.items() if es_numero(v)}
        distintos = sorted(set(nums.values()))
        if len(nums) < 2 or len(distintos) < 2:
            return None
        if len(distintos) <= VALORES_EN_CASILLAS and not c.get("tramos"):
            valor_de = {pid: con_unidad(num_es(v), unidad) for pid, v in nums.items()}
            orden = [con_unidad(num_es(v), unidad) for v in distintos]
            clave = "v:" + cid
        else:
            tramos = tramos_de(list(nums.values()), unidad, c.get("tramos"))
            valor_de = {pid: next(et for et, lo, hi in tramos if (lo is None or v > lo) and (hi is None or v <= hi))
                        for pid, v in nums.items()}
            orden = [et for et, _, _ in tramos]
            clave = "r:" + cid
        cuenta = {o: sum(1 for x in valor_de.values() if x == o) for o in orden}
        opciones = [(o, n) for o, n in cuenta.items() if n]
        if len(opciones) < 2:
            return None
        return {**base, "clave": clave, "opciones": opciones, "valor_de": valor_de}
    valor_de = {}
    for pid, v in vals.items():
        o = agrupar_opcion(cid, v)
        if o:
            valor_de[pid] = o
    ops = {}
    for o in valor_de.values():
        ops[o] = ops.get(o, 0) + 1
    total = sum(ops.values())
    if ops and set(ops) <= SI_NO:
        # Sí/no: una casilla «Sí», si hay alguno que sí y alguno que no o sin dato.
        if ops.get("Sí") and ops["Sí"] < len(prods) and len(prods) >= 3:
            return {**base, "clave": "t:" + cid, "opciones": [("Sí", ops["Sí"])], "valor_de": valor_de, "si_no": True}
        return None
    if 2 <= len(ops) <= FILTRO_MAX_OPCIONES and total >= 3 and len(ops) < total:
        return {**base, "clave": "t:" + cid, "opciones": sorted(ops.items(), key=lambda kv: (-kv[1], kv[0])), "valor_de": valor_de}
    return None


# --------------------------------------------------------------------------- #
# Filtros: una sola receta para todos los listados (apartado, sección y rebajas).
# Mejora 2 de la revisión de organización (5/12/2026): cada regla, escrita una vez; app.js solo la aplica.
# --------------------------------------------------------------------------- #

def descuento(p):
    """Lo que baja una rebaja vigente (0.25 = −25 %), o 0 si no está en oferta. Para ordenar y filtrar; el
    número que se enseña, en pct_rebaja()."""
    return round((p["precio_antes"] - p["precio"]) / p["precio_antes"], 4) if en_oferta(p) else 0


def pct_rebaja(p):
    """El «−N %» que se enseña de una rebaja vigente (0 si no está en oferta): el mismo en la tarjeta, la ficha y
    la columna «Rebajas ahora». Se redondea una sola vez (redondeando descuento() salía a veces un punto más), y un ,5
    justo sube, como Math.round del comparador (app.js) y del panel; round() de Python lo bajaba (12,5 → 12)."""
    return int(100 * (p["precio_antes"] - p["precio"]) / p["precio_antes"] + 0.5) if en_oferta(p) else 0


def ficha_filtro(p, f):
    """Lo que app.js necesita de un producto para filtrar y ordenar un listado (va en #datos-filtros).
    f: el valor de cada filtro («ap», datos técnicos…). Aquí se añade la Nota Nexora («c:_nota»), que no
    tienen los «Sin valorar». La fecha de lanzamiento («lanz») va siempre que el producto la tenga: así
    «Fecha de lanzamiento», que opciones_orden() enciende si algún producto la tiene, siempre tiene con qué
    ordenar (sin fecha, app.js la toma por vacía y el producto va al final)."""
    nota = media(p["_punt"])
    if nota is not None and not p.get("_sin_valorar"):
        f = {**f, "c:_nota": nota}
    if gama_web(p):
        f = {**f, "g:gama": gama_web(p)}
    d = {"precio": p.get("precio"), "nota": nota, "marca": p.get("marca") or "—", "nuevo": fecha_nuevo(p),
         "f": f, "nombre": p.get("nombre") or "", "desc": descuento(p)}
    if p.get("lanzamiento"):
        d["lanz"] = p["lanzamiento"]
    return d


# «Ordenar por» (4/12/2026, idea de Kimovil). Reglas del propietario, las mismas en todos los listados:
# - «Más baratos» y «Más caros», sí («permito poner más barato y más caro»), pero solo con precios.
# - «Más vendidos», no sale.
# - Lo que aún no tiene datos sale apagado y dice «aún no disponible».
NO_DISPONIBLE = " (aún no disponible)"


def opciones_orden(prods, precios, criterios=(), es_movil=False, primero=None):
    """Las opciones de «Ordenar por» de un listado. primero: la que va arriba y sale elegida, si se puede
    usar (en rebajas, «descuento»). AnTuTu solo en Móviles."""
    hay_rebaja = any(en_oferta(p) for p in prods)
    ops = [("nota", '<option value="nota">Mejor nota</option>')]
    if precios:
        ops += [("precio-asc", '<option value="precio-asc">Más baratos</option>'),
                ("precio-desc", '<option value="precio-desc">Más caros</option>')]
    ops.append(("nuevo", '<option value="nuevo">Más nuevos en la web</option>'))
    ops.append(("lanzamiento", '<option value="lanzamiento">Fecha de lanzamiento</option>'
                if any(p.get("lanzamiento") for p in prods) else f"<option disabled>Fecha de lanzamiento{NO_DISPONIBLE}</option>"))
    if precios:
        ops.append(("descuento", '<option value="descuento">Más rebajados</option>' if hay_rebaja
                    else "<option disabled>Más rebajados (ninguno rebajado ahora)</option>"))
    ops += [("crit-" + ej["id"], f'<option value="crit-{e(ej["id"])}">Nota en {e(ej["etiqueta"].lower())}</option>')
            for ej in criterios]
    ops.append(("", f"<option disabled>Más deseados{NO_DISPONIBLE}</option>"))
    if es_movil:
        ops.append(("", f"<option disabled>AnTuTu{NO_DISPONIBLE}</option>"))
    ops.append(("", f"<option disabled>Mejor valorados por usuarios{NO_DISPONIBLE}</option>"))
    if primero and any(k == primero and "disabled" not in h for k, h in ops):
        ops.sort(key=lambda o: o[0] != primero)  # la sube sin cambiar el orden de las demás
    return "".join(h for _, h in ops)


def marco_filtros(bloques, total, busca=True):
    """La columna de filtros, con el mismo marco en todos los listados: arriba «Filtros · N puestos»,
    «Limpiar todo» y cerrar; dentro, «Buscar un filtro» (si busca) y los bloques; abajo, «Limpiar todo»
    y «Ver N productos». Lo maneja app.js (safe("filtros"))."""
    busca_html = (f"""
    <div class="filtros-busca">{buscador("busca-filtro", "Buscar un filtro", "data-buscar-filtro")}
      <p class="filtro-pista" data-filtro-nada hidden>Ningún filtro se llama así.</p></div>""" if busca else "")
    return f"""<aside class="filtros" id="filtros" data-filtros aria-label="Filtros">
  <div class="filtros-cabeza">
    <h2>{icono("filtros")}Filtros<span class="filtros-puestos" data-filtros-puestos hidden></span></h2>
    <button type="button" class="enlace-boton" data-filtros-limpiar hidden>Limpiar todo</button>
    <button type="button" class="filtros-cerrar" data-filtros-cerrar aria-label="Cerrar filtros">{icono("cerrar")}</button>
  </div>
  <div class="filtros-cuerpo">{busca_html}
    {"".join(bloques)}
  </div>
  <div class="filtros-pie"><button type="button" class="btn btn-sec" data-filtros-limpiar hidden>Limpiar todo</button><button type="button" class="btn btn-prim" data-filtros-cerrar>Ver <span data-filtros-total>{total}</span> productos</button></div>
</aside>"""


def filtros_de(s, cat, prods):
    """Qué filtros tiene sentido ofrecer en este apartado y los datos de cada producto para filtrar.
    Devuelve (filtros de datos técnicos —ver `filtro_campo`—, criterios, datos). Solo datos de productos.json."""
    campos = campos_de(cat, prods[0])  # los del apartado, si tiene propios
    orden = claves_de(prods[0], cat) + [c for c in campos if c not in claves_de(prods[0], cat)]
    filtros = [f for f in (filtro_campo(campos[cid], prods) for cid in orden) if f]
    criterios = [ej for ej in cat["ejes"] if sum(1 for p in prods if p["_punt"].get(ej["id"]) is not None) >= 2]
    datos = {}
    for p in prods:
        f = {}
        for fc in filtros:
            if p["id"] in fc["valor_de"]:
                f[fc["clave"]] = fc["valor_de"][p["id"]]
        for ej in criterios:
            v = p["_punt"].get(ej["id"])
            if v is not None:
                f["c:" + ej["id"]] = v
        if p.get("_ap"):
            f["ap"] = p["_ap"]
        datos[p["id"]] = ficha_filtro(p, f)
    return filtros, criterios, datos


def casilla(grupo, valor, texto, n, extra="", ico=""):
    return (f'<li><label class="opcion"><input type="checkbox" data-f="{e(grupo)}" value="{e(valor)}">'
            f'{icono(ico, "ico ico-opcion") if ico else ""}'
            f'<span class="opcion-texto">{texto}{extra}</span><span class="cuenta" data-cuenta>{n}</span></label></li>')


OPCIONES_A_LA_VISTA = 8  # con más, la lista va en una caja con barra para bajar (styles.css > .opciones-largas)


def lista_larga(n):
    """Clase de una lista de casillas con n opciones: con muchas, caja con barra para bajar con la rueda o el
    dedo (unas 7 a la vista en el ordenador; en el móvil, la lista entera)."""
    return " opciones-largas" if n > OPCIONES_A_LA_VISTA else ""


def filtro_marca(prods, sigue=False):
    """Filtro «Marca»: casillas en lista, las de más productos primero; con muchas, buscador y caja con barra
    para bajar (el propietario, 5/12/2026, con una captura: antes había «Ver N más»). Con `sigue` (página de
    una sección) sigue a la categoría: al elegir apartados, solo sus marcas (app.js). Con una sola marca, nada."""
    marcas = {}
    for p in prods:
        m = p.get("marca") or "—"
        marcas[m] = marcas.get(m, 0) + 1
    if len(marcas) < 2:
        return ""
    ops = "".join(casilla("marca", m, e(m), n) for m, n in sorted(marcas.items(), key=lambda kv: (-kv[1], kv[0].lower())))
    largo = lista_larga(len(marcas))
    buscar = buscador("busca-marca", "Buscar marca", "data-marca-buscar", clase="marca-buscar") if largo else ""
    atr = ' data-sigue="ap"' if sigue else ""
    return (f'<fieldset class="filtro filtro-marca" data-marcas data-nombre="Marca"{atr}>'
            f'<legend class="filtro-titulo">{icono("tipo")}Marca</legend>'
            f'{buscar}<ul class="opciones opciones-marcas{largo}">{ops}</ul></fieldset>')


# Piezas del árbol de «Categoría» con casillas: las usan arbol_categorias (secciones) y arbol_marca (marcas).
# Sacadas de arbol_categorias el 6/12/2026 para que los dos árboles no se separen (app.js > pintarArbol los pinta igual).
def opcion_padre(texto, ids, n):
    """Fila padre del árbol: marca o desmarca de una vez los apartados `ids` (separados por espacios)."""
    return (f'<label class="opcion opcion-padre"><input type="checkbox" data-padre data-hijos="{e(ids)}">'
            f'<span class="opcion-texto">{texto}</span><span class="cuenta" data-cuenta-padre>{n}</span></label>')


def filas_arbol(grupos):
    """Filas del árbol, grupos = [(nodo con «corto», [(apartado, n)])]. Un nodo con un solo apartado es una casilla
    normal con el nombre del apartado; con varios, un padre con sus apartados dentro."""
    filas = ""
    for nodo, hijos in grupos:
        if len(hijos) == 1:
            ap, n = hijos[0]
            filas += casilla("ap", ap["id"], e(ap["nombre"]), n)
        else:
            lis = "".join(casilla("ap", ap["id"], e(ap["nombre"]), n) for ap, n in hijos)
            filas += (f'<li>{opcion_padre(e(nodo["corto"]), " ".join(ap["id"] for ap, _ in hijos), sum(n for _, n in hijos))}'
                      f'<ul class="opciones arbol-hijos">{lis}</ul></li>')
    return filas


def fieldset_arbol(filas):
    """El bloque «Categoría» del panel de filtros con las filas del árbol dentro."""
    return (f'<fieldset class="filtro filtro-arbol" data-arbol data-nombre="Categoría">'
            f'<legend class="filtro-titulo">{icono("multi")}Categoría</legend>'
            f'<ul class="opciones arbol">{filas}</ul></fieldset>')


def arbol_categorias(sec, aps, actual=None):
    """Categoría en árbol: sección → categoría → apartado, cada fila con su número.
    En la página de la sección: casillas (data-f="ap"); un padre (data-padre) marca o desmarca a sus hijos.
    En la página de un apartado (`actual`): las mismas filas como enlaces, con el actual marcado.
    Una categoría con un solo apartado es una sola fila. Sin dos apartados o más, no hay árbol."""
    if len(aps) < 2:
        return ""
    grupos = []  # [(categoría, [(apartado, n)])], en el orden de la sección
    for ap, c, suyos in aps:
        if grupos and grupos[-1][0] is c:
            grupos[-1][1].append((ap, len(suyos)))
        else:
            grupos.append((c, [(ap, len(suyos))]))
    total = sum(len(suyos) for _, _, suyos in aps)
    pag_sec = f"categoria-{sec['id']}.html"
    if actual is None:
        todos = " ".join(ap["id"] for ap, _, _ in aps)
        return fieldset_arbol(f'<li>{opcion_padre(e(sec["corto"]), todos, total)}'
                              f'<ul class="opciones arbol-hijos">{filas_arbol(grupos)}</ul></li>')

    def enlace(href, texto, n, clase=""):
        actual_attr = " aria-current=page" if clase == "actual" else ""
        return (f'<a class="opcion opcion-arbol {clase}" href="{e(href)}"{actual_attr}><span class="arbol-caja" aria-hidden="true"></span>'
                f'<span class="opcion-texto">{texto}</span><span class="cuenta">{n}</span></a>')
    filas = ""
    for c, hijos in grupos:
        if len(hijos) == 1:
            ap, n = hijos[0]
            filas += f'<li>{enlace(url_apartado(ap["id"], sec), e(ap["nombre"]), n, "actual" if ap["id"] == actual else "")}</li>'
        else:
            dentro = any(ap["id"] == actual for ap, _ in hijos)
            lis = "".join(f'<li>{enlace(url_apartado(ap["id"], sec), e(ap["nombre"]), n, "actual" if ap["id"] == actual else "")}</li>'
                          for ap, n in hijos)
            href = pag_sec + "#ap=" + ",".join(ap["id"] for ap, _ in hijos)
            filas += (f'<li>{enlace(href, e(c["corto"]), sum(n for _, n in hijos), "a-medias" if dentro else "")}'
                      f'<ul class="opciones arbol-hijos">{lis}</ul></li>')
    return (f'<nav class="filtro filtro-arbol" data-arbol data-nombre="Categoría" aria-label="Categorías de {e(sec["corto"])}">'
            f'<p class="filtro-titulo">{icono("multi")}Categoría</p>'
            f'<ul class="opciones arbol"><li>{enlace(pag_sec, e(sec["corto"]), total, "a-medias")}'
            f'<ul class="opciones arbol-hijos">{filas}</ul></li></ul></nav>')


def nombre_comun(etiquetas):
    """Nombre de un dato común a varias categorías que se llama distinto en cada una: las palabras con que
    empiezan todos («Sistema y apps» + «Sistema» → «Sistema»); si no comparten ninguna, el más corto."""
    trozos = [t.split() for t in etiquetas]
    comun = []
    for palabras in zip(*trozos):
        if any(p != palabras[0] for p in palabras):
            break
        comun.append(palabras[0])
    return " ".join(comun) or min(etiquetas, key=len)


def campos_seccion(aps):
    """Los datos técnicos en la página de una sección (salen al marcar apartados, lo hace app.js):
    - con un solo apartado marcado, los mismos filtros que en su página: clave «<clave>@<apartado>», «solo»;
    - con varios, los datos que tienen en común, con opciones sacadas de los productos de esos apartados."""
    out = []
    for ap, c, suyos in aps:
        for fc in filtros_de(ap, c, suyos)[0]:
            fc.update(clave=fc["clave"] + "@" + ap["id"], aps=[ap["id"]], solo=True)
            out.append(fc)
    por_campo, orden = {}, []
    for ap, c, suyos in aps:
        campos = campos_de(c, suyos[0])
        claves = claves_de(suyos[0], c)
        for cid in claves + [x for x in campos if x not in claves]:
            campo = campos[cid]
            if not any((p.get("specs") or {}).get(cid) not in (None, "") for p in suyos):
                continue
            k = (cid, campo.get("tipo"))
            if k not in por_campo:
                por_campo[k] = (campo, [], [], [])
                orden.append(k)
            por_campo[k][1].append(ap["id"])
            por_campo[k][2].extend(suyos)
            por_campo[k][3].append(campo["etiqueta"])
    for k in orden:
        campo, ids, suyos, etiquetas = por_campo[k]
        campo = {**campo, "etiqueta": nombre_comun(etiquetas)}  # el de una categoría no vale para las demás
        fc = filtro_campo(campo, suyos) if len(ids) >= 2 else None
        if fc:
            fc.update(aps=ids, solo=False)
            out.append(fc)
    return out


def panel_filtros(s, cat, prods, aps=None, sec=None, otros=None, arbol: str | None = None, notas_vacias: bool = True,
                  por_criterio: bool = True):
    """Columna de filtros, en este orden: buscador de filtros, categoría en árbol, marca, Nota Nexora,
    (precio, si la web enseña precios), un grupo plegado por cada dato técnico, notas por criterio y «sin dato».
    Con `aps` (página de una sección con varios apartados), los datos técnicos salen al elegir apartados.
    Páginas de marca (6/12/2026): `arbol` va en lugar del árbol de la sección y, con notas_vacias=False, no salen
    «7 o más» ni «8 o más» si ningún producto con nota llega (en Garmin no hay «8 o más»); si no queda más que
    «Todas», no sale el bloque «Nota Nexora». Con por_criterio=False no salen «Notas por criterio» ni, en «Ordenar»,
    «Nota en …» ni AnTuTu (§5.3; hace falta en la marca de un solo apartado: con varios, ya no salen).
    Devuelve (html del panel, datos de cada producto, opciones de «Ordenar»)."""
    if aps:
        criterios, datos = [], {}
        filtros = campos_seccion(aps)
        for ap, c, suyos in aps:
            for p in suyos:
                f = {"ap": ap["id"]}
                for fc in filtros:
                    if p["id"] in fc["valor_de"]:
                        f[fc["clave"]] = fc["valor_de"][p["id"]]
                datos[p["id"]] = ficha_filtro(p, f)
    else:
        filtros, criterios, datos = filtros_de(s, cat, prods)
    es_movil = not aps and any(isinstance(x, dict) and x.get("id") == "moviles" for x in (s, cat))
    if not por_criterio:  # página de una marca (§5.3): sin notas por criterio, ni en el panel ni en «Ordenar»
        criterios, es_movil = [], False
    # «Ordenar por» va en la barra de arriba del listado, no en el panel.
    ops_orden = opciones_orden(prods, PRECIOS, criterios, es_movil)
    bloques = []
    # 1. Categoría en árbol (sección → categoría → apartado; en una marca, arbol_marca)
    if arbol is not None:
        bloques.append(arbol)
    elif aps:
        bloques.append(arbol_categorias(sec, aps))
    elif otros and sec:
        bloques.append(arbol_categorias(sec, otros, s["id"]))
    # 1b. Gama (10/12/2026, dibujo gama-2026-12-10): abierta, justo debajo de la categoría
    por_gama = collections.Counter(gama_web(p) for p in prods)
    if any(por_gama[g] for g in GAMA_WEB):
        lis = "".join(casilla("g:gama", g, nombre, por_gama[g]) for g, (nombre, _) in GAMA_WEB.items() if por_gama[g])
        bloques.append(f'<details class="grupo-filtro filtro-gama" data-grupo-filtro data-nombre="Gama" open>'
                       f'<summary>{icono("barras")}<span>Gama</span><b class="grupo-n" data-grupo-n hidden></b>'
                       f'{icono("abajo", "ico ico-flecha")}</summary><div class="grupo-cuerpo"><ul class="opciones">{lis}</ul></div></details>')
    # 2. Marca (filtro_marca): en una sección sigue a la categoría
    marca = filtro_marca(prods, sigue=bool(aps))
    if marca:
        bloques.append(marca)
    # 3. Nota Nexora en pastillas
    notas = [d["f"]["c:_nota"] for d in datos.values() if "c:_nota" in d["f"]]
    # Con notas_vacias=False y ninguno de 7 o más, quedaría solo «Todas», que no filtra nada: entonces no sale
    if notas and (notas_vacias or max(notas) >= 7):
        pastillas = "".join(
            f'<label class="pastilla"><input type="radio" name="f-nota" data-f-nota value="{v}"{" checked" if v == "0" else ""}>'
            f'<span>{t}</span></label>' for v, t in (("0", "Todas"), ("7", "7 o más"), ("8", "8 o más"))
            if notas_vacias or max(notas) >= int(v))
        bloques.append(f'<fieldset class="filtro filtro-nota-pastillas" data-nombre="Nota Nexora">'
                       f'<legend class="filtro-titulo">{icono("estrella")}Nota Nexora</legend>'
                       f'<div class="pastillas">{pastillas}</div></fieldset>')
    # 4. Precio (solo si la web enseña precios): dos tiradores y dos cajas
    con_precio = [p["precio"] for p in prods if p.get("precio") is not None] if PRECIOS else []
    if len(con_precio) >= 2:
        lo, hi = int(math.floor(min(con_precio))), int(math.ceil(max(con_precio)))
        if hi <= lo:  # un solo precio: la barra va de 0 a ese precio
            lo = 0
        sin = len(prods) - len(con_precio)
        n_tramos = 14
        ancho = (hi - lo) / n_tramos or 1
        cuentas = [0] * n_tramos
        for v in con_precio:
            cuentas[min(n_tramos - 1, int((v - lo) / ancho))] += 1
        mayor = max(cuentas) or 1
        barritas = "".join(
            f'<i style="height:{max(4, round(100 * c / mayor)) if c else 0}%" data-de="{lo + i * ancho:.2f}" data-a="{lo + (i + 1) * ancho:.2f}"'
            f' title="{c} {"producto" if c == 1 else "productos"} entre {round(lo + i * ancho)} y {round(lo + (i + 1) * ancho)} €"></i>'
            for i, c in enumerate(cuentas))
        bloques.append(f"""<fieldset class="filtro filtro-doble filtro-precio-doble" data-doble-precio data-min="{lo}" data-max="{hi}" data-nombre="Precio">
  <legend class="filtro-titulo">{icono("euro")}Precio</legend>
  <div class="barritas barritas-filtro" data-precio-barritas aria-hidden="true">{barritas}</div>
  <div class="doble-pista">
    <input type="range" min="{lo}" max="{hi}" step="1" value="{lo}" data-extremo="min" aria-label="Precio mínimo">
    <input type="range" min="{lo}" max="{hi}" step="1" value="{hi}" data-extremo="max" aria-label="Precio máximo">
  </div>
  <div class="filtro-precio">
    <label><span>Desde</span><input type="number" inputmode="numeric" min="0" step="1" placeholder="{lo}" data-f-precio="min" aria-label="Precio desde, en euros"><i>€</i></label>
    <label><span>Hasta</span><input type="number" inputmode="numeric" min="0" step="1" placeholder="{hi}" data-f-precio="max" aria-label="Precio hasta, en euros"><i>€</i></label>
  </div>
  {f'<p class="rango-texto"><span class="rango-sin">{sin} sin precio confirmado</span></p>' if sin else ''}
</fieldset>""")
    # 5. Datos técnicos: un grupo plegado por dato (abierto solo si lleva algo puesto, lo hace app.js).
    # En una sección, cada grupo dice de qué apartados es (data-aps) y sale al elegirlos.
    grupos = []
    for fc in filtros:
        ic = CAMPOS_INFO.get(fc["id"], ("info", "otros"))[0]
        if fc["si_no"]:
            lis = casilla(fc["clave"], "Sí", "Sí", fc["opciones"][0][1])
        else:
            lis = "".join(casilla(fc["clave"], o, e(o), n) for o, n in fc["opciones"])
        de_aps = (f' data-aps="{e(" ".join(fc["aps"]))}"{" data-solo" if fc.get("solo") else ""} hidden'
                  if "aps" in fc else "")
        grupos.append(f'<details class="grupo-filtro" data-grupo-filtro data-nombre="{e(fc["etiqueta"])}"{de_aps}>'
                      f'<summary>{icono(ic)}<span>{e(fc["etiqueta"])}</span><b class="grupo-n" data-grupo-n hidden></b>'
                      f'{icono("abajo", "ico ico-flecha")}</summary><div class="grupo-cuerpo"><ul class="opciones">{lis}</ul></div></details>')
    if grupos:
        pista = ('<p class="filtro-pista" data-campos-pista>Elige una categoría y salen sus filtros: batería, tamaño, conexiones…</p>'
                 if aps else "")
        bloques.append(f'<div class="filtro filtro-grupos" data-campos>{pista}{"".join(grupos)}</div>')
    # 6. Nota mínima en cada criterio (no en Móviles: lo pidió el propietario el 4/12/2026)
    if criterios and not es_movil:
        pasos = [x / 2 for x in range(0, 21)]
        barras = ""
        for ej in criterios:
            rid = f"c-{ej['id']}"
            barras += f"""<div class="filtro-rango filtro-nota">
  <label for="{rid}">{e(ej["etiqueta"])}</label>
  <input type="range" id="{rid}" min="0" max="{len(pasos) - 1}" step="1" value="0" data-f="c:{e(ej['id'])}" data-modo="min"
    data-valores="{e(json.dumps(pasos))}" data-unidad="" data-etiqueta="{e(ej['etiqueta'])}">
  <output for="{rid}">Cualquiera</output>
</div>"""
        bloques.append(f'<div class="filtro filtro-grupos"><details class="grupo-filtro" data-grupo-filtro data-nombre="Notas por criterio"><summary>{icono("estrella")}'
                       f'<span>Notas por criterio</span><b class="grupo-n" data-grupo-n hidden></b>{icono("abajo", "ico ico-flecha")}</summary>'
                       f'<div class="grupo-cuerpo"><p class="filtro-pista">Nota mínima del editor, de 0 a 10, en cada criterio.</p>{barras}</div></details></div>')
    # 7. Productos a los que les falta el dato: no se esconden por eso (se puede cambiar)
    bloques.append("""<div class="filtro" data-nombre="Incluir los que no tienen el dato"><label class="opcion opcion-sola"><input type="checkbox" data-f-sindato checked>
  <span class="opcion-texto">Incluir los que no tienen el dato<small>Si a un producto le falta un dato, sigue saliendo aunque filtres por él («sin dato»).</small></span></label></div>""")
    return marco_filtros(bloques, len(prods)), datos, ops_orden


def columna_ofertas(prods):
    """Columna de la derecha: las rebajas vigentes del listado o, si no hay, la mejor calidad-precio.
    Solo datos confirmados (precio y precio de antes del panel; nota del editor)."""
    of = sorted([p for p in prods if en_oferta(p)], key=lambda p: -descuento(p))
    if of:
        titulo, lista = "Rebajas ahora", of[:5]
    else:
        cp = [p for p in prods if p.get("precio") and p["_punt"].get("calidad_precio") is not None]
        titulo, lista = "Mejor calidad-precio", sorted(cp, key=lambda p: (-p["_punt"]["calidad_precio"], p["precio"]))[:5]
    if not lista:
        return ""
    filas = []
    for p in lista:
        if en_oferta(p):
            dato = (f'<s>{e(euros(p["precio_antes"]))}</s> <b>{e(euros(p["precio"]))}</b>'
                    f' <span class="chapa chapa-oferta">−{pct_rebaja(p)} %</span>')
        else:
            dato = f'<b>{e(euros(p["precio"]))}</b> · {nota_txt(p["_punt"]["calidad_precio"])} en calidad-precio'
        filas.append(f'<li><a href="producto-{e(p["id"])}.html"><img src="{e(img_tarjeta(p))}" alt="" loading="lazy" width="56" height="56">'
                     f'<span><span class="lateral-nombre">{e(p["nombre"])}</span><small>{dato}</small></span></a></li>')
    mas = '<a class="mas" href="ofertas.html">Ver todas las rebajas</a>' if of else ""
    return (f'<aside class="lateral" aria-labelledby="lateral-titulo"><h2 id="lateral-titulo">{icono("euro")}{titulo}</h2>'
            f'<ul>{"".join(filas)}</ul>{mas}</aside>')


def atajos_html(s, datos):
    """Atajos de un toque encima del listado (esquema.json > apartado > "atajos": [{"nombre", "filtro"}]).
    «Todos» los quita. Un atajo cuyo filtro no tiene ningún producto no sale. Sin atajos, no hay fila.
    Un filtro puede ser de marca ({"marca": "Sony"}) y llevar varios valores ({"marca": ["Sony", "Apple"]})."""
    def tiene(d, k, v):
        valor = d.get("marca") if k == "marca" else d["f"].get(k)
        return valor in (v if isinstance(v, list) else [v])
    validos = []
    for a in (s or {}).get("atajos") or []:
        filtro = a.get("filtro") or {}
        if a.get("nombre") and filtro and all(any(tiene(d, k, v) for d in datos.values()) for k, v in filtro.items()):
            validos.append(a)
        else:
            avisar(f"Atajo «{a.get('nombre')}» de {s['id']}: ningún producto tiene ese filtro; no sale")
    if not validos:
        return ""
    return (f'<div class="atajos" role="group" aria-label="Atajos">{boton_atajo("Todos", {}, True)}'
            + "".join(boton_atajo(a["nombre"], a["filtro"]) for a in validos) + "</div>")


def boton_atajo(nombre, filtro, pulsado=False, n=None):
    """Un atajo de un toque: app.js (ponerAtajo) pone `filtro` al pulsarlo. Con `n`, lleva su cuenta (marcas, 6/12/2026)."""
    dato = json.dumps(filtro, ensure_ascii=False).replace("&", "&amp;").replace("'", "&#39;").replace("<", "&lt;")
    cuenta = f' <span class="cuenta">{n}</span>' if n is not None else ""
    return (f"<button type=\"button\" class=\"atajo\" data-atajo='{dato}' aria-pressed=\"{'true' if pulsado else 'false'}\">"
            f"{e(nombre)}{cuenta}</button>")


def listado_apartado(s, cat, prods, sec, aps=None, otros=None, nombre: str | None = None, atajos: str | None = None,
                     arbol: str | None = None, comparar: bool = True, lateral: bool = True, linea: dict | None = None,
                     clase: str = "", atributos: str = "", notas_vacias: bool = True, por_criterio: bool = True):
    """Barra de arriba (Filtros, buscar en la página, atajos, ordenar), filtros a la izquierda, tarjetas en el
    centro y rebajas a la derecha. En el móvil, barra fija abajo con «Ordenar» y «Filtrar».
    Con `aps`, el listado de toda una sección, con la categoría en árbol.
    Páginas de marca (6/12/2026; con los valores por defecto, todo sale como antes):
    - `nombre` va en «Buscar en …»; `atajos` (pastillas_marca) va en lugar de los atajos del apartado;
    - `arbol`, `notas_vacias` y `por_criterio` pasan a panel_filtros;
    - comparar=False quita «Comparar lado a lado»; lateral=False, la columna de la derecha (también con precios);
    - `linea` = {id del producto: texto que va en su tarjeta en vez de la marca};
    - `clase` se añade a las del div.listado y `atributos` va tal cual detrás de data-listado (con su espacio delante)."""
    panel, datos, ops_orden = panel_filtros(s, cat, prods, aps, sec, otros, arbol=arbol, notas_vacias=notas_vacias,
                                            por_criterio=por_criterio)
    cat_de = {p["id"]: c for _, c, suyos in aps for p in suyos} if aps else {}
    linea = linea or {}
    tarjetas = "".join(tarjeta(p, cat_de.get(p["id"], cat), {"punt": p["_punt"]}, linea=linea.get(p["id"]))
                       for p in por_nota(prods))
    dato_ap = "" if aps else f' data-apartado="{e(s["id"])}"'
    enlace_comparar = f"comparador.html#sec={e(sec['id'])}" if aps else f"comparador.html#ap={e(s['id'])}"
    boton_comparar = (f'<p class="centrado"><a class="btn btn-sec" href="{enlace_comparar}">Comparar lado a lado</a></p>'
                      if comparar else "")
    if nombre is None:
        nombre = sec["corto"] if aps else s["nombre"]
    if atajos is None:
        atajos = "" if aps else atajos_html(s, datos)
    return f"""
<div class="envoltura-ancha listado con-barra{" " + clase if clase else ""}" data-listado{atributos}{dato_ap}>
  <div class="listado-herramientas">
    <button type="button" class="btn-filtros" data-filtros-abrir aria-controls="filtros" aria-expanded="true">{icono("filtros")}Filtros <span class="contador" data-filtros-n hidden></span></button>
    {buscador("busca-lista", "Buscar en " + nombre, "data-buscar-lista", clase="buscar-lista")}
    {atajos}
    <label class="orden-arriba" for="orden"><span>Ordenar:</span><select id="orden" data-f-orden>{ops_orden}</select></label>
  </div>
  {panel}
  <div class="listado-resultados">
    <div class="filtros-activos" data-filtros-activos hidden></div>
    <div class="resultados-barra">
      <p class="resultados-total" aria-live="polite"><b data-filtros-total>{len(prods)}</b> <span data-filtros-palabra>productos</span></p>
    </div>
    <div class="rejilla rejilla-listado rejilla-compacta" data-rejilla-filtros>{tarjetas}</div>
    <div class="vacia" data-filtros-vacio hidden><p>Ningún producto cumple todos estos filtros.</p><p><button type="button" class="btn btn-sec" data-filtros-limpiar>Quitar filtros</button></p></div>
    {boton_comparar}
    <div class="franja-filtros" data-franja hidden>
      <p><b data-franja-filtros>0 filtros</b> · <span data-franja-productos>{len(prods)} productos</span></p>
      <button type="button" class="btn btn-sec btn-peq" data-filtros-copiar>{icono("enlace")}Copiar enlace de esta búsqueda</button>
    </div>
  </div>
  {columna_ofertas(prods) if lateral else ""}
  <div class="barra-movil" data-barra-movil>
    <label class="btn btn-sec barra-orden">{icono("ordenar")}Ordenar<select data-f-orden-movil aria-label="Ordenar">{ops_orden}</select></label>
    <button type="button" class="btn btn-prim" data-filtros-abrir aria-controls="filtros" aria-expanded="false">{icono("filtros")}Filtrar <span class="contador" data-filtros-n hidden></span></button>
  </div>
</div>
<script type="application/json" id="datos-filtros">{json_en_script(datos)}</script>"""


def nav_apartados(sec, aps, actual=None, todos=False):
    """Botones para saltar entre los apartados de una sección («Todos» = la página de la sección)."""
    if len(aps) < 2:
        return ""
    total = sum(len(suyos) for _, _, suyos in aps)
    chips = (f'<a class="chip" href="categoria-{e(sec["id"])}.html"{" aria-current=page" if actual is None else ""}>'
             f'Todos <span class="cuenta">{total}</span></a>' if todos else "") + "".join(
        f'<a class="chip" href="{e(url_apartado(s["id"], sec))}"{" aria-current=page" if actual == s["id"] else ""}>'
        f'{e(s["nombre"])} <span class="cuenta">{len(suyos)}</span></a>' for s, _, suyos in aps)
    return f'<nav class="apartados" aria-label="Apartados de {e(sec["corto"])}">{chips}</nav>'


def pag_apartado(sec, s, cat, prods, aps, sitio, cats, guias):
    """Página de un apartado: todos sus productos con filtros."""
    g_html = "".join(f'<a class="guia-enlace mas" href="guia-{e(g["slug"])}.html">Leer la guía: {e(g["titulo"])}</a>'
                     for g in guias if g["categoria"] == cat["id"])
    intro = s.get("intro") or cat.get("intro") or sec["intro"]
    migas = (f'<a href="index.html">Inicio</a> › <a href="categoria-{e(sec["id"])}.html">{e(sec["corto"])}</a> › '
             f'<span>{e(s["nombre"])}</span>')
    cuerpo = f"""
{cabeza_sec(sec, s['nombre'], intro, prods, migas=migas, extra=g_html + consejo_amigo(s['id']))}
{listado_apartado(s, cat, prods, sec, otros=aps)}"""
    titulo = f"{s['nombre']}: comparativa con filtros | {sitio['nombre']}"
    return pagina(titulo, intro[:158], cuerpo, sitio, cats, canonical=url_apartado(s["id"], sec), activo=sec["id"])


def pag_seccion(sec, prods, sitio, cats, guias):
    """Página de una sección del menú. Con un solo apartado, es directamente el listado con filtros;
    con varios, enseña cada apartado con sus mejores productos y un enlace a su página con filtros."""
    g_html = "".join(f'<a class="guia-enlace mas" href="guia-{e(g["slug"])}.html">Leer la guía: {e(g["titulo"])}</a>'
                     for g in guias if SECCION_CAT.get(g["categoria"]) is sec)
    titulo = f"{sec['nombre']}: comparativa y análisis | {sitio['nombre']}"
    url = f"categoria-{sec['id']}.html"
    if not prods:
        cuerpo = f"""
{cabeza_sec(sec, sec['nombre'], sec['intro'], migas=migas_sec(sec), chips=subcats_html(sec, url))}
<section class="envoltura">
  <div class="vacia"><p><strong>Próximamente.</strong> Estamos preparando esta categoría: muy pronto tendrás aquí las primeras comparativas.</p>{mientras_tanto(cats)}</div>
</section>"""
        return pagina(titulo, sec["intro"][:158], cuerpo, sitio, cats, canonical=f"categoria-{sec['id']}.html",
                      activo=sec["id"], extra_head=NOINDEX)  # vacía: que Google no la muestre aún
    aps = apartados_con_productos(sec, prods, cats)
    if len(aps) == 1:
        s, cat, suyos = aps[0]
        cuerpo = f"""
{cabeza_sec(sec, sec['nombre'], sec['intro'], suyos, migas=migas_sec(sec), extra=g_html + consejo_amigo(sec['id']), id_sec="ap-" + s['id'])}
{listado_apartado(s, cat, suyos, sec)}"""
        return pagina(titulo, sec["intro"][:158], cuerpo, sitio, cats, canonical=f"categoria-{sec['id']}.html", activo=sec["id"])
    todos = [p for _, _, suyos in aps for p in suyos]
    cuerpo = f"""
{cabeza_sec(sec, sec['nombre'], sec['intro'], todos, migas=migas_sec(sec), extra=g_html + consejo_amigo(sec['id']))}
{listado_apartado(aps[0][0], aps[0][1], todos, sec, aps=aps)}"""
    return pagina(titulo, sec["intro"][:158], cuerpo, sitio, cats, canonical=f"categoria-{sec['id']}.html", activo=sec["id"])


def pag_redireccion(sec, destino, sitio, cats, vacia=False, canonical=None):
    """Direcciones viejas (secciones de antes del 5/12/2026 y categorías de datos): llevan a la nueva.
    Con `vacia`, una categoría o subcategoría sin productos (desde el 10/12/2026): lleva a su categoría o a la portada."""
    if vacia:
        a_inicio = destino == "index.html"
        cuerpo = (f'<section class="envoltura texto"><h1>Aquí todavía no hay productos</h1>'
                  f'<p><a class="btn btn-prim" href="{e(destino)}">{"Ir al inicio" if a_inicio else "Ir a " + e(sec["nombre"])}</a></p></section>')
    else:
        cuerpo = f'<section class="envoltura texto"><h1>Esta sección se ha movido</h1><p><a class="btn btn-prim" href="{e(destino)}">Ir a {e(sec["nombre"])}</a></p></section>'
    return pagina(f"{sec['nombre']} | {sitio['nombre']}", sec["intro"][:158], cuerpo, sitio, cats,
                  canonical=canonical or f"categoria-{sec['id']}.html", activo=sec["id"],
                  extra_head=NOINDEX + f'<meta http-equiv="refresh" content="0; url={e(destino)}">\n')


# --------------------------------------------------------------------------- #
# Subcategorías de cada categoría del menú (5/12/2026): pastillas, menú grande,
# «Próximamente», zonas y «por X». Plan: 03-guia/plan-categorias-2026-12-05.md.
# --------------------------------------------------------------------------- #
CUENTA = {}  # id de subcategoría -> productos visibles (la pone main())
MEGA = [""]  # el menú de categorías, igual en todas las páginas (lo pone main())
ICONO_MENU = ('<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" '
              'stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>')


def id_entrada(x):
    return x.get("ap") or x.get("id") or x.get("enlace")


def nombre_entrada(x):
    if "ap" in x:
        return x.get("nombre") or APARTADO[x["ap"]][0]["nombre"]
    if "enlace" in x:
        t = x["enlace"]
        return APARTADO[t][0]["nombre"] if t in APARTADO else EXTRAS[t][0]["nombre"]
    return x["nombre"]


def url_entrada(x):
    return AP_URL.get(id_entrada(x)) or f"apartado-{id_entrada(x)}.html"


def subcats_html(sec, url_actual=""):
    """Fila de pastillas con las subcategorías de una categoría que tienen productos (desde el 10/12/2026, encargo
    de mejoras, las vacías ya no salen: antes iban en gris con «Pronto»)."""
    piezas = []
    for x in sec["_entradas"]:
        if "grupo" in x:
            continue
        n, url = CUENTA.get(id_entrada(x), 0), url_entrada(x)
        actual = " aria-current=page" if url == url_actual else ""
        if n:
            piezas.append(f'<a class="chip subcat" href="{e(url)}"{actual}>{e(nombre_entrada(x))} <span class="cuenta">{n}</span></a>')
    if not piezas:
        return ""
    return f'<nav class="apartados" data-subcats aria-label="Subcategorías de {e(sec["corto"])}">{"".join(piezas)}</nav>'


def foto_menu(prods):
    """El mejor valorado de una lista que tiene foto propia (el mismo orden que «Mejor nota» del listado); si
    ninguno tiene nota, el primero con foto. None si no hay foto."""
    for p in con_foto_y_nota(prods) + por_nota(prods):
        if not p["_imgs"][0].endswith("-pendiente.svg"):
            return p
    return None


def mega_columnas(sec):
    """Las subcategorías de una categoría en columnas: [(título o "", [(entrada, n)])] según sus separadores
    «grupo» (sin separador, una sola columna), y las que no tienen productos aparte, para «Próximamente»."""
    grupos, vacias = [("", [])], []
    for x in sec["_entradas"]:
        if "grupo" in x:
            grupos.append((x["grupo"], []))
            continue
        n = CUENTA.get(id_entrada(x), 0)
        (grupos[-1][1] if n else vacias).append((x, n))
    return [g for g in grupos if g[1]], vacias


def mega_html(productos):
    """Menú de categorías (opción 3 del dibujo, 7/12/2026): a la izquierda las 12 como tarjetas con tinte y la foto
    de su mejor valorado sobre blanco; a la derecha, la categoría elegida con sus subcategorías en columnas (según
    sus grupos). Desde el 10/12/2026 (encargo de mejoras) solo salen las categorías y subcategorías con productos. En el móvil, primero las 12 y luego las de la
    elegida (app.js, safe("menu")). Las fotos llevan `data-src` y no `src`: Chrome baja las `loading=lazy` de un menú escondido si
    la hoja de estilos aún no ha llegado al leer la página; app.js les pone el `src` la primera vez que se abre el menú."""
    izq, der = [], []
    for k, s in enumerate(secciones_con_productos()):  # sin las vacías (encargo de mejoras, 10/12/2026)
        tinta = tinte_seccion(s["id"])
        n = s.get("_n", 0)
        top = foto_menu([p for p in productos if seccion_de(p) is s]) if n else None
        amb = foto_categoria(s["id"], mini=True) if n else None
        if amb:  # la foto de ambiente de la portada (9/12/2026, el propietario: «mete esas también en el botón de categoría»)
            foto = (f'<span class="mega-foto mega-foto-amb"><img data-src="{e(amb)}" alt="" width="400" height="400" '
                    f'loading="lazy" decoding="async"></span>')
        elif top:
            foto = (f'<span class="mega-foto"><img data-src="{e(top["_imgs"][0])}" alt="{e(top["nombre"])}" width="800" height="800" '
                    f'loading="lazy" decoding="async"></span>')
        else:
            foto = '<span class="mega-foto mega-foto-vacia" aria-hidden="true"><span class="mega-punto"></span></span>'
        cuenta = "Pronto" if not n else "1 producto" if n == 1 else f"{n} productos"
        izq.append(f'<li style="--k:{k}"><a class="mega-cat{"" if n else " mega-cat-pronto"}" href="categoria-{e(s["id"])}.html" '
                   f'data-mega-cat="{e(s["id"])}" style="{tinta}" aria-label="{e(s["corto"])}, {e(cuenta.lower())}">{foto}'
                   f'<span class="mega-cat-nombre">{e(s["corto"])}</span><span class="mega-cat-n">{cuenta}</span></a></li>')
        grupos, _vacias = mega_columnas(s)
        cols = ""
        if grupos:
            bloques = []
            for titulo, lista in grupos:
                etq = f'<h3 class="mega-g-etq">{e(titulo)}</h3>' if titulo else '<div class="mega-g-etq" aria-hidden="true"></div>'
                lis = "".join(f'<li><a href="{e(url_entrada(x))}"><span>{e(nombre_entrada(x))}</span>'
                              f'<span class="mega-n">{m}</span></a></li>' for x, m in lista)
                bloques.append(f'<div class="mega-g">{etq}<ul class="mega-subs">{lis}</ul></div>')
            cols = f'<div class="mega-grupos mega-g{min(len(grupos), 3)}">{"".join(bloques)}</div>'
        ver = (f'<a class="mas mega-mas" href="categoria-{e(s["id"])}.html">Ver {"el producto" if n == 1 else f"los {n} productos"}'
               f' de {e(minuscula(s["corto"]))}</a>' if n else
               '<p class="mega-nada">Próximamente: todavía no hay productos en esta categoría.</p>')
        der.append(f'<div class="mega-panel" id="mega-{e(s["id"])}" data-mega-panel="{e(s["id"])}" style="{tinta}" hidden>'
                   f'<button type="button" class="mega-volver" data-mega-volver>‹ Todas las categorías</button>'
                   f'<p class="mega-titulo"><span class="mega-punto" aria-hidden="true"></span>{e(s["nombre"])}</p>{ver}'
                   f'{cols}</div>')
    return (f'<div class="mega" id="categorias" data-mega data-activa="">'
            f'<div class="envoltura mega-dentro"><ul class="mega-izq">{"".join(izq)}{{extra}}</ul>'
            f'<div class="mega-der">{"".join(der)}</div></div></div>')


def con_foto_y_nota(prods):
    """Los productos con foto propia y con nota, en el mismo orden que «Mejor nota» del listado (por_nota)."""
    return [p for p in por_nota(prods)
            if not p["_imgs"][0].endswith("-pendiente.svg") and not p.get("_sin_valorar") and media(p["_punt"]) is not None]


def meta_cabeza(prods):
    """«6 productos | 4 marcas | Mejor nota 9,0/10» de una cabecera, con los mismos productos que enseña el listado.
    Marcas: las distintas del filtro «Marca» (sin contar los que no tienen marca)."""
    n = len(prods)
    marcas = len({p["marca"] for p in prods if p.get("marca")})
    notas = [m for m in (media(p["_punt"]) for p in prods if not p.get("_sin_valorar")) if m is not None]
    piezas = [f'<li><b>{n}</b> {"producto" if n == 1 else "productos"}</li>']
    if marcas:
        piezas.append(f'<li><b>{marcas}</b> {"marca" if marcas == 1 else "marcas"}</li>')
    if notas:
        piezas.append(f'<li>Mejor nota <b>{nota_txt(max(notas))}</b>/10</li>')
    return f'<ul class="cabeza-meta" aria-label="Datos de esta lista">{"".join(piezas)}</ul>'


def fotos_cabeza(nombre, prods):
    """«Los mejor valorados»: hasta 4 fotos redondas (enlace a la ficha, con su nota), las primeras del «Mejor nota»."""
    top = con_foto_y_nota(prods)[:4]
    if not top:
        return ""
    lis = "".join(
        f'<li style="--k:{k}"><a class="cabeza-foto" href="producto-{e(p["id"])}.html" '
        f'aria-label="{e(p["nombre"])}, nota {nota_txt(media(p["_punt"]))} sobre 10">'
        f'<img src="{e(p["_imgs"][0])}" alt="{e(p["nombre"])}" width="800" height="800" decoding="async">'
        f'<span class="cabeza-nota" aria-hidden="true">{nota_txt(media(p["_punt"]))}</span></a></li>'
        for k, p in enumerate(top))
    etiqueta = f"Los {len(top)} productos con mejor nota de {nombre}" if len(top) > 1 else f"El producto con mejor nota de {nombre}"
    return (f'<div class="cabeza-fotos"><p class="cabeza-etq">Los mejor valorados</p>'
            f'<ul class="cabeza-pila" aria-label="{e(etiqueta)}">{lis}</ul></div>')


def migas_sec(sec):
    return f'<a href="index.html">Inicio</a> › <span>{e(sec["corto"])}</span>'


def cabeza_sec(sec, titulo, intro, prods=None, migas="", extra="", chips="", id_sec=""):
    """Cabecera de las páginas de lista (el «hero» de la opción 2 del dibujo, 7/12/2026): migas, título, datos,
    frase y, a la derecha, las fotos de los mejor valorados; el fondo es el tinte de la categoría.
    Con filtros (`chips` vacío) no lleva pastillas de subcategorías; sin filtros, van debajo (`chips`).
    `extra` = guía y consejo de temporada. Sin `prods` (página vacía), sin datos ni fotos."""
    prods = prods or []
    return f"""<section class="cabeza-sec"{f' id="{e(id_sec)}"' if id_sec else ""} style="{tinte_seccion(sec['id'])}">
  <div class="envoltura-ancha cabeza-sec-dentro">
    <div class="cabeza-sec-texto">
      {f'<nav class="migas" aria-label="Estás en">{migas}</nav>' if migas else ""}
      <h1>{e(titulo)}</h1>
      {meta_cabeza(prods) if prods else ""}
      <p class="entradilla">{e(intro)}</p>{extra}
    </div>
    {fotos_cabeza(titulo, prods) if prods else ""}
  </div>
  {f'<div class="envoltura-ancha">{chips}</div>' if chips else ""}
</section>"""


def cabeza_sub(sec, nombre, intro, url, prods=None):
    """Cabecera de una subcategoría sin filtros (zona, «por X», «Próximamente»): la misma que la de las listas
    (cabeza_sec), con datos y fotos si enseña productos, y sus pastillas debajo (aquí no hay filtros)."""
    migas = (f'<a href="index.html">Inicio</a> › <a href="categoria-{e(sec["id"])}.html">{e(sec["corto"])}</a> › '
             f'<span>{e(nombre)}</span>')
    return "\n" + cabeza_sec(sec, nombre, intro, prods, migas=migas, chips=subcats_html(sec, url))


def pag_proximamente(sec, x, sitio, cats):
    """Subcategoría sin productos todavía: sale en el menú, pero Google no la guarda (noindex)."""
    nombre = nombre_entrada(x)
    url = url_entrada(x)
    intro = f"Próximamente. Estamos eligiendo {minuscula(nombre)} para comparar."
    llenas = [y for y in sec["_entradas"] if "grupo" not in y and CUENTA.get(id_entrada(y))]
    if llenas:
        enlaces = " · ".join(f'<a href="{e(url_entrada(y))}">{e(nombre_entrada(y))}</a>' for y in llenas[:6])
        mientras = f'<p>Mientras tanto, en {e(sec["corto"])}: {enlaces}.</p>'
    else:
        mientras = mientras_tanto(cats)
    cuerpo = cabeza_sub(sec, nombre, intro, url) + f"""
<section class="envoltura">
  <div class="vacia"><p><strong>Próximamente</strong></p>{mientras}</div>
</section>"""
    return pagina(f"{nombre} | {sitio['nombre']}", intro[:158], cuerpo, sitio, cats, canonical=url,
                  activo=sec["id"], extra_head=NOINDEX)


def pag_zona(sec, x, prods, sitio, cats):
    """Zona: productos elegidos a mano (esquema.json). Cada uno sigue en su apartado de siempre."""
    intro = x.get("intro") or "Productos elegidos a mano."
    tarjetas = "".join(tarjeta(p, cats[p["categoria"]], {"punt": p["_punt"]}) for p in por_nota(prods))
    cuerpo = cabeza_sub(sec, x["nombre"], intro, url_entrada(x), prods) + f"""
<section class="envoltura-ancha">
  <h2 class="sr">Productos de {e(x['nombre'])}</h2>
  <p class="nota-pie">{len(prods)} producto{"s" if len(prods) != 1 else ""}, de mejor a peor nota.</p>
  <div class="rejilla">{tarjetas}</div>
</section>"""
    # Con la categoría en el título: «Zona Apple» sale en Telefonía y en Informática, y Google veía
    # dos páginas con el mismo título (auditoría SEO de la fábrica, 14/12/2026).
    return pagina(f"{x['nombre']} · {sec['corto']} | {sitio['nombre']}", intro[:158], cuerpo, sitio, cats,
                  canonical=url_entrada(x), activo=sec["id"])


def pag_ideas_regalo(prods, sitio, cats):
    """Ideas de regalo (encargo de mejoras, 10/12/2026): lo mejor de cada gama (baja, media y alta), de más a menos
    nota, con 2 como mucho de cada categoría para que salgan variados. A ella lleva el botón de la barra de Navidad."""
    partes, chips, primeros, todos = [], [], [], []
    for g, (nombre, _n) in GAMA_WEB.items():
        elegidos, por_sec = [], {}
        for p in con_nota([p for p in prods if gama_web(p) == g]):
            sec = (seccion_de(p) or {}).get("id")
            if por_sec.get(sec, 0) < 2:
                elegidos.append(p)
                por_sec[sec] = por_sec.get(sec, 0) + 1
            if len(elegidos) == 8:
                break
        if elegidos:
            todos += elegidos
            con_foto = con_foto_y_nota(elegidos)
            if con_foto:
                primeros.append((nombre, con_foto[0]))
            barras = "".join(f'<i{" class=on" if i < _n else ""}></i>' for i in range(3))
            chips.append(f'<a class="chip subcat" href="#gama-{g}"><span class="gama-barras" aria-hidden="true">{barras}</span>'
                         f'{nombre} <span class="cuenta">{len(elegidos)}</span></a>')
            partes.append(f'<div class="ideas-grupo" id="gama-{g}">'
                          f'<h2 class="gama-titulo ideas-gama"><span class="gama-barras" aria-hidden="true">{barras}</span>{nombre}'
                          f'<span>{len(elegidos)} ideas, de mejor a peor nota</span></h2>'
                          f'<div class="rejilla">{"".join(tarjeta(p, cats[p["categoria"]], {"punt": p["_punt"]}) for p in elegidos)}</div></div>')
    # A la derecha, la mejor idea de cada gama (las mismas fotos redondas que «Los mejor valorados» de las categorías)
    fotos = "".join(
        f'<li style="--k:{k}"><a class="cabeza-foto" href="producto-{e(p["id"])}.html" '
        f'aria-label="{e(p["nombre"])}, la mejor idea de {e(minuscula(nombre))}, nota {nota_txt(media(p["_punt"]))} sobre 10">'
        f'<img src="{e(p["_imgs"][0])}" alt="{e(p["nombre"])}" width="800" height="800" decoding="async">'
        f'<span class="cabeza-nota" aria-hidden="true">{nota_txt(media(p["_punt"]))}</span></a></li>'
        for k, (nombre, p) in enumerate(primeros))
    fotos_html = (f'<div class="cabeza-fotos"><p class="cabeza-etq">La mejor de cada gama</p>'
                  f'<ul class="cabeza-pila" aria-label="La mejor idea de cada gama">{fotos}</ul></div>') if fotos else ""
    meta = (f'<ul class="cabeza-meta" aria-label="Datos de esta lista"><li><b>{len(todos)}</b> ideas</li>'
            f'<li><b>{len(chips)}</b> gamas</li>'
            f'<li>Mejor nota <b>{nota_txt(max(media(p["_punt"]) for p in todos))}</b>/10</li></ul>') if todos else ""
    intro = "Lo mejor de cada gama, de más a menos nota. Elige la gama que encaja con tu regalo y empieza por arriba."
    cuerpo = f"""
<section class="cabeza-sec cabeza-ideas" style="--tinte:#fcefee;--tinta:#b3261e">
  <div class="envoltura-ancha cabeza-sec-dentro">
    <div class="cabeza-sec-texto">
      <nav class="migas" aria-label="Estás en"><a href="index.html">Inicio</a> › <span>Ideas de regalo</span></nav>
      <h1>Ideas de regalo</h1>
      {meta}
      <p class="entradilla">{e(intro)}</p>
    </div>
    {fotos_html}
  </div>
  <div class="envoltura-ancha"><nav class="apartados" aria-label="Ir a una gama">{"".join(chips)}</nav></div>
</section>
<section class="envoltura-ancha ideas-bloques">{"".join(partes)}</section>"""
    return pagina(f"Ideas de regalo de tecnología por gama | {sitio['nombre']}",
                  "Ideas de regalo de tecnología en gama baja, media y alta, con la nota de cada producto y su ficha.",
                  cuerpo, sitio, cats, canonical="ideas-regalo.html")


def valor_bloque(p, dato):
    """El valor con que se agrupa un producto en «por X»: su marca o su dato, sin lo que va entre paréntesis."""
    v = p.get("marca") if dato == "marca" else (p.get("specs") or {}).get(dato)
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return v
    return re.sub(r"\s*\(.*\)\s*$", "", str(v)).strip() or None


def pag_por(sec, x, prods, sitio, cats):
    """«Por X»: los productos de un apartado en bloques por un dato (pulgadas, tecnología…) o por marca."""
    dato = x["por"]["dato"]
    bloques = {}
    for p in prods:
        bloques.setdefault(valor_bloque(p, dato), []).append(p)
    numeros = all(isinstance(k, (int, float)) for k in bloques if k is not None)
    orden = sorted((k for k in bloques if k is not None),
                   key=(lambda k: k) if numeros else (lambda k: (-len(bloques[k]), str(k).lower())))
    if None in bloques:
        orden.append(None)
    titulo = lambda k: "Sin este dato" if k is None else (f"{k:g}″" if numeros and dato == "pulgadas" else f"{k:g}" if numeros else k)
    partes = "".join(
        f'<h2 class="gama-titulo">{e(titulo(k))}<span>{len(bloques[k])} producto{"s" if len(bloques[k]) != 1 else ""}</span></h2>'
        f'<div class="rejilla">{"".join(tarjeta(p, cats[p["categoria"]], {"punt": p["_punt"]}) for p in por_nota(bloques[k]))}</div>'
        for k in orden)
    a, _cat = APARTADO[x["por"]["apartado"]]
    intro = x.get("intro") or f"Todos los {minuscula(a['nombre'])} que hemos comparado, en bloques."
    cuerpo = cabeza_sub(sec, x["nombre"], intro, url_entrada(x), prods) + f'\n<section class="envoltura-ancha por-bloques">{partes}</section>'
    return pagina(f"{x['nombre']} | {sitio['nombre']}", intro[:158], cuerpo, sitio, cats, canonical=url_entrada(x), activo=sec["id"])


# Atajos de búsqueda por uso: cada botón escribe su palabra en el buscador.
# --------------------------------------------------------------------------- #
# Portada (opción A aprobada por el propietario el 4/12/2026: «¿Cuánto quieres gastar?»).
# Diseño en 03-guia/diseno-portada-2026-12-04.md. Cada bloque devuelve su <section> o "".
# Nunca «barato», «caro» ni «económico»: solo datos, precio con fecha y la nota.
# --------------------------------------------------------------------------- #
MIN_PORTADA = 9  # un apartado sale en la portada si tiene al menos estos productos visibles
ACTUAL = ' aria-current="true"'
# Color de la portada (4/12/2026, petición del propietario: «un poco de color, manteniendo lo minimalista»).
# Cada sección tiene un tinte plano muy claro (fondo de sus tarjetas) y una tinta (su punto de color).
# No son colores de acción: lo que se pulsa sigue siendo azul. Explicado en DESIGN.md > Tintes de la portada.
# Las 12 categorías del 5/12/2026 (dibujo aprobado); las 8 que ya estaban conservan su color.
TINTES_SECCION = {
    "informatica": ("#e9f7f8", "#0b7285"), "gaming": ("#f4eefc", "#7b3fc4"),
    "accesorios-informatica": ("#eef2f6", "#475569"), "telefonia": ("#eef1fe", "#3b4cca"),
    "wearables": ("#ebf7f0", "#1a7f37"), "television": ("#fdeef1", "#c2185b"),
    "belleza-salud": ("#fbeefa", "#a21caf"), "hogar": ("#fff4e6", "#b35c00"),
    "oficina": ("#f7f5e4", "#7c6a0a"), "sonido": ("#f3effe", "#6b3fd4"),
    "fotografia": ("#edf4ff", "#1f5fbf"), "otras": ("#f2f2f4", "#6e6e73"),
}
TINTES_OTROS = [("#edf4ff", "#1f5fbf"), ("#ebf7f0", "#1a7f37"), ("#fff4e6", "#b35c00"), ("#f3effe", "#6b3fd4")]


def tinte_seccion(sec_id, i=0):
    tinte, tinta = TINTES_SECCION.get(sec_id) or TINTES_OTROS[i % len(TINTES_OTROS)]
    return f'--tinte:{tinte};--tinta:{tinta}'


def con_nota(prods):
    """Mejor nota primero, sin los «Sin valorar» ni los que no tienen nota."""
    return [p for p in por_nota(prods) if not p.get("_sin_valorar") and media(p["_punt"]) is not None]


def minuscula(t):
    """«Cámaras de acción» -> «cámaras de acción» (para meterlo dentro de una frase)."""
    return t[:1].lower() + t[1:] if t[1:2].islower() else t


def apartados_portada(prods, cats):
    """[(apartado, sección, sus productos)] con MIN_PORTADA o más productos, en el orden del menú."""
    out = []
    for sec in secciones_con_productos():
        lista = [p for p in prods if seccion_de(p) is sec]
        for a, _cat, suyos in apartados_con_productos(sec, lista, cats):
            # «Otros de…» no tiene página propia de filtros: no se ofrece.
            if len(suyos) >= MIN_PORTADA and suyos[0]["_ap"] == a["id"] and a["id"] in AP_URL:
                out.append((a, sec, suyos))
    return out


def ultimo_video(sitio, prods):
    """(vídeo, sus productos visibles, vídeos anteriores) o None.
    Los vídeos se apuntan en esquema.json > sitio > videos: [{"fecha", "titulo", "productos": [ids], "enlace"}]."""
    por_id = {p["id"]: p for p in prods}
    buenos = []
    for v in sitio.get("videos") or []:
        ids = v.get("productos") or []
        faltan = [i for i in ids if i not in por_id]
        if faltan:
            avisar(f"Vídeo «{v.get('titulo', '')}»: estos productos no existen o están ocultos: {', '.join(faltan)}")
        suyos = [por_id[i] for i in ids if i in por_id]
        if len(suyos) >= 2:
            buenos.append((v, suyos))
        else:
            avisar(f"Vídeo «{v.get('titulo', '')}»: no sale en la portada (necesita 2 productos visibles o más)")
    if not buenos:
        return None
    buenos.sort(key=lambda x: x[0].get("fecha") or "")  # orden estable: a igual fecha, gana el último apuntado
    v, suyos = buenos[-1]
    return v, suyos, buenos[-2::-1]


def nota_html(p):
    n = media(p["_punt"])
    if n is None or p.get("_sin_valorar"):
        return f'<span class="nota sin-dato" title="{SIN_VALORAR}">—</span>'
    return f'<span class="nota">{nota_txt(n)}<small>/10</small></span>'


def mini_tarjeta(p, cats):
    """Tarjeta pequeña de la portada: foto, nombre, 2 datos clave, nota y precio con fecha.
    Clase «mini» y no «tarjeta»: el buscador copia las .tarjeta que haya en la página."""
    img = img_tarjeta(p)
    datos = [(etq, corto, entero) for _ic, etq, corto, entero, _l in datos_clave(p, cats[p["categoria"]]) if entero != "—"][:2]
    lis = "".join(f'<li title="{e(etq)}: {e(entero)}"><small>{e(etq)}</small> {e(corto)}</li>' for etq, corto, entero in datos)
    return f"""<article class="mini">
  <a class="mini-foto{" foto-pendiente" if img.endswith("pendiente-mini.svg") else ""}" href="producto-{e(p["id"])}.html" tabindex="-1" aria-hidden="true"><img src="{e(img)}" alt="" loading="lazy" width="800" height="600"></a>
  <div class="mini-cabeza"><h3><a href="producto-{e(p["id"])}.html">{e(p["nombre"])}</a></h3>{nota_html(p)}</div>
  {f'<ul class="mini-datos">{lis}</ul>' if lis else ''}
  {bloque_precio(p)}
</article>"""


def bloque_presupuesto(aps, marcado):
    """Bloque 1. Sin JavaScript, los botones son enlaces normales a cada apartado y la barra no sale."""
    botones = "".join(
        f'<a class="chip" href="{e(AP_URL[a["id"]])}" data-precio-ap="{e(a["id"])}"{ACTUAL if a["id"] == marcado else ""}>{e(a["nombre"])}</a>'
        for a, _sec, _suyos in aps)
    return f"""
<section class="intro presupuesto">
  <div class="envoltura">
    <h2>¿Cuánto quieres gastar?</h2>
    <p class="entradilla">Elige qué buscas y mueve la barra. Te enseñamos los que entran, ordenados por nota.</p>
    <nav class="chips" aria-label="Qué buscas">{botones}</nav>
    <div class="barra-precio" data-presupuesto hidden>
      <div class="barritas" data-barritas aria-hidden="true"></div>
      <input type="range" min="0" max="0" value="0" step="1" data-tope aria-label="Precio máximo">
      <div class="presupuesto-res">
        <p aria-live="polite" data-presupuesto-texto></p>
        <a class="btn btn-prim" href="#" data-presupuesto-ver>Ver</a>
      </div>
    </div>
  </div>
</section>"""


def cabeza_bloque(sello, titulo, texto, id_):
    """Cabecera de los bloques de la portada nueva (5/12/2026): pastilla azul, título grande y una frase."""
    return (f'<div class="cabeza-r"><p class="sello">{e(sello)}</p><h2 id="{e(id_)}">{e(titulo)}</h2>'
            f'{f"<p>{e(texto)}</p>" if texto else ""}</div>')


def bloque_hero(prods):
    """Parte de arriba (5/12/2026, dibujo aprobado; idea de la receta «Reelmark hero» que trajo el propietario).
    Titular, frase, el buscador y una fila curva con el mejor de cada sección. La fila la mueve app.js (safe("hero"));
    sin JavaScript, las tarjetas van en una fila normal que se desliza a mano."""
    cartas = []
    for i, sec in enumerate(secciones_con_productos()):
        top = con_nota([p for p in prods if seccion_de(p) is sec])[:1]
        if not top:
            continue
        p = top[0]
        nota = nota_txt(media(p["_punt"]))
        cartas.append(
            f'<a class="hero-carta" href="producto-{e(p["id"])}.html" style="{tinte_seccion(sec["id"], i)}" aria-label="{e(p["nombre"])}, nota {nota} de 10">'
            f'<span class="hero-carta-dentro"><span class="hero-carta-sec">{e(sec["corto"])}</span>'
            f'<img src="{e(img_tarjeta(p))}" alt="" width="800" height="600" draggable="false">'
            f'<span class="hero-carta-pie"><span class="hero-carta-nombre">{e(p["nombre"])}</span><span class="hero-carta-nota">{nota}</span></span></span></a>')
    form = (f'<form class="buscador" role="search" hidden>'
            f'{buscador("q", "O busca una marca o un modelo", 'enterkeyhint="search" maxlength="80" data-buscar', clase="busca-grande", enviar=True)}</form>')
    return f"""
<section class="hero" data-hero aria-labelledby="hero-titulo">
  <div class="hero-marco">
    <p class="hero-sello"><b>{CIFRAS.get("productos", 0)}</b> productos comparados · <b>{CIFRAS.get("marcas", 0)}</b> marcas</p>
    <h1 class="hero-titulo" id="hero-titulo"><span>Tecnología comparada,</span><span>clara y sin humo</span></h1>
    <p class="hero-sub">Cada producto, con los datos de su marca y una nota clara. <br>Mira cuál te conviene, compáralo con otros <br>y cómpralo en Amazon.</p>
    <svg class="hero-trazo hero-garabato" viewBox="0 0 40 40" aria-hidden="true"><path pathLength="1" d="M15 5 L7 35"/><path pathLength="1" d="M31 5 L23 35"/></svg>
    <p class="hero-nota hero-nota-1" aria-hidden="true">Toca uno<br>y mira su ficha</p>
    <svg class="hero-trazo hero-flecha-1" viewBox="0 0 200 170" aria-hidden="true"><path pathLength="1" d="M150 8 C 186 46, 176 112, 112 138 C 92 146, 70 150, 50 150"/><path pathLength="1" d="M66 136 L 48 150 L 68 162"/></svg>
    <div class="hero-fila" data-hero-fila role="group" aria-roledescription="carrusel" aria-label="El mejor de cada sección">{"".join(cartas)}</div>
    <button class="hero-pausa" type="button" aria-label="Pausar los productos" data-hero-pausa hidden><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M9 6v12M15 6v12"/></svg></button>
    <div class="hero-busca">{form}</div>
    <p class="hero-nota hero-nota-2" aria-hidden="true">Gratis para ti</p>
    <svg class="hero-trazo hero-flecha-2" viewBox="0 0 62 40" aria-hidden="true"><path pathLength="1" d="M4 30 C 20 12, 38 10, 56 18"/><path pathLength="1" d="M44 10 L 57 18 L 45 28"/></svg>
  </div>
</section>"""


# --------------------------------------------------------------------------- #
# Parte de arriba de la página de cada marca (6/12/2026, diseño: 03-guia/diseno-paginas-marca-2026-12-05.md §5.1, §5.2, §7.5)
# --------------------------------------------------------------------------- #
def grupos_marca(suyos, cats):
    """[(sección, [(apartado, categoría, productos)], total)] de los productos de una marca (6/12/2026).
    Secciones de más a menos productos (si empatan, en el orden del menú) y, dentro, apartados de más a menos
    (si empatan, en el de la sección). Incluye los grupos «Otros de…» de apartados_con_productos."""
    grupos = []
    for i, sec in enumerate(SECCIONES):
        lista = [p for p in suyos if seccion_de(p) is sec]
        if not lista:
            continue
        aps = sorted(apartados_con_productos(sec, lista, cats), key=lambda a: -len(a[2]))
        grupos.append((sec, aps, sum(len(a[2]) for a in aps), i))
    grupos.sort(key=lambda g: (-g[2], g[3]))
    return [(sec, aps, total) for sec, aps, total, _ in grupos]


def sin_marca(nombre, marca):
    """«Sony WF-1000XM5» -> «WF-1000XM5»: en la fila no cabe la marca, que ya está arriba. Nunca devuelve vacío."""
    return re.sub(rf"^{re.escape(marca)}\s+", "", nombre, flags=re.I) or nombre


def _valido_fila(p):
    """Entra en la fila de la marca: con nota y con foto propia."""
    return media(p["_punt"]) is not None and not p.get("_sin_valorar") and "pendiente" not in img_tarjeta(p)


def carta_marca(p, sec, ap_nombre, marca, copia=False):
    """Una tarjeta de la fila de la marca (la de bloque_hero, con el tipo en vez de la sección y sin la marca en el
    nombre). Las copias (para llegar a 8) se pueden tocar, pero el lector de pantalla y el tabulador las saltan."""
    nota = nota_txt(media(p["_punt"]))
    i = SECCIONES.index(sec) if sec in SECCIONES else 0
    extra = ' data-copia aria-hidden="true" tabindex="-1"' if copia else ""
    return (f'<a class="hero-carta" href="producto-{e(p["id"])}.html" style="{tinte_seccion(sec["id"], i)}" '
            f'aria-label="{e(p["nombre"])}, {e(minuscula(ap_nombre))}, nota {nota} de 10"{extra}>'
            f'<span class="hero-carta-dentro"><span class="hero-carta-sec">{e(ap_nombre)}</span>'
            f'<img src="{e(img_tarjeta(p))}" alt="" width="800" height="600" draggable="false">'
            f'<span class="hero-carta-pie"><span class="hero-carta-nombre">{e(sin_marca(p["nombre"], marca))}</span>'
            f'<span class="hero-carta-nota">{nota}</span></span></span></a>')


def fila_marca(marca, suyos, grupos):
    """La fila de arriba de la marca (§7.5 «Cómo se colocan»): hasta 12 productos con nota y foto propia. Primero el
    mejor de cada tipo, por nota (si empatan, en el orden de los grupos), y luego el resto por nota. El mejor va en la
    posición 5 y los demás se reparten a un lado y a otro (6, 4, 7, 3…). Con menos de 8, la lista se repite hasta
    llegar a 8 o más (copias con data-copia). Con menos de 3 productos válidos no hay fila: devuelve ""."""
    info, mejores, resto = {}, [], set()
    for sec, aps, _total in grupos:
        for ap, _cat, lista in aps:
            buenos = [p for p in por_nota(lista) if _valido_fila(p)]
            for p in buenos:
                info[p["id"]] = (sec, ap)
            if buenos:
                mejores.append(buenos[0])
                resto.update(p["id"] for p in buenos[1:])
    mejores.sort(key=lambda p: -media(p["_punt"]))  # estable: si empatan, en el orden de los grupos
    lista = (mejores + [p for p in por_nota(suyos) if p["id"] in resto])[:12]
    nr = len(lista)
    if nr < 3:
        return ""
    nt = nr if nr >= 8 else nr * math.ceil(8 / nr)
    desp = [(j + 1) // 2 if j % 2 else -(j // 2) for j in range(nr)]  # 0, +1, -1, +2, -2…
    huecos = {(5 + desp[j]) % nt: p for j, p in enumerate(lista)}
    a0 = 5 + min(desp)
    cartas = []
    for q in range(nt):
        copia = q not in huecos
        p = huecos[(a0 + ((q - a0) % nr)) % nt] if copia else huecos[q]
        sec, ap = info[p["id"]]
        cartas.append(carta_marca(p, sec, ap["nombre"], marca, copia))
    return (f'<div class="hero-fila" data-hero-fila role="group" aria-roledescription="carrusel" '
            f'aria-label="Productos de {e(marca)}">{"".join(cartas)}</div>')


def sello_marca(n, grupos):
    """Texto de la pastilla de arriba: «13 productos · 4 categorías»; con una sola categoría, su nombre."""
    prods = f"{n} producto{'s' if n != 1 else ''}"
    if len(grupos) == 1:
        return f"{prods} · {e(grupos[0][0]['corto'])}"
    return f"{prods} · {len(grupos)} categorías"


def hero_marca(marca, n, grupos, fila):
    """Parte de arriba de la página de una marca (dibujo A aprobado): sello, el logo con su color como h1 (sin caja),
    una frase y la fila. Los logos cuadrados llevan el nombre escrito al lado y alt vacío; una marca sin logo, solo el
    nombre. El botón de pausa solo sale si hay fila. Sin notas a mano ni animación de entrada."""
    logo = logo_marca(marca, perezoso=False)
    if not logo:
        tipo = "texto"
    else:
        tipo = re.search(r'class="marca-logo ?([a-z]*)"', logo).group(1) or "cuadrado"
        if tipo == "cuadrado":
            logo = logo_marca(marca, perezoso=False, alt="")
    titulo = logo + (f"<span>{e(marca)}</span>" if tipo in ("cuadrado", "texto") else "")
    pausa = ('<button class="hero-pausa" type="button" aria-label="Pausar los productos" data-hero-pausa hidden>'
             '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" '
             'aria-hidden="true"><path d="M9 6v12M15 6v12"/></svg></button>') if fila else ""
    return f"""
<section class="hero hero-marca" data-hero data-sin-entrada aria-labelledby="hero-titulo">
  <p class="hero-marca-sello">{sello_marca(n, grupos)}</p>
  <h1 class="hero-marca-titulo logo-{tipo}" id="hero-titulo">{titulo}</h1>
  <p class="hero-sub">Todo lo que hemos comparado de {e(marca)}, con sus datos oficiales y una nota clara.</p>
  {fila}
  {pausa}
</section>"""


# Lista de productos de la página de cada marca (6/12/2026, diseño §5.3 y §7.5): árbol y pastillas para listado_apartado.
def arbol_marca(grupos):
    """«Categoría» en árbol para una marca: una raíz por categoría del menú, con sus tipos dentro y la cuenta de cada
    uno, sin la raíz de la sección (arbol_categorias). Una categoría con un solo tipo es una casilla normal con el
    nombre del tipo. grupos: los de grupos_marca."""
    return fieldset_arbol(filas_arbol([(sec, [(ap, len(lista)) for ap, _c, lista in aps]) for sec, aps, _t in grupos]))


def pastillas_marca(marca, grupos, total):
    """Pastillas de un toque con su cuenta, encima de la lista: «Todos 13» (pulsada al entrar) · «Sonido 6»…
    Una por categoría, en el orden de grupos_marca; si en ella la marca tiene un solo tipo, con el nombre del tipo.
    Si la marca está en una sola categoría, una por tipo. Cada una marca esos tipos en el panel ({"ap": [ids]})."""
    if len(grupos) == 1:
        items = [(ap["nombre"], [ap["id"]], len(lista)) for ap, _c, lista in grupos[0][1]]
    else:
        items = [(aps[0][0]["nombre"] if len(aps) == 1 else sec["corto"], [ap["id"] for ap, _c, _l in aps], n)
                 for sec, aps, n in grupos]
    return (f'<div class="atajos" role="group" aria-label="Categorías de {e(marca)}">{boton_atajo("Todos", {}, True, total)}'
            + "".join(boton_atajo(nombre, {"ap": ids}, n=n) for nombre, ids, n in items) + "</div>")


ICO_PASOS = {
    "busca": '<path d="M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zM15.5 15.5L20 20"/>',
    "nota": '<path d="M12 3l2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.4 6.7 19.4l1.2-6L3.4 9.3l6-.7z"/>',
    "compara": '<path d="M4 6h7v12H4zM13 6h7v12h-7z"/>',
    "compra": '<path d="M6 7h12l-1 13H7zM9 7a3 3 0 0 1 6 0"/>',
}


OCULTO = ' aria-hidden="true"'


def icono_paso(k):
    return (f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
            f'aria-hidden="true">{ICO_PASOS[k]}</svg>')


def num_corto(v):
    """8.0 -> «8»; 8.5 -> «8,5»."""
    return f"{v:g}".replace(".", ",")


def bloque_como_funciona(prods, cats):
    """Cómo funciona Nexora (5/12/2026, boceto aprobado; idea de la receta «How it Works 03 Kelo» que trajo el propietario).
    4 pestañas; en cada una, el texto y una tarjeta de cristal con una pieza de la web en pequeño y datos de verdad:
    el producto con mejor nota que tenga otro en su apartado (A) y el segundo de ese apartado (B).
    Aquí vive ahora la explicación de la nota (antes, en «Mejor nota»). Las pestañas las mueve app.js (safe("pasos"))."""
    todos = con_nota(prods)
    por_ap = {}
    for p in todos:
        por_ap.setdefault(p["_ap"], []).append(p)
    # El ejemplo: el de mejor nota que tenga otro en su apartado y 5 criterios o más (lo que dice el texto del paso 2).
    a = (next((p for p in todos if len(por_ap[p["_ap"]]) > 1 and sum(v is not None for v in p["_punt"].values()) >= 5), None)
         or next((p for p in todos if len(por_ap[p["_ap"]]) > 1), None))
    if a is None:
        return ""
    b_ = next(p for p in por_ap[a["_ap"]] if p is not a)
    ejes = cats[a["categoria"]]["ejes"]
    pa, pb = a["_punt"], b_["_punt"]
    nota_a = nota_txt(media(pa))
    marca = (a.get("marca") or a["nombre"].split()[0]).strip()
    de_marca = [p for p in todos if (p.get("marca") or "").strip() == marca][:3] or [a]
    foto = lambda p: f'<img src="{e(img_tarjeta(p))}" alt="" loading="lazy" width="800" height="600">'
    cabeza_a = (f'<div class="cr-cabeza">{foto(a)}<div><b>{e(a["nombre"])}</b><small>Nota del editor</small></div>'
                f'<span class="cr-grande">{nota_a}<small>/10</small></span></div>')
    filas = "".join(f'<li class="cr-fila">{foto(p)}<span>{e(p["nombre"])}</span><b class="cr-nota">{nota_txt(media(p["_punt"]))}</b></li>'
                    for p in de_marca)
    barras = "".join(f'<li><span>{e(ej["etiqueta"])}</span><i style="--v:{pa[ej["id"]] * 10:.0f}%"></i><b>{num_corto(pa[ej["id"]])}</b></li>'
                     for ej in ejes if pa.get(ej["id"]) is not None)
    duelo = [ej for ej in ejes if pa.get(ej["id"]) is not None and pb.get(ej["id"]) is not None][:4]
    tabla = "".join(
        f'<li><b{" class=gana" if pa[ej["id"]] > pb[ej["id"]] else ""}>{num_corto(pa[ej["id"]])}</b><span>{e(ej["etiqueta"])}</span>'
        f'<b{" class=gana" if pb[ej["id"]] > pa[ej["id"]] else ""}>{num_corto(pb[ej["id"]])}</b></li>' for ej in duelo)
    ir = f'<i>{FLECHA_VER}</i>'
    pasos = [
        ("busca", "1. Busca o elige", "Paso 01 · Busca", "Encuentra lo que buscas en segundos.",
         "Escribe una marca o un modelo, o entra en una categoría: allí los verás todos, ordenados por nota.",
         f'<button class="paso-boton" type="button" data-ir-buscar>Buscar ahora {ir}</button>',
         f'<div class="cr-busca">{icono_paso("busca")}{e(marca.lower())}<span class="cursor"></span></div><ul class="cr-lista">{filas}</ul>',
         "#edf4ff", True),
        ("nota", "2. Mira la nota", "Paso 02 · La nota", "Una nota clara, hecha con datos.",
         "Cada producto tiene 5 o 6 criterios puntuados de 0 a 10. Algunos salen de un dato oficial, como el peso o la batería. "
         "La nota es su media; si faltan datos, no hay nota.",
         f'<a class="paso-boton" href="como-elegimos.html">Cómo elegimos {ir}</a>',
         f'{cabeza_a}<ul class="cr-barras">{barras}</ul>', "#f3effe", True),
        ("compara", "3. Compara", "Paso 03 · Compara", "Ponlos lado a lado.",
         "Añade hasta 3 productos del mismo apartado al comparador y mira en qué gana cada uno, dato a dato.",
         f'<a class="paso-boton" href="comparador.html#c={e(a["id"])},{e(b_["id"])}">Abrir el comparador {ir}</a>',
         f'<div class="cr-duelo"><div>{foto(a)}{e(a["nombre"])}</div><span class="cr-vs">vs</span><div>{foto(b_)}{e(b_["nombre"])}</div></div>'
         f'<ul class="cr-tabla">{tabla}</ul>', "#ebf7f0", True),
        ("compra", "4. Compra en Amazon", "Paso 04 · Compra", "Termina la compra en Amazon.",
         "El botón te lleva a Amazon.es. Si compras, Amazon nos da una pequeña comisión; a ti no te cuesta nada más.",
         f'<a class="paso-boton" href="producto-{e(a["id"])}.html">Ver un ejemplo {ir}</a>',
         f'<div class="cr-compra"><div class="cr-cabeza">{foto(a)}<div><b>{e(a["nombre"])}</b><small>Nota {nota_a}/10</small></div></div>'
         f'{boton_amazon(a, "btn btn-amazon btn-grande")}<p class="cr-aviso">Enlace de afiliado</p></div>',
         "#fff4e6", False),
    ]
    tabs = "".join(
        f'<button class="paso-tab" type="button" role="tab" id="tab-{k}" aria-controls="panel-{k}" aria-selected="{str(i == 0).lower()}" '
        f'tabindex="{0 if i == 0 else -1}"><span class="paso-ico">{icono_paso(k)}</span>{e(et)}</button>'
        for i, (k, et, *_r) in enumerate(pasos))
    paneles = "".join(
        f'<div class="paso-panel" role="tabpanel" id="panel-{k}" aria-labelledby="tab-{k}"{"" if i == 0 else " hidden"}>'
        f'<div class="paso-texto"><span class="paso-sello">{e(sello)}</span><h3>{e(h3)}</h3><p>{e(texto)}</p>{boton}</div>'
        f'<div class="paso-vista" style="--tinte:{tinte}"{OCULTO if adorno else ""}><div class="cristal">{vista}</div></div></div>'
        for i, (k, _et, sello, h3, texto, boton, vista, tinte, adorno) in enumerate(pasos))
    return f"""
<section class="envoltura bloque-r" aria-labelledby="r-como">
  {cabeza_bloque("Así de fácil", "Cómo funciona Nexora", "De la duda a la compra en cuatro pasos, sin registrarte.", "r-como")}
  <div class="pasos-r"><div class="pasos-pestanas" role="tablist" aria-label="Pasos">{tabs}</div>{paneles}</div>
</section>"""


def bloque_cifras(prods):
    """Nexora en cifras (5/12/2026, boceto aprobado; idea de la receta «Stats & Metrics Vendo» que trajo el propietario).
    Solo números de verdad (CIFRAS); en vez de las caras de la receta, fotos de productos y logos de marcas.
    Los números van ya escritos: app.js (safe("cifras")) los cuenta desde 0 al llegar, una vez, si no hay «reducir movimiento»."""
    if not CIFRAS:
        return ""
    fotos = "".join(f'<img src="{e(img_tarjeta(p))}" alt="" loading="lazy" width="800" height="600">' for p in con_nota(prods)[:3])
    cuenta = {}
    for p in prods:
        if p.get("marca"):
            cuenta[p["marca"]] = cuenta.get(p["marca"], 0) + 1
    logos = []
    for m in sorted(cuenta, key=lambda m: -cuenta[m]):
        slug = re.sub(r"[^a-z0-9]", "", m.lower())
        if (LOGOS / f"{slug}.svg").is_file():
            logos.append(f'<img class="logo-r" src="assets/logos/{slug}.svg" alt="" loading="lazy" width="48" height="48">')
        if len(logos) == 3:
            break
    n_secs = len(secciones_con_productos())
    P, M = CIFRAS["productos"], CIFRAS["marcas"]
    return f"""
<section class="envoltura bloque-r" aria-label="Nexora en cifras">
  <div class="cifras-r">
    <div class="cifra"><div class="cifra-dibujo" aria-hidden="true">{fotos}</div><p class="cifra-num" data-cuenta="{P}">{P}</p>
      <p>productos comparados,<br>en <b>{n_secs} categorías</b></p></div>
    <div class="cifra"><div class="cifra-dibujo" aria-hidden="true">{"".join(logos)}</div><p class="cifra-num" data-cuenta="{M}">{M}</p>
      <p>marcas, comparadas<br>con <b>los mismos datos</b></p></div>
    <div class="cifra"><div class="cifra-dibujo" aria-hidden="true"><span class="interruptor-r"><span>€</span></span></div><p class="cifra-num">0 €</p>
      <p>más por comprar desde aquí:<br><b>el mismo precio</b></p></div>
  </div>
</section>"""


def bloque_video(video, prods, cats):
    if not video:
        return ""
    v, suyos, anteriores = video
    p0 = suyos[0]
    cat = cats[p0["categoria"]]
    ap = subcat_de(p0, cat)
    nombre_ap = ap["nombre"] if ap else cat["corto"]
    n_ap = sum(1 for p in prods if p["_ap"] == p0["_ap"])
    botones = [f'<a class="btn btn-prim" href="comparador.html#c={",".join(e(p["id"]) for p in suyos)}">Ver los {len(suyos)} comparados</a>',
               f'<a class="btn btn-sec" href="{e(url_apartado(p0["_ap"], seccion_de(p0)))}">Ver los {n_ap} de {e(minuscula(nombre_ap))}</a>']
    enlace = v.get("enlace") or ""
    if enlace.startswith(("https://", "http://")):
        botones.append(f'<a class="btn btn-sec" href="{e(enlace)}" target="_blank" rel="noopener">Ver el vídeo</a>')
    antes = " · ".join(f'<a href="comparador.html#c={",".join(e(p["id"]) for p in ps)}">{e(w.get("titulo", ""))}</a>'
                       for w, ps in anteriores[:4])
    return f"""
<section class="envoltura" data-ultimo-video>
  <div class="titulo-seccion"><h2>Último vídeo</h2><p class="sub">{e(v.get("titulo", ""))}{" · " + fecha_es(v["fecha"]) if v.get("fecha") else ""}</p></div>
  <div class="minis">{"".join(mini_tarjeta(p, cats) for p in suyos)}</div>
  <div class="botones-fila">{"".join(botones)}</div>
  {f'<p class="anteriores">Vídeos anteriores: {antes}</p>' if antes else ''}
</section>"""


def bloque_redes(prods):
    """«Visto en TikTok y Reels» (encargo de mejoras, 10/12/2026): justo debajo del buscador, los productos marcados
    con "destacado_redes": true en productos.json, para quien llega de un vídeo. Sin ninguno marcado, no sale."""
    if not MOSTRAR_REDES:
        return ""
    suyos = sorted((p for p in prods if p.get("destacado_redes")), key=lambda p: p.get("alta") or "", reverse=True)[:12]
    if not suyos:
        return ""
    play = ('<span class="redes-play" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14">'
            '<path d="M8 5v14l11-7z" fill="currentColor"/></svg></span>')
    cartas = "".join(
        f'<li><a class="redes-carta" href="producto-{e(p["id"])}.html">'
        f'<span class="redes-foto"><img src="{e(img_tarjeta(p))}" alt="" loading="lazy" width="800" height="600">{play}</span>'
        f'<span class="redes-nombre">{e(p["nombre"])}</span>'
        f'<span class="redes-meta">{chapa_gama(p)}{nota_html(p)}</span></a></li>'
        for p in suyos)
    return f"""
<section class="envoltura bloque-r redes-r" aria-labelledby="r-redes">
  {cabeza_bloque("En vídeo", "Visto en TikTok y Reels", "¿Vienes de un vídeo? Aquí lo tienes, sin buscarlo.", "r-redes")}
  <ul class="redes-fila">{cartas}</ul>
</section>"""


def bloque_mejor_nota(prods):
    """Top 10 · Calidad-precio (10/12/2026, encargo de mejoras; antes «Mejor nota», dibujo A2 aprobado: «mejor nota a2»).
    Solo gama baja y media, de más a menos nota en calidad-precio (y, si empatan, nota media). Los 3 primeros en un
    podio con escalones (el 1 en el centro y más alto; en el HTML van en orden 1-2-3 y el CSS los coloca). Del 4 al 10,
    lista con foto y sin rayas."""
    cp = lambda p: p["_punt"].get("calidad_precio") or 0
    top = sorted((p for p in con_nota(prods) if gama_web(p) in ("baja", "media") and cp(p)),
                 key=lambda p: (-cp(p), -(media(p["_punt"]) or 0)))[:10]
    if not top:
        return ""

    def precio(p):
        return f'<b class="mn-precio">{euros(p.get("precio")) or "—"}</b>' if PRECIOS else ""

    def escalon(p, puesto):
        sec = seccion_de(p)
        cat = f'<small>{e(sec["corto"])}</small>' if sec else ""
        return (f'<li class="podio-{puesto}" data-producto="{e(p["id"])}" data-nota="{media(p["_punt"])}">'
                f'<a href="producto-{e(p["id"])}.html"><span class="podio-arriba">'
                f'<img src="{e(img_tarjeta(p))}" alt="" loading="lazy" width="800" height="600">'
                f'<span class="podio-nombre">{e(p["nombre"])}</span><small class="mn-cp">Calidad-precio {nota_txt(cp(p))}/10</small>'
                f'{nota_html(p)}{precio(p)}</span>'
                f'<span class="podio-peldano"><span class="podio-num" aria-hidden="true">{puesto}</span>{cat}</span></a></li>')
    podio = "".join(escalon(p, i + 1) for i, p in enumerate(top[:3]))
    filas = "".join(
        f'<li data-producto="{e(p["id"])}" data-nota="{media(p["_punt"])}"><a href="producto-{e(p["id"])}.html">'
        f'<span class="mn-foto"><img src="{e(img_tarjeta(p))}" alt="" loading="lazy" width="800" height="600"></span>'
        f'<span class="mn-nombre">{e(p["nombre"])}<small class="mn-cp">Calidad-precio {nota_txt(cp(p))}/10</small></span>{nota_html(p)}</a>{precio(p)}</li>'
        for p in top[3:])
    fechas = sorted(p["precio_fecha"] for p in top if p.get("precio") is not None and p.get("precio_fecha"))
    if not fechas:
        cuando = ""
    elif fechas[0] == fechas[-1]:
        cuando = f"Precios orientativos del {fecha_es(fechas[0])}."
    else:
        cuando = f"Precios orientativos del {fecha_es(fechas[0])} al {fecha_es(fechas[-1])}."
    return f"""
<section class="mejor-nota-banda" data-mejor-nota aria-labelledby="r-mejor">
 <div class="envoltura mejor-nota">
  <div class="mejor-nota-lista">
    {cabeza_bloque("Compra recomendada", "Top calidad-precio", "Los 10 con mejor nota en calidad-precio, de gama baja y media.", "r-mejor")}
    <ol class="podio-r">{podio}</ol>
    {f'<ol class="ranking" start="4">{filas}</ol>' if filas else ''}
    {f'<p class="nota-pie">{cuando}</p>' if cuando else ''}
  </div>
 </div>
</section>"""


FLECHA_VER = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" '
              'aria-hidden="true" width="14" height="14"><path d="M5 12h14M13 6l6 6-6 6"/></svg>')


FOTOS_CAT = PLANTILLA / "categorias"  # fotos de ambiente de cada categoría (las hizo el propietario con Flow, 9/12/2026)
FLECHA_FILA = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" '
               'stroke-linejoin="round" aria-hidden="true" width="18" height="18"><path d="M9 6l6 6-6 6"/></svg>')


def foto_categoria(sec_id, mini=False):
    """La foto de ambiente de una categoría: assets/categorias/<id>.webp (1000 px) o <id>-mini.webp (400 px).
    None si no la tiene. Origen: plantilla/categorias/ (se copia al generar)."""
    nombre = f"{sec_id}-mini.webp" if mini else f"{sec_id}.webp"
    return f"assets/categorias/{nombre}" if (FOTOS_CAT / nombre).is_file() else None


def bloque_categorias(prods):
    """Categorías en escaparate (9/12/2026, dibujo C de .superpowers/brainstorm/retoques-2026-12-09/; el propietario:
    «categoria c» y, con sus fotos, «me gusta»). Sustituye al mosaico del 5/12. A la izquierda, una foto grande de
    ambiente; a la derecha, las categorías de más a menos productos. Al pasar el ratón (o el foco) por una, la foto
    cambia (app.js, safe("escaparate")). En el móvil no hay foto grande: cada fila lleva la suya en pequeño.
    Si una categoría no tiene foto de ambiente, sale la de su mejor valorado."""
    secs = []
    for i, sec in enumerate(secciones_con_productos()):
        suyos = [p for p in prods if seccion_de(p) is sec]
        if suyos:
            secs.append((sec, i, suyos))
    if not secs:
        return ""
    secs.sort(key=lambda x: -len(x[2]))  # estable: a igual número, el orden del menú
    fotos, filas = [], []
    for k, (sec, i, suyos) in enumerate(secs):
        on = " on" if k == 0 else ""
        grande, mini, clase = foto_categoria(sec["id"]), foto_categoria(sec["id"], mini=True), ""
        if not grande:
            p = foto_menu(suyos)
            grande = mini = img_tarjeta(p) if p else None
            clase = " esc-producto"
        if grande:
            fotos.append(f'<img class="esc-foto{clase}{on}" data-esc="{k}" src="{e(grande)}" alt="" '
                         f'loading="lazy" decoding="async" width="1000" height="1000">')
        mini_html = (f'<img class="esc-mini{clase}" src="{e(mini)}" alt="" loading="lazy" decoding="async" width="400" height="400">'
                     if mini else '<span class="esc-mini" aria-hidden="true"></span>')
        filas.append(f'<li><a class="esc-fila{on}" href="categoria-{e(sec["id"])}.html" data-esc="{k}" '
                     f'style="{tinte_seccion(sec["id"], i)}">{mini_html}<span class="esc-nombre">{e(sec["corto"])}</span>'
                     f'<span class="esc-n">{len(suyos)} productos</span>{FLECHA_FILA}</a></li>')
    return f"""
<section class="envoltura bloque-r" aria-labelledby="r-cats">
  {cabeza_bloque(f"{len(secs)} categorías", "Elige por categoría", "Entra en una y verás todos sus productos, ordenados por nota.", "r-cats")}
  <div class="cat-esc" data-escaparate><div class="esc-vista" aria-hidden="true">{"".join(fotos)}</div>
  <ol class="esc-lista">{"".join(filas)}</ol></div>
</section>"""


def parejas_portada(aps, cuantas=6):
    """[(apartado, (p, q))]: los 2 de mejor nota de un apartado, una sección cada vez para que salgan variadas."""
    por_sec = {}
    for a, sec, suyos in aps:
        por_sec.setdefault(sec["id"], []).append((a, suyos))
    pares, turno = [], 0
    while len(pares) < cuantas and any(len(x) > turno for x in por_sec.values()):
        for lista in por_sec.values():
            if len(lista) > turno and len(pares) < cuantas:
                a, suyos = lista[turno]
                dos = con_nota(suyos)[:2]
                if len(dos) == 2:
                    pares.append((a, tuple(dos)))
        turno += 1
    return pares


def bloque_notas(aps, guias, prods, cats):
    """Guías y comparativas (5/12/2026, boceto aprobado; idea de la receta «Blog 01 Orbit» que trajo el propietario).
    Junta los bloques «Comparativas» y «Guías de compra»: primero una tarjeta por guía y luego 5 comparativas.
    Al pasar el ratón sube «Leer la guía» o «Comparar». Sin autores ni fechas: solo datos de la web."""
    def foto(p):
        return f'<img src="{e(img_tarjeta(p))}" alt="" loading="lazy" width="800" height="600">'

    def tarjeta(href, tinte, medio, titulo, tipo, dato, leer):
        return (f'<a class="nota-r" href="{href}" style="{tinte}"><span class="nota-r-foto">{medio}'
                f'<span class="nota-r-leer" aria-hidden="true"><span>{leer}</span></span></span>'
                f'<h3>{titulo}</h3><hr><span class="nota-r-meta"><span>{ICONO_LOGO}{tipo}</span><small>{dato}</small></span></a>')

    cartas = []
    for g in guias:
        cat = cats.get(g.get("categoria"))
        lista = productos_guia(g, cat, prods) if cat else []
        if not lista:
            continue
        sec = seccion_de(lista[0])
        cartas.append(tarjeta(f'guia-{e(g["slug"])}.html', tinte_seccion(sec["id"]), "".join(foto(p) for p in lista[:3]),
                              e(g["titulo"]), "Guía de compra", f"{len(lista)} productos", "Leer la guía"))
    for a, (x, y) in parejas_portada(aps, 5):
        sec = seccion_de(x)
        cartas.append(tarjeta(f'comparador.html#c={e(x["id"])},{e(y["id"])}', tinte_seccion(sec["id"]),
                              f'{foto(x)}<span class="cr-vs">vs</span>{foto(y)}',
                              f'{e(x["nombre"])} <span class="nota-r-vs">vs</span> {e(y["nombre"])}',
                              f'Comparativa · {e(a["nombre"])}',
                              f'{nota_txt(media(x["_punt"]))} vs {nota_txt(media(y["_punt"]))}', "Comparar"))
    if not cartas:
        return ""
    return f"""
<section class="envoltura bloque-r" aria-labelledby="r-notas">
  {cabeza_bloque("Guías y comparativas", "Para elegir bien", "Una guía para cada duda y los duelos más reñidos de cada apartado, frente a frente.", "r-notas")}
  <div class="notas-r">{"".join(cartas)}</div>
</section>"""


LOGOS = PLANTILLA / "logos"  # se copian a assets/logos/ (origen y reglas en plantilla/logos/LEEME.md)


def slug_marca(m):
    """Nombre de marca en minúsculas, sin acentos y solo a-z0-9 (6/12/2026): «TP-Link» -> «tplink».
    Es el nombre del logo y de la página de la marca; una marca escrita de dos formas cuenta como una."""
    sin = unicodedata.normalize("NFKD", m or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", sin.lower())


def marcas_con_pagina(prods):
    """Las 12 marcas con más productos, como [(nombre, slug, n)], por (-n, nombre en minúsculas) (6/12/2026).
    Cuenta por slug (HUAWEI y Huawei son una) y el nombre es la forma más usada (en empate, la primera por orden)."""
    formas, total = {}, {}
    for p in prods:
        m = p.get("marca")
        s = slug_marca(m)
        if not s:
            continue
        total[s] = total.get(s, 0) + 1
        formas.setdefault(s, {})
        formas[s][m] = formas[s].get(m, 0) + 1
    filas = [(sorted(f.items(), key=lambda x: (-x[1], x[0]))[0][0], s, total[s]) for s, f in formas.items()]
    return sorted(filas, key=lambda x: (-x[2], x[0].lower()))[:12]


def logo_marca(marca, perezoso=True, alt=None):
    """Logo de la marca como imagen (con sus colores), o "" si no hay archivo.
    Archivo: plantilla/logos/<slug_marca>.svg, recortado a su dibujo (viewBox).
    Los logos con letras, más bajos, para que todos pesen lo mismo a la vista.
    perezoso=False quita loading="lazy" (logo de la cabecera); alt="" lo marca como decorativo (6/12/2026)."""
    slug = slug_marca(marca)
    f = LOGOS / f"{slug}.svg"
    if not f.is_file():
        return ""
    vb = re.search(r'viewBox="([^"]+)"', f.read_text(encoding="utf-8"))
    ancho, alto = (float(x) for x in vb.group(1).split()[2:]) if vb else (1.0, 1.0)
    r = ancho / alto
    clase, h = (" ancho", 26) if r > 5 else ((" medio", 34) if r > 1.5 else ("", 40))
    texto_alt = e(marca) if alt is None else e(alt)
    carga = ' loading="lazy"' if perezoso else ""
    return (f'<img class="marca-logo{clase}" src="assets/logos/{slug}.svg" alt="{texto_alt}" '
            f'width="{round(h * r)}" height="{h}"{carga} decoding="async">')


def carrusel_marcas(marcas, sello, titulo, texto, id_, clase=""):
    """Sección con el carrusel de marcas (6/12/2026: sacado tal cual de bloque_marcas para reutilizarlo).
    marcas = [(nombre, href)]. Carrusel centrado (5/12/2026, dibujo A aprobado:
    .superpowers/brainstorm/marcas-carrusel-2026-12-05/dibujo.html): app.js deja la del centro entera, las de al lado a
    medias y el resto flojas; sin fin, con flechas, puntos, teclado, arrastre y paso solo cada 3 s con botón de pausa.
    Sin JS, la fila se pasa con el dedo y los mandos no salen."""
    def enlace(m, href):
        logo = logo_marca(m)
        if logo:
            return f'<a class="marca con-logo" href="{href}" title="{e(m)}">{logo}</a>'
        return f'<a class="marca" href="{href}">{e(m)}</a>'
    enlaces = "".join(enlace(m, href) for m, href in marcas)
    icono = ('<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.2" '
             'stroke-linecap="round" stroke-linejoin="round">{}</svg>')
    flecha = '<button class="flecha" type="button" aria-label="{texto}" data-flecha="{paso}">' + icono + '</button>'
    puntos = "".join(f'<button class="punto" type="button" aria-label="{e(m)}" data-punto="{i}"></button>'
                     for i, (m, _href) in enumerate(marcas))
    # Pausa: el paso solo dura más de 5 s, así que hay que poder pararlo (WCAG 2.2.2). app.js cambia su texto y su dibujo.
    pausa = ('<button class="pausa" type="button" aria-label="Pausar las marcas" data-pausa>'
             + icono.format('<path d="M9 6v12M15 6v12"/>') + '</button>')
    return f"""
<section class="envoltura{clase}" aria-labelledby="{id_}">
  {cabeza_bloque(sello, titulo, texto, id_)}
  <div class="carrusel" data-carrusel>
    <div class="marcas-ventana"><div class="marcas">{enlaces}</div></div>
    <div class="carrusel-mandos" hidden>
      {flecha.format('<path d="M15 5l-7 7 7 7"/>', texto="Marca anterior", paso="-1")}
      <div class="puntos">{puntos}</div>
      {flecha.format('<path d="M9 5l7 7-7 7"/>', texto="Marca siguiente", paso="1")}
      {pausa}
    </div>
    <p class="sr" data-carrusel-vivo aria-live="polite"></p>
  </div>
</section>"""


def bloque_marcas(prods):
    """Las 12 marcas con más productos, en tarjetas iguales, sin número (5/12/2026, capturas del propietario):
    cada una con su logo y sus colores; la que no tenga logo, con su nombre. El carrusel está en carrusel_marcas.
    Cada una lleva a su página, marca-<slug>.html (6/12/2026; antes, index.html?q=<marca>)."""
    top = marcas_con_pagina(prods)
    if not top:
        return ""
    return carrusel_marcas([(m, f"marca-{s}.html") for m, s, _n in top],
                           f"{CIFRAS.get('marcas', 0)} marcas", "Marcas", "Toca una para ver todo lo suyo.", "r-marcas")


# --------------------------------------------------------------------------- #
# Página de cada marca (6/12/2026, diseño: 03-guia/diseno-paginas-marca-2026-12-05.md §5 y §7.5)
# --------------------------------------------------------------------------- #
def bloque_otras_marcas(actual, top):
    """«Otras marcas» al pie de la página de una marca: el mismo carrusel de la portada con las otras 11, en el mismo
    orden y sin la de la página (`actual`, su slug). Lo pidió el propietario el 6/12/2026 («quiero lo de marca igual
    que tenemos en el panel principal»). top: el de marcas_con_pagina."""
    return carrusel_marcas([(m, f"marca-{s}.html") for m, s, _n in top if s != actual],
                           "Marcas", "Otras marcas", "Toca una para ver todo lo suyo.", "otras-marcas", " otras-marcas")


def pag_marca(marca, slug, suyos, top, sitio, cats):
    """La página de una marca: migas, la parte de arriba (hero_marca), todos sus productos con filtros y «Otras marcas».
    Los productos llevan la marca escrita como la página (6/12/2026): si los datos la escriben de dos formas
    («HUAWEI» y «Huawei»), filtro_marca no saca un filtro «Marca» con las dos.
    Con un solo apartado, el listado normal de ese apartado, sin pastillas, árbol ni notas por criterio (hoy no pasa
    con ninguna).
    En las tarjetas, el tipo de producto en vez de la marca; los del grupo «Otros de…» llevan ese nombre."""
    suyos = [dict(p, marca=marca) for p in suyos]
    n = len(suyos)
    grupos = grupos_marca(suyos, cats)
    aps = [a for _sec, lista, _t in grupos for a in lista]
    # Lo que cambia en el listado de una marca, con uno o con varios apartados (§5.3 y §7.4)
    opciones_marca = dict(nombre=marca, linea={p["id"]: ap["nombre"] for ap, _c, lista in aps for p in lista},
                          comparar=False, lateral=False, clase="listado-marca", atributos=" data-pagina-marca",
                          notas_vacias=False, por_criterio=False)
    if len(aps) == 1:
        listado = listado_apartado(aps[0][0], aps[0][1], suyos, grupos[0][0], atajos="", **opciones_marca)
    else:
        sec_marca = {"id": f"marca-{slug}", "corto": marca, "nombre": marca}
        listado = listado_apartado(aps[0][0], aps[0][1], suyos, sec_marca, aps=aps,
                                   atajos=pastillas_marca(marca, grupos, n), arbol=arbol_marca(grupos), **opciones_marca)
    migas = (f'<nav class="migas envoltura-ancha migas-marca" aria-label="Estás en"><a href="index.html">Inicio</a> › '
             f'<a href="index.html#r-marcas">Marcas</a> › <span>{e(marca)}</span></nav>')
    cuerpo = f"""
{migas}{hero_marca(marca, n, grupos, fila_marca(marca, suyos, grupos))}
<section class="productos-marca" id="productos" aria-labelledby="productos-titulo">
  <h2 class="sr" id="productos-titulo">Todos los productos de {e(marca)}</h2>
{listado}
</section>
{bloque_otras_marcas(slug, top)}"""
    s = "s" if n != 1 else ""
    titulo = f"{marca}: {n} producto{s} comparado{s} | {sitio['nombre']}"
    cuales = f"Los {n} productos" if n != 1 else "El producto"  # con uno, en singular (como la pestaña)
    desc = (f"{cuales} de {marca} que hemos comparado, con sus datos oficiales y una nota clara. "
            "Filtra por categoría, nota y datos, y elige el tuyo.")
    return pagina(titulo, desc, cuerpo, sitio, cats, canonical=f"marca-{slug}.html")


def pag_inicio(prods, sitio, cats, guias):
    aps = apartados_portada(prods, cats)
    video = ultimo_video(sitio, prods)
    ids_aps = [a["id"] for a, _s, _l in aps]
    marcado = video[1][0]["_ap"] if video and video[1][0]["_ap"] in ids_aps else (ids_aps[0] if ids_aps else None)
    cuerpo = "".join([
        bloque_hero(prods),
        '\n<section class="envoltura" data-resultados hidden><h2>Resultados <small class="resultados-cuenta" data-resultados-cuenta aria-live="polite"></small></h2>'
        '<div class="rejilla" data-rejilla-busqueda></div></section>',
        bloque_redes(prods),
        bloque_presupuesto(aps, marcado) if PRECIOS else "",
        bloque_categorias(prods),
        bloque_como_funciona(prods, cats),
        bloque_video(video, prods, cats),
        bloque_mejor_nota(prods),
        bloque_cifras(prods),
        bloque_notas(aps, guias, prods, cats),
        bloque_marcas(prods),
    ])
    return pagina(f"{sitio['nombre']} · {sitio['lema']}",
                  "Comparativas de tecnología para Amazon España: elige cuánto quieres gastar y mira los productos con mejor nota, con datos oficiales y precio con fecha."
                  if PRECIOS else "Comparativas de tecnología para Amazon España: elige qué buscas y mira los productos con mejor nota, con datos oficiales.",
                  cuerpo, sitio, cats, canonical="index.html")


def pag_comparador(sitio, cats):
    # Comparador «Bento vivo» (dibujo aprobado el 7/12/2026): la página trae solo la estructura; app.js (safe("comparador"))
    # pinta secciones, apartados, productos, radar y tabla con los datos de db.js. Sin JavaScript queda el aviso de siempre.
    utiles = secciones_con_productos()
    pestanas = "".join(f'<button type="button" class="cx-b" style="--k:{i}" aria-pressed="false" data-sec-tab="{s["id"]}"><span>{e(s["corto"])}</span></button>'
                       for i, s in enumerate(utiles))
    titulo = "".join(f'<span class="pal" style="--w:{i}">{e(c)}</span>' for i, c in enumerate("Comparador"))
    cuerpo = f"""
<div class="bx cx" data-comparador>
<div class="bx-progreso" data-cx-progreso aria-hidden="true"></div>
<nav class="migas envoltura" aria-label="Estás en"><a href="index.html">Inicio</a> › <span>Comparador</span></nav>
<div class="envoltura">
  <header class="bx-cab cx-cab">
    <div>
      <p class="bx-marca cx-ctx rev" data-ctx></p>
      <h1 class="bx-h1 cx-h1" aria-label="Comparador"><span aria-hidden="true">{titulo}</span></h1>
      <p class="cx-lead rev" style="--d:200ms">Elige un apartado, marca dos o más productos y míralos lado a lado.</p>
    </div>
    <div class="bx-card cx-stat rev" style="--d:300ms" data-stat hidden></div>
  </header>
  <div class="bx-grid">
    <section class="bx-card cx-elige rev" style="--d:380ms" aria-label="Qué comparar">
      <div class="cx-bloque">
        <h2 class="bx-t" id="cx-t-sec">Sección</h2>
        <div class="cx-fila" role="group" aria-labelledby="cx-t-sec" data-fila-sec>{pestanas}</div>
      </div>
      <div class="cx-bloque" data-bloque-ap hidden>
        <h2 class="bx-t" id="cx-t-ap">Apartado</h2>
        <div class="cx-fila" role="group" aria-labelledby="cx-t-ap" data-ap-tabs></div>
      </div>
      <fieldset class="cx-bloque selector">
        <legend class="bx-t"><span>Productos a comparar</span><span class="cx-n" data-n-txt></span></legend>
        <div class="cx-chips" data-selector></div>
      </fieldset>
    </section>
    <div class="bx-grid cx-res" style="grid-column: 1 / -1" data-comparador-res data-n="0">
      <p class="vacia">Marca al menos dos productos para ver la comparación.</p>
    </div>
    <div class="cx-pie rev" style="--d:460ms">
      <p>Las notas son nuestra opinión, de 0 a 10, con los mismos criterios para todos los productos de la categoría. <a href="como-elegimos.html#criterios">Qué mide cada criterio</a>.</p>
      <button type="button" class="cx-copiar" data-copiar><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1.2 1.2"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1.2-1.2"/></svg><span data-copiar-t>Copiar enlace de esta comparación</span></button>
    </div>
  </div>
  <p class="sr" aria-live="polite" data-vivo></p>
</div>
<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs><linearGradient id="bx-grad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4da3ff"/><stop offset="1" stop-color="#0066cc"/></linearGradient></defs></svg>
<noscript><p class="envoltura">El comparador necesita JavaScript. Puedes ver cada ficha por separado desde las categorías.</p></noscript>
</div>"""
    return pagina(f"Comparador de tecnología lado a lado | {sitio['nombre']}",
                  "Compara cámaras y otros productos de tecnología lado a lado: tabla de características y gráficos superpuestos.",
                  cuerpo, sitio, cats, canonical="comparador.html", activo="comparador")


def productos_guia(g, cat, prods):
    """Los productos de una guía, en su orden. «seleccion»: [{"apartado": id, "max": n}, ...] en el orden en que se quieren.
    Sin ella, toda la categoría."""
    candidatos = [p for p in prods if p["categoria"] == cat["id"] and not p.get("_sin_valorar")]
    if g.get("seleccion"):
        lista = []
        for sel in g["seleccion"]:
            del_ap = [p for p in candidatos if (subcat_de(p, cat) or {}).get("id") == sel["apartado"]]
            del_ap.sort(key=lambda p: media(p["_punt"]) or 0, reverse=True)
            lista += del_ap[:sel.get("max", 3)]
        return lista
    return sorted(candidatos, key=lambda p: media(p["_punt"]) or 0, reverse=True)


def pag_guia(g, cat, prods, sitio, cats):
    lista = productos_guia(g, cat, prods)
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
                  canonical=f"guia-{g['slug']}.html", activo=SECCION_CAT[cat["id"]]["id"], jsonld=ld)


def listado_rebajas(lista, cats, rebajas, resto):
    """Rebajas (o, si hoy no hay, ideas de regalo) con la misma receta que un apartado: el mismo marco de
    filtros (ordenar, sección, apartado y marca, con su cuenta), el mismo «Ordenar por» y las mismas tarjetas.
    resto: los productos sin rebaja, para la columna de la derecha.
    Sin filtros de «menos de X €»: el propietario no los quiere aquí."""
    datos, secs, aps, marcas = {}, {}, {}, {}
    for p in lista:
        c = cats[p["categoria"]]
        sec, ap = seccion_de(p), subcat_de(p, c)
        sid, aid = sec["id"], (ap or {}).get("id") or p["_ap"]
        secs.setdefault(sid, [sec["nombre"], 0])[1] += 1
        aps.setdefault(aid, [(ap or {}).get("nombre") or aid, 0, sec["corto"]])[1] += 1
        m = p.get("marca") or "—"
        marcas[m] = marcas.get(m, 0) + 1
        datos[p["id"]] = ficha_filtro(p, {"sec": sid, "ap": aid})
    orden = opciones_orden(lista, PRECIOS, primero="descuento" if rebajas else None)
    bloques = [f"""<div class="filtro">
  <label class="filtro-titulo" for="orden">{icono("ordenar")}Ordenar por</label>
  <select id="orden" data-f-orden>{orden}</select>
</div>"""]
    # Con varias secciones, «Apartado» y «Marca» solo se abren al elegir una sección,
    # y solo con lo de esa sección (data-depende; lo hace app.js).
    dep = ' data-depende="sec" hidden' if len(secs) >= 2 else ""
    if len(secs) >= 2:
        ops = "".join(casilla("sec", k, e(v[0]), v[1]) for k, v in sorted(secs.items(), key=lambda kv: kv[1][0].lower()))
        bloques.append(f'<fieldset class="filtro"><legend class="filtro-titulo">{icono("multi")}Sección</legend><ul class="opciones">{ops}</ul>'
                       f'<p class="filtro-pista" data-depende-pista="sec">Elige una sección y se abren sus apartados y marcas.</p></fieldset>')
    if len(aps) >= 2:
        ops = "".join(casilla("ap", k, e(v[0]), v[1]) for k, v in sorted(aps.items(), key=lambda kv: kv[1][0].lower()))
        largo = lista_larga(len(aps))
        bloques.append(f'<fieldset class="filtro"{dep}><legend class="filtro-titulo">{icono("multi")}Apartado</legend><ul class="opciones{largo}">{ops}</ul></fieldset>')
    if len(marcas) >= 2:
        ops = "".join(casilla("marca", m, e(m), n) for m, n in sorted(marcas.items(), key=lambda kv: kv[0].lower()))
        largo = lista_larga(len(marcas))
        dep_marca = dep.replace('"sec"', '"sec,ap"')  # y, si eliges apartado, solo las marcas de ese apartado
        bloques.append(f'<fieldset class="filtro"{dep_marca}><legend class="filtro-titulo">{icono("tipo")}Marca</legend><ul class="opciones{largo}">{ops}</ul></fieldset>')
    panel = marco_filtros(bloques, len(lista), busca=False)
    tarjetas = "".join(tarjeta(p, cats[p["categoria"]], {"punt": p["_punt"]}) for p in lista)
    return f"""
<div class="envoltura-ancha listado" data-listado>
  {panel}
  <div class="listado-resultados">
    <div class="resultados-barra">
      <p class="resultados-total" aria-live="polite"><b data-filtros-total>{len(lista)}</b> <span data-filtros-palabra>productos</span></p>
      <button type="button" class="btn btn-sec filtros-abrir" data-filtros-abrir aria-controls="filtros" aria-expanded="false">{icono("filtros")}Filtros <span class="contador" data-filtros-n hidden></span></button>
    </div>
    <div class="filtros-activos" data-filtros-activos hidden></div>
    <div class="rejilla rejilla-listado rejilla-compacta" data-rejilla-filtros>{tarjetas}</div>
    <div class="vacia" data-filtros-vacio hidden><p>Ningún producto cumple todos estos filtros.</p><p><button type="button" class="btn btn-sec" data-filtros-limpiar>Quitar filtros</button></p></div>
    <div class="franja-filtros" data-franja hidden>
      <p><b data-franja-filtros>0 filtros</b> · <span data-franja-productos>{len(lista)} productos</span></p>
      <button type="button" class="btn btn-sec btn-peq" data-filtros-copiar>{icono("enlace")}Copiar enlace</button>
    </div>
  </div>
  {columna_ofertas(resto)}
</div>
<script type="application/json" id="datos-filtros">{json_en_script(datos)}</script>"""


def pag_ofertas(prods, sitio, cats):
    """Página de rebajas (en Navidad, «Rebajas de Navidad»). Solo rebajas de verdad: precio de antes
    guardado, mayor que el de hoy y precio revisado hace 7 días o menos (en_oferta). Si hoy no hay,
    lo dice con cariño y enseña las ideas de regalo, con el mismo marco y los mismos filtros."""
    t = TEMPORADA
    of = [p for p in prods if en_oferta(p)]
    of.sort(key=descuento, reverse=True)
    resto = [p for p in prods if not en_oferta(p)]  # para la columna de la derecha
    ideas = por_nota([p for p in prods if p.get("_regalo")]) if t else []
    titulo_h1 = t["titulo"] if t else "Ofertas en tecnología"
    ante = f'<p class="antetitulo" data-temporada>{ICONO_ESTRELLA} {e(t["nombre"])}</p>' if t else ""
    texto = ("Solo rebajas de verdad: productos analizados que tienen guardado el precio de antes y cuyo precio "
             f"hemos revisado hace {DIAS_OFERTA} días o menos (o hasta el día en que acaba la oferta). Los precios cambian rápido: confírmalo siempre en Amazon antes de comprar.")
    if not PRECIOS:  # precios apagados: sin rebajas; la página enseña solo las ideas de regalo, sin precio
        titulo_h1 = "Ideas de regalo"
        texto = "El que tiene mejor nota en cada apartado. El precio, míralo en Amazon antes de comprar."
    cabeza = f"""
<section class="cabeza-banda">
  <div class="envoltura-ancha cabeza-banda-dentro">
    <div>{ante}<h1>{e(titulo_h1)}</h1></div>
    <div class="cabeza-banda-texto"><p class="entradilla">{e(texto)}</p></div>
  </div>
</section>"""
    titulo = (f"{t['titulo']}: rebajas e ideas de regalo de tecnología | {sitio['nombre']}" if t
              else f"Ofertas en tecnología | {sitio['nombre']}")
    desc = "Rebajas de tecnología en Amazon España en productos analizados, con el precio de antes comprobado."
    if not PRECIOS:
        titulo = f"Ideas de regalo de tecnología | {sitio['nombre']}"
        desc = "Ideas de regalo de tecnología: el producto con mejor nota de cada apartado, con datos oficiales."
        if ideas:
            return pagina(titulo, desc, cabeza + listado_rebajas(ideas, cats, rebajas=False, resto=resto), sitio, cats,
                          canonical="ofertas.html", activo="ofertas")
        vacia = f'<section class="envoltura"><div class="vacia"><p>Ahora no hay ideas de regalo.</p>{mientras_tanto(cats)}</div></section>'
        return pagina(titulo, desc, cabeza + vacia, sitio, cats, canonical="ofertas.html", activo="ofertas", extra_head=NOINDEX)
    if of:
        regalos_html = ""
        if ideas:
            regalos_html = f"""
<section class="envoltura-ancha regalos-debajo" id="ideas-regalo" data-temporada>
  <div class="titulo-seccion"><h2>{ICONO_REGALO} Ideas de regalo</h2></div>
  <p class="regalos-nota">El mejor valorado de cada apartado, con precio confirmado.</p>
  <div class="rejilla rejilla-3">{"".join(tarjeta(p, cats[p["categoria"]], {"punt": p["_punt"]}) for p in ideas[:6])}</div>
</section>"""
        cuerpo = cabeza + listado_rebajas(of, cats, rebajas=True, resto=resto) + regalos_html
        return pagina(titulo, desc, cuerpo, sitio, cats, canonical="ofertas.html", activo="ofertas")
    if ideas:
        aviso = f"""
<section class="envoltura-ancha" id="ideas-regalo">
  <div class="aviso-sin-rebajas" data-temporada>{ICONO_REGALO}<div>
    <p><b>Hoy no hay rebajas de verdad en lo que hemos analizado.</b> No nos inventamos descuentos: solo enseñamos uno cuando tenemos el precio de antes y lo hemos revisado hace {DIAS_OFERTA} días o menos, o hasta el día en que acaba la oferta.</p>
    <p>Mientras tanto, te dejamos nuestras <b>ideas de regalo</b>: el mejor valorado de cada apartado, con precio confirmado. Vuelve en unos días, que esto cambia rápido.</p>
  </div></div>
</section>"""
        cuerpo = cabeza + aviso + listado_rebajas(ideas, cats, rebajas=False, resto=resto)
        return pagina(titulo, desc, cuerpo, sitio, cats, canonical="ofertas.html", activo="ofertas")
    cuerpo = cabeza + f"""
<section class="envoltura"><div class="vacia"><p>Hoy no hay rebajas de verdad en los productos analizados. No nos inventamos descuentos: vuelve pronto.</p>{mientras_tanto(cats)}</div></section>"""
    return pagina(titulo, desc, cuerpo, sitio, cats, canonical="ofertas.html", activo="ofertas", extra_head=NOINDEX)


# Temas de la página de Contacto: (asunto del correo, texto de la tarjeta, dibujo 48×48, preguntas que se escriben solas)
TEMAS_CONTACTO = [
    ("Ayuda para elegir", "Quiero ayuda para elegir",
     '<path d="M6 9h5l4 22h22l4-15H13"/><circle cx="18" cy="38" r="2.5"/><circle cx="33" cy="38" r="2.5"/>',
     "Qué buscas:\nPara qué lo vas a usar:\n"),
    ("Dato incorrecto", "He visto un dato incorrecto",
     '<path d="M30 9l9 9-20 20H10v-9z"/><path d="M26 13l9 9"/>',
     "Producto (nombre o enlace):\nQué dato está mal:\nDónde lo has visto bien (enlace oficial, si lo tienes):\n"),
    ("Producto que falta", "Echo en falta un producto",
     '<path d="M8 15l16-7 16 7v18l-16 7-16-7z"/><path d="M8 15l16 7 16-7M24 22v18"/>',
     "Producto:\nPara qué apartado:\n"),
    ("Algo no funciona", "Algo no funciona en la web",
     '<rect x="15" y="14" width="18" height="24" rx="9"/><path d="M24 20v18M19 9l3 5M29 9l-3 5M15 23H8M33 23h7M15 32H9M33 32h6"/>',
     "Página (enlace):\nQué ha pasado:\nMóvil u ordenador:\n"),
    ("Idea para mejorar", "Tengo una idea para mejorar",
     '<path d="M18 31c-3-2.5-5-6-5-10a11 11 0 0 1 22 0c0 4-2 7.5-5 10v3H18z"/><path d="M19 39h10M21 43h6"/>', ""),
    ("Privacidad", "Privacidad y mis datos",
     '<path d="M24 6l14 5v11c0 9-6 16-14 20-8-4-14-11-14-20V11z"/><path d="M18 24l4 4 8-8"/>', ""),
    ("Otro tema", "Otro tema",
     '<circle cx="13" cy="24" r="3"/><circle cx="24" cy="24" r="3"/><circle cx="35" cy="24" r="3"/>', ""),
]


def pag_contacto(sitio, cats):
    """Contacto (9/12/2026, dibujo C aprobado: «contacto la c»). A la izquierda, el título, el correo bien grande con
    «Copiar correo» y el aviso de Amazon; a la derecha, los temas en una columna. Cada tema abre el correo con el asunto
    ya puesto (y unas preguntas, si ayudan). Sin formularios: la web sigue sin recoger datos (ver Privacidad)."""
    correo = ((sitio.get("titular") or {}).get("email") or "").strip()
    if not correo:
        avisar("Contacto: falta 'email' en datos/esquema.json > sitio > titular; los temas no abren el correo.")

    def tema(asunto, texto, dibujo, preguntas):
        href = f"mailto:{correo}?subject={quote(sitio['nombre'] + ' · ' + asunto, safe='')}"
        if preguntas:
            href += f"&body={quote(preguntas, safe='')}"
        return (f'<a class="contacto-tema" href="{e(href)}"><span class="contacto-ico"><svg viewBox="0 0 48 48" aria-hidden="true" '
                f'fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">{dibujo}</svg></span>'
                f'<span>{e(texto)}</span><svg class="contacto-flecha" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" '
                f'stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg></a>')
    bloque_correo = f"""
    <p class="contacto-etq">Nuestro correo</p>
    <a class="contacto-correo" href="mailto:{e(correo)}">{e(correo)}</a>
    <div class="contacto-copiar"><button class="btn btn-prim" type="button" data-copiar="{e(correo)}">Copiar correo</button><span class="contacto-copiado" role="status"></span></div>""" if correo else ""
    cuerpo = f"""
<section class="envoltura contacto">
 <div class="contacto-dos">
  <div class="contacto-info">
    <h1>Escríbenos</h1>
    <p class="contacto-intro">Elige un tema y se abrirá tu correo con el asunto ya escrito. Leemos todos los mensajes.</p>{bloque_correo}
    <p class="contacto-nota">No vendemos ni enviamos nada. Para pedidos, envíos o devoluciones, escribe a la atención al cliente de Amazon.es.</p>
  </div>
  <div class="contacto-temas">{"".join(tema(*t) for t in TEMAS_CONTACTO)}</div>
 </div>
</section>"""
    return pagina(f"Contacto | {sitio['nombre']}",
                  "Escríbenos: ayuda para elegir, un dato incorrecto, algo que no funciona o una idea para mejorar la web.",
                  cuerpo, sitio, cats, canonical="contacto.html")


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
<p>Los datos técnicos salen de la web del fabricante, de Icecat cuando la marca está, de los datos de producto de Amazon que revisamos a mano y de otras webs de confianza. Cuando hay varias fuentes, las comparamos; cada ficha cita las suyas. No copiamos textos, fotos ni reseñas de Amazon. Si no podemos confirmar un dato, aparece «—»: preferimos un hueco a un dato inventado.</p>
<h2>Cómo puntuamos</h2>
<p>Cada categoría tiene entre 5 y 6 criterios puntuados de 0 a 10. Algunos se calculan directamente con un dato técnico y un rango fijo (por ejemplo, la autonomía en minutos o el peso en gramos), así que dos productos con el mismo dato reciben la misma nota. Otros, como la calidad de imagen o la relación calidad-precio, son valoraciones del editor basadas en las especificaciones y los análisis publicados. La nota media es la media de esos criterios. Si un criterio no tiene sentido para un producto (por ejemplo, la batería de una webcam que va enchufada al ordenador), sale «No aplica» y no cuenta en la media. La relación calidad-precio solo se valora cuando hay un precio confirmado; si no, sale «—» y tampoco cuenta.</p>
<h2>Precios</h2>
<p>Los precios son orientativos y llevan la fecha en que los revisamos. Amazon cambia los precios a menudo: el que vale es el que ves en Amazon al comprar.</p>
<h2>Cómo ganamos dinero</h2>
<p>Si compras en Amazon a través de nuestros enlaces, Amazon nos paga una pequeña comisión. A ti no te cuesta nada más y no influye en las notas.</p>
<h2 id="criterios">Qué mide cada criterio</h2>"""
    if not PRECIOS:  # precios apagados (4/12/2026): hasta tener la API de Amazon
        como = como.replace("<p>Los precios son orientativos y llevan la fecha en que los revisamos. Amazon cambia los precios a menudo: el que vale es el que ves en Amazon al comprar.</p>",
                            "<p>De momento no enseñamos precios: Amazon los cambia a menudo y el que vale es el que ves allí al comprar. Pulsa «Ver precio en Amazon» en cada producto.</p>")
    como += "".join(f"<h3>{e(c['nombre'])}</h3>{criterios_html(c)}" for c in cats.values())
    legal = f"""
<h2>Titular de la web</h2>
<p>Nombre: {dato('nombre', 'nombre y apellidos o empresa')}<br>NIF: {dato('nif', 'NIF')}<br>Domicilio: {dato('domicilio', 'domicilio')}<br>Correo de contacto: {dato('email', 'correo de contacto')}</p>
<h2>Programa de afiliados de Amazon</h2>
<p>{e(sitio['nombre'])} participa en el Programa de Afiliados de Amazon EU, un programa de publicidad para afiliados diseñado para ofrecer a sitios web un modo de obtener comisiones por publicidad, publicitando e incluyendo enlaces a Amazon.es. En calidad de Afiliado de Amazon, obtengo ingresos por las compras adscritas que cumplen los requisitos aplicables.</p>
<p>Los botones «{texto_boton_amazon()}» son enlaces de afiliado. Las compras se realizan en Amazon, que es responsable de la venta, el envío y las devoluciones. Amazon y el logotipo de Amazon son marcas registradas de Amazon.com, Inc. o sus afiliados.</p>
<h2>Contenido</h2>
<p>Las valoraciones son opiniones editoriales. Los datos técnicos se revisan en fuentes oficiales, pero pueden contener errores o cambiar: si ves uno, escríbenos y lo corregimos.</p>"""
    contador_txt = ("\n<h2>Estadísticas de visitas</h2>\n<p>Para saber cuántas personas visitan la web y qué páginas se leen, usamos "
                    "Cloudflare Web Analytics, que no usa cookies ni guarda datos en tu navegador y no te sigue por otras webs. "
                    "Solo vemos cifras de conjunto, nunca quién eres.</p>"
                    if ((sitio.get("analitica") or {}).get("cloudflare") or "").strip() else "")
    priv = f"""
<h2>Qué datos recogemos</h2>
<p>Esta web no tiene formularios, no pide registro y no usa cookies propias de publicidad ni de analítica. Solo guarda en tu navegador (almacenamiento local) los productos que añades al comparador y la lista «Vistos hace poco», para recordarlos; no sale de tu dispositivo.</p>
<p>La lista «Vistos hace poco» guarda los identificadores de las últimas 8 fichas que abres, solo en tu navegador, para enseñártelas de nuevo. Para quitarla, pulsa «Borrar la lista» bajo «Vistos hace poco» o borra los datos del sitio en los ajustes de tu navegador. Si estás en una ficha, esa ficha puede volver a aparecer en la lista.</p>{contador_txt}
<h2>Al pulsar «{texto_boton_amazon()}»</h2>
<p>Pasas a Amazon.es, que puede usar sus propias cookies para atribuir la compra a nuestro enlace de afiliado. Consulta la política de privacidad y de cookies de Amazon.</p>
<h2>Alojamiento</h2>
<p>La web se sirve desde GitHub Pages (GitHub, Inc.), que puede registrar datos técnicos de la conexión, como la dirección IP, por seguridad.</p>
<h2>Quién es el responsable</h2>
<p>Los datos del titular de la web están en la página <a href="aviso-legal.html">Aviso legal</a>.</p>
<h2>Para qué usamos tu correo</h2>
<p>Si nos escribes, usamos tu correo y tu mensaje solo para responderte.</p>
<h2>Por qué podemos usarlo</h2>
<p>Nos escribes tú: tratamos tus datos para atender tu petición.</p>
<h2>Cuánto tiempo lo guardamos</h2>
<p>Lo guardamos mientras sea necesario para responderte.</p>
<h2>Tus derechos</h2>
<p>Puedes pedirnos acceso, rectificación, supresión, oposición, limitación y portabilidad de tus datos. Escribe a {dato('email', 'correo de contacto')}.</p>
<p>Si crees que no tratamos bien tus datos, puedes reclamar ante la Agencia Española de Protección de Datos: <a href="https://www.aepd.es" target="_blank" rel="noopener">www.aepd.es</a>.</p>
<h2>Redes sociales</h2>
<p>Si nos escribes por una red social, también se aplica la política de privacidad de esa red.</p>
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

ESPACIOS_HTML = re.compile(r"[ \t\r\n\f]+")


def compactar(h):
    """El HTML de una tarjeta en una línea para tarjetas.js: junta los espacios, saltos y sangrías, pero no toca
    los espacios fijos (U+00A0, U+202F) que puedan llegar en los textos de los productos (str.split() sí los
    cambiaba). Es prevención: hoy no hay ninguno, y «−N %» lleva un espacio normal."""
    return ESPACIOS_HTML.sub(" ", h).strip(" ")


def main():
    esquema, productos, cats = cargar()
    preparar_secciones(esquema, cats)
    GLOSARIO.update(esquema.get("glosario") or {})
    sitio = esquema["sitio"]
    global TEMPORADA, PRECIOS, ETIQUETA_AFILIADO
    ETIQUETA_AFILIADO = (esquema["sitio"].get("etiqueta_afiliado") or "").strip()
    TEMPORADA = leer_temporada(sitio)
    PRECIOS = sitio.get("mostrar_precios", True) is not False
    guias = esquema.get("guias", [])

    if SALIDA.exists():
        shutil.rmtree(SALIDA)
    (SALIDA / "assets").mkdir(parents=True)

    for p in productos:
        cat = cats[p["categoria"]]
        p["_punt"] = puntuaciones(p, cat)
        p["_sin_valorar"] = faltan_datos(p, cat)
        if p["_sin_valorar"]:
            p["_punt"] = {k: None for k in p["_punt"]}
            if not p.get("oculto"):
                avisar(f"{p['id']}: sale «Sin valorar» (menos de {MIN_DATOS_CLAVE} datos clave confirmados).")
        revisar_contradicciones(p, cat)
        p["_imgs"] = procesar_fotos(p, cat)
        p["_gama"] = gama_de(p, cat)
        if cat.get("subcategorias") and not subcat_de(p, cat):
            avisar(f"{p['id']}: falta 'subcategoria' (o no existe en esquema.json); sale en «Otros»")
    marcar_renta(productos, cats)
    marcar_regalo(productos, cats)
    revisar_superlativos(productos, cats)
    for p in productos:  # la gama se calcula antes de quitar los precios: así sale aunque estén apagados
        p["_gama_web"] = gama_web(p)
    if not PRECIOS:
        # Precios apagados: siguen en productos.json, pero no llegan a ninguna página ni a db.js.
        # Se quitan aquí, después de calcular la nota (la calidad-precio los usa) y las ideas de regalo.
        for p in productos:
            for k in ("precio", "precio_antes", "precio_fecha", "oferta_hasta"):
                p.pop(k, None)
    # Cada apartado tiene un id único en toda la web (el comparador los usa).
    vistos = {}
    for c in cats.values():
        for a in apartados_de(c):
            if a["id"] in vistos and vistos[a["id"]] != c["id"]:
                sys.exit(f"ERROR: el apartado '{a['id']}' está repetido en {vistos[a['id']]} y {c['id']}")
            vistos[a["id"]] = c["id"]
    for p in productos:
        p["_ap"] = ap_de(p, cats[p["categoria"]])
    CIFRAS.clear()
    CIFRAS.update(productos=len(productos), marcas=len({p["marca"] for p in productos if p.get("marca")}),
                  apartados=len({p["_ap"] for p in productos}))

    # Cuántos productos tiene cada categoría y si hay ofertas: decide qué sale en el menú.
    for c in cats.values():
        c["_n"] = sum(1 for p in productos if p["categoria"] == c["id"])
    for s in SECCIONES:
        s["_n"] = sum(1 for p in productos if seccion_de(p) is s)
    sitio["_n_ofertas"] = sum(1 for p in productos if en_oferta(p))
    sitio["_hay_ofertas"] = sitio["_n_ofertas"] > 0
    caducadas = [p["id"] for p in productos if p.get("precio_antes") and not en_oferta(p)]
    if caducadas:
        avisar(f"Rebajas que no salen (pasó su fecha «Hasta», precio de más de {DIAS_OFERTA} días o ya no más barato): {', '.join(caducadas)}")

    escribir = lambda nombre, txt: (SALIDA / nombre).write_text(txt, encoding="utf-8")

    # Página de cada apartado. Si la sección tiene un solo apartado, su página es la de la sección.
    paginas_ap = []
    AP_URL.clear()
    for s in SECCIONES:
        lista = [p for p in productos if seccion_de(p) is s]
        aps = apartados_con_productos(s, lista, cats)
        for a, cat, suyos in aps:
            if len(aps) == 1:
                AP_URL[a["id"]] = f"categoria-{s['id']}.html"
            else:
                AP_URL[a["id"]] = f"apartado-{a['id']}.html"
                paginas_ap.append((s, a, cat, suyos, aps))
    # Las demás subcategorías (apartados sin productos visibles, zonas, «por X», «Próximamente») tienen su página,
    # y cada una, cuántos productos visibles tiene (menú y pastillas).
    por_id = {p["id"]: p for p in productos}
    CUENTA.clear()
    for p in productos:
        CUENTA[p["_ap"]] = CUENTA.get(p["_ap"], 0) + 1
    for xid, (x, _s) in EXTRAS.items():
        if "zona" in x:
            CUENTA[xid] = sum(1 for i in x["zona"] if i in por_id)
        elif "por" in x:
            CUENTA[xid] = CUENTA.get(x["por"]["apartado"], 0)
    for xid in list(APARTADO) + list(EXTRAS):
        AP_URL.setdefault(xid, f"apartado-{xid}.html")
    MEGA[0] = mega_html(productos)

    for p in productos:
        cat = cats[p["categoria"]]
        mismos = [s for s in productos if s["categoria"] == p["categoria"] and s["id"] != p["id"]]
        if p.get("precio"):
            mismos.sort(key=lambda s: abs((s.get("precio") or 1e9) - p["precio"]))
        if p.get("subcategoria"):  # primero, los del mismo apartado
            mismos.sort(key=lambda s: s.get("subcategoria") != p["subcategoria"])
        escribir(f"producto-{p['id']}.html", pag_producto(p, cat, sitio, cats, alternativas(p, mismos),
                                                            [s for s in mismos if s.get("subcategoria") == p.get("subcategoria")]))

    escribir("ideas-regalo.html", pag_ideas_regalo(productos, sitio, cats))
    # Categorías y subcategorías vacías (10/12/2026, encargo de mejoras, el propietario: «me gusta»): ya no tienen
    # página con «Próximamente» (decisión anterior, 5/12/2026). Su dirección se queda como desvío, sin indexar,
    # a su categoría (o a la portada si la categoría entera está vacía), para que no se rompa ningún enlace viejo.
    for s in SECCIONES:
        lista = [p for p in productos if seccion_de(p) is s]
        if lista:
            escribir(f"categoria-{s['id']}.html", pag_seccion(s, lista, sitio, cats, guias))
        else:
            escribir(f"categoria-{s['id']}.html", pag_redireccion(s, "index.html", sitio, cats, vacia=True))
    for s, a, cat, suyos, aps in paginas_ap:
        escribir(AP_URL[a["id"]], pag_apartado(s, a, cat, suyos, aps, sitio, cats, guias))
    for s in SECCIONES:  # subcategorías sin filtros: zonas, «por X» y las vacías (desvío)
        for x in s["_entradas"]:
            xid = x.get("ap") or x.get("id")
            if not xid or (xid in APARTADO and CUENTA.get(xid)):
                continue  # títulos, enlaces y apartados con productos (ya tienen su página)
            if "zona" in x and CUENTA.get(xid):
                html = pag_zona(s, x, [por_id[i] for i in x["zona"] if i in por_id], sitio, cats)
            elif "por" in x and CUENTA.get(xid):
                html = pag_por(s, x, [p for p in productos if p["_ap"] == x["por"]["apartado"]], sitio, cats)
            else:
                html = pag_redireccion(s, f"categoria-{s['id']}.html" if s.get("_n") else "index.html", sitio, cats,
                                       vacia=True, canonical=AP_URL[xid])
            escribir(AP_URL[xid], html)
    # Direcciones viejas: primero las secciones de antes del 5/12/2026 («antes»), luego las categorías de datos.
    ids_sec = {s["id"] for s in SECCIONES}
    antes = {v: s for s in SECCIONES for v in s.get("antes") or [] if v not in ids_sec}
    for v, s in antes.items():
        escribir(f"categoria-{v}.html", pag_redireccion(s, f"categoria-{s['id']}.html", sitio, cats))
    for cid, s in SECCION_CAT.items():
        if cid not in ids_sec and cid not in antes and s.get("_n"):
            ap0 = apartados_de(cats[cid])[0]["id"]  # si su primer apartado está vacío (es un desvío), directo a la categoría
            destino = url_apartado(ap0, s) if CUENTA.get(ap0) else f"categoria-{s['id']}.html"
            escribir(f"categoria-{cid}.html", pag_redireccion(s, destino, sitio, cats))

    for g in guias:
        escribir(f"guia-{g['slug']}.html", pag_guia(g, cats[g["categoria"]], productos, sitio, cats))

    escribir("index.html", pag_inicio(productos, sitio, cats, guias))
    # Página de cada marca del carrusel de la portada (6/12/2026): las mismas 12, con la misma lista.
    top = marcas_con_pagina(productos)
    for marca, slug, _n in top:
        suyos = [p for p in productos if slug_marca(p.get("marca")) == slug]
        escribir(f"marca-{slug}.html", pag_marca(marca, slug, suyos, top, sitio, cats))
    escribir("comparador.html", pag_comparador(sitio, cats))
    escribir("ofertas.html", pag_ofertas(productos, sitio, cats))
    for slug, titulo, cuerpo, desc in legales(sitio, cats):
        escribir(f"{slug}.html", pag_texto(slug, titulo, cuerpo, sitio, cats, desc))
    escribir("contacto.html", pag_contacto(sitio, cats))
    escribir("404.html", pagina(f"Página no encontrada | {sitio['nombre']}", "Página no encontrada",
                                '<section class="envoltura texto"><h1>Esta página no existe</h1><p><a class="btn btn-prim" href="index.html">Volver al inicio</a></p></section>',
                                sitio, cats))

    # Datos para el JavaScript (comparador, buscador, ordenar)
    db = {
        "version": VER,
        "categorias": [{"id": c["id"], "nombre": c["nombre"], "corto": c["corto"], "grupos": c["grupos"], "ejes": [{"id": x["id"], "etiqueta": x["etiqueta"]} for x in c["ejes"]]} for c in cats.values()],
        # Secciones y apartados con productos: el comparador compara dentro de un apartado.
        # «antes»: ids viejos de la sección (enlaces viejos del comparador, #sec=moviles).
        "secciones": [{"id": s["id"], "corto": s["corto"], "antes": s.get("antes") or [], "apartados": [
            {"id": a["id"], "nombre": a["nombre"], "cat": c["id"], **({"grupos": a["grupos"]} if a.get("grupos") else {})}
            for a, c in entradas_ap(s)
            if any(p["_ap"] == a["id"] for p in productos)]} for s in secciones_con_productos()],
        "precios": PRECIOS,
        "productos": [{
            "id": p["id"], "categoria": p["categoria"], "ap": p["_ap"], "nombre": p["nombre"], "marca": p.get("marca", ""),
            "img": p["_imgs"][0], "url": p.get("affiliate_url") or "", "specs": p.get("specs") or {},
            **({"precio": p.get("precio"), "precio_antes": p.get("precio_antes"), "precio_fecha": p.get("precio_fecha"),
                "oferta": en_oferta(p), "oferta_hasta": p.get("oferta_hasta") if en_oferta(p) else None} if PRECIOS else {}),
            "punt": p["_punt"], "nota": media(p["_punt"]), "resumen": p.get("resumen", ""), "para_que": p.get("para_que", ""), "na": p.get("no_aplica") or [],
        } for p in productos],
    }
    (SALIDA / "assets" / "db.js").write_text(
        "(function(){\"use strict\";window.__DB__=" + json.dumps(db, ensure_ascii=False) + ";})();\n", encoding="utf-8")
    # Un solo molde (5/12/2026): el buscador enseña la misma tarjeta que las páginas, hecha aquí con tarjeta().
    # Va aparte porque app.js solo la pide cuando alguien empieza a buscar: las demás visitas no la descargan.
    tarjetas = {p["id"]: compactar(tarjeta(p, cats[p["categoria"]], {"punt": p["_punt"]})) for p in productos}
    (SALIDA / "assets" / "tarjetas.js").write_text(
        "window.__TARJETAS__=" + json.dumps(tarjetas, ensure_ascii=False) + ";\n", encoding="utf-8")

    for f in PLANTILLA.iterdir():
        if f.is_file():
            revisar_svg(f)
            shutil.copyfile(f, SALIDA / "assets" / f.name)
    (SALIDA / "assets" / "logos").mkdir(exist_ok=True)
    for f in LOGOS.glob("*.svg"):  # logos de las marcas de la portada
        revisar_svg(f)
        shutil.copyfile(f, SALIDA / "assets" / "logos" / f.name)
    (SALIDA / "assets" / "categorias").mkdir(exist_ok=True)
    for f in FOTOS_CAT.glob("*.webp"):  # fotos de ambiente de las categorías (escaparate y menú)
        shutil.copyfile(f, SALIDA / "assets" / "categorias" / f.name)
    (SALIDA / ".nojekyll").write_text("", encoding="utf-8")
    # Solo para Cloudflare (ver wrangler.jsonc). GitHub Pages no los usa. _redirects se escribe más abajo,
    # cuando ya están todas las páginas.
    # _headers: cabeceras que GitHub Pages no deja poner, y noindex en *.workers.dev para que Google no indexe la copia.
    escribir("_headers", "/*\n  X-Frame-Options: DENY\n  X-Content-Type-Options: nosniff\n"
             "  Strict-Transport-Security: max-age=31536000\n\n"
             "https://:version.:subdomain.workers.dev/*\n  X-Robots-Tag: noindex\n")
    imagen_compartir(sitio)

    base = (sitio.get("url_base") or "").rstrip("/")
    paginas = sorted(x.name for x in SALIDA.glob("*.html")
                     if x.name != "404.html" and NOINDEX.strip() not in x.read_text(encoding="utf-8"))
    # _redirects (Cloudflare): con html_handling "none", Cloudflare no sirve la portada en "/" por sí solo.
    # Y GitHub servía también las direcciones sin .html (/contacto): aquí llevan con 301 a la de .html,
    # para que no se rompa ningún enlace de fuera (mudanza, 9/12/2026). Cloudflare admite 2.000 reglas fijas.
    sin_html = sorted(x.stem for x in SALIDA.glob("*.html") if x.name != "404.html")
    # Enlaces cortos para los vídeos (10/12/2026, paso 1 del encargo de mejoras; el propietario: «si»):
    # /ir/<id> lleva a la ficha. 302 (temporal) para poder cambiar el destino más adelante sin que lo guarde el navegador.
    cortos = sorted(x.stem[len("producto-"):] for x in SALIDA.glob("producto-*.html"))
    if len(sin_html) + len(cortos) > 1900:
        avisar(f"_redirects: {len(sin_html) + len(cortos)} reglas, cerca del límite de 2.000 de Cloudflare")
    escribir("_redirects", "/ /index.html 200\n" + "".join(f"/{n} /{n}.html 301\n" for n in sin_html)
             + "".join(f"/ir/{c} /producto-{c}.html 302\n" for c in cortos))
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

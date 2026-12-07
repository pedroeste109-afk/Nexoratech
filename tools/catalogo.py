"""Catálogo de Nexora Tech: las reglas sobre los productos, escritas una sola vez.

Mejora 3 de la revisión de organización (5/12/2026; informe en 03-guia/revision-arquitectura-2026-12-05.html).
Lo usan tres programas, y así no puede pasar que cada uno tenga su propia copia de una regla:
- tools/build_site.py, que genera la web;
- tools/anadir_lote.py, que revisa los lotes de productos nuevos;
- el panel (05-herramientas/panel/panel.py), que lo carga desde la carpeta tools/ de cada web que maneja.

Solo reglas: no guarda nada y solo lee la carpeta de fotos (fotos()). Las pruebas están en
tools/pruebas/test_catalogo.py.
"""
import datetime as _dt
import re
from urllib.parse import urlsplit

DIAS_OFERTA = 7  # sin fecha «Hasta», una rebaja se enseña si su precio se revisó hace 7 días o menos
EXT_FOTO = (".jpg", ".jpeg", ".png", ".webp")


# --------------------------------------------------------------------------- #
# Categorías de datos y apartados (esquema.json > categorias)
# --------------------------------------------------------------------------- #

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


def grupos_de(cat, p=None):
    """Los grupos de datos técnicos de un producto: los de su apartado si los tiene (esquema.json >
    subcategorias > "grupos", p. ej. Robots aspiradores dentro de Hogar); si no, los de su categoría."""
    s = subcat_de(p, cat) if p is not None else None
    return (s or {}).get("grupos") or cat["grupos"]


def campos_de(cat, p=None):
    """Los datos técnicos que puede tener un producto: {id: campo}. Con p, los de su apartado."""
    return {c["id"]: c for g in grupos_de(cat, p) for c in g["campos"]}


# --------------------------------------------------------------------------- #
# Secciones del menú (esquema.json > secciones)
# --------------------------------------------------------------------------- #

def ap_de_entrada(x):
    """El apartado de verdad que nombra una entrada de una sección («moviles» o {"ap": "moviles", …}), o None
    si la entrada es otra cosa (zona, «por X», «Próximamente», enlace o título)."""
    if isinstance(x, str):
        return x
    return x.get("ap")


def seccion_por_apartado(esquema):
    """{id de apartado: sección}. Sin comprobar nada: build_site.py ya avisa de los errores del esquema."""
    mapa = {}
    for s in esquema.get("secciones") or []:
        for x in s.get("apartados") or []:
            ap = ap_de_entrada(x)
            if ap:
                mapa[ap] = s
    return mapa


def seccion_de(p, cat, mapa):
    """La sección de un producto: la de su apartado. Si no es un apartado de su categoría (borrado o renombrado
    en el esquema, o mal escrito), la del primer apartado de su categoría, como hace la web (build_site.seccion_de;
    test_catalogo.py comprueba que las dos coinciden en todas las categorías). mapa: seccion_por_apartado(esquema)."""
    s = subcat_de(p, cat)
    return mapa.get(s["id"]) if s and s["id"] in mapa else mapa.get(apartados_de(cat)[0]["id"])


# --------------------------------------------------------------------------- #
# Rebajas, enlace de Amazon y fotos
# --------------------------------------------------------------------------- #

def fin_rebaja(p):
    """Último día en que la web enseña la rebaja: (fecha, automática) o (None, False) si no hay rebaja.
    Con «oferta_hasta», ese día (incluido); si no, la fecha del precio + DIAS_OFERTA (automática)."""
    precio, antes = p.get("precio"), p.get("precio_antes")
    if not precio or not antes or antes <= precio:
        return None, False
    try:
        if p.get("oferta_hasta"):
            return _dt.date.fromisoformat(p["oferta_hasta"]), False
        return _dt.date.fromisoformat(p.get("precio_fecha") or "") + _dt.timedelta(days=DIAS_OFERTA), True
    except ValueError:
        return None, False


def en_oferta(p, hoy):
    """Rebaja visible hoy: precio de antes mayor que el de hoy y dentro de su plazo (fin_rebaja)."""
    fin = fin_rebaja(p)[0]
    return fin is not None and hoy <= fin


def enlace_amazon(asin, tag):
    """Enlace de afiliado de Amazon.es para un ASIN, con la etiqueta de la web (esquema.json > sitio)."""
    return f"https://www.amazon.es/dp/{asin}?tag={tag}"


# --------------------------------------------------------------------------- #
# Seguridad (6/12/2026, revisión de seguridad): qué ids y qué enlaces se aceptan
# --------------------------------------------------------------------------- #
ID_VALIDO = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
ASIN_VALIDO = re.compile(r"[A-Z0-9]{10}")
HOSTS_AMAZON = {"www.amazon.es", "amazon.es", "amzn.to", "amzn.eu"}


def id_valido(pid):
    """Un id de producto solo lleva minúsculas, números y guiones: así nunca se sale de su carpeta
    al escribir archivos (producto-<id>.html, assets/img/<id>-1.webp, fotos/<id>/)."""
    return isinstance(pid, str) and ID_VALIDO.fullmatch(pid) is not None


def asin_valido(asin):
    """Código de Amazon (ASIN): 10 letras mayúsculas o números."""
    return isinstance(asin, str) and ASIN_VALIDO.fullmatch(asin) is not None


def es_https(url):
    """Enlace https:// con servidor. Nunca «javascript:», «data:» ni «http://»."""
    if not isinstance(url, str) or not url.startswith("https://"):
        return False
    try:
        return bool(urlsplit(url).hostname)
    except ValueError:
        return False


def es_amazon(url):
    """Enlace https:// de Amazon.es o de sus enlaces cortos (amzn.to, amzn.eu): ningún otro dominio."""
    try:
        return es_https(url) and urlsplit(url).hostname in HOSTS_AMAZON
    except ValueError:
        return False


def fotos(carpeta_fotos, pid):
    """Las fotos de un producto, en orden: <id>-1, <id>-2… (por número) y luego las de la carpeta <id>/
    (por nombre). Solo las de ese id: «x-y-1.jpg» es del producto «x-y», no del «x»."""
    suelta = re.compile(re.escape(pid) + r"-(\d+)")
    sueltas = sorted((f for f in carpeta_fotos.glob(f"{pid}-*")
                      if f.suffix.lower() in EXT_FOTO and suelta.fullmatch(f.stem)),
                     key=lambda f: int(suelta.fullmatch(f.stem).group(1)))
    dentro = carpeta_fotos / pid
    en_carpeta = sorted(f for f in dentro.iterdir() if f.is_file() and f.suffix.lower() in EXT_FOTO) if dentro.is_dir() else []
    return sueltas + en_carpeta

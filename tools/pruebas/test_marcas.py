"""Pruebas de las páginas de marca (6/12/2026). Se lanzan desde la raíz con:
python -I -X utf8 -m unittest discover -s 01-web/tools/pruebas -p test_marcas.py

Lista prueba las funciones de la lista de marcas y del carrusel; Arriba, las de la parte de arriba de la página;
Listado, las del listado de sus productos. Solo Paginas genera la web entera (una vez, en una carpeta temporal).
Lo esperado sale de los datos (marcas_con_pagina, grupos_marca, validos…) o de productos y marcas hechos a mano, nunca
del catálogo de hoy: el propietario mete productos por el panel y las pruebas tienen que seguir valiendo (6/12/2026).
"""
import collections
import contextlib
import html
import io
import json
import math
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site as b  # noqa: E402
from test_portada import PROHIBIDAS, datos, generar  # noqa: E402

PRUEBA = "Marca De Prueba"  # inventada: sin logo y sin productos propios, así que vale con cualquier catálogo


def falsos():
    prods = []
    for i in range(10):
        prods += [{"marca": f"M{i:02d}"}] * 6
    prods += [{"marca": "HUAWEI"}] * 2 + [{"marca": "Huawei"}] * 3
    prods += [{"marca": "Zeta"}] * 4 + [{"marca": "Alfa"}] * 4 + [{"marca": "Bose"}] * 3
    prods += [{"marca": ""}, {}]
    return prods


class Lista(unittest.TestCase):
    def test_slug_marca(self):
        self.assertEqual(b.slug_marca("TP-Link"), "tplink")
        self.assertEqual(b.slug_marca("Señal Ñú"), "senalnu")
        self.assertEqual(b.slug_marca(None), "")

    def test_marcas_con_pagina_por_slug(self):
        r = b.marcas_con_pagina(falsos())
        self.assertEqual(len(r), 12)
        self.assertEqual(r.count(("Huawei", "huawei", 5)), 1)
        self.assertEqual(r[-1], ("Alfa", "alfa", 4))
        nombres = [x[0] for x in r]
        self.assertNotIn("Zeta", nombres)
        self.assertNotIn("Bose", nombres)

    def test_marcas_con_pagina_datos(self):  # con los datos reales: lo que pide §5, no la lista de hoy
        prods = datos()
        total = collections.Counter(b.slug_marca(p.get("marca")) for p in prods)
        total.pop("", None)
        r = b.marcas_con_pagina(prods)
        self.assertEqual(len(r), min(12, len(total)))
        self.assertEqual(len({s for _n, s, _c in r}), len(r))  # sin repetir
        for nombre, slug, n in r:
            self.assertEqual((b.slug_marca(nombre), n), (slug, total[slug]), nombre)
        self.assertEqual(r, sorted(r, key=lambda x: (-x[2], x[0].lower())))  # de más a menos productos
        fuera = [n for s, n in total.items() if s not in {x[1] for x in r}]
        if fuera:  # ninguna de las que se quedan fuera tiene más productos que la última de las 12
            self.assertLessEqual(max(fuera), r[-1][2])

    def test_logo_marca_opciones(self):  # los logos de Sony y Apple son archivos fijos; la marca sin logo, inventada
        self.assertIn('loading="lazy"', b.logo_marca("Sony"))
        self.assertIn('alt="Sony"', b.logo_marca("Sony"))
        self.assertNotIn("loading=", b.logo_marca("Sony", perezoso=False))
        self.assertIn('alt=""', b.logo_marca("Apple", alt=""))
        self.assertFalse((b.LOGOS / f"{b.slug_marca(PRUEBA)}.svg").exists())
        self.assertEqual(b.logo_marca(PRUEBA), "")

    def test_carrusel_marcas(self):
        marcas = [(f"Marca{i}", f"marca-{i}.html") for i in range(11)]
        h = b.carrusel_marcas(marcas, "11 marcas", "Más marcas", "Texto.", "r-otras", clase=" otras-marcas")
        self.assertEqual(h.count('<a class="marca'), 11)
        self.assertEqual(h.count("data-punto"), 11)
        self.assertIn('class="envoltura otras-marcas"', h)
        for t in ("data-carrusel", 'carrusel-mandos" hidden', "data-carrusel-vivo", 'aria-labelledby="r-otras"'):
            self.assertIn(t, h)
        for _n, href in marcas:
            self.assertIn(f'href="{href}"', h)


_PREPARADO = {}


def preparado():
    """Productos y categorías listos para las funciones de la parte de arriba, sin generar la web (6/12/2026):
    como main() pero sin tocar fotos: «_imgs» apunta a la foto propia si existe y, si no, al dibujo «pendiente»."""
    if not _PREPARADO:
        with contextlib.redirect_stdout(io.StringIO()):
            esquema, prods, cats = b.cargar()
            b.preparar_secciones(esquema, cats)
        for p in prods:
            cat = cats[p["categoria"]]
            p["_ap"] = b.ap_de(p, cat)
            p["_punt"] = b.puntuaciones(p, cat)
            p["_sin_valorar"] = b.faltan_datos(p, cat)
            if p["_sin_valorar"]:
                p["_punt"] = {k: None for k in p["_punt"]}
            fotos = b.catalogo.fotos(b.FOTOS, p["id"])
            p["_imgs"] = [f"assets/img/{p['id']}-1.webp"] if fotos else [f"assets/img/{p['id']}-pendiente.svg"]
        _PREPARADO.update(prods=prods, cats=cats)
    return _PREPARADO["prods"], _PREPARADO["cats"]


def de_marca(marca):
    prods, cats = preparado()
    suyos = [p for p in prods if b.slug_marca(p.get("marca")) == b.slug_marca(marca)]
    return suyos, cats, b.grupos_marca(suyos, cats)


def validos(grupos):
    """Los de la fila: con nota y foto propia, en el orden en que los elige el diseño (§7.5): el mejor de cada
    apartado, de mayor a menor nota (si empatan, en el orden de los grupos), y luego el resto por nota."""
    mejores, resto = [], []
    for _sec, aps, _t in grupos:
        for _ap, _cat, lista in aps:
            buenos = [p for p in b.por_nota(lista) if b.media(p["_punt"]) is not None and not p.get("_sin_valorar")
                      and "pendiente" not in b.img_tarjeta(p)]
            if buenos:
                mejores.append(buenos[0])
                resto += buenos[1:]
    mejores.sort(key=lambda p: -b.media(p["_punt"]))
    return mejores, resto


def todo():
    """El catálogo entero como si fuera una sola marca: (productos, categorías, grupos_marca). Con cualquier catálogo
    tiene muchas categorías y tipos y más de 12 productos con nota y foto, así que sirve para probar las reglas sin
    depender de cuántos productos tenga hoy cada marca."""
    prods, cats = preparado()
    return prods, cats, b.grupos_marca(prods, cats)


def buenos():
    """Los productos de todo el catálogo que pueden ir en una fila (con nota y foto propia), en el orden de validos()."""
    mejores, resto = validos(todo()[2])
    return mejores + resto


def mezcla():
    """Grupos hechos a mano con el catálogo entero: una categoría con varios tipos y otra con uno solo (el primer tipo
    de otra categoría). Así se prueban las dos formas de la pastilla y del árbol con cualquier catálogo."""
    g = todo()[2]
    varios = next(x for x in g if len(x[1]) >= 2)
    otra = next(x for x in g if x is not varios)
    uno = otra[1][0]
    return [varios, (otra[0], [uno], len(uno[2]))]


def con_varias():
    """La primera de las marcas con página que tiene productos en dos categorías o más (sale de los datos)."""
    prods, _c = preparado()
    for nombre, _s, _n in b.marcas_con_pagina(prods):
        if len(de_marca(nombre)[2]) >= 2:
            return nombre
    raise unittest.SkipTest("ninguna marca con productos en dos categorías")


class Arriba(unittest.TestCase):
    def test_sello(self):  # con grupos de todo el catálogo: el texto no depende de los productos de hoy
        g = todo()[2]
        self.assertGreaterEqual(len(g), 4)
        self.assertEqual(b.sello_marca(13, g[:4]), "13 productos · 4 categorías")
        self.assertEqual(b.sello_marca(5, g[:2]), "5 productos · 2 categorías")
        corto = b.e(g[0][0]["corto"])  # con una sola categoría, su nombre
        self.assertEqual(b.sello_marca(16, g[:1]), f"16 productos · {corto}")
        self.assertEqual(b.sello_marca(1, g[:1]), f"1 producto · {corto}")

    def test_sin_marca(self):
        self.assertEqual(b.sin_marca("Sony WF-1000XM5", "Sony"), "WF-1000XM5")
        self.assertEqual(b.sin_marca("sony wh", "Sony"), "wh")
        self.assertEqual(b.sin_marca("Pixel 10a", "Google"), "Pixel 10a")
        self.assertEqual(b.sin_marca("Sony", "Sony"), "Sony")

    def test_grupos_otros(self):
        suyos, cats, g = de_marca(con_varias())
        suelto = dict(suyos[0], id="suelto-de-prueba", _ap=None, subcategoria=None)
        g2 = b.grupos_marca(suyos + [suelto], cats)
        ids = [ap["id"] for _s, aps, _t in g2 for ap, _c, _l in aps]
        self.assertTrue(any(i.endswith("-otros") for i in ids), ids)
        self.assertEqual(sum(len(l) for _s, aps, _t in g2 for _a, _c, l in aps), len(suyos) + 1)
        self.assertEqual(sum(t for _s, _a, t in g2), len(suyos) + 1)
        totales = [t for _s, _a, t in g]
        self.assertEqual(totales, sorted(totales, reverse=True))
        self.assertEqual(sum(len(l) for _s, aps, _t in g for _a, _c, l in aps), len(suyos))

    def cartas(self, fila):
        return re.findall(r'<a class="hero-carta".*?</a>', fila)

    def ids(self, cartas):
        return [re.search(r'href="producto-([^"]+)\.html"', c).group(1) for c in cartas]

    def test_fila_piramide(self):  # todo el catálogo como una marca: 12 productos, sin copias
        prods, _c, g = todo()
        mejores, resto = validos(g)
        self.assertGreaterEqual(len(mejores), 3)
        self.assertGreaterEqual(len(mejores) + len(resto), 12)
        fila = b.fila_marca(PRUEBA, prods, g)
        cartas = self.cartas(fila)
        self.assertEqual(len(cartas), 12)
        self.assertNotIn("data-copia", fila)
        # El mejor en el centro (posición 5), y luego 6 y 4. Es mejores[0] y no max(): si dos empatan, manda el orden
        # de los grupos (test_fila_empate).
        self.assertEqual(b.media(mejores[0]["_punt"]), max(b.media(p["_punt"]) for p in mejores + resto))
        for pos, p in ((5, mejores[0]), (6, mejores[1]), (4, mejores[2])):
            self.assertIn(f'href="producto-{p["id"]}.html"', cartas[pos], pos)

    def test_fila_empate(self):  # tres con la misma nota, de tres tipos: van en el orden de los grupos (§7.5)
        _p, cats, _g = todo()
        trio, aps = [], set()
        for p in buenos():
            if p["_ap"] not in aps:
                aps.add(p["_ap"])
                trio.append(dict(p, _punt={k: 8.0 for k in p["_punt"]}))
        trio = trio[:3]
        g = b.grupos_marca(trio, cats)
        orden = [lista[0] for _s, grupo, _t in g for _a, _c, lista in grupo]
        self.assertEqual(len(orden), 3)
        cartas = self.cartas(b.fila_marca(PRUEBA, trio[::-1], g))
        for pos, p in zip((5, 6, 4), orden):
            self.assertIn(f'href="producto-{p["id"]}.html"', cartas[pos], pos)

    def test_fila_copias(self):  # de 3 a 12 productos: con menos de 8, la lista se repite hasta 8 o más (NT = NR·⌈8/NR⌉)
        _p, cats, _g = todo()
        todos = buenos()
        self.assertGreaterEqual(len(todos), 12)
        for nr in range(3, 13):
            suyos = todos[:nr]
            fila = b.fila_marca(PRUEBA, suyos, b.grupos_marca(suyos, cats))
            cartas = self.cartas(fila)
            nt = nr if nr >= 8 else nr * math.ceil(8 / nr)
            self.assertEqual(len(cartas), nt, nr)
            ids = self.ids(cartas)
            originales = [i for c, i in zip(cartas, ids) if "data-copia" not in c]
            self.assertEqual(sorted(originales), sorted(p["id"] for p in suyos), nr)  # cada uno, una vez sin copia
            self.assertEqual(sum('data-copia aria-hidden="true" tabindex="-1"' in c for c in cartas), nt - nr, nr)
            self.assertEqual(ids, ids[nr:] + ids[:nr], nr)  # las copias siguen el ciclo: sin saltos al dar la vuelta
            self.assertNotIn("inert", fila)
            self.assertIn(f'aria-label="Productos de {PRUEBA}"', fila)

    def test_fila_tarjeta(self):  # las tarjetas de la fila de cada marca con página
        prods, _c = preparado()
        vistas = 0
        for marca, _s, _n in b.marcas_con_pagina(prods):
            suyos, _c, g = de_marca(marca)
            fila = b.fila_marca(marca, suyos, g)
            por_id = {p["id"]: p for p in suyos}
            for c in self.cartas(fila):
                vistas += 1
                p = por_id[self.ids([c])[0]]
                sec = b.seccion_de(p)
                ap = next(a for s, aps, _t in g for a, _c2, l in aps if p in l)
                nota = b.nota_txt(b.media(p["_punt"]))
                self.assertIn(f'aria-label="{b.e(p["nombre"])}, {b.e(b.minuscula(ap["nombre"]))}, nota {nota} de 10"', c)
                self.assertIn(f'style="{b.tinte_seccion(sec["id"], b.SECCIONES.index(sec))}"', c)
                self.assertIn('<img src="', c)
                self.assertIn('alt=""', c)
                self.assertIn(f'hero-carta-nombre">{b.e(b.sin_marca(p["nombre"], marca))}<', c)
        self.assertGreater(vistas, 0)

    def test_sin_fila_con_menos_de_3(self):
        _p, cats, _g = todo()
        dos = buenos()[:2]
        g2 = b.grupos_marca(dos, cats)
        self.assertEqual(b.fila_marca(PRUEBA, dos, g2), "")
        h = b.hero_marca(PRUEBA, 2, g2, "")
        self.assertNotIn("data-hero-pausa", h)
        self.assertNotIn("data-hero-fila", h)

    def test_hero_titulo(self):  # los logos de Sony (ancho) y Apple (cuadrado) son archivos fijos; la marca sin logo, inventada
        prods, _c, g = todo()
        fila = b.fila_marca("Sony", prods, g)
        h = b.hero_marca("Sony", 13, g, fila)
        self.assertIn('<section class="hero hero-marca" data-hero data-sin-entrada aria-labelledby="hero-titulo">', h)
        self.assertEqual(h.count("<h1"), 1)
        titulo = re.search(r"<h1.*?</h1>", h, re.S).group(0)
        self.assertIn("logo-ancho", titulo)
        self.assertIn('id="hero-titulo"', titulo)
        self.assertNotIn("loading=", titulo)
        self.assertNotIn("<span>Sony</span>", titulo)
        self.assertIn(f'<p class="hero-marca-sello">{b.sello_marca(13, g)}</p>', h)
        self.assertIn('<p class="hero-sub">Todo lo que hemos comparado de Sony, con sus datos oficiales y una nota clara.</p>', h)
        self.assertIn("data-hero-pausa", h)
        t = re.search(r"<h1.*?</h1>", b.hero_marca("Apple", 5, g, ""), re.S).group(0)
        self.assertIn("logo-cuadrado", t)
        self.assertIn('alt=""', t)
        self.assertIn("<span>Apple</span>", t)
        t = re.search(r"<h1.*?</h1>", b.hero_marca(PRUEBA, 5, g, ""), re.S).group(0)
        self.assertIn("logo-texto", t)
        self.assertIn(f"<span>{PRUEBA}</span>", t)
        self.assertNotIn("<img", t)


def texto(trozo):
    """El texto que se ve de un trozo de HTML, con los espacios juntos."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", trozo)).strip()


def sin_hijos(arbol):
    """El árbol sin los apartados de dentro de cada raíz: quedan solo las raíces."""
    return re.sub(r'<ul class="opciones arbol-hijos">.*?</ul>', "", arbol)


def para_listado(marca):
    """Lo que necesita listado_apartado en modo «varios apartados» para una marca: (productos, grupos, aps, sección)."""
    suyos, _c, g = de_marca(marca)
    aps = [a for _s, lista, _t in g for a in lista]
    return suyos, g, aps, {"id": f"marca-{b.slug_marca(marca)}", "corto": marca, "nombre": marca}


CUENTA_RAIZ = r'<span class="cuenta" data-cuenta(?:-padre)?>(\d+)</span>'


class Listado(unittest.TestCase):
    """El listado de la marca (6/12/2026): los parámetros nuevos de tarjeta, panel_filtros y listado_apartado, y
    el árbol y las pastillas de la marca. Que con los valores por defecto la salida no cambia lo demuestra la
    comparación de la web entera, no estas pruebas."""

    def meta(self, tarjeta):
        return re.search(r'<p class="tarjeta-meta">.*?</p>', tarjeta).group(0)

    def listado(self, marca, **k):
        suyos, _g, aps, sec = para_listado(marca)
        return b.listado_apartado(aps[0][0], aps[0][1], suyos, sec, aps=aps, **k)

    def panel(self, suyos, **k):
        """panel_filtros como en la página de una marca, con estos productos (de una marca o hechos a mano)."""
        _p, cats = preparado()
        g = b.grupos_marca(suyos, cats)
        aps = [a for _s, lista, _t in g for a in lista]
        sec = {"id": "marca-de-prueba", "corto": PRUEBA, "nombre": PRUEBA}
        return b.panel_filtros(aps[0][0], aps[0][1], suyos, aps=aps, sec=sec, arbol=b.arbol_marca(g), **k)[0]

    def test_tarjeta_linea(self):
        prods, cats = preparado()
        p = next(x for x in prods if x.get("marca") and x["marca"].lower() not in x["nombre"].lower())
        cat, extra = cats[p["categoria"]], {"punt": p["_punt"]}
        marca = f'<span>{b.e(p["marca"])}</span>'
        self.assertIn(f'<p class="tarjeta-meta">{marca}', b.tarjeta(p, cat, extra))
        h = b.tarjeta(p, cat, extra, linea="Auriculares de botón")
        self.assertIn('<p class="tarjeta-meta"><span>Auriculares de botón</span>', h)
        self.assertNotIn(marca, h)
        # Detrás del tipo, las chapas de siempre («Ejemplo», «N versiones», «Idea de regalo»)
        ej = dict(p, ejemplo=True)
        chapas = self.meta(b.tarjeta(ej, cat, extra)).removeprefix(f'<p class="tarjeta-meta">{marca}')
        self.assertIn('class="chapa chapa-ejemplo"', chapas)
        self.assertEqual(self.meta(b.tarjeta(ej, cat, extra, linea="Tipo")), f'<p class="tarjeta-meta"><span>Tipo</span>{chapas}')

    def botones(self, h):
        return re.findall(r'<button type="button" class="atajo".*?</button>', h)

    def filtro(self, boton):
        return json.loads(html.unescape(re.search(r"data-atajo='([^']*)'", boton).group(1)))

    def test_pastillas_varias(self):  # una por categoría (§5.3); si en ella hay un solo tipo, con el nombre del tipo
        g = mezcla()
        (sec, aps, n1), (_sec2, [(ap, _c, _l)], n2) = g
        h = b.pastillas_marca(PRUEBA, g, n1 + n2)
        botones = self.botones(h)
        self.assertEqual([texto(x) for x in botones],
                         [f"Todos {n1 + n2}", f"{b.e(sec['corto'])} {n1}", f"{b.e(ap['nombre'])} {n2}"])
        self.assertTrue(h.startswith(f'<div class="atajos" role="group" aria-label="Categorías de {PRUEBA}">'))
        self.assertIn('aria-pressed="true"', botones[0])
        self.assertIn("data-atajo='{}'", botones[0])
        for x in botones[1:]:
            self.assertIn('aria-pressed="false"', x)
        for x in botones:
            self.assertIn('<span class="cuenta">', x)
        # Tocar una pastilla = marcar en el panel los tipos de esa categoría
        self.assertEqual([self.filtro(x) for x in botones[1:]],
                         [{"ap": [a["id"] for a, _c2, _l2 in aps]}, {"ap": [ap["id"]]}])

    def test_pastillas_una_categoria(self):  # la marca en una sola categoría: una pastilla por tipo
        sec, aps, n = mezcla()[0]
        botones = self.botones(b.pastillas_marca(PRUEBA, [(sec, aps, n)], n))
        self.assertEqual([texto(x) for x in botones],
                         [f"Todos {n}"] + [f"{b.e(ap['nombre'])} {len(lista)}" for ap, _c, lista in aps])
        self.assertEqual([self.filtro(x) for x in botones[1:]], [{"ap": [ap["id"]]} for ap, _c, _l in aps])

    def test_arbol_marca(self):
        g = mezcla()  # una categoría con varios tipos y otra con uno solo
        (sec, aps, n1), (_sec2, [(ap, _c, _l)], n2) = g
        arbol = b.arbol_marca(g)
        self.assertTrue(arbol.startswith('<fieldset class="filtro filtro-arbol" data-arbol data-nombre="Categoría">'))
        raices = re.findall(r"<li>.*?</label>", sin_hijos(arbol))
        self.assertEqual(len(raices), 2)
        self.assertIn(f'data-padre data-hijos="{" ".join(a["id"] for a, _c2, _l2 in aps)}"', raices[0])
        self.assertIn(f">{b.e(sec['corto'])}<", raices[0])
        # un solo tipo: casilla normal con el nombre del tipo
        self.assertIn(f'data-f="ap" value="{ap["id"]}"', raices[1])
        self.assertNotIn("data-padre", raices[1])
        self.assertIn(f">{b.e(ap['nombre'])}<", raices[1])
        self.assertEqual([int(x) for x in re.findall(CUENTA_RAIZ, sin_hijos(arbol))], [n1, n2])
        self.assertEqual(arbol.count('data-f="ap"'), len(aps) + 1)
        self.assertNotIn("data-category", arbol)
        # Y con cada marca con página: una raíz por categoría, y sus cuentas suman todos sus productos
        prods, _c = preparado()
        for marca, _s, _n in b.marcas_con_pagina(prods):
            suyos, _c, gm = de_marca(marca)
            a = sin_hijos(b.arbol_marca(gm))
            self.assertEqual(len(re.findall(r"<li>.*?</label>", a)), len(gm), marca)
            self.assertEqual(sum(int(x) for x in re.findall(CUENTA_RAIZ, a)), len(suyos), marca)

    def con_nota(self, nota):
        """Unos productos de verdad, de varios tipos, con todas sus notas cambiadas a mano por `nota`."""
        return [dict(p, _punt={k: nota for k in p["_punt"]}) for p in buenos()[:6]]

    def notas(self, h):
        return re.findall(r'data-f-nota value="(\d+)"', h)

    def test_notas_vacias(self):  # notas_vacias=False: solo las pastillas de «Nota Nexora» que tienen productos (§5.3)
        for nota, quedan in ((9.0, ["0", "7", "8"]), (8.0, ["0", "7", "8"]), (7.9, ["0", "7"]), (7.0, ["0", "7"])):
            suyos = self.con_nota(nota)
            self.assertEqual(self.notas(self.panel(suyos)), ["0", "7", "8"], nota)  # por defecto (categorías), las tres
            sin = self.panel(suyos, notas_vacias=False)
            self.assertEqual(self.notas(sin), quedan, nota)
            self.assertIn('data-f-nota value="0" checked', sin)

    def test_nota_solo_todas(self):  # ninguno llega a 7: «Todas» sola no filtra nada, así que el bloque no sale
        suyos = self.con_nota(6.5)
        self.assertEqual(self.notas(self.panel(suyos)), ["0", "7", "8"])  # por defecto (categorías), como siempre
        sin = self.panel(suyos, notas_vacias=False)
        self.assertNotIn("data-f-nota", sin)
        self.assertNotIn('data-nombre="Nota Nexora"', sin)

    def test_panel_arbol(self):
        suyos, _c, g = de_marca(con_varias())
        h = self.panel(suyos)
        self.assertIn(b.arbol_marca(g), h)
        self.assertEqual(h.count("data-arbol"), 1)

    def test_listado_marca_sin_extras(self):
        marca = con_varias()
        antes = b.PRECIOS
        try:
            b.PRECIOS = True
            con = self.listado(marca)
            self.assertIn("Comparar lado a lado", con)
            self.assertIn('class="lateral"', con)
            sin = self.listado(marca, comparar=False, lateral=False)
            self.assertNotIn("Comparar lado a lado", sin)
            self.assertNotIn('class="lateral"', sin)
        finally:
            b.PRECIOS = antes

    def test_listado_marca(self):
        marca = con_varias()
        suyos, _c, g = de_marca(marca)
        tipo = {p["id"]: ap["nombre"] for _s, aps, _t in g for ap, _c2, lista in aps for p in lista}
        pastillas = b.pastillas_marca(marca, g, len(suyos))
        h = self.listado(marca, nombre=f"todo {marca}", atajos=pastillas, arbol=b.arbol_marca(g), linea=tipo,
                         clase="listado-marca", atributos=" data-pagina-marca", notas_vacias=False)
        self.assertIn('<div class="envoltura-ancha listado con-barra listado-marca" data-listado data-pagina-marca>', h)
        self.assertIn(f'for="busca-lista">Buscar en todo {b.e(marca)}</label>', h)
        self.assertIn(pastillas, h)
        self.assertEqual(h.count('class="atajos"'), 1)
        self.assertIn(b.arbol_marca(g), h)
        self.assertEqual(h.count("data-arbol"), 1)
        tarjetas = re.findall(r'<article class="tarjeta.*?</article>', h, re.S)
        self.assertEqual(len(tarjetas), len(suyos))
        for t in tarjetas:
            pid = re.search(r'data-producto="([^"]+)"', t).group(1)
            self.assertTrue(self.meta(t).startswith(f'<p class="tarjeta-meta"><span>{b.e(tipo[pid])}</span>'), pid)
        # «Nota Nexora»: «Todas» y las que tienen productos de la marca; si ninguna, no sale el bloque
        mejor = max((b.media(p["_punt"]) for p in suyos if b.media(p["_punt"]) is not None), default=0)
        quedan = [v for v in ("7", "8") if mejor >= int(v)]
        self.assertEqual(self.notas(h), ["0"] + quedan if quedan else [])


def visible(h):
    """El texto que se ve dentro de <main>, sin los scripts (como test_sin_palabras_de_precio de la portada)."""
    main = h[h.find("<main"):h.find("</main>")]
    return re.sub(r"<script.*?</script>|<[^>]+>", " ", main, flags=re.S)


def descripcion(marca, n):
    """La descripción de la página de una marca para Google (§5.6), en singular con un solo producto."""
    if n == 1:
        return (f"El producto de {marca} que hemos comparado, con sus datos oficiales y una nota clara. "
                "Filtra por categoría, nota y datos, y elige el tuyo.")
    return (f"Los {n} productos de {marca} que hemos comparado, con sus datos oficiales y una nota clara. "
            "Filtra por categoría, nota y datos, y elige el tuyo.")


class Paginas(unittest.TestCase):
    """Las páginas de marca de la web generada (6/12/2026), sin precios y con Navidad, como hoy: una por cada marca de
    marcas_con_pagina (las 12 con más productos, que cambian cuando el propietario mete productos). Los casos que hoy
    no se dan (un solo apartado, un solo producto, «Otros de…», la marca escrita de dos formas) se prueban con
    pag_marca y productos de preparado()."""

    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.salida, cls.portada = generar(precios=False, temporada=True)
        cls.prods = datos()
        cls.doce = [s for _m, s, _n in b.marcas_con_pagina(cls.prods)]  # salen de los datos, no de una lista fija (§5)
        cls.nombre = {s: m for m, s, _n in b.marcas_con_pagina(cls.prods)}
        cls.paginas = {}
        for slug in cls.doce:
            f = cls.salida / f"marca-{slug}.html"
            if f.is_file():
                cls.paginas[slug] = f.read_text(encoding="utf-8")
        cls.sitio = json.loads((b.DATOS / "esquema.json").read_text(encoding="utf-8"))["sitio"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def pagina(self, slug):
        self.assertIn(slug, self.paginas, f"falta marca-{slug}.html")
        return self.paginas[slug]

    def suyos(self, slug):
        return [p for p in self.prods if b.slug_marca(p.get("marca")) == slug]

    def armar(self, marca, suyos):
        """pag_marca con unos productos de prueba (los de preparado(), con nota y foto como en main())."""
        prods, cats = preparado()
        return b.pag_marca(marca, b.slug_marca(marca), suyos, b.marcas_con_pagina(prods), self.sitio, cats)

    def con_suelto(self):
        """La página de una marca con un producto más sin apartado (va al grupo «Otros de…»): (html, productos, su tipo)."""
        marca = con_varias()
        suyos, cats, _g = de_marca(marca)
        suelto = dict(suyos[0], id="suelto-de-prueba", _ap=None, subcategoria=None)
        return self.armar(marca, suyos + [suelto]), len(suyos) + 1, f"Otros de {cats[suelto['categoria']]['corto'].lower()}"

    def test_doce_paginas(self):  # una página por marca de marcas_con_pagina, y ninguna más; la portada enlaza a todas
        self.assertEqual(len(self.doce), min(12, len({b.slug_marca(p.get("marca")) for p in self.prods} - {""})))
        self.assertEqual(sorted(f.name for f in self.salida.glob("marca-*.html")), sorted(f"marca-{s}.html" for s in self.doce))
        trozo = self.portada[self.portada.index('aria-labelledby="r-marcas"'):]
        trozo = trozo[:trozo.index("</section>")]
        self.assertEqual(re.findall(r'<a class="marca[^"]*" href="([^"]+)"', trozo), [f"marca-{s}.html" for s in self.doce])

    def test_solo_su_marca(self):
        por_id = {p["id"]: p for p in self.prods}
        for slug in self.doce:
            h = self.pagina(slug)
            tarjetas = re.findall(r'data-producto="([^"]+)"', h)
            cartas = re.findall(r'<a class="hero-carta" href="producto-([^"]+)\.html"', h)
            for pid in tarjetas + cartas:
                self.assertEqual(b.slug_marca(por_id[pid]["marca"]), slug, f"{slug}: {pid}")
            self.assertEqual(len(tarjetas), len(self.suyos(slug)), slug)
            # La fila está de verdad: con 3 o más productos con nota y foto, sus tarjetas (con las copias); si no, ninguna
            mejores, resto = validos(de_marca(self.nombre[slug])[2])
            nr = min(12, len(mejores) + len(resto))
            nt = 0 if nr < 3 else (nr if nr >= 8 else nr * math.ceil(8 / nr))
            self.assertEqual(len(cartas), nt, slug)

    def test_pastillas_suman_el_total(self):
        def cuentas(h):
            atajos = re.search(r'<div class="atajos".*?</div>', h, re.S).group(0)
            pastillas = [int(n) for n in re.findall(r'<span class="cuenta">(\d+)</span>', atajos)]
            return pastillas[0], sum(pastillas[1:]), int(re.search(r"<b data-filtros-total>(\d+)</b>", h).group(1))
        paginas = {slug: (self.pagina(slug), len(self.suyos(slug))) for slug in self.doce}
        h, n, _tipo = self.con_suelto()  # un producto sin apartado también cuenta en su pastilla (punto 1 de la ficha)
        paginas["marca con un producto suelto"] = (h, n)
        for nombre, (h, n) in paginas.items():
            self.assertEqual(cuentas(h), (n, n, n), nombre)  # «Todos», la suma de las demás y «N productos»

    def test_otros_con_su_tipo(self):  # un producto del grupo «Otros de…» lleva ese nombre como tipo en su tarjeta
        h, _n, tipo = self.con_suelto()
        art = re.search(r'<article class="tarjeta[^"]*" data-producto="suelto-de-prueba".*?</article>', h, re.S)
        self.assertIn(f'<p class="tarjeta-meta"><span>{b.e(tipo)}</span>', art.group(0))

    def test_marca_escrita_de_dos_formas(self):  # «Marca» y «MARCA»: una sola marca, sin filtro «Marca»
        marca = con_varias()
        _s, _c, g = de_marca(marca)
        uno, otro = g[0][1][0][2][0], g[1][1][0][2][0]  # de dos categorías: el listado de varios apartados
        h = self.armar(marca, [uno, dict(otro, marca=marca.upper())])
        self.assertIn("data-pagina-marca", h)
        self.assertNotIn("filtro-marca", h)

    def test_nada_de_mas(self):
        fuera = ("filtro-marca", "data-doble-precio", "Notas por criterio", "Comparar lado a lado", 'class="lateral"',
                 # los bloques de la portada (test_orden_portada)
                 'class="mosaico"', 'id="r-como"', "data-mejor-nota", 'class="cifras-r"', 'class="notas-r"', 'id="r-marcas"')
        for slug in self.doce:
            h = self.pagina(slug)
            for t in fuera:
                self.assertNotIn(t, h, f"{slug}: {t}")
            m = PROHIBIDAS.search(visible(h))
            self.assertIsNone(m, f"{slug}: {m and m.group(0)}")

    def test_otras_marcas_carrusel(self):
        for slug in self.doce:
            h = self.pagina(slug)
            i = h.index('<section class="envoltura otras-marcas" aria-labelledby="otras-marcas">')
            trozo = h[i:h.index("</section>", i)]
            self.assertIn("data-carrusel", trozo)
            self.assertEqual(trozo.count('<a class="marca'), len(self.doce) - 1, slug)
            self.assertEqual(trozo.count("data-punto"), len(self.doce) - 1, slug)
            self.assertNotIn(f'href="marca-{slug}.html"', trozo)
            # en el orden de la portada, sin la de la página (§5.4)
            self.assertEqual(re.findall(r'href="marca-([a-z0-9]+)\.html"', trozo), [s for s in self.doce if s != slug])

    def test_migas(self):
        for slug in self.doce:
            h = self.pagina(slug)
            nav = re.search(r'<nav class="migas[^"]*" aria-label="Estás en">.*?</nav>', h)
            self.assertIsNotNone(nav, slug)
            self.assertIn('href="index.html"', nav.group(0))
            self.assertIn('href="index.html#r-marcas"', nav.group(0))
            self.assertEqual(texto(nav.group(0)), f"Inicio › Marcas › {self.nombre[slug]}")
            self.assertLess(nav.start(), h.index("hero-marca"), slug)

    def comprobar_google(self, h, marca, n, slug):
        s = "s" if n != 1 else ""
        self.assertEqual(h.count("<h1"), 1, slug)
        titulo = html.unescape(re.search(r"<title>(.*?)</title>", h).group(1))
        self.assertEqual(titulo, f"{marca}: {n} producto{s} comparado{s} | {self.sitio['nombre']}")
        self.assertLessEqual(len(titulo), 60, titulo)
        desc = html.unescape(re.search(r'<meta name="description" content="([^"]*)">', h).group(1))
        self.assertEqual(desc, descripcion(marca, n))
        self.assertLessEqual(len(desc), 160, desc)
        base = (self.sitio.get("url_base") or "").rstrip("/")
        if base:  # sin url_base, pagina() no pone canónica (ni sitemap)
            self.assertIn(f'<link rel="canonical" href="{base}/marca-{slug}.html">', h)
        self.assertNotIn("noindex", h)
        self.assertNotIn("application/ld+json", h)

    def test_google(self):
        for slug in self.doce:
            self.comprobar_google(self.pagina(slug), self.nombre[slug], len(self.suyos(slug)), slug)

    def test_un_producto(self):  # con 1 producto, la pestaña y la descripción en singular (§5.6)
        self.comprobar_google(self.armar(PRUEBA, buenos()[:1]), PRUEBA, 1, b.slug_marca(PRUEBA))

    def test_sitemap(self):
        base = (self.sitio.get("url_base") or "").rstrip("/")
        if not base:
            self.skipTest("esquema.json sin url_base: no hay sitemap.xml")
        mapa = (self.salida / "sitemap.xml").read_text(encoding="utf-8")
        for slug in self.doce:
            self.assertIn(f"<loc>{base}/marca-{slug}.html</loc>", mapa)

    def test_un_solo_apartado(self):  # el listado normal de ese apartado, sin pastillas ni árbol (hoy no pasa)
        aps = [a for _s, lista, _t in todo()[2] for a in lista]
        casos = [next(a for a in aps if 'value="crit-' in b.panel_filtros(a[0], a[1], a[2])[2])]  # con notas por criterio
        casos += [a for a in aps if a[1].get("id") == "moviles"][:1]  # y uno de Móviles (AnTuTu), si hay
        for ap, cat, lista in casos:
            # En su categoría sí salen: «Nota en …» en «Ordenar» y, en el panel, «Notas por criterio» (en Móviles no, por
            # decisión del 4/12/2026; allí, AnTuTu en «Ordenar»). Es lo que sacaba la marca de un solo apartado antes del arreglo.
            normal = b.panel_filtros(ap, cat, lista)
            self.assertIn('value="crit-', normal[2], ap["id"])
            if cat.get("id") == "moviles":
                self.assertIn("AnTuTu", normal[2])
            else:
                self.assertIn("Notas por criterio", normal[0], ap["id"])
            h = self.armar(PRUEBA, lista)
            self.assertIn(f'data-apartado="{ap["id"]}"', h)
            self.assertIn("data-pagina-marca", h)
            self.assertNotIn('class="atajos"', h)
            self.assertNotIn("data-padre", h)
            # §5.3: sin «Notas por criterio», y en «Ordenar» solo las opciones de siempre, sin «Nota en …» ni AnTuTu
            self.assertNotIn("Notas por criterio", h, ap["id"])
            self.assertNotIn('value="crit-', h, ap["id"])
            self.assertNotIn("AnTuTu", h, ap["id"])
            self.assertIn(f'<select id="orden" data-f-orden>{b.opciones_orden(lista, b.PRECIOS)}</select>', h)

    def test_ids_unicos(self):  # como el de la portada: un id repetido rompe las etiquetas y los saltos
        for slug in self.doce:
            ids = re.findall(r'\bid="([^"]+)"', self.pagina(slug))
            self.assertEqual(sorted(i for i in set(ids) if ids.count(i) > 1), [], slug)


class Script(unittest.TestCase):
    """Los cambios de app.js para las páginas de marca (6/12/2026). Rápidas: leen plantilla/app.js, no generan la web."""

    @classmethod
    def setUpClass(cls):
        cls.js = (b.PLANTILLA / "app.js").read_text(encoding="utf-8")

    def trozo(self, nombre):
        i = self.js.index('safe("%s"' % nombre)
        return self.js[i:self.js.index("\n  });", i)]

    def test_fila_salta_lejanas(self):  # con 14 tarjetas o más, la de detrás volvía enorme en el móvil
        hero = self.trozo("hero")
        d = hero[hero.index("function dibujar()"):]
        salida = d.index("if (d > 3)")
        self.assertLess(d.index("var d = "), salida)
        self.assertLess(salida, d.index("var w = "), "la salida va antes de calcular w")

    def test_sin_entrada(self):
        hero = self.trozo("hero")
        self.assertRegex(hero, r'if \(quieto \|\| !document\.documentElement\.animate \|\| hero\.hasAttribute\("data-sin-entrada"\)\) return;')

    def test_hero_sin_fila(self):  # una marca con menos de 3 productos con nota y foto no lleva fila: sin error en la consola
        hero = self.trozo("hero")
        self.assertRegex(hero, r'var fila = hero\.querySelector\("\[data-hero-fila\]"\);\s*if \(!fila\) return;')

    def test_vistos_no_en_marcas(self):
        vistos = self.trozo("vistos")
        self.assertRegex(vistos, r'if \(\$\("\[data-pagina-marca\]"\)\) return;')

    def test_nota_sin_pastilla_js(self):  # #nota=8 en una marca sin «8 o más»: queda «Todas», sin filtro fantasma
        filtros = self.trozo("filtros")
        leer = filtros[filtros.index("function leerURL()"):]
        i = leer.index("notas.forEach(function (x) { x.checked = x.value === nota; });")
        self.assertRegex(leer[i:i + 400], r'notas\.some\(function \(x\) \{ return x\.checked; \}\)[^\n]*x\.value === "0"')

    def test_bajar_al_cerrar(self):
        filtros = self.trozo("filtros")
        i = filtros.index("var bajarAlCerrar")
        c = filtros[i:filtros.index("Escape", i)]
        self.assertIn("data-pagina-marca", c)
        self.assertIn('matchMedia("(max-width: 900px)")', c)
        self.assertIn(".listado-resultados", c)
        self.assertIn("scrollIntoView", c)
        self.assertIn("prefers-reduced-motion: reduce", c)
        self.assertRegex(c, r'behavior: [^,}]*"auto"')


class Estilos(unittest.TestCase):
    """El bloque «Página de marca» de plantilla/styles.css (6/12/2026). Rápidas: leen la plantilla, no generan la web."""

    MARCA = "/* Página de marca"

    @classmethod
    def setUpClass(cls):
        cls.css = (b.PLANTILLA / "styles.css").read_text(encoding="utf-8")

    def bloque(self):
        self.assertIn(self.MARCA, self.css, "falta el bloque «Página de marca»")
        return self.css[self.css.index(self.MARCA):]

    def test_bloque_marca(self):
        bloque = self.bloque()
        for selector in (".hero-marca", ".atajo .cuenta", ".listado-marca .listado-herramientas", ".otras-marcas"):
            self.assertIn(selector, bloque)
        for ancla in ("#productos", "#r-marcas"):
            self.assertRegex(bloque, re.escape(ancla) + r"[^{]*\{[^}]*scroll-margin-top")
        self.assertRegex(bloque, r"\.hero-fila:not\(\.viva\) \[data-copia\]\s*\{\s*display:\s*none")

    def test_sin_colores_nuevos(self):  # el blanco o el negro con transparencia que la web ya usa valen; un tono nuevo, no
        patron = r"#[0-9a-fA-F]{3,8}\b|(?:rgba?|hsla?)\([^)]*\)"
        norm = lambda c: re.sub(r"\s+", "", c).lower()
        bloque = self.bloque()
        resto = self.css[:self.css.index(self.MARCA)]
        usados = {norm(c) for c in re.findall(patron, resto)}
        nuevos = sorted({norm(c) for c in re.findall(patron, bloque)} - usados)
        self.assertEqual(nuevos, [], "colores que la web no usa")


if __name__ == "__main__":
    unittest.main()

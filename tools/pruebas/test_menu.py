"""Pruebas del menú «Categorías» (7/12/2026, «lo de la categoría de la opción 3» del dibujo): 12 tarjetas con la foto
de su mejor valorado a la izquierda y, a la derecha, la categoría elegida con sus subcategorías en columnas.
Se lanzan desde la raíz con: python -I -m unittest discover -s 01-web/tools/pruebas
Generan la web en una carpeta temporal: nunca tocan 01-web/sitio.
"""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_portada as tp  # noqa: E402
import build_site as b  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
DOCE = ["informatica", "gaming", "accesorios-informatica", "telefonia", "wearables", "television",
        "belleza-salud", "hogar", "oficina", "sonido", "fotografia", "otras"]


def llenas():
    """Desde el 10/12/2026 (encargo de mejoras) el menú solo enseña las categorías con productos, en el orden de DOCE."""
    con = {s["id"] for s in b.SECCIONES if s["_n"]}
    return [sid for sid in DOCE if sid in con]


def menu(html):
    i = html.index("data-mega")
    return html[i:html.index("</header>", i)]


def tarjetas(m):
    """{id: html de su tarjeta} de la parte izquierda del menú."""
    return {mm.group(1): mm.group(0) for mm in re.finditer(r'<a class="mega-cat[^>]*data-mega-cat="([^"]+)".*?</a>', m, re.S)}


def paneles(m):
    return {mm.group(1): mm.group(2) for mm in
            re.finditer(r'<div class="mega-panel" id="[^"]+" data-mega-panel="([^"]+)"[^>]*>(.*?)</div>(?=<div class="mega-panel"|</div></div></div>)', m, re.S)}


def prod(id_, nombre, nota, foto=True):
    return {"id": id_, "nombre": nombre, "marca": "Acme", "precio": None, "_punt": {"a": nota, "b": nota},
            "_imgs": [f"assets/img/{id_}-1.webp" if foto else f"assets/img/{id_}-pendiente.svg"]}


class FotoMenu(unittest.TestCase):
    def test_el_mejor_valorado_con_foto(self):
        ps = [prod("a", "A", 7), prod("b", "B", 9), prod("c", "C", 8)]
        self.assertEqual(b.foto_menu(ps)["id"], "b")

    def test_se_salta_al_que_no_tiene_foto(self):
        ps = [prod("a", "A", 7), prod("b", "B", 9, foto=False)]
        self.assertEqual(b.foto_menu(ps)["id"], "a")

    def test_sin_fotos_no_hay_foto(self):
        self.assertIsNone(b.foto_menu([prod("a", "A", 7, foto=False)]))
        self.assertIsNone(b.foto_menu([]))


class MenuTarjetas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.sitio, cls.index = tp.generar()
        cls.m = menu(cls.index)
        cls.cartas = tarjetas(cls.m)
        cls.pan = paneles(cls.m)
        cls.productos = {p["id"]: p for p in tp.datos()}
        cls.nombres = {p["nombre"] for p in cls.productos.values()}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_tarjetas_y_paneles_en_orden_sin_vacias(self):
        self.assertEqual(list(self.cartas), llenas())
        self.assertEqual(list(self.pan), llenas())

    def test_con_productos_llevan_foto_del_mejor_con_alt_real(self):
        for s in b.SECCIONES:
            if not s["_n"]:
                self.assertNotIn(s["id"], self.cartas)
                continue
            carta = self.cartas[s["id"]]
            amb = re.search(r'<span class="mega-foto mega-foto-amb"><img data-src="([^"]+)" alt="" width="400" height="400" loading="lazy" decoding="async"></span>', carta)
            if amb:  # 9/12/2026: foto de ambiente de la categoría (decorativa: el nombre ya está en la tarjeta)
                self.assertTrue((self.sitio / amb.group(1)).exists(), amb.group(1))
                continue
            img = re.search(r'<img data-src="([^"]+)" alt="([^"]+)" width="800" height="800" loading="lazy" decoding="async">', carta)
            self.assertIsNotNone(img, s["id"])
            src, alt = img.groups()
            self.assertTrue((self.sitio / src).exists(), src)
            from html import unescape
            self.assertIn(unescape(alt), self.nombres, s["id"])
            self.assertIn(f"{s['_n']} producto", carta)  # «36 productos»
            self.assertIn("mega-foto", carta)
            self.assertNotIn("pendiente", src)

    def test_las_vacias_no_salen(self):
        # 10/12/2026 (encargo de mejoras; antes salían discretas, con «Pronto»)
        vacias = [s["id"] for s in b.SECCIONES if not s["_n"]]
        self.assertTrue(vacias)
        for sid in vacias:
            self.assertNotIn(sid, self.cartas)
            self.assertNotIn(sid, self.pan)
            self.assertNotIn(f'href="categoria-{sid}.html"', self.m)
        self.assertNotIn("mega-cat-pronto", self.m)
        self.assertNotIn(">Pronto<", self.m)

    def test_las_con_productos_no_son_discretas(self):
        for s in b.SECCIONES:
            if s["_n"]:
                self.assertNotIn("mega-cat-pronto", self.cartas[s["id"]], s["id"])

    def test_fotos_sin_src_hasta_abrir(self):
        # Chrome baja las lazy de un menú escondido si la hoja de estilos aún no llegó: por eso van con data-src
        self.assertNotRegex(self.m, r'<img src=')
        self.assertIn("img[data-src]", (RAIZ / "plantilla" / "app.js").read_text(encoding="utf-8"))

    def test_los_numeros_del_panel_son_los_de_cada_subcategoria(self):
        for s in b.SECCIONES:
            if not s["_n"]:
                continue
            panel = self.pan[s["id"]]
            for x in s["_entradas"]:
                if "grupo" in x:
                    continue
                url, n = b.url_entrada(x), b.CUENTA.get(b.id_entrada(x), 0)
                enlace = re.search(r'<a href="' + re.escape(url) + r'"><span>[^<]*</span><span class="mega-n">(\d+)</span>', panel)
                if n:
                    self.assertIsNotNone(enlace, (s["id"], url))
                    self.assertEqual(int(enlace.group(1)), n, (s["id"], url))
                else:  # sin productos: no sale (10/12/2026; antes, en una línea gris «Próximamente»)
                    self.assertIsNone(enlace, (s["id"], url))
                    self.assertNotIn(f'href="{url}"', panel, (s["id"], url))

    def test_sin_proximamente(self):
        # 10/12/2026 (encargo de mejoras): ni línea «Próximamente» ni categorías vacías en el menú
        self.assertNotIn("mega-pronto", self.m)
        self.assertNotIn("Próximamente", self.m)

    def test_ver_los_n_productos(self):
        for s in b.SECCIONES:
            if s["_n"]:
                self.assertRegex(self.pan[s["id"]], rf'class="mas mega-mas" href="categoria-{s["id"]}.html">Ver (los {s["_n"]} productos|el producto) de ')
            else:
                self.assertNotIn(s["id"], self.pan)

    def test_columnas_segun_los_grupos(self):
        hogar = self.pan["hogar"]
        self.assertIn('class="mega-grupos mega-g2"', hogar)
        self.assertEqual(re.findall(r'<h3 class="mega-g-etq">([^<]+)</h3>', hogar), ["Hogar inteligente", "Casa"])
        for sid in ("informatica", "sonido"):  # sin separadores: una sola columna, sin título
            self.assertIn('class="mega-grupos mega-g1"', self.pan[sid])
            self.assertNotIn("<h3", self.pan[sid])

    def test_los_grupos_no_cuentan_vacias(self):
        # una columna de Hogar solo con subcategorías vacías no sale: sus enlaces pasan a «Próximamente»
        old = dict(b.CUENTA)
        try:
            b.CUENTA.clear()
            b.CUENTA["x1"] = 3
            cols, vacias = b.mega_columnas({"_entradas": [{"grupo": "Uno"}, {"ap": "x1"}, {"grupo": "Dos"}, {"ap": "x2"}]})
        finally:
            b.CUENTA.clear()
            b.CUENTA.update(old)
        self.assertEqual([g[0] for g in cols], ["Uno"])
        self.assertEqual([x["ap"] for x, _ in vacias], ["x2"])

    def test_extra_del_movil_sigue(self):
        self.assertIn('<li class="mega-extra"><a href="comparador.html">Comparador</a></li>', self.m)
        self.assertNotIn("{extra}", self.m)

    def test_aria_de_la_tarjeta(self):
        self.assertRegex(self.cartas["informatica"], r'aria-label="Informática, \d+ productos"')
        self.assertNotIn(', pronto"', self.m)  # 10/12/2026: las vacías ya no salen

    def test_menu_en_todas_las_paginas(self):
        for nombre in ("contacto.html", "categoria-sonido.html", "apartado-portatiles.html"):
            html = (self.sitio / nombre).read_text(encoding="utf-8")
            self.assertEqual(list(tarjetas(menu(html))), llenas(), nombre)

    def test_sin_nombres_del_dibujo_ni_css_muerto(self):
        css = (RAIZ / "plantilla" / "styles.css").read_text(encoding="utf-8")
        js = (RAIZ / "plantilla" / "app.js").read_text(encoding="utf-8")
        self.assertNotRegex(css + js + self.m, r"\be3-|data-e3")
        for muerto in (".mega-ind", ".mega-flecha", ".mega-grupo {", ".mega-grupo:"):
            self.assertNotIn(muerto, css)
        self.assertNotIn("mega-ind", js)

    def test_movimiento_solo_sin_reducir(self):
        css = (RAIZ / "plantilla" / "styles.css").read_text(encoding="utf-8")
        for m in re.finditer(r"animation:[^;{}]*\b(?:mega-baja|bx-condensa)\b", css):
            if ".mega" not in css[max(0, m.start() - 120):m.start() + 5]:
                continue
            antes = css[:m.start()]
            self.assertIn("no-preference", antes[antes.rfind("@media"):antes.rfind("@media") + 80])
        self.assertRegex(css, r"\.mega-cat:not\(\.activa\):hover \{ transform")
        self.assertIn("@media (hover: hover) { .mega-cat", css)


class MenuTecladoYEmpates(unittest.TestCase):
    def test_flechas_llevan_al_panel_y_vuelven(self):
        js = (RAIZ / "plantilla" / "app.js").read_text(encoding="utf-8")
        self.assertIn('"ArrowRight"', js)
        self.assertIn('"ArrowLeft"', js)

    def test_empate_de_nota_estable_por_id(self):
        base = {"_punt": {}, "precio": None}
        a, z = dict(base, id="a-1"), dict(base, id="z-1")
        self.assertEqual([p["id"] for p in b.por_nota([z, a])], ["a-1", "z-1"])
        self.assertEqual([p["id"] for p in b.por_nota([a, z])], ["a-1", "z-1"])


class MenuEscapado(unittest.TestCase):
    def test_lo_que_viene_de_los_datos_sale_escapado(self):
        sec = {"id": "x<y", "corto": 'Co"rto<b>', "nombre": "Nombre<script>", "_n": 1,
               "_entradas": [{"grupo": "Gr<i>"}, {"id": "s1", "nombre": "Sub<u>"}, {"id": "s2", "nombre": "Vac<ia>"}]}
        p = prod("p1", "Prod <img src=x onerror=1>", 9)
        copia = (list(b.SECCIONES), dict(b.CUENTA), b.seccion_de, dict(b.AP_URL))
        try:
            b.SECCIONES[:] = [sec]
            b.CUENTA.clear()
            b.CUENTA["s1"] = 2
            b.seccion_de = lambda _p: sec
            html = b.mega_html([p])
        finally:
            b.SECCIONES[:] = copia[0]
            b.CUENTA.clear()
            b.CUENTA.update(copia[1])
            b.seccion_de = copia[2]
        for crudo in ("<script>", "<b>", "<i>", "<u>", "<ia>", "<img src=x"):
            self.assertNotIn(crudo, html)
        self.assertIn("Prod &lt;img src=x onerror=1&gt;", html)
        self.assertIn("Gr&lt;i&gt;", html)


if __name__ == "__main__":
    unittest.main()

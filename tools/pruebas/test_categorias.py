"""Pruebas de las categorías nuevas (5/12/2026; plan en 03-guia/plan-categorias-2026-12-05.md).
Se lanzan desde la raíz con: python -I -m unittest discover -s 01-web/tools/pruebas
Generan la web con los datos reales en una carpeta temporal: nunca tocan 01-web/sitio.
"""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_portada as tp  # noqa: E402
import build_site as b  # noqa: E402

DOCE = ["informatica", "gaming", "accesorios-informatica", "telefonia", "wearables", "television",
        "belleza-salud", "hogar", "oficina", "sonido", "fotografia", "otras"]


def menu(html):
    """El menú de categorías (va dentro de la cabecera)."""
    i = html.find("data-mega")
    return "" if i == -1 else html[i:html.find("</header>", i)]


def pastillas(html):
    """La fila de subcategorías de una página."""
    i = html.find("data-subcats")
    return "" if i == -1 else html[i:html.find("</nav>", i)]


def entradas(sec):
    """Las entradas de una sección de esquema.json, siempre como diccionario."""
    return [{"ap": x} if isinstance(x, str) else x for x in sec.get("apartados") or []]


class Categorias(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.sitio, cls.index = tp.generar()
        cls.esquema = json.loads((b.DATOS / "esquema.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def leer(self, nombre):
        return (self.sitio / nombre).read_text(encoding="utf-8")

    def test_doce_categorias_en_orden(self):
        self.assertEqual([s["id"] for s in self.esquema["secciones"]], DOCE)
        m = menu(self.index)  # 10/12/2026: en el menú, solo las que tienen productos (mismo orden)
        con = {s["id"] for s in b.SECCIONES if s["_n"]}
        self.assertEqual(re.findall(r'data-mega-cat="([^"]+)"', m), [sid for sid in DOCE if sid in con])

    def test_cada_apartado_en_una_sola_categoria(self):
        reales = [a["id"] for c in self.esquema["categorias"] for a in c.get("subcategorias") or []]
        puestos = [x["ap"] for s in self.esquema["secciones"] for x in entradas(s) if "ap" in x]
        self.assertEqual(sorted(reales), sorted(puestos))  # ni falta ninguno ni hay repetidos
        for p in tp.datos():
            if not p.get("oculto"):
                self.assertIn(b.seccion_de(p)["id"], DOCE, p["id"])

    def test_direcciones_viejas_llevan_a_la_nueva(self):
        viejas = {"moviles": "telefonia", "imagen": "fotografia", "audio": "sonido", "salud": "wearables",
                  "ocio": "television", "estudio": "informatica"}
        for vieja, nueva in viejas.items():
            html = self.leer(f"categoria-{vieja}.html")
            self.assertIn(f'url=categoria-{nueva}.html"', html, vieja)
            self.assertIn('content="noindex"', html)

    def test_vacias_son_un_desvio(self):
        # 10/12/2026 (encargo de mejoras; antes, página «Próximamente»): una subcategoría vacía lleva a su categoría
        # y una categoría entera vacía, a la portada. Sin indexar, fuera del sitemap y sin enlaces desde la web.
        html = self.leer("apartado-impresoras.html")
        self.assertIn('url=categoria-informatica.html"', html)
        self.assertNotIn("Próximamente", html)
        self.assertIn('content="noindex"', html)
        self.assertNotIn("apartado-impresoras.html", self.leer("sitemap.xml"))
        oficina = self.leer("categoria-oficina.html")
        self.assertIn('url=index.html"', oficina)
        self.assertIn('content="noindex"', oficina)
        self.assertNotIn("Próximamente", oficina)
        self.assertNotIn("categoria-oficina.html", self.leer("sitemap.xml"))
        self.assertNotIn('href="categoria-oficina.html"', self.index)
        self.assertNotIn('href="apartado-impresoras.html"', self.index)

    def test_zona_con_sus_productos(self):
        zona = next(x for s in self.esquema["secciones"] for x in entradas(s) if x.get("id") == "zona-apple-moviles")
        visibles = {p["id"] for p in tp.datos()}
        suyos = [pid for pid in zona["zona"] if pid in visibles]  # los ocultos salen solos al confirmarse
        self.assertTrue(suyos)
        html = self.leer("apartado-zona-apple-moviles.html")
        for pid in suyos:
            self.assertIn(f'href="producto-{pid}.html"', html)
        self.assertEqual(len(re.findall(r'class="tarjeta[" ]', html)), len(suyos))
        niveles = [int(n) for n in re.findall(r"<h([1-6])[ >]", html)]  # sin saltar de h1 a h3 (lectores de pantalla)
        self.assertTrue(all(b - a <= 1 for a, b in zip(niveles, niveles[1:])), niveles)
        ficha = self.leer(f"producto-{suyos[0]}.html")  # el producto sigue en su sitio de siempre
        migas = tp.bloque(ficha, 'class="migas')
        self.assertIn('href="categoria-telefonia.html"', migas)
        self.assertNotIn("zona-apple", migas)

    def test_zonas_sin_productos_inventados(self):
        todos = {p["id"] for p in json.loads((b.DATOS / "productos.json").read_text(encoding="utf-8"))}
        for s in self.esquema["secciones"]:
            for x in entradas(s):
                for pid in x.get("zona") or []:
                    self.assertIn(pid, todos, x["id"])

    def test_por_tecnologia_en_bloques(self):
        html = self.leer("apartado-televisores-por-tecnologia.html")
        bloques = re.findall(r'<h2 class="gama-titulo">([^<]+)<', html)
        self.assertIn("LED", bloques)
        self.assertIn("Mini LED", bloques)
        n_tv = sum(1 for p in tp.datos() if p.get("subcategoria") == "televisores" and not p.get("oculto"))
        self.assertEqual(len(re.findall(r'class="tarjeta[" ]', html)), n_tv)

    def test_menu_en_todas_las_paginas(self):
        for nombre in ("contacto.html", "categoria-sonido.html", "apartado-diadema.html"):
            menu_ = menu(self.leer(nombre))
            con = {s["id"] for s in b.SECCIONES if s["_n"]}
            self.assertEqual(re.findall(r'data-mega-cat="([^"]+)"', menu_), [sid for sid in DOCE if sid in con], nombre)

    def test_accesorios_gaming_en_dos_categorias(self):
        m = menu(self.index)
        self.assertEqual(m.count('href="apartado-accesorios-gaming.html"'), 2)

    def test_pastillas_de_la_categoria(self):
        # 7/12/2026: la cabecera de una página con filtros ya no lleva pastillas (el propietario: «no tiene sentido
        # tener un hero así si ya tenemos filtros»). Siguen en las páginas sin filtros (zonas) y en el menú.
        # Desde el 10/12/2026 (encargo de mejoras) las subcategorías vacías no salen (antes, en gris con «Pronto»).
        self.assertEqual(pastillas(self.leer("categoria-telefonia.html")), "")
        fila = pastillas(self.leer("apartado-zona-apple-moviles.html"))
        self.assertIn('href="apartado-zona-apple-moviles.html"', fila)
        self.assertNotIn("subcat-pronto", fila)
        self.assertNotIn('href="apartado-moviles-basicos.html"', fila)
        self.assertNotIn('href="apartado-moviles-basicos.html"', menu(self.index))


if __name__ == "__main__":
    unittest.main()

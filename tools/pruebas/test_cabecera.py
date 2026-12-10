"""Pruebas de la cabecera de las páginas de lista (7/12/2026, «el hero de la opción 2» del dibujo).
Se lanzan desde la raíz con: python -I -m unittest discover -s 01-web/tools/pruebas
Generan la web en una carpeta temporal: nunca tocan 01-web/sitio.
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_portada as tp  # noqa: E402
import build_site as b  # noqa: E402

SEC = {"id": "informatica", "corto": "Informática", "nombre": "Informática"}


def prod(id_, nombre, nota, marca="Acme", foto=True, precio=None):
    """Un producto de mentira con lo mínimo que usan las cabeceras."""
    return {"id": id_, "nombre": nombre, "marca": marca, "precio": precio, "_punt": {"a": nota, "b": nota},
            "_imgs": [f"assets/img/{id_}-1.webp" if foto else "assets/img/x-pendiente.svg"]}


def cabecera(html):
    i = html.index('<section class="cabeza-sec"')
    return html[i:html.index("</section>", i)]


def tarjetas(html):
    """[(id, tiene foto, tiene nota)] de las tarjetas del listado, en el orden en que salen."""
    out = []
    for trozo in html.split('<article class="tarjeta')[1:]:
        pid = re.search(r'data-producto="([^"]+)"', trozo).group(1)
        foto = "pendiente" not in re.search(r'<img src="([^"]+)"', trozo).group(1)
        nota = 'class="nota tarjeta-nota sin-dato"' not in trozo
        out.append((pid, foto, nota))
    return out


class CabezaUnidades(unittest.TestCase):
    def test_fotos_en_el_orden_de_mejor_nota(self):
        ps = [prod("a", "A", 6), prod("b", "B", 9), prod("c", "C", 7.5), prod("d", "D", 8), prod("e", "E", 5), prod("f", "F", 9.5)]
        html = b.fotos_cabeza("X", ps)
        ids = re.findall(r'href="producto-([^"]+)\.html"', html)
        self.assertEqual(ids, [p["id"] for p in b.por_nota(ps)][:4])
        self.assertEqual(ids, ["f", "b", "d", "c"])
        self.assertEqual(len(re.findall(r"<li ", html)), 4)

    def test_menos_de_cuatro_y_ninguna(self):
        ps = [prod("a", "A", 6), prod("b", "B", 9, foto=False), prod("c", "C", 7)]
        self.assertEqual(re.findall(r'href="producto-([^"]+)\.html"', b.fotos_cabeza("X", ps)), ["c", "a"])
        self.assertEqual(b.fotos_cabeza("X", [prod("b", "B", 9, foto=False)]), "")  # sin foto: sin bloque
        self.assertEqual(b.fotos_cabeza("X", []), "")
        uno = b.fotos_cabeza("X", [prod("a", "A", 6)])
        self.assertIn("El producto con mejor nota de X", uno)

    def test_sin_nota_no_sale_en_las_fotos(self):
        ps = [prod("a", "A", None), prod("b", "B", 7)]
        self.assertEqual(re.findall(r'href="producto-([^"]+)\.html"', b.fotos_cabeza("X", ps)), ["b"])

    def test_alt_nombre_nota_y_escapado(self):
        p = prod("a", 'Portátil 14" <b>&</b>', 8.66, marca="Ac&me")
        html = b.fotos_cabeza('Mi "lista"', [p])
        self.assertIn('alt="Portátil 14&quot; &lt;b&gt;&amp;&lt;/b&gt;"', html)
        self.assertIn('aria-label="Portátil 14&quot; &lt;b&gt;&amp;&lt;/b&gt;, nota 8,7 sobre 10"', html)
        self.assertIn('<span class="cabeza-nota" aria-hidden="true">8,7</span>', html)
        self.assertNotIn("<b>", html)
        self.assertIn('width="800" height="800" decoding="async"', html)
        self.assertIn('de Mi &quot;lista&quot;"', html)

    def test_datos_de_la_linea(self):
        ps = [prod("a", "A", 6, "Sony"), prod("b", "B", 9, "Sony"), prod("c", "C", 7, "Apple"), prod("d", "D", 7, marca="")]
        m = b.meta_cabeza(ps)
        self.assertIn("<li><b>4</b> productos</li>", m)
        self.assertIn("<li><b>2</b> marcas</li>", m)  # los sin marca no cuentan
        self.assertIn("<li>Mejor nota <b>9,0</b>/10</li>", m)
        uno = b.meta_cabeza([prod("a", "A", 6, "Sony")])
        self.assertIn("<b>1</b> producto<", uno)
        self.assertIn("<b>1</b> marca<", uno)
        self.assertNotIn("Mejor nota", b.meta_cabeza([prod("a", "A", None)]))

    def test_titulo_y_frase_escapados_y_pastillas_solo_si_se_piden(self):
        b.TEMPORADA = None
        sec = dict(SEC, _entradas=[])
        h = b.cabeza_sec(sec, "<i>T</i>", "frase <script>", [prod("a", "A", 7)], migas="", extra="", chips="")
        self.assertIn("<h1>&lt;i&gt;T&lt;/i&gt;</h1>", h)
        self.assertNotIn("<script>", h)
        self.assertNotIn("apartados", h)
        h2 = b.cabeza_sec(sec, "T", "f", chips='<nav class="apartados">x</nav>')
        self.assertIn('<nav class="apartados">x</nav>', h2)
        self.assertNotIn("cabeza-fotos", h2)  # sin productos: ni datos ni fotos
        self.assertNotIn("cabeza-meta", h2)


class CabezaEnLaWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.sitio, cls.index = tp.generar()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def leer(self, nombre):
        return (self.sitio / nombre).read_text(encoding="utf-8")

    def paginas_con_filtros(self):
        for f in sorted(self.sitio.glob("*.html")):
            h = f.read_text(encoding="utf-8")
            if "data-listado" in h and '<section class="cabeza-sec"' in h:
                yield f.name, h

    def test_sin_pastillas_en_la_cabecera_de_las_paginas_con_filtros(self):
        n = 0
        for nombre, h in self.paginas_con_filtros():
            n += 1
            cab = cabecera(h)
            self.assertNotIn("data-subcats", cab, nombre)
            self.assertNotIn('class="chip', cab, nombre)
            self.assertNotIn("cabeza-banda", h.split("data-listado")[0], nombre)
        self.assertGreater(n, 10)

    def test_fotos_iguales_a_las_primeras_tarjetas_de_mejor_nota(self):
        visto = 0
        for nombre, h in self.paginas_con_filtros():
            cab = cabecera(h)
            fotos = re.findall(r'class="cabeza-foto" href="producto-([^"]+)\.html"', cab)
            esperado = [pid for pid, foto, nota in tarjetas(h) if foto and nota][:4]
            self.assertEqual(fotos, esperado, nombre)
            self.assertLessEqual(len(fotos), 4)
            visto += bool(fotos)
        self.assertGreater(visto, 10)

    def test_datos_correctos_en_portatiles(self):
        h = self.leer("apartado-portatiles.html")
        cab = cabecera(h)
        t = tarjetas(h)
        self.assertEqual(re.search(r"<li><b>(\d+)</b> productos?</li>", cab).group(1), str(len(t)))
        marcas = set(re.findall(r'data-nombre="[^"]*"', h))  # solo para comprobar que hay tarjetas
        self.assertTrue(marcas)
        notas = [float(x) for x in re.findall(r'data-nota="([\d.]+)"', h)]
        self.assertIn(f"Mejor nota <b>{max(notas):.1f}".replace(".", ","), cab)
        # las marcas de la cabecera = las del filtro «Marca» de la misma página
        filtro = re.search(r'data-marcas.*?</fieldset>', h, re.S).group(0)
        self.assertEqual(re.search(r"<li><b>(\d+)</b> marcas?</li>", cab).group(1),
                         str(len(re.findall(r'data-f="marca"', filtro))))

    def test_guia_y_migas_en_la_cabecera(self):
        cab = cabecera(self.leer("apartado-portatiles.html"))
        self.assertIn('class="migas"', cab)
        self.assertIn("<h1>Portátiles</h1>", cab)
        self.assertIn('class="entradilla"', cab)
        self.assertIn("Los mejor valorados", cab)

    def test_pagina_de_seccion_con_varios_apartados(self):
        h = self.leer("categoria-informatica.html")
        cab = cabecera(h)
        self.assertIn("--tinte:#e9f7f8", cab)
        self.assertNotIn("data-subcats", cab)
        self.assertEqual(re.search(r"<li><b>(\d+)</b> productos?</li>", cab).group(1), str(len(tarjetas(h))))

    def test_sin_filtros_la_cabecera_igual_y_las_pastillas_debajo(self):
        h = self.leer("apartado-zona-apple-informatica.html")
        cab = cabecera(h)
        self.assertIn("cabeza-fotos", cab)  # lista productos: datos y fotos
        self.assertIn("data-subcats", cab)
        self.assertLess(cab.index("cabeza-sec-dentro"), cab.index("data-subcats"))
        # 10/12/2026 (encargo de mejoras): una subcategoría vacía ya no tiene cabecera, es un desvío a su categoría
        vacia = self.leer("apartado-moviles-basicos.html")
        self.assertNotIn('<section class="cabeza-sec"', vacia)
        self.assertIn('url=categoria-telefonia.html"', vacia)

    def test_imagenes_de_la_cabecera_existen(self):
        for nombre in ("apartado-portatiles.html", "categoria-informatica.html"):
            for src in re.findall(r'<img src="([^"]+)"', cabecera(self.leer(nombre))):
                self.assertTrue((self.sitio / src).exists(), src)


if __name__ == "__main__":
    unittest.main()

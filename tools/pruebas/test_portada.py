"""Pruebas de la portada (se lanzan desde la raíz con:
python -I -m unittest discover -s 01-web/tools/pruebas).

Generan la web con los datos reales en una carpeta temporal: nunca tocan 01-web/sitio.
"""
import collections
import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_site as b  # noqa: E402

PROHIBIDAS = re.compile(r"\b(barat\w*|car[oa]s?|económic\w*|gama (alta|media|baja))\b", re.I)


def generar(videos=None, precios=None):
    """Genera la web en una carpeta temporal y devuelve (carpeta, sitio, index.html).
    precios: None = lo que diga esquema.json; True/False = fuerza sitio.mostrar_precios."""
    tmp = tempfile.TemporaryDirectory()
    original_cargar, original_salida = b.cargar, b.SALIDA

    def cargar():
        esquema, productos, cats = original_cargar()
        if videos is not None:
            esquema["sitio"]["videos"] = videos
        if precios is not None:
            esquema["sitio"]["mostrar_precios"] = precios
        return esquema, productos, cats

    b.cargar, b.SALIDA = cargar, Path(tmp.name) / "sitio"
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            b.main()
    finally:
        b.cargar, b.SALIDA = original_cargar, original_salida
    salida = Path(tmp.name) / "sitio"
    return tmp, salida, (salida / "index.html").read_text(encoding="utf-8")


def datos():
    """Productos visibles con su apartado y si salen «Sin valorar»."""
    with contextlib.redirect_stdout(io.StringIO()):
        _, prods, cats = b.cargar()
    for p in prods:
        c = cats[p["categoria"]]
        s = b.subcat_de(p, c)
        p["_ap"] = s["id"] if s else p["categoria"]
        p["_sv"] = b.faltan_datos(p, c)
    return prods


def bloque(html, marca):
    """El trozo de la sección que lleva el atributo «marca»."""
    i = html.find(marca)
    if i == -1:
        return ""
    return html[i:html.find("</section>", i)]


class Portada(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.salida, cls.html = generar()
        cls.prods = datos()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_titular(self):
        titular = r"¿Cuánto quieres gastar\?" if b.PRECIOS else r"¿Qué buscas\?"
        self.assertRegex(self.html, rf"<h1[^>]*>{titular}</h1>")

    def test_botones_apartado(self):
        cuenta = collections.Counter(p["_ap"] for p in self.prods)
        esperados = {b.AP_URL[ap] for ap, n in cuenta.items() if n >= 9}
        chips = re.search(r'<nav class="chips"[^>]*>(.*?)</nav>', self.html, re.S).group(1)
        botones = re.findall(r'<a[^>]*href="([^"]+)"', chips)
        self.assertEqual(set(botones), esperados)
        self.assertEqual(len(botones), len(esperados))
        for href in botones:
            self.assertTrue((self.salida / href.split("#")[0]).exists(), href)

    def test_sin_palabras_de_precio(self):
        main = self.html[self.html.find("<main"):self.html.find("</main>")]
        texto = re.sub(r"<script.*?</script>|<[^>]+>", " ", main, flags=re.S)
        self.assertIsNone(PROHIBIDAS.search(texto), PROHIBIDAS.search(texto) and PROHIBIDAS.search(texto).group(0))

    def test_mejor_nota(self):
        trozo = bloque(self.html, "data-mejor-nota")
        filas = re.findall(r'<li[^>]*data-producto="([^"]+)"[^>]*data-nota="([\d.]+)"', trozo)
        self.assertEqual(len(filas), 10)
        validos = {p["id"] for p in self.prods if not p["_sv"]}
        for pid, _ in filas:
            self.assertIn(pid, validos)
        notas = [float(n) for _, n in filas]
        self.assertEqual(notas, sorted(notas, reverse=True))

    def test_bloques_viejos_fuera(self):
        for viejo in ("cat-card", "data-usos", "escaparate", "antetitulo"):
            self.assertNotIn(viejo, self.html, viejo)

    def test_enlaces_existen(self):
        for href in set(re.findall(r'href="([^"#?:]+\.html)', self.html)):
            self.assertTrue((self.salida / href).exists(), href)

    def test_sin_videos_no_sale(self):
        self.assertNotIn("data-ultimo-video", self.html)


class Precios(unittest.TestCase):
    """El interruptor esquema.json > sitio > mostrar_precios (propietario, 4/12/2026: apagado hasta tener la API)."""

    # Lo que pone el generador cuando enseña un precio (los textos de cada producto no cuentan).
    HUELLAS = re.compile(r'class="(precio|mn-precio|sp-precio|par-precio|menu-temporada)|Orientativo|Precio sin confirmar|'
                         r'Precios orientativos|data-presupuesto|value="precio-(asc|desc)"')

    def test_apagados(self):
        tmp, salida, html = generar(precios=False)
        try:
            self.assertRegex(html, r"<h1[^>]*>¿Qué buscas\?</h1>")
            for pag in salida.glob("*.html"):
                m = self.HUELLAS.search(pag.read_text(encoding="utf-8"))
                self.assertIsNone(m, f"{pag.name}: {m and m.group(0)}")
            db = (salida / "assets" / "db.js").read_text(encoding="utf-8")
            self.assertNotRegex(db, r'"precio(_antes|_fecha)?": ')
            self.assertIn('"precios": false', db)
            self.assertIn("Ver precio en Amazon", (salida / "producto-dji-osmo-action-5-pro.html").read_text(encoding="utf-8"))
        finally:
            tmp.cleanup()

    def test_encendidos(self):
        tmp, salida, html = generar(precios=True)
        try:
            self.assertRegex(html, r"<h1[^>]*>¿Cuánto quieres gastar\?</h1>")
            self.assertIn("data-precio-ap=", html)
            self.assertIn('"precio": ', (salida / "assets" / "db.js").read_text(encoding="utf-8"))
        finally:
            tmp.cleanup()


class Videos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prods = datos()
        cls.ids = [p["id"] for p in prods if p["_ap"] == "accion" and not p["_sv"]][:3]

    def test_video(self):
        v = [{"fecha": "2026-12-01", "titulo": "Viejo", "productos": self.ids[:2]},
             {"fecha": "2026-12-04", "titulo": "Cámaras de acción", "productos": self.ids}]
        tmp, _, html = generar(v)
        tmp.cleanup()
        trozo = bloque(html, "data-ultimo-video")
        self.assertEqual(trozo.count('class="mini"'), 3)
        self.assertIn(f'comparador.html#c={",".join(self.ids)}', trozo)
        self.assertIn(f'comparador.html#c={",".join(self.ids[:2])}', trozo)  # vídeos anteriores

    def test_video_con_producto_que_falta(self):
        tmp, _, html = generar([{"fecha": "2026-12-04", "titulo": "X", "productos": ["no-existe"] + self.ids[:2]}])
        tmp.cleanup()
        self.assertEqual(bloque(html, "data-ultimo-video").count('class="mini"'), 2)
        tmp, _, html = generar([{"fecha": "2026-12-04", "titulo": "X", "productos": ["no-existe", self.ids[0]]}])
        tmp.cleanup()
        self.assertNotIn("data-ultimo-video", html)


if __name__ == "__main__":
    unittest.main()

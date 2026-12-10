"""Pruebas de la ficha de producto «Bento vivo» (dibujo B, elegido el 7/12/2026).
Se lanzan con: python -I -X utf8 -m unittest discover -s tools/pruebas  (desde 01-web)."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site as b  # noqa: E402
from test_portada import generar, PROHIBIDAS  # noqa: E402

# Lista amplia, escrita aparte del generador a propósito (si el generador se queda corto, esta prueba lo caza).
PRECIO_AMPLIO = re.compile(r"\b(precios?|asequibles?|dinero|gast(ar|o|os|ando)|rebaj\w*|coste\w*|euros?|descuent\w*|ofertas?|ahorr\w*|"
                           r"barat\w*|car[oa]s?|económic\w*)\b|€", re.I)  # «gama …» se permite desde el 10/12/2026


class FichaBento(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.salida, _ = generar()
        cls.paginas = {f.stem: f.read_text(encoding="utf-8") for f in sorted(cls.salida.glob("producto-*.html"))}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_todas_usan_el_diseno_b(self):
        self.assertGreater(len(self.paginas), 100)
        for pid, h in self.paginas.items():
            self.assertIn('<div class="bx" data-bx>', h, pid)
            self.assertIn('class="bx-card bx-foto', h, pid)
            self.assertIn('class="bx-card bx-nota', h, pid)
            self.assertIn('class="bx-card bx-crit', h, pid)

    def test_se_quita_lo_viejo(self):  # menú de partes, radar y columna de precio ya no están en la ficha
        for pid, h in self.paginas.items():
            self.assertNotIn("ficha-nav", h, pid)
            self.assertNotIn("precio-lateral", h, pid)
            self.assertNotIn("radar-leyenda", h, pid)
            self.assertNotIn('class="radar', h, pid)

    def test_mas_detalles_existe_y_esta_cerrado(self):
        for pid, h in self.paginas.items():
            m = re.findall(r'<details class="bx-card bx-mas"([^>]*)>', h)
            self.assertEqual(len(m), 1, pid)
            self.assertNotIn("open", m[0], pid)
            self.assertIn("<summary>Más detalles", h, pid)

    def test_mas_detalles_va_antes_de_comparar(self):  # propietario, 7/12/2026: «subirlo encima de comparador»
        for pid, h in self.paginas.items():
            main = re.search(r"<main.*?</main>", h, re.S).group(0)
            mas = main.index('<details class="bx-card bx-mas"')
            self.assertLess(main.index('class="bx-card bx-ficha-t'), mas, pid)
            if 'class="bx-card bx-pc' in main:
                self.assertLess(main.index('class="bx-card bx-pc'), mas, pid)
            if 'class="bx-card bx-comp' in main:
                self.assertLess(mas, main.index('class="bx-card bx-comp'), pid)
            self.assertLess(mas, main.index('class="bx-card bx-cta'), pid)

    def test_sin_emojis_en_la_ficha(self):  # propietario, 7/12/2026: «quiero quitar los emojis»
        emoji = re.compile("[\U0001F300-\U0001FAFF]")
        for pid, h in self.paginas.items():
            main = re.search(r"<main.*?</main>", h, re.S).group(0)
            self.assertIsNone(emoji.search(main), f"{pid}: {emoji.search(main)}")

    def test_los_textos_largos_solo_dentro_del_desplegable(self):
        for pid, h in self.paginas.items():
            main = re.search(r"<main.*?</main>", h, re.S).group(0)
            bloque = re.search(r'<details class="bx-card bx-mas".*?</details>', main, re.S)
            dentro, fuera = bloque.group(0), main[:bloque.start()] + main[bloque.end():]
            fuera = re.sub(r"<script.*?</script>|<[^>]+>", " ", fuera, flags=re.S)
            for texto in ("Para qué sirve", "Para quién es", "Nuestro análisis", "Ideal para:", "No es para ti si", "Explicación de palabras",
                          "¿Qué mide cada criterio?", "De dónde salen los datos"):
                self.assertNotIn(texto, fuera, f"{pid}: «{texto}» fuera del desplegable")
            self.assertIn("<h3>¿Qué mide cada criterio?</h3>", dentro, pid)
        h = self.paginas["producto-razer-viper-v3-pro"]
        self.assertIn("<h3>Para qué sirve</h3>", h)
        self.assertIn("<h3>Para quién es</h3>", h)
        self.assertIn("<h3>Nuestro análisis</h3>", h)

    def test_sin_script_en_linea(self):  # CSP: script-src 'self'; solo vale el JSON-LD (datos, no código)
        for pid, h in self.paginas.items():
            for atributos in re.findall(r"<script\b([^>]*)>", h):
                self.assertTrue("src=" in atributos or "application/ld+json" in atributos, f"{pid}: <script{atributos}>")
            self.assertNotRegex(h, r"\son(click|load|error|mouseover)\s*=", pid)
            self.assertIn("script-src 'self'", h, pid)

    def test_botones_de_amazon_con_su_rel(self):
        for pid, h in self.paginas.items():
            enlaces = re.findall(r"<a [^>]*href=\"https://([a-z0-9.-]*amazon\.es)[^>]*>", h)
            self.assertTrue(enlaces, pid)
            for a in re.findall(r"<a [^>]*href=\"https://[a-z0-9.-]*amazon\.es[^>]*>", h):
                self.assertIn('target="_blank"', a, pid)
                self.assertIn('rel="sponsored nofollow noopener"', a, pid)
            self.assertIn("Ver precio en Amazon", h, pid)

    def test_boton_gotas_y_filtro_una_vez(self):
        for pid, h in self.paginas.items():
            self.assertEqual(h.count('<filter id="gotas-liquido"'), 1, pid)
            self.assertIn('<span class="gotas-env">', h, pid)

    def test_sin_palabras_de_precio_en_la_ficha(self):
        # Todo lo que se ve nada más abrir (fuera de «Más detalles») va sin palabras de precio. Los textos largos de
        # dentro del desplegable salen de productos.json, que no se toca desde aquí: se cuentan aparte (ver el resumen).
        for pid, h in self.paginas.items():
            main = re.sub(r'<details class="bx-card bx-mas".*?</details>', " ", re.search(r"<main.*?</main>", h, re.S).group(0), flags=re.S)
            texto = re.sub(r"<script.*?</script>|<[^>]+>", " ", main, flags=re.S)
            self.assertIsNone(PROHIBIDAS.search(texto), f"{pid}: {PROHIBIDAS.search(texto)}")
            # lo que se ve de entrada: sin la palabra «precio» salvo el botón y el criterio «Calidad-precio»
            limpio = texto.replace("Ver precio en Amazon", " ").replace("Calidad-precio", " ").replace("Calidad - precio", " ").replace("sin coste extra", " ")
            self.assertIsNone(PRECIO_AMPLIO.search(limpio), f"{pid}")

    def test_sin_datos_rotos(self):
        for pid, h in self.paginas.items():
            main = re.search(r"<main.*?</main>", h, re.S).group(0)
            texto = re.sub(r"<script.*?</script>|<[^>]+>", " ", main, flags=re.S)
            for malo in ("None", "nan", "undefined", "NaN"):
                self.assertIsNone(re.search(r"(?<![\w-])" + malo + r"(?![\w-])", texto), f"{pid}: {malo}")
            for c in re.findall(r'data-cifra="([^"]*)"', h):
                float(c)  # una cifra rota lanzaría ValueError
            for etiqueta in re.findall(r'<p class="bx-etiq">(.*?)</p>', h, re.S):
                self.assertTrue(etiqueta.strip(), pid)

    def test_comparador_y_alternativas(self):
        h = self.paginas["producto-razer-viper-v3-pro"]
        self.assertIn('data-comparar="razer-viper-v3-pro"', h)
        self.assertIn('data-comparar-con="razer-viper-v3-pro"', h)
        self.assertIn('class="bx-card bx-par', h)
        self.assertIn("Ver ficha", h)
        self.assertIn("Comparar con este", h)
        self.assertIn('class="barra-movil bx-barra"', h)

    def test_anillo_y_criterios_sin_nota(self):
        p = {"id": "x", "nombre": "X"}
        self.assertIn("—", b.bx_nota(None))
        self.assertIn(b.SIN_VALORAR, b.bx_nota(None))
        self.assertIn('data-cifra="9.3"', b.bx_nota(9.3))
        cat = {"ejes": [{"id": "a", "etiqueta": "A"}, {"id": "b", "etiqueta": "B"}, {"id": "c", "etiqueta": "C"}]}
        h = b.bx_criterios(cat, {"a": 8.5, "b": None, "c": 0}, {"no_aplica": ["b"]})
        self.assertIn("No aplica", h)
        self.assertIn("No lo hace", h)
        self.assertIn('data-cifra="8.5" data-dec="1"', h)

    def test_cifras_numericas_y_de_texto(self):
        m = b.BX_NUM
        self.assertTrue(m.match("35000 DPI"))
        self.assertTrue(m.match("6,7 pulgadas"))
        self.assertTrue(m.match("90 millones de clics"))
        self.assertFalse(m.match("2,4 GHz y cable USB-C"))
        self.assertFalse(m.match("4K (3840 × 2160)"))
        self.assertFalse(m.match("1920 × 1080"))

    def test_galeria_conserva_sus_enlaces(self):  # app.js usa data-galeria-main; las miniaturas (si hay) data-galeria-src
        self.assertIn("data-galeria-main", self.paginas["producto-razer-viper-v3-pro"])

    def test_js_de_la_ficha(self):
        js = (b.PLANTILLA / "app.js").read_text(encoding="utf-8")
        self.assertIn('safe("ficha-bento"', js)
        i = js.index('safe("ficha-bento"')
        bloque = js[i:js.index('safe("botones-comparar"', i)]
        self.assertIn("prefers-reduced-motion: reduce", bloque)  # quieto y visible
        self.assertNotIn("eval(", bloque)
        css = (b.PLANTILLA / "styles.css").read_text(encoding="utf-8")
        self.assertIn("@media (prefers-reduced-motion: no-preference)", css[css.index("Ficha de producto · «Bento vivo»"):])


if __name__ == "__main__":
    unittest.main()

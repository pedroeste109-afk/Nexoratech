"""Pruebas del comparador «Bento vivo» y de las animaciones del panel de inicio (dibujo aprobado el 7/12/2026).
Se lanzan con: python -I -X utf8 -m unittest discover -s tools/pruebas  (desde 01-web)."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_portada import generar, PROHIBIDAS  # noqa: E402

PLANTILLA = Path(__file__).resolve().parents[2] / "plantilla"


def trozo_comparador(js):
    i = js.index("/* --- comparador «Bento vivo»")
    return js[i:]


class Comparador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.salida, _ = generar()
        cls.html = (cls.salida / "comparador.html").read_text(encoding="utf-8")
        cls.css = (cls.salida / "assets" / "styles.css").read_text(encoding="utf-8")
        cls.js = (cls.salida / "assets" / "app.js").read_text(encoding="utf-8")
        cls.cmp = trozo_comparador(cls.js)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_estructura_del_diseno_nuevo(self):
        h = self.html
        self.assertIn('class="bx cx" data-comparador', h)
        for pieza in ("cx-h1", "cx-stat", "cx-elige", "data-fila-sec", "data-ap-tabs", "data-selector", "data-comparador-res", "cx-pie", "data-copiar"):
            self.assertIn(pieza, h, pieza)
        self.assertGreater(h.count('data-sec-tab="'), 5)
        self.assertIn("Qué mide cada criterio", h)
        self.assertIn("Copiar enlace de esta comparación", h)
        self.assertIn("Marca al menos dos productos para ver la comparación.", h)
        self.assertIn("<noscript>", h)

    def test_sin_script_en_linea_y_csp(self):
        for f in self.salida.glob("*.html"):
            h = f.read_text(encoding="utf-8")
            for m in re.finditer(r"<script\b([^>]*)>", h):
                attrs = m.group(1)
                self.assertTrue("src=" in attrs or "application/json" in attrs or "application/ld+json" in attrs, f"{f.name}: script en línea {attrs}")
        self.assertIn("script-src 'self'", self.html)

    def test_ya_no_hay_para_que_sirve(self):
        self.assertNotIn("fila-paraque", self.html)
        self.assertNotIn("fila-paraque", self.css)
        self.assertNotIn("fila-paraque", self.cmp)
        self.assertNotIn("¿Para qué sirve?", self.html)
        self.assertNotIn("¿Para qué sirve?", self.cmp)
        self.assertNotIn("para_que", self.cmp)

    def test_sin_precios_ni_palabras_de_precio(self):
        texto = re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", self.html, flags=re.S)
        self.assertIsNone(PROHIBIDAS.search(texto))
        self.assertIn("Ver precio en Amazon", self.js)

    def test_enlaces_de_amazon_con_su_rel(self):
        self.assertIn('target="_blank" rel="sponsored nofollow noopener"', self.cmp)
        self.assertNotIn('rel="noopener"', self.cmp)

    def test_se_conserva_lo_de_siempre(self):
        for pieza in ("#c=", "leerSel", "guardarSel", "Quitar", "Copiar enlace de esta comparación", "Desliza la tabla", "Mejor nota", "cx-mejor", "cx-pt",
                      "Dato sin confirmar en una fuente fiable", "No aplica", "Selección de ejemplo", "location.hash"):
            self.assertIn(pieza, self.cmp, pieza)
        self.assertIn("data-quitar", self.cmp)
        self.assertIn('class="cx-sd"', self.cmp)

    def test_el_comparador_sirve_para_cualquier_apartado(self):
        # no hay datos de las consolas metidos a mano: todo sale de db.js
        self.assertNotIn("nintendo-switch", self.cmp)
        self.assertNotIn("consolas-portatiles", self.cmp)
        self.assertIn("DB.productos", self.cmp)
        self.assertIn("c.ejes", self.cmp)
        self.assertIn("c.grupos", self.cmp)

    def test_animaciones_solo_sin_reducir_movimiento(self):
        css = self.css
        self.assertIn("prefers-reduced-motion: no-preference", css)
        for clave in ("cx-fila-in", "cx-crece", "cx-barrido", "mega-baja", "fila-entra", "cinta-barrido"):
            self.assertIn("@keyframes " + clave, css, clave)
            # cada animación nombrada solo se usa dentro de un bloque no-preference
            for m in re.finditer(r"animation(?:-name)?:[^;{}]*\b" + re.escape(clave) + r"\b", css):
                antes = css[:m.start()]
                ini = antes.rfind("@media")
                self.assertTrue(ini >= 0 and "no-preference" in antes[ini:ini + 80], f"{clave} fuera de no-preference")
        # el JS no anima si el visitante pide quietud
        self.assertIn("prefers-reduced-motion: reduce", self.cmp)
        self.assertIn("var anim = !(", self.cmp)

    def test_menu_categorias_animado(self):
        css = self.css
        self.assertIn(".mega.abierto { animation: mega-baja", css)
        self.assertIn(".mega-panel:not([hidden]) .mega-g {", css)  # menú nuevo (7/12/2026): sus columnas entran una tras otra
        i = self.js.index('safe("menu"')
        menu = self.js[i:self.js.index('safe("', i + 20)]
        self.assertNotIn("mega-ind", menu)  # la marca blanca deslizante ya no existe: cada tarjeta marca su borde
        self.assertIn('ev.key !== "Escape"', menu)  # el teclado sigue igual

    def test_filas_de_botones_solo_con_css(self):
        css = self.css
        self.assertIn(".apartados > *", css)
        self.assertIn("animation: fila-entra", css)
        # sin esconder nada: no hay opacity:0 fijo sobre las filas, solo el «desde» de la animación
        self.assertNotRegex(css, r"\.apartados\s*>\s*\*\s*\{[^}]*opacity:\s*0\s*;")
        h = (self.salida / "apartado-zona-apple-moviles.html").read_text(encoding="utf-8")
        self.assertIn('class="apartados"', h)

    def test_boton_amazon_de_navidad_con_brillo_y_flecha(self):
        css = self.css
        self.assertIn(".cinta-boton::after", css)
        self.assertIn("animation: cinta-barrido", css)
        self.assertIn(".cinta-boton:hover .icono-ext", css)
        self.assertIn("translate(3px, -3px)", css)

    def test_foco_visible_y_movil(self):
        self.assertIn(".cx-b:focus-visible", self.css)
        self.assertIn(".cx-chip input:focus-visible", self.css)
        self.assertIn(".cx-caja:focus-visible", self.css)
        self.assertIn("position: sticky; left: 0", self.css)  # primera columna fija
        self.assertIn('class="cx-desliza"', self.cmp)  # aviso de deslizar

    def test_piezas_de_la_ficha_no_duplicadas(self):
        # las cajas, la rejilla y los anillos se reutilizan de la ficha
        for clase in (".bx-card {", ".bx-grid {", ".bx-t {", ".bx-pista {"):
            self.assertEqual(self.css.count("\n" + clase), 1, clase)
        self.assertEqual(self.css.count("@keyframes bx-condensa"), 1)


if __name__ == "__main__":
    unittest.main()

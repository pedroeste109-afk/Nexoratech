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

    def test_marcas_con_logo(self):  # 5/12/2026: logo (archivo en plantilla/logos), sin números, todos del mismo tamaño
        self.assertRegex(self.html, r'<a class="marca con-logo" href="index.html\?q=Samsung" title="Samsung">'
                                    r'<img class="marca-logo[^"]*" src="assets/logos/samsung.svg" alt="Samsung"')
        for marca in ("amazon", "logitech", "soundcore"):
            self.assertIn(f'src="assets/logos/{marca}.svg"', self.html)
        bloque = self.html[self.html.index('<div class="marcas">'):]
        self.assertNotIn("<small>", bloque[:bloque.index("</div>")])
        self.assertTrue((self.salida / "assets" / "logos" / "samsung.svg").is_file())

    def test_marcas_carrusel_centrado(self):  # 5/12/2026, dibujo A aprobado: la del centro resaltada, puntos y paso solo con pausa
        trozo = self.html[self.html.index("data-carrusel"):]
        trozo = trozo[:trozo.index("</section>")]
        self.assertIn('<div class="marcas-ventana"><div class="marcas">', trozo)
        marcas = re.findall(r'<a class="marca[^"]*" href="index\.html\?q=([^"]+)"', trozo)
        self.assertEqual(len(marcas), 12)
        # Los mandos salen escondidos: los enseña app.js (sin JS, la fila se pasa con el dedo, como antes)
        mandos = trozo[trozo.index('<div class="carrusel-mandos" hidden>'):]
        self.assertRegex(mandos, r'<button class="flecha" type="button" aria-label="[^"]+" data-flecha="-1">')
        self.assertRegex(mandos, r'<button class="flecha" type="button" aria-label="[^"]+" data-flecha="1">')
        puntos = re.findall(r'<button class="punto" type="button" aria-label="([^"]+)" data-punto="(\d+)">', mandos)
        self.assertEqual([b.quote(n) for n, _ in puntos], marcas)  # un punto por marca, en el mismo orden
        self.assertEqual([int(i) for _, i in puntos], list(range(12)))
        self.assertRegex(mandos, r'<button class="pausa" type="button" aria-label="[^"]+" data-pausa>')
        self.assertIn('<p class="sr" data-carrusel-vivo aria-live="polite"></p>', trozo)
        self.assertNotIn("data-flecha", trozo[:trozo.index('<div class="carrusel-mandos"')])  # ya no hay flechas a los lados

    def test_marcas_carrusel_app_js(self):  # el comportamiento vive en app.js; aquí, solo que está y respeta «reducir movimiento»
        js = (self.salida / "assets" / "app.js").read_text(encoding="utf-8")
        trozo = js[js.index('safe("carrusel"'):]
        trozo = trozo[:trozo.index("safe(", 10)]
        for clave in ("[data-carrusel]", "prefers-reduced-motion", "ResizeObserver", "pointercancel", "PASO_SOLO = 3000", "aria-hidden"):
            self.assertIn(clave, trozo)

    def test_pie_nuevo(self):  # 5/12/2026: logo, Contacto, redes, cifras y avisos, en todas las páginas
        self.assertNotIn('class="pie-cifras"', self.html)  # la banda de cifras de la portada pasa al pie
        for pag in ("index.html", "comparador.html", "privacidad.html"):
            pie = (self.salida / pag).read_text(encoding="utf-8").split('<footer class="pie">')[1]
            self.assertIn('class="logo pie-logo" href="index.html"', pie, pag)
            self.assertIn('<a href="contacto.html">Contacto</a>', pie, pag)
            self.assertRegex(pie, r"<b>\d+</b> productos")
            self.assertIn("Aviso de afiliados:", pie)
            self.assertIn("Amazon y el logotipo de Amazon son marcas registradas", pie)
            for red in ("tiktok.com/@", "instagram.com/", "youtube.com/@"):
                self.assertIn(red, pie, pag)

    def test_pie_oscuro(self):  # 5/12/2026, dibujo aprobado: botón de metal (TikTok), redes en círculos y 3 columnas
        pie = self.html.split('<footer class="pie">')[1]
        self.assertRegex(pie, r'<div class="metal" data-metal>.*?<a class="metal-btn" href="https://www\.tiktok\.com/@[^"]+" '
                              r'target="_blank" rel="me noopener">')
        redes = re.findall(r'<a class="red-circulo" href="https://[^"]+" target="_blank" rel="me noopener" data-red="(\w+)"', pie)
        self.assertEqual(redes, ["tiktok", "instagram", "youtube"])
        for titulo in ("Categorías", "Nexora", "Legal"):
            self.assertIn(f"<h4>{titulo}</h4>", pie)
        self.assertIn('<a href="categoria-', pie)
        self.assertRegex(pie, r"© 20\d\d ")
        self.assertGreaterEqual(pie.count("data-sube"), 4)  # las filas aparecen una tras otra (app.js)
        js = (self.salida / "assets" / "metal.js").read_text(encoding="utf-8")
        self.assertIn("ThreeUI", js)
        self.assertIn("MIT", js)

    def test_ficha_boton_gotas(self):  # 5/12/2026, dibujo aprobado: gotas solo en «Ver precio en Amazon» de la ficha
        ficha = (self.salida / "producto-8bitdo-ultimate-2-wireless.html").read_text(encoding="utf-8")
        self.assertRegex(ficha, r'<span class="gotas-env"><a class="btn btn-amazon btn-grande btn-gotas" href="https://www\.amazon\.es/')
        self.assertIn('<span class="gotas" aria-hidden="true"><i></i><i></i><i></i></span></span>', ficha)
        self.assertEqual(ficha.count('<filter id="gotas-liquido"'), 1)
        self.assertNotIn("btn-gotas", self.html)

    def test_buscadores_nuevos(self):  # 5/12/2026, dibujo aprobado: la etiqueta sube, entra la lupa y sale la ✕; en todos
        campo = r'<input class="busca-campo" id="([^"]+)" type="search" placeholder=" "[^>]*{}'
        paginas = {"index.html": ["data-buscar"],
                   "categoria-gaming.html": ["data-buscar-lista", "data-buscar-filtro", "data-marca-buscar"],
                   "producto-8bitdo-ultimate-2-wireless.html": ["data-comparar-buscar"]}
        for pag, datos_ in paginas.items():
            html = self.html if pag == "index.html" else (self.salida / pag).read_text(encoding="utf-8")
            for dato in datos_:
                m = re.search(campo.format(re.escape(dato) + r"\b"), html)
                self.assertTrue(m, f"{pag}: {dato}")
                self.assertIn(f'<label class="busca-etiqueta" for="{m.group(1)}">', html, f"{pag}: {dato}")
            self.assertEqual(html.count('class="busca-campo"'), html.count('class="busca-borrar"'), pag)
            self.assertEqual(html.count('class="busca-campo"'), html.count('class="busca-lupa"'), pag)
            self.assertNotIn('class="caja-buscar', html, pag)
        self.assertIn('id="q"', self.html)  # el buscador de la portada sigue siendo #q (enlaces ?q=)

    def test_contacto(self):  # 5/12/2026: página con tarjetas por tema; cada una abre el correo con el asunto puesto
        html = (self.salida / "contacto.html").read_text(encoding="utf-8")
        temas = re.findall(r'<a class="contacto-tema" href="mailto:[^"?]+@[^"?]+\?subject=([^"&]+)', html)
        self.assertEqual(len(temas), 7)
        self.assertEqual(len(set(temas)), 7)
        self.assertRegex(html, r"<h1[^>]*>Contacto</h1>")

    # 5/12/2026, dibujo aprobado: arriba, el titular, el buscador y una fila curva con el mejor de cada sección
    def test_hero_titulo(self):
        self.assertIn('<h1 class="hero-titulo" id="hero-titulo"><span>Tecnología comparada,</span><span>clara y sin humo</span></h1>', self.html)
        self.assertEqual(self.html.count("<h1"), 1)
        sello = re.search(r'<p class="hero-sello"><b>(\d+)</b> productos comparados · <b>(\d+)</b> marcas</p>', self.html)
        self.assertEqual((int(sello[1]), int(sello[2])), (b.CIFRAS["productos"], b.CIFRAS["marcas"]))
        self.assertNotIn("¿Qué buscas?", self.html)

    def test_hero_tarjetas(self):
        fila = re.search(r'<div class="hero-fila"[^>]*data-hero-fila[^>]*>(.*?)</div>\s*<button class="hero-pausa"', self.html, re.S).group(1)
        hrefs = re.findall(r'<a class="hero-carta" href="(producto-[^"]+\.html)" style="--tinte:[^"]+" aria-label="[^"]+, nota [\d,]+ de 10">', fila)
        con_nota = {b.seccion_de(p)["id"] for p in self.prods if not p["_sv"]}
        secs = [s for s in b.secciones_con_productos() if s["id"] in con_nota]
        self.assertEqual(len(hrefs), len(secs))
        self.assertEqual(len(hrefs), fila.count('class="hero-carta"'))
        for h in hrefs:
            self.assertTrue((self.salida / h).exists(), h)
        self.assertIn("data-hero-pausa", self.html)
        self.assertRegex(self.html, r'<div class="hero-busca"><form class="buscador" role="search" hidden>.*?id="q"')

    def test_hero_sin_js(self):  # sin JavaScript, las tarjetas van en una fila que se desliza a mano
        css = (self.salida / "assets" / "styles.css").read_text(encoding="utf-8")
        self.assertIn(".hero-fila.viva .hero-carta { position: absolute;", css)
        self.assertNotRegex(css, r"\n\.hero-carta \{[^}]*position: absolute")
        self.assertNotRegex(css, r"\n\.hero-fila \{[^}]*touch-action")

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


class Redes(unittest.TestCase):
    """Iconos de redes del pie (esquema.json > sitio > redes): solo las que tienen un enlace https."""

    def test_solo_las_que_tienen_enlace(self):
        with contextlib.redirect_stdout(io.StringIO()):
            html = b.redes_html({"tiktok": "https://www.tiktok.com/@x", "instagram": "", "youtube": "http://inseguro"}, "Web")
        self.assertEqual(html.count("<a "), 1)
        self.assertIn('href="https://www.tiktok.com/@x"', html)
        self.assertIn('aria-label="TikTok de Web (se abre en otra pestaña)"', html)
        self.assertEqual(b.redes_html({}, "Web"), "")


class Precios(unittest.TestCase):
    """El interruptor esquema.json > sitio > mostrar_precios (propietario, 4/12/2026: apagado hasta tener la API)."""

    # Lo que pone el generador cuando enseña un precio (los textos de cada producto no cuentan).
    HUELLAS = re.compile(r'class="(precio|mn-precio|sp-precio|par-precio|menu-temporada)|Orientativo|Precio sin confirmar|'
                         r'Precios orientativos|data-presupuesto|value="precio-(asc|desc)"')

    def test_apagados(self):
        tmp, salida, html = generar(precios=False)
        try:
            self.assertNotIn("¿Qué buscas?", html)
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
            self.assertIn("<h2>¿Cuánto quieres gastar?</h2>", html)
            self.assertEqual(html.count('id="q"'), 1)  # un solo buscador: el de arriba
            self.assertIn("data-precio-ap=", html)
            chips = re.search(r'<nav class="chips"[^>]*>(.*?)</nav>', html, re.S).group(1)
            for href in re.findall(r'<a[^>]*href="([^"]+)"', chips):
                self.assertTrue((salida / href.split("#")[0]).exists(), href)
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

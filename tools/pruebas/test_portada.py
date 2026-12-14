"""Pruebas de la portada (se lanzan desde la raíz con:
python -I -m unittest discover -s 01-web/tools/pruebas).

Generan la web con los datos reales en una carpeta temporal: nunca tocan 01-web/sitio.
"""
import collections
import contextlib
import datetime as dt
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_site as b  # noqa: E402

# «Gama alta/media/baja» sí se permite desde el 10/12/2026 (decisión del propietario; build_site.gama_web).
PROHIBIDAS = re.compile(r"\b(barat\w*|car[oa]s?|económic\w*)\b", re.I)


TEMPORADA_DE_PRUEBA = {"estilo": "navidad", "nombre": "Especial de prueba", "titulo": "Rebajas de prueba", "menu": "Rebajas",
                       "regalo": "Idea de regalo"}  # por si esquema.json ya no tiene temporada


def generar(videos=None, precios=None, temporada=None):
    """Genera la web en una carpeta temporal y devuelve (carpeta, sitio, index.html).
    precios: None = lo que diga esquema.json; True/False = fuerza sitio.mostrar_precios.
    temporada: None = lo que diga esquema.json; True = una temporada que dura hoy (la de esquema.json con las fechas
    movidas, o una de prueba), para que el resultado no dependa del día en que se pasan las pruebas; False = ninguna."""
    tmp = tempfile.TemporaryDirectory()
    original_cargar, original_salida = b.cargar, b.SALIDA

    def cargar():
        esquema, productos, cats = original_cargar()
        if videos is not None:
            esquema["sitio"]["videos"] = videos
        if precios is not None:
            esquema["sitio"]["mostrar_precios"] = precios
        if temporada is True:
            t = dict(esquema["sitio"].get("temporada") or TEMPORADA_DE_PRUEBA)
            t["desde"] = (b.HOY - dt.timedelta(days=1)).isoformat()
            t["hasta"] = (b.HOY + dt.timedelta(days=30)).isoformat()
            esquema["sitio"]["temporada"] = t
        elif temporada is False:
            esquema["sitio"].pop("temporada", None)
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
        p["_ap"] = b.ap_de(p, c)  # como main()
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
        self.assertRegex(self.html, r'<a class="marca con-logo" href="marca-samsung\.html" title="Samsung">'
                                    r'<img class="marca-logo[^"]*" src="assets/logos/samsung.svg" alt="Samsung"')
        for marca in ("amazon", "logitech", "tplink"):  # 10/12/2026: con los nuevos de Tapo, TP-Link entra y Soundcore sale
            self.assertIn(f'src="assets/logos/{marca}.svg"', self.html)
        bloque = self.html[self.html.index('<div class="marcas">'):]
        self.assertNotIn("<small>", bloque[:bloque.index("</div>")])
        self.assertTrue((self.salida / "assets" / "logos" / "samsung.svg").is_file())

    def test_marcas_carrusel_centrado(self):  # 5/12/2026, dibujo A aprobado: la del centro resaltada, puntos y paso solo con pausa
        trozo = self.html[self.html.index("data-carrusel"):]
        trozo = trozo[:trozo.index("</section>")]
        self.assertIn('<div class="marcas-ventana"><div class="marcas">', trozo)
        marcas = re.findall(r'<a class="marca[^"]*" href="marca-([a-z0-9]+)\.html"', trozo)  # 6/12/2026: su página
        self.assertEqual(len(marcas), 12)
        # Los mandos salen escondidos: los enseña app.js (sin JS, la fila se pasa con el dedo, como antes)
        mandos = trozo[trozo.index('<div class="carrusel-mandos" hidden>'):]
        self.assertRegex(mandos, r'<button class="flecha" type="button" aria-label="[^"]+" data-flecha="-1">')
        self.assertRegex(mandos, r'<button class="flecha" type="button" aria-label="[^"]+" data-flecha="1">')
        puntos = re.findall(r'<button class="punto" type="button" aria-label="([^"]+)" data-punto="(\d+)">', mandos)
        self.assertEqual([b.slug_marca(n) for n, _ in puntos], marcas)  # un punto por marca, en el mismo orden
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
        self.assertRegex(html, r"<h1[^>]*>Escríbenos</h1>")  # 9/12/2026: diseño C aprobado, titular «Escríbenos»
        self.assertEqual(html.count("<h1"), 1)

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

    def test_escaparate_categorias(self):  # 9/12/2026, dibujo C aprobado: escaparate con foto grande y lista de categorías
        m = bloque(self.html, 'class="cat-esc"')
        filas = re.findall(r'<a class="esc-fila(?: on)?" href="(categoria-[^"]+\.html)" data-esc="(\d+)" style="--tinte', m)
        self.assertEqual(len(filas), len(b.secciones_con_productos()))
        self.assertEqual([int(i) for _, i in filas], list(range(len(filas))))
        self.assertEqual(m.count('class="esc-fila on"'), 1)  # la primera empieza encendida
        fotos = re.findall(r'<img class="esc-foto[^"]*" data-esc="(\d+)" src="([^"]+)"', m)
        self.assertEqual([int(i) for i, _ in fotos], list(range(len(filas))))  # una foto por fila, mismo número
        for _, src in fotos:
            self.assertTrue((self.salida / src).exists(), src)
        cuentas = [int(n) for n in re.findall(r'<span class="esc-n">(\d+) productos</span>', m)]
        self.assertEqual(cuentas, sorted(cuentas, reverse=True))
        self.assertEqual(sum(cuentas), b.CIFRAS["productos"])
        for h, _ in filas:
            self.assertTrue((self.salida / h).exists(), h)
        self.assertIn('<h2 id="r-cats">Elige por categoría</h2>', self.html)
        self.assertNotIn('class="sec-panel"', self.html)

    def test_como_funciona(self):  # 5/12/2026, receta «How it Works 03 Kelo»: 4 pestañas con una tarjeta de cristal
        tabs = re.findall(r'<button class="paso-tab" type="button" role="tab" id="tab-(\w+)" aria-controls="panel-\1" aria-selected="(true|false)"', self.html)
        self.assertEqual([t for t, _ in tabs], ["busca", "nota", "compara", "compra"])
        self.assertEqual([s for _, s in tabs], ["true", "false", "false", "false"])
        for t, _ in tabs:
            self.assertRegex(self.html, rf'<div class="paso-panel" role="tabpanel" id="panel-{t}" aria-labelledby="tab-{t}"')
        self.assertEqual(len(re.findall(r'role="tabpanel" id="panel-\w+" aria-labelledby="tab-\w+" hidden>', self.html)), 3)
        self.assertIn('<h2 id="r-como">Cómo funciona Nexora</h2>', self.html)
        self.assertIn('href="como-elegimos.html"', self.html)
        self.assertIn("La nota es su media; si faltan datos, no hay nota.", self.html)
        # Revisión final: lo que sale al buscar no va ordenado por nota; lo de cada categoría, sí
        self.assertIn("Escribe una marca o un modelo, o entra en una categoría: allí los verás todos, ordenados por nota.", self.html)
        barras = re.search(r'<ul class="cr-barras">(.*?)</ul>', self.html).group(1)
        self.assertGreaterEqual(barras.count("<li>"), 5)  # el ejemplo, con 5 o 6 criterios de verdad, como dice el texto
        self.assertNotIn("btn-gotas", self.html)  # las gotas, solo en la ficha

    def test_cifras(self):  # 5/12/2026, receta «Stats & Metrics Vendo»: números de verdad, sin caras ni cifras inventadas
        c = bloque(self.html, 'class="cifras-r"')
        for n in (b.CIFRAS["productos"], b.CIFRAS["marcas"]):
            self.assertIn(f'<p class="cifra-num" data-cuenta="{n}">{n}</p>', c)
        self.assertIn('<p class="cifra-num">0 €</p>', c)
        self.assertIn(f'en <b>{len(b.secciones_con_productos())} categorías</b>', c)
        self.assertNotRegex(c, r"randomuser|millones|M\+|con nota")  # no todos tienen nota: «comparados»
        for src in re.findall(r'<img[^>]+src="([^"]+)"', c):
            self.assertTrue((self.salida / src).exists(), src)

    def test_guias_y_comparativas(self):  # 5/12/2026, receta «Blog 01 Orbit»: la guía y 5 comparativas en tarjetas
        n = bloque(self.html, 'class="notas-r"')
        tarjetas = re.findall(r'<a class="nota-r" href="([^"]+)"', n)
        self.assertTrue(tarjetas and tarjetas[0].startswith("guia-"), tarjetas)
        self.assertTrue((self.salida / tarjetas[0]).exists(), tarjetas[0])
        comps = [h for h in tarjetas if h.startswith("comparador.html#c=")]
        self.assertEqual(len(comps), 5)
        for h in comps:
            self.assertEqual(len(h.split("#c=")[1].split(",")), 2)
        self.assertIn('<h2 id="r-notas">Para elegir bien</h2>', self.html)
        self.assertNotIn('class="parejas"', self.html)
        self.assertNotIn('class="guia-card"', self.html)

    def test_orden_portada(self):  # 5/12/2026, boceto aprobado: de arriba abajo
        marcas = ['class="hero"', 'class="cat-esc"', 'id="r-como"', "data-mejor-nota", 'class="cifras-r"', 'class="notas-r"', 'id="r-marcas"']
        pos = [self.html.find(m) for m in marcas]
        self.assertTrue(all(p > 0 for p in pos), dict(zip(marcas, pos)))
        self.assertEqual(pos, sorted(pos))
        self.assertIn('<h2 id="r-marcas">Marcas</h2>', self.html)

    def test_ids_unicos(self):  # un id repetido rompe las etiquetas, las pestañas y los saltos
        ids = re.findall(r'\bid="([^"]+)"', self.html)
        self.assertEqual(sorted(i for i in set(ids) if ids.count(i) > 1), [])

    def test_portada_js(self):  # el movimiento vive en app.js; aquí, solo que está y que respeta «reducir movimiento»
        js = (self.salida / "assets" / "app.js").read_text(encoding="utf-8")
        for s in ('safe("hero"', 'safe("pasos"', 'safe("cifras"', 'safe("sube"', "prefers-reduced-motion", "ArrowRight", "focusin"):
            self.assertIn(s, js)
        css = (self.salida / "assets" / "styles.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"@media \(prefers-reduced-motion: reduce\) \{ \.sube \{")
        # Revisión final (5/12/2026): las tarjetas de fuera de la pantalla no se esconden del teclado ni del lector de pantalla
        self.assertNotIn('style.visibility = "hidden"', js)

    def test_css_sin_restos(self):  # revisión final (5/12/2026): un trozo suelto hace que el navegador tire la regla siguiente
        css = re.sub(r"/\*.*?\*/", "", (self.salida / "assets" / "styles.css").read_text(encoding="utf-8"), flags=re.S)
        nivel, previo, malos = 0, "", []
        for c in css:
            if c == "{":
                if ";" in previo and not previo.strip().startswith("@"):
                    malos.append(previo.strip()[:80])
                nivel += 1
                previo = ""
            elif c == "}":
                nivel -= 1
                if nivel < 0:
                    malos.append("} de más")
                    nivel = 0
                previo = ""
            elif c == ";" and previo.strip().startswith("@"):
                previo = ""  # @import, @charset…
            else:
                previo += c
        self.assertEqual(malos, [])

    def test_nieve_en_la_entrada(self):  # revisión final (5/12/2026): la nieve y las bolas iban en «¿Qué buscas?», que ya no está
        css = (self.salida / "assets" / "styles.css").read_text(encoding="utf-8")
        self.assertIn(".navidad .hero { background-image:", css)
        self.assertNotIn(".navidad .intro", css)
        self.assertIn('class="hero"', self.html)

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
        # 10/12/2026 (encargo de mejoras): «Top calidad-precio» (antes «Mejor nota», por la nota media). El mismo
        # podio, solo gama baja y media, de más a menos nota de calidad-precio.
        trozo = bloque(self.html, "data-mejor-nota")
        filas = re.findall(r'<li[^>]*data-producto="([^"]+)"[^>]*data-nota="([\d.]+)"', trozo)
        self.assertEqual(len(filas), 10)
        validos = {p["id"] for p in self.prods if not p["_sv"]}
        por_id = {p["id"]: p for p in self.prods}
        for pid, _ in filas:
            self.assertIn(pid, validos)
            self.assertIn(b.gama_web(por_id[pid]), ("baja", "media"), pid)
        cps = [float(x.replace(",", ".")) for x in re.findall(r"Calidad-precio ([\d,]+)/10", trozo)]
        self.assertEqual(len(cps), 10)
        self.assertEqual(cps, sorted(cps, reverse=True))
        self.assertIn('<h2 id="r-mejor">Top calidad-precio</h2>', trozo)
        self.assertNotIn("nota-explica", self.html)  # la explicación de la nota pasa a «Cómo funciona», paso 2

    def test_bloques_viejos_fuera(self):
        for viejo in ("cat-card", "data-usos", 'class="escaparate', "antetitulo", 'class="mosaico'):  # 9/12: el escaparate de categorías usa data-escaparate
            self.assertNotIn(viejo, self.html, viejo)

    def test_enlaces_existen(self):
        for href in set(re.findall(r'href="([^"#?:]+\.html)', self.html)):
            self.assertTrue((self.salida / href).exists(), href)

    def test_sin_videos_no_sale(self):
        self.assertNotIn("data-ultimo-video", self.html)

    # 5/12/2026, mejora 1 de la revisión de organización (el propietario: «vamos con la primera»):
    # un solo molde para la tarjeta. El buscador usa la tarjeta que hace build_site.py, no una copia en app.js.
    def test_buscador_misma_tarjeta(self):
        tarjetas = leer_js(self.salida / "assets" / "tarjetas.js")
        db = leer_js(self.salida / "assets" / "db.js")
        self.assertEqual(set(tarjetas), {p["id"] for p in db["productos"]}, "una tarjeta por producto visible")
        vistas = 0
        for pag in self.salida.glob("apartado-*.html"):
            for html, pid in re.findall(r'(<article class="tarjeta[^"]*" data-producto="([^"]+)".*?</article>)',
                                        pag.read_text(encoding="utf-8"), re.S):
                self.assertEqual(plano(tarjetas[pid]), plano(html), f"{pid} en {pag.name}")
                vistas += 1
        self.assertGreater(vistas, 100)
        con_regalo = [k for k, v in tarjetas.items() if "chapa-regalo" in v]
        # Desde el 10/12/2026 la chapa se puede apagar (b.MOSTRAR_CHAPA_REGALO); encendida, solo en temporada.
        esperada = b.MOSTRAR_CHAPA_REGALO and "data-temporada-hasta=" in self.html
        self.assertEqual(bool(con_regalo), esperada, "«Idea de regalo» solo en temporada y con la chapa encendida")

    def test_buscador_sin_copia_del_molde(self):
        js = (self.salida / "assets" / "app.js").read_text(encoding="utf-8")
        self.assertFalse("function tarjetaHTML" in js, "la copia del molde sigue en app.js")
        self.assertTrue("tarjetas.js" in js, "app.js no pide tarjetas.js")  # se pide al empezar a buscar
        self.assertFalse("tarjetas.js" in self.html, "la portada no debe cargar tarjetas.js")
        db = leer_js(self.salida / "assets" / "db.js")
        for k in ("clave", "nver", "ejemplo"):  # solo los usaba la copia
            self.assertNotIn(k, db["productos"][0], k)


class BuscadorScript(unittest.TestCase):
    """El buscador de app.js tras la revisión del 5/12. Rápidas: leen plantilla/app.js, no generan la web."""

    @classmethod
    def setUpClass(cls):
        cls.js = (b.PLANTILLA / "app.js").read_text(encoding="utf-8")
        i = cls.js.index('safe("buscar"')
        cls.buscar = cls.js[i:cls.js.index("\n  });", i)]

    def test_quita_lo_caducado_tambien_en_los_resultados(self):
        # Navidad acabada o «Oferta hasta» ya pasada: lo mismo en la página que en las tarjetas del buscador,
        # que llegan después de cargar (antes se quedaban con la chapa de regalo o el tachado).
        self.assertTrue("function quitarCaducado(raiz)" in self.js, "falta quitarCaducado")
        self.assertTrue("quitarCaducado(document);" in self.js, "no se limpia la página al cargar")
        self.assertTrue("quitarCaducado(rej);" in self.buscar, "el buscador no limpia sus tarjetas")

    def test_sin_nombres_sueltos_mientras_llegan_las_tarjetas(self):
        # Mientras llega tarjetas.js no se pinta nada (antes, nombres azules sin diseño, siempre al pulsar una marca
        # de la portada); el nombre con su enlace solo si no llega o tarda más de 4 s, para poder entrar en la ficha.
        self.assertTrue(re.search(r"else if \(!espera\) rej\.insertAdjacentHTML\([^\n]*tarjeta-espera", self.buscar),
                        "se pintan nombres sueltos mientras llegan las tarjetas")
        self.assertTrue("espera = pidiendo && !tarda" in self.buscar, "la espera no tiene tope")
        self.assertTrue('rej.setAttribute("aria-busy", "true")' in self.buscar, "sin aviso de espera para lectores de pantalla")
        self.assertTrue("s.remove()" in self.buscar, "un intento fallido deja su <script> en la página")

    def test_espera_con_tope(self):  # 2.ª revisión del 5/12: con la red colgada, la rejilla se quedaba vacía para siempre
        self.assertTrue(re.search(r"setTimeout\(function \(\) \{ tarda = true; repintar\(\); \}, 4000\)", self.buscar),
                        "la espera de las tarjetas no tiene tope de 4 s")
        self.assertEqual(self.buscar.count("clearTimeout(reloj)"), 2, "el tope sigue corriendo al llegar o al fallar")

    def test_solo_repinta_lo_que_espera(self):  # 2.ª revisión del 5/12: «Sin resultados» se repintaba y perdía el foco
        m = re.search(r"function repintar\(\) \{(.*?)buscar\(\)", self.buscar, re.S)
        self.assertTrue(m and "aria-busy" in m.group(1) and "tarjeta-espera" in m.group(1),
                        "al llegar tarjetas.js se repinta también lo que no esperaba")


def leer_js(ruta):
    """Los datos de un archivo «window.__X__={...};» de assets."""
    s = ruta.read_text(encoding="utf-8")
    return json.loads(s[s.index("=") + 1:s.rstrip().rindex(";")].removesuffix("})()").rstrip(";"))


def plano(html):
    """La tarjeta sin espacios de sangría, para comparar la de la página con la del buscador."""
    return re.sub(r"\s+", " ", re.sub(r">\s+<", "><", html)).strip()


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

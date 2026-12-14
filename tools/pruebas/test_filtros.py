"""Pruebas de los filtros nuevos (diseño en 03-guia/diseno-filtros-2026-12-04.md).
Se lanzan desde la raíz con: python -I -m unittest discover -s 01-web/tools/pruebas
Generan la web en una carpeta temporal: nunca tocan 01-web/sitio.
"""
import inspect
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_portada as tp  # noqa: E402  (generar() y datos(); sus pruebas no se repiten aquí)

b = tp.b


def visibles(ap):
    return [p for p in tp.datos() if not p.get("oculto") and p.get("subcategoria") == ap]


class Piezas(unittest.TestCase):
    """Tramos, números en español y opciones agrupadas."""

    def test_tramos_redondos(self):
        vals = [6.1, 6.3, 6.7, 6.72, 6.78, 6.83, 6.9, 7.6]
        t = b.tramos_de(vals, "″")
        self.assertIn(len(t), (3, 4))
        self.assertTrue(t[0][0].startswith("Hasta ") and t[-1][0].startswith("Más de "))
        for v in vals:  # cada valor, en un solo tramo
            self.assertEqual(sum(1 for _, lo, hi in t if (lo is None or v > lo) and (hi is None or v <= hi)), 1)
        for _, lo, hi in t:  # ningún tramo vacío
            self.assertTrue(any((lo is None or v > lo) and (hi is None or v <= hi) for v in vals))

    def test_tramos_cortes_fijos(self):
        self.assertEqual([x[0] for x in b.tramos_de([6.1, 6.5, 7.6], "″", cortes=[6.3, 6.7])],
                         ["Hasta 6,3″", "De 6,5 a 6,7″", "Más de 6,7″"])  # sin pisarse: el del medio empieza en su primer valor

    def test_tramos_equilibrados(self):  # revisión final: ningún tramo con más de la mitad
        vals = [6.1, 6.3, 6.7, 6.72, 6.78, 6.83, 6.9, 7.6]
        t = b.tramos_de(vals, "″")
        cuentas = [sum(1 for v in vals if (lo is None or v > lo) and (hi is None or v <= hi)) for _, lo, hi in t]
        self.assertLessEqual(max(cuentas), len(vals) // 2)

    def test_pantalla_moviles_equilibrada(self):
        f = b.filtro_campo({"id": "pulgadas", "etiqueta": "Tamaño de pantalla", "tipo": "numero", "unidad": '"'}, visibles("moviles"))
        self.assertLessEqual(max(n for _, n in f["opciones"]), sum(n for _, n in f["opciones"]) // 2)

    def test_num_es(self):
        self.assertEqual((b.num_es(6.3), b.num_es(5000), b.num_es(12)), ("6,3", "5.000", "12"))

    def test_agrupar(self):
        self.assertEqual(b.agrupar_opcion("sistema", "Android 16 (One UI 8.5)"), "Android")
        self.assertEqual(b.agrupar_opcion("sistema", "iOS 26"), "iOS (iPhone)")
        self.assertEqual(b.agrupar_opcion("procesador", "Snapdragon 6s Gen 3"), "Snapdragon")

    def test_ram_por_valor(self):  # móviles: 4, 8, 12 y 16 GB → casillas por valor (4 GB: Galaxy A18, 10/12/2026)
        f = b.filtro_campo({"id": "ram_gb", "etiqueta": "Memoria RAM", "tipo": "numero", "unidad": "GB"}, visibles("moviles"))
        self.assertEqual(f["clave"], "v:ram_gb")
        self.assertEqual({o for o, _ in f["opciones"]}, {"4 GB", "8 GB", "12 GB", "16 GB"})

    def test_bateria_por_tramos(self):  # muchos valores distintos → tramos
        f = b.filtro_campo({"id": "bateria_mah", "etiqueta": "Batería", "tipo": "numero", "unidad": "mAh"}, visibles("moviles"))
        self.assertEqual(f["clave"], "r:bateria_mah")
        self.assertIn(len(f["opciones"]), (3, 4))

    def test_nombre_comun(self):  # un dato común a varias categorías: el nombre que vale para todas
        self.assertEqual(b.nombre_comun(["Sistema y apps", "Sistema"]), "Sistema")
        self.assertEqual(b.nombre_comun(["Tamaño de pantalla", "Tamaño"]), "Tamaño")
        self.assertEqual(b.nombre_comun(["Batería", "Batería"]), "Batería")
        self.assertEqual(b.nombre_comun(["Masa", "Peso"]), "Masa")  # sin palabras en común: el más corto

    def test_datos_propios_del_apartado(self):  # un apartado con "grupos" propios no usa los de su categoría
        de_cat = [{"nombre": "A", "campos": [{"id": "x", "etiqueta": "X", "tipo": "texto"}]}]
        propios = [{"nombre": "B", "campos": [{"id": "y", "etiqueta": "Y", "tipo": "texto"}]}]
        cat = {"id": "c", "grupos": de_cat, "subcategorias": [{"id": "uno", "nombre": "Uno", "grupos": propios},
                                                              {"id": "dos", "nombre": "Dos"}]}
        self.assertEqual(list(b.campos_de(cat, {"subcategoria": "uno"})), ["y"])
        self.assertEqual(list(b.campos_de(cat, {"subcategoria": "dos"})), ["x"])
        self.assertEqual(list(b.campos_de(cat)), ["x"])

    def test_si_no_en_palabras(self):  # true/false de los datos oficiales: «Sí» / «No tiene», nunca «True»
        self.assertEqual(b.valor_campo({"tipo": "si_no"}, True), "Sí")
        self.assertEqual(b.valor_campo({"tipo": "si_no"}, False), "No tiene")

    def test_atajo_de_marca(self):  # «marca» no va en «f», y un atajo puede llevar varias
        datos = {"a": {"marca": "Sony", "f": {}}, "b": {"marca": "Apple", "f": {"t:sistema": "iOS"}}}
        h = b.atajos_html({"id": "x", "atajos": [{"nombre": "Sony", "filtro": {"marca": "Sony"}},
                                                 {"nombre": "Las dos", "filtro": {"marca": ["Sony", "Apple"]}},
                                                 {"nombre": "Nadie", "filtro": {"marca": "Nokia"}}]}, datos)
        self.assertIn(">Sony</button>", h)
        self.assertIn(">Las dos</button>", h)
        self.assertNotIn("Nadie", h)


def producto(**extra):
    p = {"id": "a", "nombre": "Producto A", "marca": "Marca", "_punt": {"x": 8, "y": 7}}
    p.update(extra)
    return p


class Receta(unittest.TestCase):
    """Mejora 2 de la revisión de organización (5/12/2026): los filtros, con una sola receta para todos los
    listados (apartado, sección y rebajas). Pruebas rápidas: no generan la web."""

    def test_descuento_una_sola_vez(self):
        hoy = b.HOY.isoformat()
        self.assertEqual(b.descuento(producto(precio=75, precio_antes=100, precio_fecha=hoy)), 0.25)
        self.assertEqual(b.descuento(producto(precio=75, precio_antes=100, precio_fecha="2000-01-01")), 0)  # caducada
        self.assertEqual(b.descuento(producto(precio=75)), 0)

    def test_ordenar_reglas_del_propietario(self):
        sin = b.opciones_orden([producto()], precios=False)
        self.assertTrue(sin.startswith('<option value="nota">Mejor nota</option>'))
        self.assertNotIn("Más vendidos", sin)  # nunca (propietario, 4/12/2026)
        self.assertNotIn("precio-asc", sin)  # «Más baratos» y «Más caros», solo con precios
        self.assertIn("<option disabled>Más deseados (aún no disponible)</option>", sin)
        self.assertIn("<option disabled>Fecha de lanzamiento (aún no disponible)</option>", sin)
        con = b.opciones_orden([producto()], precios=True)
        self.assertIn('<option value="precio-asc">Más baratos</option>', con)
        self.assertIn('<option value="precio-desc">Más caros</option>', con)
        self.assertIn("<option disabled>Más rebajados (ninguno rebajado ahora)</option>", con)
        movil = b.opciones_orden([producto()], precios=False, es_movil=True)
        self.assertIn("AnTuTu (aún no disponible)", movil)

    def test_ordenar_rebajas_primero(self):
        p = producto(precio=75, precio_antes=100, precio_fecha=b.HOY.isoformat())
        h = b.opciones_orden([p], precios=True, primero="descuento")
        self.assertTrue(h.startswith('<option value="descuento">Más rebajados</option>'), h[:80])
        self.assertEqual(h.count('value="descuento"'), 1)

    def test_ficha_de_cada_producto(self):
        d = b.ficha_filtro(producto(), {"ap": "x"})
        self.assertEqual(list(d), ["precio", "nota", "marca", "nuevo", "f", "nombre", "desc"])
        self.assertEqual(d["f"], {"ap": "x", "c:_nota": 7.5})
        self.assertNotIn("c:_nota", b.ficha_filtro(producto(_sin_valorar=True), {})["f"])  # «Sin valorar»: sin nota
        # Revisión del 5/12: la fecha va siempre que el producto la tenga. Antes dependía de que quien llamaba lo
        # pidiera, y Rebajas no lo pedía: «Fecha de lanzamiento» habría salido activa sin ordenar nada.
        self.assertEqual(b.ficha_filtro(producto(lanzamiento="2026-01-01"), {})["lanz"], "2026-01-01")
        self.assertNotIn("lanz", b.ficha_filtro(producto(), {}))  # sin fecha, app.js la toma por vacía

    def test_rebaja_en_numero_redondo(self):  # revisión del 5/12: la columna y la tarjeta, el mismo «−N %»
        p = producto(precio_antes=199.99, precio=173.0, precio_fecha=b.HOY.isoformat())  # 13,4957 %
        self.assertEqual(b.pct_rebaja(p), 13)  # redondeando dos veces salía 14
        self.assertEqual(b.pct_rebaja(producto(precio_antes=100, precio=100, precio_fecha=b.HOY.isoformat())), 0)
        # Un ,5 justo sube, como Math.round del comparador y del panel (2.ª revisión del 5/12: Python lo bajaba a 12).
        self.assertEqual(b.pct_rebaja(producto(precio_antes=40, precio=35, precio_fecha=b.HOY.isoformat())), 13)

    def test_rebaja_igual_en_la_tarjeta_y_en_rebajas_ahora(self):  # 2.ª revisión del 5/12: se probaba la cuenta, no su uso
        p = producto(precio_antes=199.99, precio=173.0, precio_fecha=b.HOY.isoformat(), _imgs=["assets/img/x-pendiente.svg"])
        with mock.patch.object(b, "PRECIOS", True):
            self.assertIn("−13 %", b.bloque_precio(p))
        self.assertIn("−13 %", b.columna_ofertas([p]))  # con el doble redondeo salía −14 %

    def test_tarjeta_compacta_sin_tocar_los_espacios_fijos(self):
        # Prevención (revisión del 5/12): compactar() no cambia los espacios fijos que lleguen en los textos de los
        # productos (pegados de Amazon). Hoy no hay ninguno: «−N %» de las tarjetas lleva un espacio normal.
        self.assertEqual(b.compactar('<p>\n  <b>−13 %</b>  </p>\n'), "<p> <b>−13 %</b> </p>")
        self.assertIn("compactar(tarjeta(", inspect.getsource(b.main))  # y es lo que usa tarjetas.js

    def test_un_solo_marco(self):
        h = b.marco_filtros(["<div>bloque</div>"], 5)
        self.assertEqual(h.count(">Limpiar todo</button>"), 2)  # arriba y en el pie
        self.assertIn("data-filtros-puestos", h)
        self.assertIn('Ver <span data-filtros-total>5</span> productos', h)
        self.assertNotIn("Borrar todo", h)


class Marcas(unittest.TestCase):
    """5/12/2026, captura del propietario: la lista de marcas se baja con la rueda o el dedo (caja con barra,
    7 a la vista en el ordenador; entera en el móvil), sin «Ver N más». Igual que la de Rebajas."""

    def marcas(self, n):
        return [producto(id=f"p{i}", marca=f"Marca {i:02d}") for i in range(n)]

    def test_muchas_en_caja_con_barra(self):
        h = b.filtro_marca(self.marcas(b.OPCIONES_A_LA_VISTA + 1))
        self.assertIn('<ul class="opciones opciones-marcas opciones-largas">', h)
        self.assertIn("data-marca-buscar", h)  # el buscador de marcas se queda
        for viejo in ("Ver ", "marca-extra", "data-marca-mas", "data-vistas"):
            self.assertNotIn(viejo, h)

    def test_pocas_sin_caja(self):
        h = b.filtro_marca(self.marcas(b.OPCIONES_A_LA_VISTA))
        self.assertIn('<ul class="opciones opciones-marcas">', h)
        self.assertNotIn("data-marca-buscar", h)

    def test_sigue_a_la_categoria(self):
        self.assertIn(' data-sigue="ap"', b.filtro_marca(self.marcas(3), sigue=True))
        self.assertNotIn("data-sigue", b.filtro_marca(self.marcas(3)))
        self.assertEqual(b.filtro_marca(self.marcas(1)), "")  # con una sola marca no hay nada que elegir

    def test_sin_ver_mas_en_el_navegador(self):
        js = (b.PLANTILLA / "app.js").read_text(encoding="utf-8")
        css = (b.PLANTILLA / "styles.css").read_text(encoding="utf-8")
        for viejo in ("plegarMarcas", "data-marca-mas", "data-vistas", "MARCAS_VISTAS"):
            self.assertFalse(viejo in js, f"app.js aún tiene {viejo}")
        for viejo in ("marca-extra", ".marca-mas"):
            self.assertFalse(viejo in css, f"styles.css aún tiene {viejo}")
        self.assertFalse(hasattr(b, "MARCAS_VISTAS"))

    def test_foco_entero_en_la_caja(self):  # 2.ª revisión del 5/12: el cuadro azul del foco salía cortado
        css = (b.PLANTILLA / "styles.css").read_text(encoding="utf-8")
        movil = re.search(r"\.opciones-largas \{ max-height: none;[^}]*\}", css)
        self.assertTrue(movil and "overflow: visible" in movil.group(0), "en el móvil la lista entera aún recorta el foco")
        self.assertTrue(re.search(r"\.opciones-largas input \{[^}]*scroll-margin-block: 6px", css),
                        "en el ordenador, la marca que asoma se enfoca con el cuadro cortado")

    def test_la_caja_vuelve_arriba_si_cambian_las_marcas(self):  # 2.ª revisión del 5/12
        js = (b.PLANTILLA / "app.js").read_text(encoding="utf-8")
        i = js.index("function aplicar() {")
        self.assertTrue("listaM.scrollTop = 0" in js[i:js.index("\n    }\n", i)],
                        "al elegir un apartado u otro filtro, la caja de marcas no vuelve arriba")
        j = js.index("if (buscaFiltro) buscaFiltro.addEventListener")
        self.assertTrue("listaM.scrollTop = 0" in js[j:js.index("\n    });", j)],
                        "el buscador de filtros no vuelve arriba la caja de marcas")


class Paginas(unittest.TestCase):
    """El panel nuevo en las páginas generadas (una sola generación para todas)."""

    @classmethod
    def setUpClass(cls):
        # Con temporada siempre y sin precios (revisiones del 5/12): sin temporada y sin rebajas, Rebajas es una página
        # vacía sin filtros; con los precios encendidos, lo que sale en Rebajas depende de las rebajas de ese día. En los
        # dos casos, las pruebas de esa página fallarían sin que nada estuviera roto.
        cls.tmp, cls.salida, _ = tp.generar(temporada=True, precios=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def pagina(self, nombre):
        return (self.salida / nombre).read_text(encoding="utf-8")

    def test_moviles_sin_modelo(self):
        h = self.pagina("categoria-telefonia.html")
        self.assertNotIn('data-f="modelo"', h)
        self.assertNotIn("data-depende", h)
        self.assertIn('data-f="marca"', h)
        self.assertIn('data-f="t:sistema"', h)

    def test_atajos_moviles(self):
        h = self.pagina("categoria-telefonia.html")
        self.assertRegex(h, r"data-atajo='[^']*Android[^']*'[^>]*>\s*Android")
        self.assertRegex(h, r"data-atajo='[^']*iOS \(iPhone\)[^']*'[^>]*>\s*iPhone")
        self.assertNotRegex(self.pagina("categoria-gaming.html"), r"data-atajo='\{\"")

    def test_arbol_gaming(self):
        h = self.pagina("categoria-gaming.html")
        self.assertIn("data-arbol", h)
        self.assertIn('data-f="ap" value="mandos"', h)
        # 5/12/2026: ratones y teclados gaming viven en Accesorios de informática, con su padre en el árbol
        acc = self.pagina("categoria-accesorios-informatica.html")
        self.assertRegex(acc, r'data-hijos="[^"]*ratones-gaming[^"]*teclados-gaming[^"]*"')

    def test_marca_sigue(self):
        h = self.pagina("categoria-gaming.html")
        etiqueta = re.search(r"<[^>]*data-marcas[^>]*>", h).group(0)
        self.assertIn('data-sigue="ap"', etiqueta)
        self.assertNotIn("hidden", etiqueta)

    def test_seccion_con_campos(self):
        self.assertRegex(self.pagina("categoria-gaming.html"), r'data-aps="[^"]*\bmandos\b[^"]*"')

    def test_todos_con_buscador(self):
        paginas = [f for f in self.salida.glob("*.html")
                   if f.name.startswith(("apartado-", "categoria-")) and "data-listado" in f.read_text(encoding="utf-8")]
        self.assertGreater(len(paginas), 10)
        for f in paginas:
            h = f.read_text(encoding="utf-8")
            for marca in ("data-buscar-filtro", "data-buscar-lista", "data-f-nota", "data-barra-movil"):
                self.assertIn(marca, h, f"{f.name} sin {marca}")

    def test_seccion_grupos_de_un_apartado(self):  # con un solo apartado marcado, sus mismos filtros que en su página
        sec = self.pagina("categoria-gaming.html")
        ap = self.pagina("apartado-mandos.html")
        en_ap = set(re.findall(r'<details class="grupo-filtro" data-grupo-filtro data-nombre="([^"]+)">', ap)) - {"Notas por criterio"}
        en_sec = set(re.findall(r'data-nombre="([^"]+)" data-aps="mandos" data-solo', sec))
        self.assertTrue(en_ap)
        self.assertEqual(en_sec, en_ap)

    def test_comun_con_nombre_comun(self):  # Televisión: «Sistema» de Cine y Teles juntos, no «Sistema y apps» (el de Cine)
        h = self.pagina("categoria-television.html")
        comunes = re.findall(r'data-nombre="([^"]+)" data-aps="[^"]*\btelevisores\b[^"]*" hidden', h)
        self.assertIn("Sistema", comunes)
        self.assertNotIn("Sistema y apps", comunes)

    def test_hueco_de_la_barra(self):  # el hueco para la barra del móvil, solo donde hay barra
        self.assertIn('class="envoltura-ancha listado con-barra"', self.pagina("categoria-telefonia.html"))
        h = self.pagina("ofertas.html")
        self.assertIn("data-listado", h)
        self.assertNotIn("con-barra", h)

    def test_robots_con_sus_datos(self):  # antes, los de domótica («Necesita centralita»…)
        h = self.pagina("producto-roborock-saros-10r.html")
        self.assertIn(">Vaciado automático<", h)
        self.assertNotIn("Necesita centralita", h)

    def test_barras_con_sus_datos(self):  # antes, los de las teles (resolución, brillo, HDR)
        h = self.pagina("producto-samsung-hw-b450f.html")
        self.assertIn(">Canales<", h)
        self.assertNotIn(">Brillo<", h)

    def test_comparador_con_datos_del_apartado(self):
        db = (self.salida / "assets" / "db.js").read_text(encoding="utf-8")
        self.assertIn('"vaciado_auto"', db)
        self.assertIn('"hdmi_earc"', db)

    def test_sin_barras_dobles(self):
        for f in self.salida.glob("*.html"):
            self.assertNotIn("data-doble=", f.read_text(encoding="utf-8"), f.name)

    def test_rebajas_con_la_misma_receta(self):  # mejora 2 (5/12/2026): mismo marco y mismo «Ordenar por»
        h = (self.salida / "ofertas.html").read_text(encoding="utf-8")
        self.assertNotIn("Borrar todo", h)
        self.assertEqual(h.count(">Limpiar todo</button>"), 2)
        self.assertIn("data-filtros-puestos", h)
        self.assertIn("<option disabled>Más deseados (aún no disponible)</option>", h)

    def test_marcas_en_caja_con_barra(self):  # 5/12/2026: sin «Ver N más» en ninguna página
        gaming = self.pagina("categoria-gaming.html")
        self.assertIn('<ul class="opciones opciones-marcas opciones-largas">', gaming)
        rebajas = self.pagina("ofertas.html")
        self.assertIn("opciones-largas", rebajas)  # la de Rebajas ya era así
        for f in self.salida.glob("*.html"):
            h = f.read_text(encoding="utf-8")
            self.assertNotIn("data-marca-mas", h, f.name)
            self.assertNotIn("marca-extra", h, f.name)


class Script(unittest.TestCase):
    def test_sin_acentos_con_escapes(self):  # si el navegador leyera mal el archivo, un rango con letras raras rompería todo app.js
        js = (b.PLANTILLA / "app.js").read_text(encoding="utf-8")
        raras = [hex(ord(ch)) for ch in js if 0x300 <= ord(ch) <= 0x36F]
        self.assertEqual(raras, [])


if __name__ == "__main__":
    unittest.main()

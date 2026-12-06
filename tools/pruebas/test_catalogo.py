"""Pruebas del catálogo (mejora 3 de la revisión de organización, 5/12/2026): las reglas de los productos,
escritas una sola vez para el generador (build_site.py), el importador de lotes (anadir_lote.py) y el panel.
Rápidas: no generan la web. Se lanzan desde la raíz con: python -I -m unittest discover -s 01-web/tools/pruebas
"""
import datetime as dt
import inspect
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import anadir_lote  # noqa: E402
import build_site as b  # noqa: E402
import catalogo  # noqa: E402

ESQUEMA = json.loads((TOOLS.parent / "datos" / "esquema.json").read_text(encoding="utf-8"))
CATS = {c["id"]: c for c in ESQUEMA["categorias"]}


def propios(cat_id, ap_id):
    """Datos técnicos que tiene el apartado y no su categoría (p. ej. la succión de los robots)."""
    cat = CATS[cat_id]
    ap = next(s for s in cat["subcategorias"] if s["id"] == ap_id)
    generales = {c["id"] for g in cat["grupos"] for c in g["campos"]}
    return [c for g in ap.get("grupos", []) for c in g["campos"] if c["id"] not in generales]


def ejemplo(cat_id, ap_id):
    specs = {c["id"]: (1 if c.get("tipo") == "numero" else "Sí") for c in propios(cat_id, ap_id)}
    return {"id": "prueba-x", "categoria": cat_id, "subcategoria": ap_id, "nombre": "Prueba X", "marca": "M", "specs": specs}


class Importador(unittest.TestCase):
    """El fallo que encontró la revisión: el importador miraba solo los datos generales de la categoría."""

    def errores_de_datos(self, p):
        err, _ = anadir_lote.revisar(p, CATS, "prueba-21", set(), {})
        return [x for x in err if x.startswith("dato técnico")]

    def test_robot_con_sus_datos_propios(self):
        p = ejemplo("hogar", "robots")
        self.assertGreaterEqual(len(p["specs"]), 6)
        self.assertEqual(self.errores_de_datos(p), [])

    def test_barra_con_sus_datos_propios(self):
        p = ejemplo("cine", "barras")
        self.assertGreaterEqual(len(p["specs"]), 5)
        self.assertEqual(self.errores_de_datos(p), [])

    def test_sigue_avisando_de_lo_que_no_existe(self):
        p = ejemplo("hogar", "robots")
        p["specs"]["dato_inventado"] = 1
        self.assertEqual(len(self.errores_de_datos(p)), 1)

    def test_enlace_de_amazon(self):
        p = ejemplo("hogar", "robots")
        p["asin"] = "B000000001"
        anadir_lote.revisar(p, CATS, "prueba-21", set(), {})
        self.assertEqual(p["affiliate_url"], catalogo.enlace_amazon("B000000001", "prueba-21"))
        self.assertEqual(p["affiliate_url"], "https://www.amazon.es/dp/B000000001?tag=prueba-21")


class Reglas(unittest.TestCase):
    def test_campos_del_apartado(self):
        p = ejemplo("hogar", "robots")
        self.assertTrue(set(p["specs"]) <= set(catalogo.campos_de(CATS["hogar"], p)))

    def test_rebaja(self):
        p = {"precio": 80, "precio_antes": 100, "precio_fecha": "2026-12-01"}
        self.assertEqual(catalogo.fin_rebaja(p), (dt.date(2026, 12, 8), True))
        self.assertTrue(catalogo.en_oferta(p, dt.date(2026, 12, 8)))
        self.assertFalse(catalogo.en_oferta(p, dt.date(2026, 12, 9)))
        self.assertEqual(catalogo.fin_rebaja({**p, "oferta_hasta": "2026-12-20"}), (dt.date(2026, 12, 20), False))
        for malo in ({"precio": 80}, {**p, "precio_fecha": "mal"}, {**p, "precio_antes": 80}):
            self.assertEqual(catalogo.fin_rebaja(malo), (None, False), malo)

    def test_orden_de_las_fotos(self):
        with tempfile.TemporaryDirectory() as t:
            base = Path(t)
            for n in ("x-10.jpg", "x-2.jpg", "x-1.webp", "x-3.txt", "otro-1.jpg", "x-y-1.jpg"):
                (base / n).write_text("f")
            (base / "x").mkdir()
            for n in ("b.png", "a.jpg", "nota.txt"):
                (base / "x" / n).write_text("f")
            fotos = [f.relative_to(base).as_posix() for f in catalogo.fotos(base, "x")]
        # «x-y-1.jpg» es de otro producto (id «x-y»), aunque su nombre empiece por «x-».
        self.assertEqual(fotos, ["x-1.webp", "x-2.jpg", "x-10.jpg", "x/a.jpg", "x/b.png"])

    def test_seccion_de_cada_apartado(self):
        mapa = catalogo.seccion_por_apartado(ESQUEMA)
        for c in CATS.values():
            for a in catalogo.apartados_de(c):
                self.assertIn(a["id"], mapa, a["id"])
        sin_apartados = {"id": "d", "nombre": "D", "corto": "D"}
        self.assertEqual(catalogo.subcat_de({"categoria": "d"}, sin_apartados)["id"], "d")

    def test_el_generador_usa_el_catalogo(self):
        # Las mismas funciones, no copias iguales (revisión del 5/12: comparar resultados no lo comprobaba).
        for nombre in ("apartados_de", "subcat_de", "grupos_de", "campos_de"):
            self.assertIs(getattr(b, nombre), getattr(catalogo, nombre), nombre)
        # Un número igual siempre es «el mismo» para assertIs: del plazo de las rebajas se mira el código.
        self.assertIn("DIAS_OFERTA = catalogo.DIAS_OFERTA", inspect.getsource(b))
        with mock.patch.object(catalogo, "en_oferta", return_value="del catálogo") as regla:
            self.assertEqual(b.en_oferta({"id": "x"}), "del catálogo")
        regla.assert_called_once_with({"id": "x"}, b.HOY)

    def test_las_fotos_salen_del_catalogo(self):
        antes = len(b.AVISOS)
        with tempfile.TemporaryDirectory() as t, \
                mock.patch.object(catalogo, "fotos", wraps=catalogo.fotos) as regla, \
                mock.patch.object(b, "FOTOS", Path(t) / "fotos"), mock.patch.object(b, "SALIDA", Path(t) / "sitio"):
            (Path(t) / "fotos").mkdir()
            b.procesar_fotos({"id": "x", "nombre": "X", "categoria": "hogar"}, CATS["hogar"])
            regla.assert_called_once_with(Path(t) / "fotos", "x")
        del b.AVISOS[antes:]  # «x: sin fotos»

    def test_seccion_igual_en_la_web_y_en_el_panel(self):  # revisión del 5/12: el panel tenía otro plan B
        mapa = catalogo.seccion_por_apartado(ESQUEMA)
        b.preparar_secciones(ESQUEMA, CATS)
        for p in json.loads((TOOLS.parent / "datos" / "productos.json").read_text(encoding="utf-8")):
            c = CATS[p["categoria"]]
            web = b.seccion_de({**p, "_ap": b.ap_de(p, c)})  # el «_ap» que le pone main()
            self.assertIs(catalogo.seccion_de(p, c, mapa), web, p["id"])
        # Un apartado que ya no existe (borrado o renombrado en esquema.json) o que es de otra categoría (mal escrito),
        # en todas las categorías: los dos, la sección del primer apartado de su categoría. En «camaras», la web lo
        # mandaba a Hogar, que tiene un apartado con ese mismo id (2.ª revisión del 5/12).
        for cid, c in CATS.items():
            ajeno = next(a["id"] for c2 in CATS.values() if c2 is not c for a in catalogo.apartados_de(c2))
            for sub in ("ya-no-existe", ajeno):
                p = {"id": "x", "categoria": cid, "subcategoria": sub}
                panel = catalogo.seccion_de(p, c, mapa)
                self.assertIs(b.seccion_de({**p, "_ap": b.ap_de(p, c)}), panel, (cid, sub))
                self.assertIs(b.seccion_de(p), panel, (cid, sub))  # también antes de tener «_ap»

    def test_producto_sin_apartado_sale_en_otros(self):  # 2.ª revisión del 5/12: antes no salía en ningún listado
        b.preparar_secciones(ESQUEMA, CATS)
        for cid, c in CATS.items():
            if not c.get("subcategorias"):
                continue  # sin apartados, la categoría entera es su apartado: no hay sueltos
            p = {"id": "x", "categoria": cid, "subcategoria": "ya-no-existe"}
            p["_ap"] = b.ap_de(p, c)
            grupos = b.apartados_con_productos(b.seccion_de(p), [p], CATS)
            self.assertEqual([(a["id"], s) for a, _c, s in grupos], [(p["_ap"], [p])], cid)  # en «Otros de …»

    def test_contradicciones_mira_el_apartado(self):
        # Un contra que dice «sin <dato del apartado>» con ese dato sin confirmar: el generador avisa.
        c = propios("hogar", "robots")[0]
        p = {**ejemplo("hogar", "robots"), "specs": {}, "contras": [f"Sin {c['etiqueta'].split()[0].lower()}"]}
        antes = len(b.AVISOS)
        b.revisar_contradicciones(p, CATS["hogar"])
        nuevos = b.AVISOS[antes:]
        del b.AVISOS[antes:]
        self.assertTrue(any(c["etiqueta"] in a for a in nuevos), nuevos)


if __name__ == "__main__":
    unittest.main()

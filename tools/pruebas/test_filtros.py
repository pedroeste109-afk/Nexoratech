"""Pruebas de los filtros nuevos (diseño en 03-guia/diseno-filtros-2026-12-04.md).
Se lanzan desde la raíz con: python -I -m unittest discover -s 01-web/tools/pruebas
Generan la web en una carpeta temporal: nunca tocan 01-web/sitio.
"""
import re
import sys
import unittest
from pathlib import Path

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
                         ["Hasta 6,3″", "De 6,3 a 6,7″", "Más de 6,7″"])

    def test_num_es(self):
        self.assertEqual((b.num_es(6.3), b.num_es(5000), b.num_es(12)), ("6,3", "5.000", "12"))

    def test_agrupar(self):
        self.assertEqual(b.agrupar_opcion("sistema", "Android 16 (One UI 8.5)"), "Android")
        self.assertEqual(b.agrupar_opcion("sistema", "iOS 26"), "iOS (iPhone)")
        self.assertEqual(b.agrupar_opcion("procesador", "Snapdragon 6s Gen 3"), "Snapdragon")

    def test_ram_por_valor(self):  # móviles: 8, 12 y 16 GB → casillas por valor
        f = b.filtro_campo({"id": "ram_gb", "etiqueta": "Memoria RAM", "tipo": "numero", "unidad": "GB"}, visibles("moviles"))
        self.assertEqual(f["clave"], "v:ram_gb")
        self.assertEqual({o for o, _ in f["opciones"]}, {"8 GB", "12 GB", "16 GB"})

    def test_bateria_por_tramos(self):  # muchos valores distintos → tramos
        f = b.filtro_campo({"id": "bateria_mah", "etiqueta": "Batería", "tipo": "numero", "unidad": "mAh"}, visibles("moviles"))
        self.assertEqual(f["clave"], "r:bateria_mah")
        self.assertIn(len(f["opciones"]), (3, 4))


class Paginas(unittest.TestCase):
    """El panel nuevo en las páginas generadas (una sola generación para todas)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.salida, _ = tp.generar()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def pagina(self, nombre):
        return (self.salida / nombre).read_text(encoding="utf-8")

    def test_moviles_sin_modelo(self):
        h = self.pagina("categoria-moviles.html")
        self.assertNotIn('data-f="modelo"', h)
        self.assertNotIn("data-depende", h)
        self.assertIn('data-f="marca"', h)
        self.assertIn('data-f="t:sistema"', h)

    def test_atajos_moviles(self):
        h = self.pagina("categoria-moviles.html")
        self.assertRegex(h, r"data-atajo='[^']*Android[^']*'[^>]*>\s*Android")
        self.assertRegex(h, r"data-atajo='[^']*iOS \(iPhone\)[^']*'[^>]*>\s*iPhone")
        self.assertNotRegex(self.pagina("categoria-gaming.html"), r"data-atajo='\{\"")

    def test_arbol_gaming(self):
        h = self.pagina("categoria-gaming.html")
        self.assertIn("data-arbol", h)
        self.assertIn('data-f="ap" value="mandos"', h)
        self.assertRegex(h, r'data-hijos="[^"]*ratones-gaming[^"]*teclados-gaming[^"]*"')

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

    def test_sin_barras_dobles(self):
        for f in self.salida.glob("*.html"):
            self.assertNotIn("data-doble=", f.read_text(encoding="utf-8"), f.name)


if __name__ == "__main__":
    unittest.main()

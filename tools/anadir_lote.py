"""Revisa un lote de productos nuevos (archivos JSON) y, con --guardar, los añade a datos/productos.json.

Uso (desde la carpeta 01-web):
    python tools/anadir_lote.py ../03-guia/seleccion-productos/lote-2026-12-04/*.json
    python tools/anadir_lote.py --guardar ../03-guia/seleccion-productos/lote-2026-12-04/*.json

Los productos entran ocultos y marcados como «nuevo»: el propietario los confirma en el panel
(enlace de Amazon + precio de hoy) y entonces salen en la web. Un producto con errores no se añade.
"""
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # con «python -I» no se mira la carpeta del script
import catalogo  # noqa: E402  (las mismas reglas que build_site.py y el panel)

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
OBLIGATORIOS = ("id", "categoria", "subcategoria", "nombre", "marca", "resumen", "specs", "puntuaciones_editor",
                "ideal_para", "no_ideal_para", "cuerpo_editorial", "pros", "contras", "fuentes", "para_que", "alt")


def norm(t):
    return re.sub(r"[^a-z0-9]+", " ", str(t or "").lower()).strip()


def revisar(p, cats, tag, ids_usados, nombres_usados):
    """Devuelve (errores, avisos) del producto; corrige solo lo que no es opinable (oculto, nuevo, precio)."""
    err, avi = [], []
    for k in OBLIGATORIOS:
        if not p.get(k):
            err.append(f"falta «{k}»")
    pid = p.get("id") or ""
    if not catalogo.id_valido(pid):
        err.append("id con caracteres no válidos")
        pid = repr(pid)
    if pid in ids_usados:
        err.append("id repetido")
    clave = norm(f'{p.get("nombre")} {p.get("variante")}')
    if clave in nombres_usados:
        err.append(f"ya existe un producto con el mismo nombre y variante ({nombres_usados[clave]})")
    cat = cats.get(p.get("categoria"))
    if not cat:
        err.append(f"categoría desconocida: {p.get('categoria')}")
        return err, avi
    if p.get("subcategoria") not in {s["id"] for s in cat.get("subcategorias", [])}:
        err.append(f"apartado desconocido: {p.get('subcategoria')}")
    campos = catalogo.campos_de(cat, p)  # los de su apartado, si tiene propios (Robots, Barras…)
    for k, v in (p.get("specs") or {}).items():
        c = campos.get(k)
        if not c:
            err.append(f"dato técnico «{k}» no está en la categoría (va en specs_extra)")
        elif c.get("tipo") == "numero" and v is not None and not (isinstance(v, (int, float)) and not isinstance(v, bool)):
            err.append(f"«{k}» tiene que ser un número: {v!r}")
        elif c.get("tipo") != "numero" and v not in (None, False) and not isinstance(v, str):
            err.append(f"«{k}» tiene que ser texto: {v!r}")
    vacios = [k for k in campos if (p.get("specs") or {}).get(k) is None]
    if len(vacios) > len(campos) / 2:
        avi.append(f"más de la mitad de los datos sin confirmar: {', '.join(vacios)}")
    editor = {e["id"] for e in cat["ejes"] if e["tipo"] == "editor"}
    for k, v in (p.get("puntuaciones_editor") or {}).items():
        if k not in editor:
            err.append(f"nota de un criterio que no existe: {k}")
        elif v is not None and not (isinstance(v, int) and 1 <= v <= 10):
            err.append(f"nota «{k}» fuera de 1-10: {v!r}")
    for k in editor - set(p.get("puntuaciones_editor") or {}) - set(p.get("no_aplica") or []) - {"calidad_precio"}:
        avi.append(f"sin nota en «{k}»")
    asin = p.get("asin")
    if asin:
        if not catalogo.asin_valido(asin):
            err.append(f"ASIN no válido: {asin!r}")
        else:
            p["affiliate_url"] = catalogo.enlace_amazon(asin, tag)
    else:
        p["asin"], p["affiliate_url"] = None, None
    for v in p.get("versiones") or []:  # sus enlaces se hacen cambiando el ASIN del producto por el de la versión
        if not (isinstance(v, dict) and catalogo.asin_valido(v.get("asin")) and v.get("nombre")):
            err.append(f"versión no válida (necesita nombre y un ASIN de 10 letras o números): {v!r}")
    if p.get("video_url") and not catalogo.es_https(p["video_url"]):
        err.append(f"video_url no válido (tiene que empezar por https://): {p['video_url']!r}")
    bloques = p.get("cuerpo_editorial") or []
    if not (4 <= len(bloques) <= 8) or not all(isinstance(b, dict) and b.get("titulo") and b.get("texto") for b in bloques):
        err.append("la descripción tiene que ser de 4 a 8 apartados con título y texto")
    quitados = [b.pop("emoji") for b in bloques if isinstance(b, dict) and "emoji" in b]  # sin emojis desde el 7/12/2026
    if any(quitados):
        avi.append("quitados los emojis de la descripción (ya no se usan)")
    for k in ("pros", "contras"):
        if not (2 <= len(p.get(k) or []) <= 5):
            avi.append(f"«{k}»: mejor 3 o 4")
    for f in p.get("fuentes") or []:
        url = (f or {}).get("url", "") if isinstance(f, dict) else ""
        if not catalogo.es_https(url) or "amazon." in url:
            err.append(f"fuente no válida: {url}")
    ref = p.get("precio_referencia")
    if ref is not None and not (isinstance(ref, dict) and isinstance(ref.get("eur"), (int, float)) and ref["eur"] > 0
                                and str(ref.get("url", "")).startswith("https://") and "amazon." not in ref.get("url", "")):
        err.append("precio_referencia no válido (necesita eur y la url de la tienda oficial)")
    # No opinable: entra oculto, sin precio y pendiente de confirmar en el panel.
    p.update({"precio": None, "precio_fecha": None, "oculto": True, "nuevo": True, "destacado": False})
    p.setdefault("alta", dt.date.today().isoformat())
    return err, avi


def main(args):
    sys.stdout.reconfigure(encoding="utf-8")
    guardar = "--guardar" in args
    archivos = [Path(a) for a in args if a != "--guardar"]
    if not archivos:
        sys.exit(__doc__)
    esquema = json.loads((DATOS / "esquema.json").read_text(encoding="utf-8"))
    productos = json.loads((DATOS / "productos.json").read_text(encoding="utf-8"))
    cats = {c["id"]: c for c in esquema["categorias"]}
    tag = esquema["sitio"]["etiqueta_afiliado"]
    ids = {p["id"] for p in productos}
    nombres = {norm(f'{p.get("nombre")} {p.get("variante")}'): p["id"] for p in productos}
    buenos, malos = [], 0
    for a in archivos:
        lote = json.loads(a.read_text(encoding="utf-8"))
        print(f"\n== {a.name}: {len(lote)} productos")
        for p in lote:
            err, avi = revisar(p, cats, tag, ids, nombres)
            marca = "ERROR" if err else ("aviso" if avi else "ok")
            if err or avi:
                print(f"  [{marca}] {p.get('id')}: " + "; ".join(err + avi))
            if err:
                malos += 1
                continue
            ids.add(p["id"])
            nombres[norm(f'{p.get("nombre")} {p.get("variante")}')] = p["id"]
            buenos.append(p)
    sin_asin = sum(1 for p in buenos if not p.get("asin"))
    print(f"\nListos: {len(buenos)} · con errores (no se añaden): {malos} · sin enlace de Amazon: {sin_asin}")
    if guardar and buenos:
        copia = RAIZ.parent / "04-recuperacion" / f"productos-antes-del-lote-{dt.date.today().isoformat()}.json"
        if not copia.exists():
            shutil.copy2(DATOS / "productos.json", copia)
        texto = json.dumps(productos + buenos, ensure_ascii=False, indent=1)  # mismo formato que el panel
        (DATOS / "productos.json").write_text(texto, encoding="utf-8", newline="\n")
        print(f"Añadidos {len(buenos)} productos (ocultos, «nuevo»). Copia de antes: {copia.name}")


if __name__ == "__main__":
    main(sys.argv[1:])

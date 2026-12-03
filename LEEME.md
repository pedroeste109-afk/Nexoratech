# Nexora Tech · web de comparativas de tecnología

Web de afiliados de Amazon.es hecha a partir de datos: cada producto es una ficha en `datos/productos.json` y las páginas se generan solas.

## Carpetas
- `datos/esquema.json`: categorías, datos técnicos de cada categoría, criterios del gráfico, guías y datos del titular (aviso legal).
- `datos/productos.json`: los productos. Para añadir uno, se añade aquí (no se escribe HTML a mano).
- `fotos/`: tus fotos. Nómbralas con el id del producto: `dji-osmo-pocket-4-1.jpg`, `dji-osmo-pocket-4-2.jpg`… Se convierten solas a WebP.
- `plantilla/`: diseño (estilos, comportamiento, icono).
- `tools/build_site.py`: genera la web en `sitio/`.

## Cómo se actualiza
Pídele a Claude «añade estos productos» con tus enlaces de afiliado. Al guardar los cambios en GitHub, la web se vuelve a publicar sola (GitHub Pages).

Para verla en tu PC: `python tools/build_site.py` y abre `sitio/index.html`.

## Reglas
- Etiqueta de afiliado `minijowi-21` en todos los enlaces.
- Ningún dato inventado: si no está confirmado, se deja vacío y la web muestra «—».
- No se copian fotos, textos ni reseñas de Amazon.
- El aviso de afiliados se queda en todas las páginas.

# Nexora Tech · web de comparativas de tecnología

Web de afiliados de Amazon.es hecha a partir de datos: cada producto es una ficha en `datos/productos.json` y las páginas se generan solas.

## Carpetas
- `datos/esquema.json`: categorías, datos técnicos de cada categoría, criterios del gráfico, guías y datos del titular (aviso legal).
- `datos/productos.json`: los productos. Para añadir uno, se añade aquí (no se escribe HTML a mano).
- `fotos/`: tus fotos. Nómbralas con el id del producto: `dji-osmo-pocket-4-1.jpg`, `dji-osmo-pocket-4-2.jpg`… Se convierten solas a WebP.
- `plantilla/`: diseño (estilos, comportamiento, icono).
- `tools/build_site.py`: genera la web en `sitio/`.

## Apartados y gamas de precio
Una categoría puede dividirse en apartados (ya lo hace Hogar). En `esquema.json`, dentro de la categoría:
`"subcategorias": [{"id": "robots", "nombre": "Robots aspiradores", "intro": "…", "gamas": [250, 500]}]`
y cada producto lleva `"subcategoria": "robots"`.
- `gamas` son los cortes de precio: menos de 250 € = Económico, de 250 a 500 € = Gama media, 500 € o más = Gama alta. La gama sale sola del precio confirmado.
- En la página de la categoría salen los apartados y, dentro de cada uno, la gama alta arriba y los económicos abajo. Sin precio confirmado: «Precio sin confirmar», al final.
- En cada apartado, el económico con mejor nota de calidad-precio (8 o más) lleva la etiqueta «Barato que renta». Solo uno por apartado.

## Cómo se actualiza
Pídele a Claude «añade estos productos» con tus enlaces de afiliado. Al guardar los cambios en GitHub, la web se vuelve a publicar sola (GitHub Pages).

Para verla en tu PC: `python tools/build_site.py` y abre `sitio/index.html`.

## Reglas
- Etiqueta de afiliado `minijowi-21` en todos los enlaces.
- Ningún dato inventado: si no está confirmado, se deja vacío y la web muestra «—».
- No se copian fotos, textos ni reseñas de Amazon.
- El aviso de afiliados se queda en todas las páginas.

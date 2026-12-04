# Nexora Tech · web de comparativas de tecnología

Web de afiliados de Amazon.es hecha a partir de datos: cada producto es una ficha en `datos/productos.json` y las páginas se generan solas.

## Carpetas
- `datos/esquema.json`: categorías, datos técnicos de cada categoría, criterios del gráfico, guías y datos del titular (aviso legal).
- `datos/productos.json`: los productos. Para añadir uno, se añade aquí (no se escribe HTML a mano).
- `fotos/`: tus fotos. Nómbralas con el id del producto: `dji-osmo-pocket-4-1.jpg`, `dji-osmo-pocket-4-2.jpg`… Se convierten solas a WebP.
- `plantilla/`: diseño (estilos, comportamiento, icono).
- `tools/build_site.py`: genera la web en `sitio/`.

## Secciones del menú
El menú tiene 6 secciones (`esquema.json > secciones`): Imagen y vídeo, Audio, Salud y deporte, Hogar, Ocio y TV, y Estudio y oficina. Cada sección junta una o varias categorías (por ejemplo, Imagen y vídeo = `camaras` + `drones` + `creadores`). Las categorías siguen existiendo por dentro, con sus datos técnicos y criterios propios. El comparador tiene dos filas de botones: secciones y, debajo, sus apartados; solo compara productos del mismo apartado (enlaces: `comparador.html#sec=hogar`, `#ap=robots`, `#c=id1,id2`; los antiguos `#cat=` siguen funcionando). Por eso el `id` de cada apartado no se puede repetir en toda la web. La página de una sección es `categoria-<id de la sección>.html`. Las direcciones antiguas (`categoria-relojes.html`, `categoria-camaras.html`…) llevan solas a la sección nueva.

## Apartados y gamas de precio
Cada categoría se divide en apartados. En `esquema.json`, dentro de la categoría:
`"subcategorias": [{"id": "robots", "nombre": "Robots aspiradores", "intro": "…", "gamas": [250, 500]}]`
y cada producto lleva `"subcategoria": "robots"`.
- `gamas` son los cortes de precio: menos de 250 € = Económico, de 250 a 500 € = Gama media, 500 € o más = Gama alta. La gama sale sola del precio confirmado.
- En la página de la categoría salen los apartados y, dentro de cada uno, la gama alta arriba y los económicos abajo. Sin precio confirmado: «Precio sin confirmar», al final.
- En cada apartado, el económico con mejor nota de calidad-precio (8 o más) lleva la etiqueta «Barato que renta». Solo uno por apartado.

## Rebajas
- Cada producto puede llevar `"precio_antes"`: el precio anterior que enseña Amazon (en España, para anunciar una rebaja, el más bajo de los últimos 30 días). Se pone desde el panel (casilla «Antes»).
- Sale tachado con «−X %» solo si es mayor que el precio de hoy **y** el precio se revisó hace 7 días o menos (`DIAS_OFERTA` en `tools/build_site.py`). Si no, no sale, y al generar avisa de las rebajas caducadas.
- `ofertas.html` las ordena de más a menos descuento.

## Temporada (Navidad)
- `esquema.json > sitio > temporada` (estilo, nombre, titulo, menu, desde, hasta). Entre `desde` y `hasta` la web sale con franja roja, guirnalda y nieve en la portada, «Ideas de regalo por precio» y la página `ofertas.html` convertida en «Rebajas de Navidad» (rebajados + regalos de menos de 30 €, 30-50, 50-100 y 100-200 €: los mejor valorados, uno por apartado).
- Pasado `hasta`, `app.js` lo quita solo aunque no se vuelva a publicar. Para otra campaña: cambia textos y fechas. Para quitarla ya: borra el bloque y publica.

## Cómo se actualiza
Pídele a Claude «añade estos productos» con tus enlaces de afiliado. Al guardar los cambios en GitHub, la web se vuelve a publicar sola (GitHub Pages).

Para verla en tu PC: `python tools/build_site.py` y abre `sitio/index.html`.

## Reglas
- Etiqueta de afiliado `minijowi-21` en todos los enlaces.
- Ningún dato inventado: si no está confirmado, se deja vacío y la web muestra «—».
- No se copian fotos, textos ni reseñas de Amazon.
- El aviso de afiliados se queda en todas las páginas.

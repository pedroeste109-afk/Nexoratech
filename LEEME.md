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
- Cada apartado tiene su página (`apartado-<id>.html`): franja gris con título y texto, filtros a la izquierda (abiertos en ordenador), tarjetas compactas en el centro y, a la derecha, «Rebajas ahora» o «Mejor calidad-precio». Filtros, en este orden: ordenar (mejor nota, precio ↑, precio ↓, más nuevo), precio (dos tiradores y dos cajas), apartado (enlaces a los otros apartados de la sección), marca, una barra de mínimo y máximo por cada dato con número, casillas con icono para datos de sí/no o de tipo (en grupos por tema que se abren y cierran) y nota mínima por criterio. Todo sale solo de `productos.json` (`panel_filtros()` y `filtros_de()`).
- Regla «sin dato»: la casilla «Incluir los que no tienen el dato» viene marcada; un producto sin un dato no se esconde por filtrar ese dato.
- Ya no hay filtro de gama ni la fila de botones de apartados encima del listado (lo pidió el propietario): el apartado se elige en el filtro.
- «Más nuevo» usa la fecha `alta` (cuándo entró en la web) y se llama «Más nuevo en la web». Si se añade a los productos `"lanzamiento": "AAAA-MM-DD"`, ordena por esa fecha y se llama «Más nuevo».
- Arriba del listado, etiquetas con los filtros puestos (cada una con ✕) y «Borrar todo»; abajo, franja fija «N filtros · N productos» con «Copiar enlace». Cada opción dice cuántos productos tiene y las vacías salen apagadas.
- La página de la sección enseña todos sus productos en un solo listado con filtros comunes (ordenar, precio, apartado, marca); los filtros técnicos y de nota están en cada apartado.
- Página de rebajas (`ofertas.html`, en Navidad «Rebajas de Navidad»): mismo marco que un apartado, con filtros ordenar (mayor descuento, mejor nota, precio), sección, apartado y marca, con su cuenta, y las mismas tarjetas. Solo salen rebajas de verdad (`en_oferta()`: `precio_antes` mayor que el precio y precio revisado hace 7 días o menos). Si hoy no hay ninguna, un mensaje amable y, en el mismo marco, las «Ideas de regalo». Sin filtros de «menos de X €». «Apartado» y «Marca» están cerrados hasta elegir una sección, y entonces solo enseñan lo de esa sección; si además eliges apartado, «Marca» solo enseña las marcas de ese apartado (atributo `data-depende="sec"` / `"sec,ap"`, función `dependientes()` de `app.js`). En la página de cada sección pasa lo mismo: «Marca» se abre al elegir apartado (`data-depende="ap"`). La hace `pag_ofertas()` / `listado_rebajas()`.
- Ficha: menú de partes fijo arriba (Resumen, temas, Análisis, Comparar), Resumen con la nota, gráfico y 8 datos clave, columna fija «Precio en Amazon» (solo Amazon.es) y la parte «Comparar», con buscador para añadir hasta 3 del mismo apartado.
- Tarjetas: foto (o dibujo «foto pendiente»), nombre, nota, 3-4 datos clave con iconos propios, precio, «Comparar» y «Ver en Amazon». Los datos clave de cada apartado están en `DATOS_CLAVE` de `tools/build_site.py`; se pueden cambiar en `esquema.json` con `"datos_clave": ["campo1", …]` en la categoría o en el apartado.
- Ficha técnica: datos agrupados por temas (`TEMAS` y `CAMPOS_INFO` en `tools/build_site.py`), cada uno con su icono; debajo de cada palabra técnica, su explicación del `glosario`. Los iconos son SVG propios (`ICONOS`).
- Los filtros se guardan en la dirección de la página (`apartado-relojes.html#marca=Amazfit&hasta=200`). El botón «Copiar enlace de esta búsqueda» la copia para compartirla; al volver atrás desde una ficha, los filtros siguen puestos.
- Barra del comparador: al pulsar «Comparar» aparece abajo una barra fija con los elegidos de ese apartado (quitar uno, «Vaciar», plegarla y «Comparar N»). En el móvil no sale en la ficha, porque ahí ya está la barra del precio; queda el botón «Comparador» de arriba.
- Alternativas en la ficha: hasta 3 del mismo apartado, cada una con su motivo sacado de datos confirmados («Mejor nota», «Más barata», «Precio parecido») y un enlace «Comparar con este cara a cara». Las elige `alternativas()` en `tools/build_site.py`.
- «Vistos hace poco»: las últimas 8 fichas abiertas salen al final de la portada, las secciones, los apartados y las fichas. Se guardan solo en el navegador de cada visitante (nada se envía) y se pueden borrar con «Borrar la lista».
- En cada apartado, el económico con mejor nota de calidad-precio (8 o más) lleva la etiqueta «Barato que renta». Solo uno por apartado.

## Rebajas
- Cada producto puede llevar `"precio_antes"`: el precio anterior que enseña Amazon (en España, para anunciar una rebaja, el más bajo de los últimos 30 días). Se pone desde el panel (casilla «Antes»).
- Sale tachado con «−X %» solo si es mayor que el precio de hoy **y** el precio se revisó hace 7 días o menos (`DIAS_OFERTA` en `tools/build_site.py`). Si no, no sale, y al generar avisa de las rebajas caducadas.
- Fecha de fin (opcional, 4/12/2026): `"oferta_hasta": "AAAA-MM-DD"` (casilla «Hasta» del panel). Con ella, la rebaja sale hasta ese día incluido, aunque el precio tenga más de 7 días, y enseña «Oferta hasta el …». Al día siguiente desaparece sola: `app.js` quita el tachado (atributo `data-oferta-hasta`) y GitHub vuelve a generar la web cada noche (`.github/workflows/publicar.yml`, `schedule`, hora de España), así salen también de la página de rebajas y del recuento de la franja. El comparador usa la misma regla (`oferta` y `oferta_hasta` en `db.js`).
- `ofertas.html` las ordena de más a menos descuento.

## Temporada (Navidad)
- Decoración en todas las páginas (4/12/2026): luces de colores que parpadean bajo la franja, nieve que cae (no tapa clics), gorro en el logo, acebo junto al título de secciones y apartados, bolas que se balancean en la portada y abetos sobre el pie. Con «reducir movimiento» activado en el móvil no hay nieve y las luces no parpadean. Todo está en `plantilla/styles.css > Temporada (Navidad)`.
- Textos de amigo en `temporada`: `saludo` (franja), `regalo` (etiqueta «Idea de regalo», para el de mejor nota de cada apartado con precio; lo elige `marcar_regalo()`) y `consejos` (uno bajo el título de cada sección y apartado, siempre el mismo para cada página).
- `esquema.json > sitio > temporada` (estilo, nombre, titulo, menu, desde, hasta). Entre `desde` y `hasta` la web sale con franja roja, «Ideas de regalo por precio» y la página `ofertas.html` convertida en «Rebajas de Navidad» (rebajados + regalos de menos de 30 €, 30-50, 50-100 y 100-200 €: los mejor valorados, uno por apartado).
- Pasado `hasta`, `app.js` lo quita solo aunque no se vuelva a publicar. Para otra campaña: cambia textos y fechas. Para quitarla ya: borra el bloque y publica.

## Cómo se actualiza
Pídele a Claude «añade estos productos» con tus enlaces de afiliado. Al guardar los cambios en GitHub, la web se vuelve a publicar sola (GitHub Pages).

Para verla en tu PC: `python tools/build_site.py` y abre `sitio/index.html`.

## Reglas
- Etiqueta de afiliado `minijowi-21` en todos los enlaces.
- Ningún dato inventado: si no está confirmado, se deja vacío y la web muestra «—».
- No se copian fotos, textos ni reseñas de Amazon.
- El aviso de afiliados se queda en todas las páginas.

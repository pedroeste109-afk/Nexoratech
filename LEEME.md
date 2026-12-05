# Nexora Tech · web de comparativas de tecnología

Web de afiliados de Amazon.es hecha a partir de datos: cada producto es una ficha en `datos/productos.json` y las páginas se generan solas.

## Carpetas
- `datos/esquema.json`: categorías, datos técnicos de cada categoría, criterios del gráfico, guías y datos del titular (aviso legal).
- `datos/productos.json`: los productos. Para añadir uno, se añade aquí (no se escribe HTML a mano).
- `fotos/`: tus fotos. Vale `fotos/<id>-1.jpg`, `-2.jpg`… o una carpeta por producto, `fotos/<id>/01.jpg`, `02.jpg`… (la que usa el panel al subirlas). Se convierten solas a WebP.
- `plantilla/`: diseño (estilos, comportamiento, icono).
- `tools/build_site.py`: genera la web en `sitio/`.

## Categorías del menú (5/12/2026)
`esquema.json > secciones` define 12 categorías, en este orden: Informática, Gaming, Accesorios de informática, Telefonía, Relojes inteligentes y wearables, Televisión, Belleza y salud, Hogar y decoración, Oficina, Sonido, Fotografía y Otras categorías (plan y decisiones del propietario: `03-guia/plan-categorias-2026-12-05.md`). Cada una lista sus **subcategorías** en `apartados`, en el orden en que salen:
- `"moviles"`: un apartado de verdad (una `subcategoria` de una categoría de datos), con sus datos y sus filtros. `{"ap": "moviles", "nombre": "Todos los smartphones"}` cambia solo el nombre que se enseña. Cada apartado de verdad va en una sola categoría del menú; si falta o se repite, la web no se genera (así ningún producto se pierde sin avisar).
- `{"id": "impresoras", "nombre": "Impresoras", "proximamente": true}`: vacía. Sale con «Pronto» en el menú y tiene una página «Próximamente» (sin indexar y fuera del sitemap). Un apartado de verdad sin productos visibles sale igual.
- `{"id": "zona-apple-moviles", "nombre": "Zona Apple", "intro": "…", "zona": ["id1", "id2"]}`: productos elegidos a mano, de cualquier apartado. Los ocultos no salen hasta que se confirman. Para cambiar una zona, se cambia esta lista (de momento, a mano o pidiéndoselo a la IA).
- `{"id": "televisores-por-pulgada", "nombre": "…", "por": {"apartado": "televisores", "dato": "pulgadas"}}`: todos los productos de ese apartado, en bloques por ese dato (`marca` o un dato técnico).
- `{"enlace": "accesorios-gaming"}`: la misma subcategoría, también en esta categoría.
- `{"grupo": "Hogar inteligente"}`: un título dentro de la lista.

Las categorías de datos (`esquema.json > categorias`, con sus datos técnicos y criterios) no cambian, y una misma puede repartirse entre varias del menú (los auriculares van a Sonido y los de gaming, a Gaming). Las 12 tienen página aunque estén vacías (Oficina y Otras, de momento, con «Próximamente»).
- **Menú:** botón «Categorías» con las 12 a la izquierda y las subcategorías de la elegida a la derecha; en el móvil, «Menú» enseña las 12 y, al tocar una, sus subcategorías (`mega_html()` en `tools/build_site.py`; `safe("menu")` en `plantilla/app.js`). Bajo el título de cada categoría y subcategoría salen todas las de esa categoría en pastillas (`subcats_html()`).
- **Páginas:** la de una categoría es `categoria-<id>.html`; la de una subcategoría, `apartado-<id>.html` (`pag_zona()`, `pag_por()`, `pag_proximamente()`). Por eso el `id` de cada subcategoría no se puede repetir en toda la web.
- **Comparador:** dos filas de botones: categorías y, debajo, sus apartados; solo compara productos del mismo apartado (enlaces: `comparador.html#sec=hogar`, `#ap=robots`, `#c=id1,id2`; los antiguos `#cat=` y `#sec=moviles` siguen funcionando).
- **Direcciones antiguas:** llevan solas a la nueva. Las de las secciones de antes, con `antes` (`categoria-moviles.html` → Telefonía, `imagen` → Fotografía, `audio` → Sonido, `salud` → Relojes y wearables, `ocio` → Televisión, `estudio` → Informática), y las de las categorías de datos (`categoria-relojes.html`, `categoria-camaras.html`…).

## Apartados
Cada categoría se divide en apartados. En `esquema.json`, dentro de la categoría:
`"subcategorias": [{"id": "robots", "nombre": "Robots aspiradores", "intro": "…", "gamas": [250, 500]}]`
y cada producto lleva `"subcategoria": "robots"`.
- **Datos propios de un apartado (4/12/2026):** un apartado puede llevar sus propios `"grupos"` de datos técnicos (mismo formato que los de la categoría); entonces sus productos usan esos, en la ficha, la tarjeta, los filtros y el comparador (`grupos_de()` en `tools/build_site.py`). Hoy: **Robots aspiradores** (succión, vaciado automático, lava y seca las mopas, altura, autonomía, conexión, asistentes) y **Barras de sonido** (canales, subwoofer, Dolby Atmos, potencia de sonido, HDMI eARC, conexiones, control y apps, peso).
- `gamas` son cortes de precio internos (por ejemplo, 250 y 500 €). La web ya no muestra gamas ni palabras como «barato», «caro» o «económico» (regla del 4/12/2026, ver `03-guia/REGLAS-DEL-PROYECTO.md`); el código las sigue calculando por dentro.
- Cada apartado tiene su página (`apartado-<id>.html`): franja gris con título y texto, filtros a la izquierda (abiertos en ordenador), tarjetas compactas en el centro y, a la derecha, «Rebajas ahora» o «Mejor calidad-precio». Filtros nuevos (4/12/2026, diseño en `03-guia/diseno-filtros-2026-12-04.md`):
  - **Barra de arriba:** botón «Filtros» con el número de filtros puestos (en ordenador esconde o enseña el panel), «Buscar en <página>…» (filtra tarjetas por nombre y marca), atajos y «Ordenar».
  - **Panel, en este orden:** «Filtros · N puestos» y «Limpiar todo»; buscador de filtros («bat» deja «Batería»; sin acentos ni mayúsculas; mira el nombre, no el número de productos; al vaciarlo, un grupo con algo marcado sigue abierto); **Categoría en árbol** (sección → categoría → apartado); **Marca** en casillas con su número, buscador y «Ver N más» si hay más de 9; **Nota Nexora** en pastillas (Todas, 7 o más, 8 o más); un grupo plegado por cada dato técnico; «Notas por criterio» (no en Móviles); «Incluir los que no tienen el dato». Con precios encendidos, también el precio.
  - **Datos técnicos como casillas** (`filtro_campo()`): un número con 5 valores distintos o menos, una casilla por valor (8 GB, 12 GB, 16 GB); con más, 3 o 4 tramos con cortes redondos y lo más parejos posible (`tramos_de()`: «Hasta 6,3″», «De 6,7 a 6,8″», «Más de 6,8″»; el del medio empieza en su primer valor real, para que no se pisen). Para fijar los cortes de un dato: `"tramos": [6.3, 6.7]` en su campo de `esquema.json`. Sí/no y textos cortos, casillas; «Sistema» se agrupa en Android / iOS (iPhone) / iPadOS / Google TV…, y «Procesador» por familia (Snapdragon, Exynos, Apple…) con `agrupar_opcion()`.
  - **Sin JavaScript** no salen la barra de arriba ni la de abajo del móvil (no funcionarían); el hueco para la barra de abajo solo lo llevan las páginas que la tienen (clase `con-barra`; «Ideas de regalo», no).
  - **Atajos:** pastillas de un toque. Se definen por apartado en `esquema.json`: `"atajos": [{"nombre": "iPhone", "filtro": {"t:sistema": "iOS (iPhone)"}}]`. También de marca: `{"marca": "Sony"}` o varias, `{"marca": ["Sony", "Apple"]}`. Hoy solo Móviles (Todos / Android / iPhone). Sin `atajos`, no sale la fila; un atajo sin productos no sale (aviso al generar).
  - **Móviles:** por marca, no por modelo (el filtro «Modelo» se quitó el 4/12/2026).
  - Todo sale solo de `productos.json` (`panel_filtros()`, `filtros_de()`, `filtro_campo()`, `arbol_categorias()`, `campos_seccion()`, `atajos_html()`); el comportamiento, en `safe("filtros")` de `plantilla/app.js`.
- Regla «sin dato»: la casilla «Incluir los que no tienen el dato» viene marcada; un producto sin un dato no se esconde por filtrar ese dato.
- Ya no hay filtro de gama ni la fila de botones de apartados encima del listado (lo pidió el propietario): el apartado se elige en el filtro.
- «Más nuevo» usa la fecha `alta` (cuándo entró en la web) y se llama «Más nuevo en la web». Si se añade a los productos `"lanzamiento": "AAAA-MM-DD"`, ordena por esa fecha y se llama «Más nuevo».
- Encima de los resultados, etiquetas con los filtros puestos (cada una con ✕) y «Borrar todo»; abajo, franja fija «N filtros · N productos · Copiar enlace de esta búsqueda». Cada opción dice cuántos productos tiene y las vacías desaparecen.
- **En el móvil (900 px o menos):** barra fija abajo con «Ordenar» y «Filtrar · N»; «Filtrar» abre el panel a pantalla completa con «Limpiar todo» y «Ver N productos». «Copiar enlace» pasa a la fila de etiquetas y la franja de abajo no sale. En los listados, la barra del comparador no sale en el móvil (queda el botón «Comparador» de arriba).
- La página de la sección enseña todos sus productos en un solo listado. La **marca sigue a la categoría** (`data-sigue="ap"`): sin marcar nada, todas; al marcar Mandos, solo las de mandos. Los datos técnicos salen al marcar apartados (`data-aps`): con uno, los mismos que en su página (`data-solo`, clave `<clave>@<apartado>`, de `campos_seccion()`); con varios, los que tienen en común; si cada categoría llama distinto a un dato común, sale con las palabras que comparten («Sistema y apps» + «Sistema» → «Sistema», `nombre_comun()`). En el árbol, marcar un padre marca todos sus hijos y, con algunos, sale a medias (–). En la página de un apartado el árbol son enlaces (el actual, marcado).
- Página de rebajas (`ofertas.html`, en Navidad «Rebajas de Navidad»): mismo marco que un apartado, con filtros ordenar (mayor descuento, mejor nota, precio), sección, apartado y marca, con su cuenta, y las mismas tarjetas. Solo salen rebajas de verdad (`en_oferta()`: `precio_antes` mayor que el precio y precio revisado hace 7 días o menos). Si hoy no hay ninguna, un mensaje amable y, en el mismo marco, las «Ideas de regalo». Sin filtros de «menos de X €». «Apartado» y «Marca» están cerrados hasta elegir una sección, y entonces solo enseñan lo de esa sección; si además eliges apartado, «Marca» solo enseña las marcas de ese apartado (atributo `data-depende="sec"` / `"sec,ap"`, función `dependientes()` de `app.js`). La hace `pag_ofertas()` / `listado_rebajas()`.
- Ficha: menú de partes fijo arriba (Resumen, temas, Análisis, Comparar), Resumen con la nota, gráfico y 8 datos clave, columna fija «Precio en Amazon» (solo Amazon.es) y la parte «Comparar», con buscador para añadir hasta 3 del mismo apartado. Las fuentes de los datos van al final de «Ficha técnica» («De dónde salen los datos»); la sección «Qué dicen los análisis» se quitó el 4/12/2026 (cambio local, sin publicar en esa fecha).
- Tarjetas: foto (o dibujo «foto pendiente»), nombre, nota, 3-4 datos clave con iconos propios, precio, «Comparar» y «Ver en Amazon». Los datos clave de cada apartado están en `DATOS_CLAVE` de `tools/build_site.py`; se pueden cambiar en `esquema.json` con `"datos_clave": ["campo1", …]` en la categoría o en el apartado.
- Ficha técnica: datos agrupados por temas (`TEMAS` y `CAMPOS_INFO` en `tools/build_site.py`), cada uno con su icono; debajo de cada palabra técnica, su explicación del `glosario`. Los iconos son SVG propios (`ICONOS`).
- Los filtros se guardan en la dirección de la página (`categoria-gaming.html#ap=mandos&marca=Sony&nota=8&q=dualsense`; claves `ap`, `marca`, `v:<dato>`, `r:<dato>`, `t:<dato>`, `c:<criterio>`, `nota`, `q`, `orden`, `sindato`). Los enlaces viejos se traducen: `#c:_nota=` pasa a «Nota Nexora» (8 o más / 7 o más) y `#modelo=` a «Buscar en…» (el primer modelo); `#n:…=a~b` se ignora. El botón «Copiar enlace de esta búsqueda» la copia para compartirla; al volver atrás desde una ficha, los filtros siguen puestos.
- Barra del comparador: al pulsar «Comparar» aparece abajo una barra fija con los elegidos de ese apartado (quitar uno, «Vaciar», plegarla y «Comparar N»). En el móvil no sale en la ficha, porque ahí ya está la barra del precio; queda el botón «Comparador» de arriba.
- Alternativas en la ficha: hasta 3 del mismo apartado, cada una con su motivo sacado de datos confirmados («Mejor nota», «Cuesta menos», «Precio parecido») y un enlace «Comparar con este cara a cara». Las elige `alternativas()` en `tools/build_site.py`.
- «Vistos hace poco»: las últimas 8 fichas abiertas salen al final de la portada, las secciones, los apartados y las fichas. Se guardan solo en el navegador de cada visitante (nada se envía) y se pueden borrar con «Borrar la lista».
- La etiqueta «Barato que renta» ya no sale (4/12/2026); `marcar_renta()` sigue en el código pero no se muestra.

## Precios apagados (4/12/2026)
- **Interruptor:** `datos/esquema.json > sitio > mostrar_precios`. `false` = la web no enseña precios (decisión del propietario hasta tener la Creators API de Amazon). `true` o sin la línea = como antes.
- Con `false`, `build_site.py` quita los precios de cada producto **después** de calcular la nota y las ideas de regalo, así que no llegan a ninguna página ni a `db.js` (que lleva `"precios": false`). `app.js` lo lee y tampoco los pinta.
- Cambia: botón «Ver precio en Amazon»; portada «¿Qué buscas?» (`bloque_que_buscas`) en vez de «¿Cuánto quieres gastar?»; sin filtro ni orden por precio, sin rebajas ni botón del menú, sin columna «Mejor calidad-precio»; `ofertas.html` = «Ideas de regalo» sin precio.
- Prueba: `tools/pruebas/test_portada.py > Precios` genera la web con el interruptor apagado y encendido.

## Portada (4/12/2026)
Opción A del diseño `03-guia/diseno-portada-2026-12-04.md`. La monta `pag_inicio()` de `tools/build_site.py`, bloque a bloque:
1. **«¿Cuánto quieres gastar?»:** un botón por apartado con 9 productos o más (`MIN_PORTADA`). Con JavaScript, la barra (`safe("presupuesto")` en `plantilla/app.js`) cuenta los que entran hasta ese precio y «Ver estos N» abre el apartado filtrado (`#hasta=…&sindato=0`). Sin JavaScript, los botones son enlaces al apartado. Debajo, el buscador.
2. **Último vídeo:** sale solo si hay vídeos en `esquema.json > sitio > videos`, así: `[{"fecha": "2026-12-04", "titulo": "…", "productos": ["id1", "id2", "id3"], "enlace": "https://…"}]` (el enlace es opcional). Manda el de fecha más reciente; los demás salen como «Vídeos anteriores». Necesita 2 productos visibles o más; si no, el generador avisa y no sale.
3. **Mejor nota:** los 10 con mejor nota de la web (nunca los «Sin valorar») y el recuadro «¿Qué es la nota Nexora?».
4. **Lo mejor de cada sección:** los 3 de mejor nota de cada sección, contando solo apartados con 9 o más.
5. **Comparativas:** hasta 6 parejas (los 2 de mejor nota de un apartado), una sección cada vez.
6. **Guías de compra.**
7. **Marcas:** las 12 con más productos; abren `index.html?q=<marca>` y el buscador sale ya hecho. Desde el 5/12/2026, tarjetas iguales en un carrusel centrado (`app.js` → `safe("carrusel")`): la del centro resaltada, sin fin, con flechas, puntos, teclado, arrastre y paso solo cada 3 s con botón de pausa; pinchar una de al lado la trae al centro y la del centro abre su búsqueda. Sin JS, la fila se pasa con el dedo. Sin número y con el logo de la marca si hay archivo en `plantilla/logos/<marca sin espacios ni guiones>.svg`, que se copia a `assets/logos/` (`logo_marca()`; origen y reglas en `plantilla/logos/LEEME.md`); si no, con su nombre. Hoy las 12 tienen logo.
8. **Pie de todas las páginas** (oscuro desde el 5/12/2026; `pie_html()`): frase y botón de metal «Síguenos en TikTok» (`metal_html()`; lo enciende `plantilla/metal.js`, que `app.js` carga al acercarse al pie); logo, lema y redes en círculos (`esquema.json > sitio > redes`: solo salen las que tienen enlace `https://`; `redes_html()`); columnas Categorías, Nexora y Legal; las cifras (`pie_numeros()`) y ©; y los avisos de Amazon, que tienen que seguir. Sin enlace de TikTok no sale la frase ni el botón.
   - **Buscadores** (5/12/2026): los cinco salen de `buscador()` (etiqueta que sube, lupa y ✕); la ✕ la maneja `safe("buscadores")` en `app.js`.
   - **Gotas** en «Ver precio en Amazon» de la ficha: `boton_amazon_gotas()` y un filtro `#gotas-liquido` por ficha.
9. **Contacto** (`contacto.html`, 5/12/2026): una tarjeta por tema (`TEMAS_CONTACTO` en `build_site.py`) que abre el correo de `sitio > titular > email` con el asunto ya puesto y, en algunos temas, unas preguntas. Sin formularios: la web sigue sin recoger datos.

Color (4/12/2026, hecho con Craft Anything a petición del propietario): parte de arriba en azul muy claro, nota en pastilla verde, «Mejor nota» en dos columnas sobre gris con el recuadro verde de la nota (fichas apiladas), «Lo mejor de cada sección» en paneles compactos con un tinte por sección y comparativas con las dos fotos, nota y precio de cada uno. Al pasar el ratón por las barritas del precio, dice cuántos hay en ese tramo. Reglas en `DESIGN.md > Tintes de la portada`.

Pruebas (desde la raíz): `python -I -m unittest discover -s 01-web/tools/pruebas` (9 pruebas; generan la web en una carpeta temporal).

## Rebajas
- Cada producto puede llevar `"precio_antes"`: el precio anterior que enseña Amazon (en España, para anunciar una rebaja, el más bajo de los últimos 30 días). Se pone desde el panel (casilla «Antes»).
- Sale tachado con «−X %» solo si es mayor que el precio de hoy **y** el precio se revisó hace 7 días o menos (`DIAS_OFERTA` en `tools/build_site.py`). Si no, no sale, y al generar avisa de las rebajas caducadas.
- Fecha de fin (opcional, 4/12/2026): `"oferta_hasta": "AAAA-MM-DD"` (casilla «Hasta» del panel). Con ella, la rebaja sale hasta ese día incluido, aunque el precio tenga más de 7 días, y enseña «Oferta hasta el …». Al día siguiente desaparece sola: `app.js` quita el tachado (atributo `data-oferta-hasta`) y GitHub vuelve a generar la web cada noche (`.github/workflows/publicar.yml`, `schedule`, hora de España), así salen también de la página de rebajas y del recuento de la franja. El comparador usa la misma regla (`oferta` y `oferta_hasta` en `db.js`).
- `ofertas.html` las ordena de más a menos descuento.

## Temporada (Navidad)
- Decoración en todas las páginas (4/12/2026): luces de colores que parpadean bajo la franja, nieve detrás del título de la portada (desde el 4/12/2026; antes caía por toda la página), gorro en el logo, acebo junto al título de secciones y apartados, bolas que se balancean en la portada y abetos sobre el pie. Con «reducir movimiento» activado en el móvil no hay nieve y las luces no parpadean. Todo está en `plantilla/styles.css > Temporada (Navidad)`.
- Textos de amigo en `temporada`: `saludo` (franja), `regalo` (etiqueta «Idea de regalo», para el de mejor nota de cada apartado con precio; lo elige `marcar_regalo()`) y `consejos` (uno bajo el título de cada sección y apartado, siempre el mismo para cada página).
- `esquema.json > sitio > temporada` (estilo, nombre, titulo, menu, desde, hasta). Entre `desde` y `hasta` la web sale con franja roja y la página `ofertas.html` convertida en «Rebajas de Navidad» («Ideas de regalo por precio» ya no sale en la portada desde el 4/12/2026) (rebajados + regalos de menos de 30 €, 30-50, 50-100 y 100-200 €: los mejor valorados, uno por apartado).
- Pasado `hasta`, `app.js` lo quita solo aunque no se vuelva a publicar. Para otra campaña: cambia textos y fechas. Para quitarla ya: borra el bloque y publica.

## Cómo se actualiza
Productos nuevos: se piden a la IA, entran ocultos y marcados «nuevo», y se confirman en el panel (enlace de Amazon y precio de hoy). Para publicar: botón 🚀 Publicar del panel; sube a GitHub y GitHub genera la web (también cada noche).

Para verla en tu PC: botón «💻 Ver en mi ordenador» del panel, o el comando de generar de `CLAUDE.md` y abrir `sitio/index.html`.

## Reglas
Las completas están en `03-guia/REGLAS-DEL-PROYECTO.md`. Las básicas:
- Solo datos y nota final: nada de «barato», «caro», «económico» ni gamas en la web. Datos técnicos solo de la web oficial de la marca.
- Etiqueta de afiliado `nexoratech0c-21` en todos los enlaces.
- Ningún dato inventado: si no está confirmado, se deja vacío y la web muestra «—».
- No se copian fotos, textos ni reseñas de Amazon.
- El aviso de afiliados se queda en todas las páginas.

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
- **Menú:** botón «Categorías» con las 12 como tarjetas (foto del mejor valorado sobre blanco, nombre y cuántos productos; las vacías, discretas con «Pronto») a la izquierda y, a la derecha, la elegida con sus subcategorías en columnas por grupos y las vacías en una línea gris «Próximamente». Las fotos llevan `data-src` y app.js las carga al abrir el menú por primera vez; en el móvil, «Menú» enseña las 12 y, al tocar una, sus subcategorías (`mega_html()` en `tools/build_site.py`; `safe("menu")` en `plantilla/app.js`). Cabecera de las páginas de lista (7/12/2026, `cabeza_sec()`): migas, título, datos (productos, marcas, mejor nota), frase y, a la derecha, las fotos redondas de los 4 mejor valorados (mismo orden que «Mejor nota»), sobre el tinte de la categoría. Con filtros, sin pastillas de subcategorías; las páginas sin filtros (zonas, «por X», «Próximamente») las llevan debajo (`subcats_html()`).
- **Páginas:** la de una categoría es `categoria-<id>.html`; la de una subcategoría, `apartado-<id>.html` (`pag_zona()`, `pag_por()`, `pag_proximamente()`). Por eso el `id` de cada subcategoría no se puede repetir en toda la web.
- **Comparador:** dos filas de botones: categorías y, debajo, sus apartados; solo compara productos del mismo apartado (enlaces: `comparador.html#sec=hogar`, `#ap=robots`, `#c=id1,id2`; los antiguos `#cat=` y `#sec=moviles` siguen funcionando).
- **Direcciones antiguas:** llevan solas a la nueva. Las de las secciones de antes, con `antes` (`categoria-moviles.html` → Telefonía, `imagen` → Fotografía, `audio` → Sonido, `salud` → Relojes y wearables, `ocio` → Televisión, `estudio` → Informática), y las de las categorías de datos (`categoria-relojes.html`, `categoria-camaras.html`…).

## Apartados
Cada categoría se divide en apartados. En `esquema.json`, dentro de la categoría:
`"subcategorias": [{"id": "robots", "nombre": "Robots aspiradores", "intro": "…", "gamas": [250, 500]}]`
y cada producto lleva `"subcategoria": "robots"`.
- **Datos propios de un apartado (4/12/2026):** un apartado puede llevar sus propios `"grupos"` de datos técnicos (mismo formato que los de la categoría); entonces sus productos usan esos, en la ficha, la tarjeta, los filtros y el comparador (`grupos_de()` en `tools/catalogo.py`). Hoy: **Robots aspiradores** (succión, vaciado automático, lava y seca las mopas, altura, autonomía, conexión, asistentes) y **Barras de sonido** (canales, subwoofer, Dolby Atmos, potencia de sonido, HDMI eARC, conexiones, control y apps, peso).
- `gamas` son cortes de precio internos (por ejemplo, 250 y 500 €). La web ya no muestra gamas ni palabras como «barato», «caro» o «económico» (regla del 4/12/2026, ver `03-guia/REGLAS-DEL-PROYECTO.md`); el código las sigue calculando por dentro.
- Cada apartado tiene su página (`apartado-<id>.html`): franja gris con título y texto, filtros a la izquierda (abiertos en ordenador), tarjetas compactas en el centro y, a la derecha, «Rebajas ahora» o «Mejor calidad-precio». Filtros nuevos (4/12/2026, diseño en `03-guia/diseno-filtros-2026-12-04.md`):
  - **Barra de arriba:** botón «Filtros» con el número de filtros puestos (en ordenador esconde o enseña el panel), «Buscar en <página>…» (filtra tarjetas por nombre y marca), atajos y «Ordenar».
  - **Panel, en este orden:** «Filtros · N puestos» y «Limpiar todo»; buscador de filtros («bat» deja «Batería»; sin acentos ni mayúsculas; mira el nombre, no el número de productos; al vaciarlo, un grupo con algo marcado sigue abierto); **Categoría en árbol** (sección → categoría → apartado); **Marca** en casillas con su número; con más de 8, buscador y caja con barra para bajar (unas 7 a la vista; en el móvil, la lista entera); **Nota Nexora** en pastillas (Todas, 7 o más, 8 o más); un grupo plegado por cada dato técnico; «Notas por criterio» (no en Móviles); «Incluir los que no tienen el dato». Con precios encendidos, también el precio.
  - **Datos técnicos como casillas** (`filtro_campo()`): un número con 5 valores distintos o menos, una casilla por valor (8 GB, 12 GB, 16 GB); con más, 3 o 4 tramos con cortes redondos y lo más parejos posible (`tramos_de()`: «Hasta 6,3″», «De 6,7 a 6,8″», «Más de 6,8″»; el del medio empieza en su primer valor real, para que no se pisen). Para fijar los cortes de un dato: `"tramos": [6.3, 6.7]` en su campo de `esquema.json`. Sí/no y textos cortos, casillas; «Sistema» se agrupa en Android / iOS (iPhone) / iPadOS / Google TV…, y «Procesador» por familia (Snapdragon, Exynos, Apple…) con `agrupar_opcion()`.
  - **Sin JavaScript** no salen la barra de arriba ni la de abajo del móvil (no funcionarían); el hueco para la barra de abajo solo lo llevan las páginas que la tienen (clase `con-barra`; «Ideas de regalo», no).
  - **Atajos:** pastillas de un toque. Se definen por apartado en `esquema.json`: `"atajos": [{"nombre": "iPhone", "filtro": {"t:sistema": "iOS (iPhone)"}}]`. También de marca: `{"marca": "Sony"}` o varias, `{"marca": ["Sony", "Apple"]}`. Hoy solo Móviles (Todos / Android / iPhone). Sin `atajos`, no sale la fila; un atajo sin productos no sale (aviso al generar).
  - **Móviles:** por marca, no por modelo (el filtro «Modelo» se quitó el 4/12/2026).
  - Todo sale solo de `productos.json` (`panel_filtros()`, `filtros_de()`, `filtro_campo()`, `arbol_categorias()`, `campos_seccion()`, `atajos_html()`); el comportamiento, en `safe("filtros")` de `plantilla/app.js`.
- Regla «sin dato»: la casilla «Incluir los que no tienen el dato» viene marcada; un producto sin un dato no se esconde por filtrar ese dato.
- Ya no hay filtro de gama ni la fila de botones de apartados encima del listado (lo pidió el propietario): el apartado se elige en el filtro.
- «Más nuevos en la web» ordena por la fecha `alta` (cuándo entró en la web); si un producto tiene `"lanzamiento": "AAAA-MM-DD"`, usa esa (`fecha_nuevo()`). «Fecha de lanzamiento» es otra opción: sale apagada, con «(aún no disponible)», mientras ningún producto del listado tenga `lanzamiento` (`opciones_orden()`).
- Encima de los resultados, etiquetas con los filtros puestos (cada una con ✕) y «Borrar todo»; abajo, franja fija «N filtros · N productos · Copiar enlace de esta búsqueda». Cada opción dice cuántos productos tiene y las vacías desaparecen.
- **En el móvil (900 px o menos):** barra fija abajo con «Ordenar» y «Filtrar · N»; «Filtrar» abre el panel a pantalla completa con «Limpiar todo» y «Ver N productos». «Copiar enlace» pasa a la fila de etiquetas y la franja de abajo no sale. En los listados, la barra del comparador no sale en el móvil (queda el botón «Comparador» de arriba).
- La página de la sección enseña todos sus productos en un solo listado. La **marca sigue a la categoría** (`data-sigue="ap"`): sin marcar nada, todas; al marcar Mandos, solo las de mandos. Los datos técnicos salen al marcar apartados (`data-aps`): con uno, los mismos que en su página (`data-solo`, clave `<clave>@<apartado>`, de `campos_seccion()`); con varios, los que tienen en común; si cada categoría llama distinto a un dato común, sale con las palabras que comparten («Sistema y apps» + «Sistema» → «Sistema», `nombre_comun()`). En el árbol, marcar un padre marca todos sus hijos y, con algunos, sale a medias (–). En la página de un apartado el árbol son enlaces (el actual, marcado).
- **Una sola receta para todos los listados** (5/12/2026, mejora 2 de la revisión de organización). Cada pieza está en una función de `build_site.py`, y la usan los apartados, las secciones y las rebajas:
  - `marco_filtros()`: el marco del panel, con «Limpiar todo» arriba y abajo.
  - `opciones_orden()`: «Ordenar por», con las reglas del propietario escritas una vez.
  - `ficha_filtro()`: los datos de cada producto para `app.js`.
  - `descuento()`: el descuento de una rebaja.
  - `filtro_marca()`: el filtro «Marca» de los apartados y las secciones.
  - `lista_larga()`: las listas de casillas con más de 8 opciones (las marcas y, en Rebajas, también los apartados) van en una caja con barra para bajar con la rueda o el dedo (clase `.opciones-largas` de `styles.css`). En el ordenador se ven unas 7 y media; en el móvil, la lista entera. Lo pidió el propietario con una captura el 5/12/2026, en vez de «Ver N más». Pruebas: `test_filtros.py > Marcas`.
  - La fila de etiquetas de filtros puestos sigue diciendo «Borrar todo» en todos los listados, como en el diseño de los filtros.
  - Pruebas rápidas: `test_filtros.py > Receta`.
- Página de rebajas (`ofertas.html`, en Navidad «Rebajas de Navidad»): mismo marco que un apartado, con «Ordenar por» (las mismas opciones; con rebajas, primero «Más rebajados»), sección, apartado y marca, con su cuenta, y las mismas tarjetas. Solo salen rebajas de verdad (`en_oferta()`: `precio_antes` mayor que el precio y precio revisado hace 7 días o menos). Si hoy no hay ninguna, un mensaje amable y, en el mismo marco, las «Ideas de regalo». Sin filtros de «menos de X €». «Apartado» y «Marca» están cerrados hasta elegir una sección, y entonces solo enseñan lo de esa sección; si además eliges apartado, «Marca» solo enseña las marcas de ese apartado (atributo `data-depende="sec"` / `"sec,ap"`, función `dependientes()` de `app.js`). La hace `pag_ofertas()` / `listado_rebajas()`.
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
- Cambia: botón «Ver precio en Amazon»; en la portada no sale «¿Cuánto quieres gastar?» (con precios, sí: debajo de la parte de arriba, con `h2` y sin buscador propio); sin filtro ni orden por precio, sin rebajas ni botón del menú, sin columna «Mejor calidad-precio»; `ofertas.html` = «Ideas de regalo» sin precio.
- Prueba: `tools/pruebas/test_portada.py > Precios` genera la web con el interruptor apagado y encendido.

## Portada (5/12/2026)
Parte de arriba aprobada en `03-guia/diseno-hero-2026-12-05.md` y resto con las recetas del propietario (`03-guia/diseno-portada-recetas-2026-12-05.md`; plan en `03-guia/plan-portada-nueva-2026-12-05.md`). La monta `pag_inicio()` de `tools/build_site.py`, bloque a bloque. Cada bloque nuevo lleva la misma cabecera (`cabeza_bloque()`: pastilla azul, título y frase) y sube al llegar (`safe("sube")` en `app.js`; nada con «reducir movimiento»):
1. **Parte de arriba** (`bloque_hero()`): sello con las cifras, titular «Tecnología comparada, clara y sin humo», frase, notas a mano y una fila curva con el mejor (con nota) de cada sección. La mueve `safe("hero")`: pasa sola, se arrastra, se para con el ratón encima, con el foco o con el botón de pausa, y con el teclado trae al centro la tarjeta con foco. Sin JavaScript, las tarjetas van en una fila normal que se desliza a mano. Debajo, el único buscador de la portada (`#q`). Las notas a mano usan Caveat si algún día está `plantilla/caveat.woff2` (hoy no: sale la letra a mano del ordenador).
2. **«¿Cuánto quieres gastar?»** (solo con precios): un botón por apartado con 9 productos o más (`MIN_PORTADA`). Con JavaScript, la barra (`safe("presupuesto")`) cuenta los que entran hasta ese precio y «Ver estos N» abre el apartado filtrado. Sin JavaScript, los botones son enlaces al apartado.
3. **Categorías en mosaico** (`bloque_categorias()`, receta «Kinetic»): una pieza por sección, de más a menos productos; la 1.ª grande (con «Mejor nota») y la 2.ª y la 7.ª anchas. Fotos de sus 3 con mejor nota sobre su tinte. Sustituye a «¿Qué buscas?» y a «Lo mejor de cada sección».
4. **Cómo funciona Nexora** (`bloque_como_funciona()`, receta «Kelo»): 4 pestañas (`safe("pasos")`: clic, flechas, Inicio y Fin) con una tarjeta de cristal hecha con datos de verdad: el producto con mejor nota que tiene otro en su apartado y 5 criterios o más. Aquí vive la explicación de la nota. El botón de Amazon del paso 4 es el normal (las gotas, solo en la ficha).
5. **Último vídeo:** sale solo si hay vídeos en `esquema.json > sitio > videos`, así: `[{"fecha": "2026-12-04", "titulo": "…", "productos": ["id1", "id2", "id3"], "enlace": "https://…"}]` (el enlace es opcional). Manda el de fecha más reciente; los demás salen como «Vídeos anteriores». Necesita 2 productos visibles o más; si no, el generador avisa y no sale.
6. **Mejor nota:** los 10 con mejor nota de la web (nunca los «Sin valorar»), en dos columnas sobre gris.
7. **Cifras** (`bloque_cifras()`, receta «Vendo»): productos, marcas y «0 € más». Los números van escritos y `safe("cifras")` los cuenta desde 0 al llegar.
8. **Guías y comparativas** (`bloque_notas()`, receta «Blog Orbit»): una tarjeta por guía (`productos_guia()`) y 5 comparativas (`parejas_portada()`), con «Leer la guía» o «Comparar» al pasar el ratón.
9. **Marcas:** las 12 con más productos (`marcas_con_pagina()`, contadas por slug); desde el 6/12/2026 cada una abre su página `marca-<slug>.html` (abajo, «Páginas de marca»). Desde el 5/12/2026, tarjetas iguales en un carrusel centrado (`app.js` → `safe("carrusel")`): la del centro resaltada, sin fin, con flechas, puntos, teclado, arrastre y paso solo cada 3 s con botón de pausa; pinchar una de al lado la trae al centro y la del centro abre su búsqueda. Sin JS, la fila se pasa con el dedo. Sin número y con el logo de la marca si hay archivo en `plantilla/logos/<marca sin espacios ni guiones>.svg`, que se copia a `assets/logos/` (`logo_marca()`; origen y reglas en `plantilla/logos/LEEME.md`); si no, con su nombre. Hoy las 12 tienen logo.
10. **Pie de todas las páginas** (oscuro desde el 5/12/2026; `pie_html()`): frase y botón de metal «Síguenos en TikTok» (`metal_html()`; lo enciende `plantilla/metal.js`, que `app.js` carga al acercarse al pie); logo, lema y redes en círculos (`esquema.json > sitio > redes`: solo salen las que tienen enlace `https://`; `redes_html()`); columnas Categorías, Nexora y Legal; las cifras (`pie_numeros()`) y ©; y los avisos de Amazon, que tienen que seguir. Sin enlace de TikTok no sale la frase ni el botón.
   - **Buscadores** (5/12/2026): los cinco salen de `buscador()` (etiqueta que sube, lupa y ✕); la ✕ la maneja `safe("buscadores")` en `app.js`.
   - **Resultados de la búsqueda** (5/12/2026, un solo molde):
     - Cada tarjeta es la misma que hace `tarjeta()` en `build_site.py`, con «Idea de regalo» en temporada.
     - Van en `assets/tarjetas.js`, que `app.js` (`safe("buscar")`) pide al tocar el buscador o, si se llega con la búsqueda hecha (`index.html?q=Sony`: enlaces viejos o compartidos; las marcas de la portada ya llevan a su página), al abrir la página. Mientras llega, los resultados esperan sin pintarse, solo con su número (es un momento). Si no llega (sin conexión), cada resultado es el nombre del producto con su enlace, hasta volver a tocar el buscador (revisión del 5/12/2026: antes salían esos nombres sueltos un momento cada vez).
     - A las tarjetas del buscador también se les quita lo caducado, como al resto de la página: la decoración de Navidad pasada la fecha y el tachado de una rebaja con «Hasta» ya pasada (`quitarCaducado()` de `app.js`).
     - `db.js` ya no lleva `clave`, `nver` ni `ejemplo`, que solo usaba la antigua copia de la tarjeta en `app.js`.
     - Prueba: `test_portada.py` (`test_buscador_*` y la clase `BuscadorScript`).
   - **Gotas** en «Ver precio en Amazon» de la ficha: `boton_amazon_gotas()` y un filtro `#gotas-liquido` por ficha.
11. **Contacto** (`contacto.html`, 5/12/2026): una tarjeta por tema (`TEMAS_CONTACTO` en `build_site.py`) que abre el correo de `sitio > titular > email` con el asunto ya puesto y, en algunos temas, unas preguntas. Sin formularios: la web sigue sin recoger datos.

Color: nota en pastilla verde y un tinte por sección (fila de arriba, mosaico y tarjetas de guías y comparativas). Al pasar el ratón por las barritas del precio, dice cuántos hay en ese tramo. Reglas en `DESIGN.md > Tintes de la portada`.

Pruebas (desde la raíz): `python -I -m unittest discover -s 01-web/tools/pruebas` (unos 4 minutos; varias generan la web en una carpeta temporal; cuántas hay, en `03-guia/ESTADO-ACTUAL.md`).

## Páginas de marca (6/12/2026)
- **Cuáles:** una `marca-<slug>.html` por cada marca del carrusel «Marcas» de la portada. Son las 12 con más productos, según `marcas_con_pagina()`.
  - Cuenta por slug: «HUAWEI» y «Huawei» son una sola marca, y el nombre es la forma más usada.
  - El slug es el mismo que el del archivo del logo (`slug_marca()`).
  - Si cambian las 12, las páginas cambian solas; la de una marca que sale de las 12 desaparece.
  - Las submarcas (Logitech G, Anker…) van aparte.
- **Qué lleva, de arriba abajo** (`pag_marca()`). Nada más de la portada:
  1. migas «Inicio › Marcas › Sony»;
  2. **parte de arriba A** (`hero_marca()`):
     - sello «13 productos · 4 categorías» (con una sola categoría, su nombre);
     - el logo con su color como título (con el nombre al lado si el logo es cuadrado);
     - una frase y la fila de sus productos (`fila_marca()`): como mucho 12, con nota y foto propia; el mejor de cada tipo primero, el mejor de todos en la posición 5 y los demás a un lado y a otro; con menos de 8 se repiten (copias con `data-copia`, que el lector y el tabulador saltan); con menos de 3 no hay fila;
  3. **sus productos con filtros** (`listado_apartado(…)` con parámetros de marca):
     - pastillas de un toque con su cuenta (`pastillas_marca()`): una por categoría o, si solo hay una, una por tipo;
     - árbol de categorías (`arbol_marca()`), Nota (solo las pastillas con productos) y datos técnicos al elegir tipo;
     - sin filtro de marca ni de precio, sin «Notas por criterio», sin «Comparar lado a lado» y sin columna derecha;
     - debajo del nombre de cada tarjeta, el tipo de producto;
  4. **«Otras marcas»:** el mismo carrusel de la portada (`carrusel_marcas()`), con las otras 11.
- **`app.js`:**
  - la fila no dibuja las tarjetas a más de 3 puestos del centro y no tiene animación de entrada (`data-sin-entrada`);
  - «Vistos hace poco» no sale;
  - un `#nota=` sin pastilla deja «Todas»;
  - en el móvil, al cerrar los filtros, la página baja a los resultados.
- **Estilos:** bloque «Página de marca» de `styles.css`.
- **Pruebas:** `tools/pruebas/test_marcas.py`. Sacan lo esperado de los datos, así que meter productos nuevos no las rompe.
- **Diseño aprobado:** `03-guia/diseno-paginas-marca-2026-12-05.md`.

## Rebajas
- Cada producto puede llevar `"precio_antes"`: el precio anterior que enseña Amazon (en España, para anunciar una rebaja, el más bajo de los últimos 30 días). Se pone desde el panel (casilla «Antes»).
- Sale tachado con «−X %» solo si es mayor que el precio de hoy **y** el precio se revisó hace 7 días o menos (`DIAS_OFERTA` en `tools/catalogo.py`; el panel y los textos de la web lo leen de ahí). Si no, no sale, y al generar avisa de las rebajas caducadas.
- Fecha de fin (opcional, 4/12/2026): `"oferta_hasta": "AAAA-MM-DD"` (casilla «Hasta» del panel). Con ella, la rebaja sale hasta ese día incluido, aunque el precio tenga más de 7 días, y enseña «Oferta hasta el …». Al día siguiente desaparece sola: `app.js` quita el tachado (atributo `data-oferta-hasta`) y GitHub vuelve a generar la web cada noche (`.github/workflows/publicar.yml`, `schedule`, hora de España), así salen también de la página de rebajas y del recuento de la franja. El comparador usa la misma regla (`oferta` y `oferta_hasta` en `db.js`).
- `ofertas.html` las ordena de más a menos descuento.

## Temporada (Navidad)
- Decoración en todas las páginas (4/12/2026): luces de colores que parpadean bajo la franja, nieve detrás del título de la portada (desde el 4/12/2026; antes caía por toda la página), gorro en el logo, acebo junto al título de secciones y apartados, bolas que se balancean en la portada y abetos sobre el pie. Con «reducir movimiento» activado en el móvil no hay nieve y las luces no parpadean. Todo está en `plantilla/styles.css > Temporada (Navidad)`.
- Textos de amigo en `temporada`: `saludo` (franja), `regalo` (etiqueta «Idea de regalo», para el de mejor nota de cada apartado con precio; lo elige `marcar_regalo()`) y `consejos` (uno bajo el título de cada sección y apartado, siempre el mismo para cada página).
- `esquema.json > sitio > temporada` (estilo, nombre, titulo, menu, desde, hasta). Entre `desde` y `hasta` (los dos días incluidos) la web sale con franja roja y la página `ofertas.html` convertida en «Rebajas de Navidad»: las rebajas de verdad y, si no hay, las ideas de regalo (el producto con mejor nota de cada apartado, `marcar_regalo()`). Con los precios apagados, la página se llama «Ideas de regalo» y enseña solo esas ideas, sin precio. «Ideas de regalo por precio» ya no sale en la portada desde el 4/12/2026 (`regalos()` y `RANGOS_REGALO` quedan sin usar).
- Pasado `hasta`, `app.js` lo quita solo aunque no se vuelva a publicar. Para otra campaña: cambia textos y fechas. Para quitarla ya: borra el bloque y publica.

## Cómo se actualiza
**Las reglas de los productos, en un solo sitio** (5/12/2026, mejora 3 de la revisión de organización): `tools/catalogo.py`.
- Contiene los datos técnicos de cada producto (los de su apartado, si tiene propios), la sección de cada apartado, cuándo se ve una rebaja (7 días o «Hasta»), el enlace de Amazon con la etiqueta y el orden de las fotos.
- Lo usan el generador (`build_site.py`), el importador de lotes (`anadir_lote.py`) y el panel, que lo carga desde la carpeta `tools/` de la web.
- Si una regla cambia, se cambia ahí y vale para los tres. Una excepción: las secciones las calcula y comprueba el generador al arrancar (`preparar_secciones()`, que para si el esquema está mal); el panel usa `catalogo.seccion_de()`, con la misma regla, y `test_catalogo.py` comprueba que las dos dan lo mismo, también con un apartado que no existe o que es de otra categoría.
- **Un producto cuyo apartado ya no existe** (borrado o renombrado en el esquema, o mal escrito) sale en el grupo «Otros de …» de su categoría (`ap_de()`: `<categoría>-otros`), y su sección es la del primer apartado de su categoría.
- Pruebas: `tools/pruebas/test_catalogo.py`.

Productos nuevos: se piden a la IA, entran ocultos y marcados «nuevo», y se confirman en el panel (enlace de Amazon y precio de hoy). Para publicar: botón 🚀 Publicar del panel; sube a GitHub y GitHub genera la web (también cada noche).

Copia de prueba en Cloudflare (plan B, desde el 9/12/2026): cada vez que se publica, Cloudflare genera también una copia en `https://nexora.pedroeste109.workers.dev`, con noindex (no se comparte ni se compra desde ella). La configura `wrangler.jsonc`; `build_site.py` escribe `sitio/_headers` y `sitio/_redirects` solo para ella. La web real sigue en GitHub Pages. Plan: `03-guia/plan-cloudflare-2026-12-09.md`.

Para verla en tu PC: botón «💻 Ver en mi ordenador» del panel, o el comando de generar de `CLAUDE.md` y abrir `sitio/index.html`.

## Reglas
Las completas están en `03-guia/REGLAS-DEL-PROYECTO.md`. Las básicas:
- Solo datos y nota final: nada de «barato», «caro», «económico» ni gamas en la web. Datos técnicos solo de la web oficial de la marca.
- Etiqueta de afiliado `nexoratech0c-21` en todos los enlaces.
- Ningún dato inventado: si no está confirmado, se deja vacío y la web muestra «—».
- No se copian fotos, textos ni reseñas de Amazon.
- El aviso de afiliados se queda en todas las páginas.

## Seguridad (6/12/2026, revisión de seguridad)
Lo hace `tools/build_site.py`, con las reglas de `tools/catalogo.py`; las pruebas están en `tools/pruebas/test_catalogo.py` (clase `Seguridad`).
- **Lista de permitidos:** cada página lleva una `<meta http-equiv="Content-Security-Policy">`, porque GitHub Pages no deja poner cabeceras. Solo se cargan los archivos de la propia web. Si algún día se colara un script ajeno, el navegador no lo ejecuta. **Si se añade algo de fuera** (un vídeo de YouTube incrustado, una fuente, otro contador…), hay que añadir su dominio en `pagina()`; si no, el navegador lo bloquea. El contador de Cloudflare ya está previsto: sus dominios entran solos cuando tiene código.
- **Enlaces:** el de compra solo se publica si es https de Amazon.es (o amzn.to / amzn.eu); el del vídeo y los de las fuentes, solo si son https; las versiones, solo con un ASIN válido. Lo que no cumple no sale y se avisa al generar. `anadir_lote.py` lo rechaza antes.
- **Ids:** los de productos (minúsculas, números y guiones) y los del esquema van en nombres de archivo. Si uno trae «/» o «..», la web no se genera.
- **JSON dentro de `<script>`:** «<» va como `<` (`json_en_script()`), así ningún texto de producto puede cerrar la etiqueta.
- **SVG:** si un logo o un dibujo de `plantilla/` trae `<script>`, «on…=» o enlaces de fuera, la web no se genera.
- **GitHub:** el flujo que publica instala una versión fija de Pillow (`.github/workflows/publicar.yml`). Para cambiarla, se cambia a mano y se prueba.
- **Fotos (7/12/2026):** el generador solo abre JPG, PNG, WebP o AVIF de verdad. Si una foto de `fotos/` es de otro formato (un GIF llamado .jpg, por ejemplo), la web no se genera: hay que pasarla a JPG.
- **`?de=` (7/12/2026):** `plantilla/app.js` solo cambia la etiqueta de Amazon si la red está en `esquema.json > ids_seguimiento` y su ID acaba en `-21`. Cualquier otro valor deja la etiqueta de siempre.

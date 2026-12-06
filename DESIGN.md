---
name: Nexora Tech
description: Escaparate premium de tecnología con datos comprobados y enlaces de afiliado a Amazon.
colors:
  acento: "#0066cc"
  acento-hover: "#0055b3"
  acento-suave: "#e8f1fb"
  fondo: "#ffffff"
  banda: "#f5f5f7"
  banda-2: "#ececf0"
  texto: "#1d1d1f"
  texto-2: "#424245"
  texto-3: "#6e6e73"
  linea: "#d2d2d7"
  linea-suave: "#e8e8ed"
  verde: "#1a7f37"
  verde-suave: "#e9f6ec"
  rojo: "#b3261e"
  rojo-suave: "#fcefee"
  aviso-fondo: "#fff4c2"
  aviso-texto: "#4d3b00"
  dibujo-pendiente: "#aeaeb2"
typography:
  display:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "clamp(2.4rem, 5.6vw, 4.25rem)"
    fontWeight: 600
    lineHeight: 1.08
    letterSpacing: "-0.035em"
  headline:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "clamp(2.25rem, 4.6vw, 3.75rem)"
    fontWeight: 600
    lineHeight: 1.08
    letterSpacing: "-0.028em"
  section:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "clamp(1.6rem, 3vw, 2.25rem)"
    fontWeight: 600
    lineHeight: 1.08
    letterSpacing: "-0.028em"
  title:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "1.15rem"
    fontWeight: 600
    lineHeight: 1.08
    letterSpacing: "-0.015em"
  lead:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "clamp(1.1rem, 1.6vw, 1.3rem)"
    fontWeight: 400
    lineHeight: 1.45
  body:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "17px"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "-0.011em"
  label:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 400
    lineHeight: 1.5
  score:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "3.25rem"
    fontWeight: 500
    lineHeight: 1
    letterSpacing: "-0.04em"
    fontFeature: "tnum"
  headline-ficha:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "clamp(2.1rem, 4vw, 3.25rem)"
    fontWeight: 600
    lineHeight: 1.08
  section-bloque:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "clamp(1.5rem, 2.6vw, 2rem)"
    fontWeight: 600
    lineHeight: 1.08
  card-lg:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "1.35rem"
    fontWeight: 600
    lineHeight: 1.2
  price:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 600
    lineHeight: 1.2
    fontFeature: "tnum"
  base:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  ui:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.45
  small:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.45
  badge:
    fontFamily: "Geist, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 500
    lineHeight: 1.3
  hand-note:
    fontFamily: "Caveat, Ink Free, Segoe Print, Bradley Hand, cursive"
    fontSize: "calc(30 * var(--u))"
    fontWeight: 600
    lineHeight: 1.05
rounded:
  mark: "4px"
  foco: "8px"
  radio-peq: "12px"
  radio: "18px"
  pastilla: "980px"
spacing:
  xs: "8px"
  sm: "12px"
  md: "16px"
  lg: "28px"
  xl: "40px"
  banda: "72px"
  seccion: "88px"
components:
  button-primary:
    backgroundColor: "{colors.acento}"
    textColor: "{colors.fondo}"
    rounded: "{rounded.pastilla}"
    padding: "10px 22px"
    height: "44px"
  button-primary-hover:
    backgroundColor: "{colors.acento-hover}"
  button-primary-grande:
    backgroundColor: "{colors.acento}"
    textColor: "{colors.fondo}"
    rounded: "{rounded.pastilla}"
    padding: "13px 28px"
    height: "50px"
  button-primary-peq:
    backgroundColor: "{colors.acento}"
    textColor: "{colors.fondo}"
    rounded: "{rounded.pastilla}"
    padding: "7px 16px"
    height: "36px"
  button-secondary:
    backgroundColor: "{colors.banda}"
    textColor: "{colors.texto}"
    rounded: "{rounded.pastilla}"
    padding: "10px 22px"
    height: "44px"
  button-secondary-hover:
    backgroundColor: "{colors.banda-2}"
  button-off:
    backgroundColor: "{colors.banda}"
    textColor: "{colors.texto-3}"
    rounded: "{rounded.pastilla}"
  button-selected:
    backgroundColor: "{colors.texto}"
    textColor: "{colors.fondo}"
    rounded: "{rounded.pastilla}"
  search-input:
    backgroundColor: "{colors.banda}"
    textColor: "{colors.texto}"
    rounded: "{rounded.pastilla}"
    padding: "12px 22px"
    height: "50px"
  chip:
    backgroundColor: "{colors.banda}"
    textColor: "{colors.texto}"
    rounded: "{rounded.pastilla}"
    padding: "8px 16px"
    height: "40px"
  chip-checked:
    backgroundColor: "{colors.texto}"
    textColor: "#ffffff"
  card:
    backgroundColor: "{colors.banda}"
    textColor: "{colors.texto}"
    rounded: "{rounded.radio}"
    padding: "4px 20px 20px"
  card-hover:
    backgroundColor: "{colors.banda-2}"
  badge:
    backgroundColor: "{colors.fondo}"
    textColor: "{colors.texto-2}"
    rounded: "{rounded.pastilla}"
    padding: "2px 9px"
  badge-oferta:
    backgroundColor: "{colors.rojo-suave}"
    textColor: "{colors.rojo}"
  badge-ejemplo:
    backgroundColor: "{colors.aviso-fondo}"
    textColor: "{colors.aviso-texto}"
---

# Design System: Nexora Tech

## Overview

**Creative North Star: "El escaparate honesto"**

Nexora Tech es una tienda de tecnología vista como un escaparate caro: cada producto aparece solo, grande y con mucho aire alrededor, y el único adorno es la honestidad de los datos. Fondo blanco que se alterna con bandas de gris muy claro, texto casi negro, una sola tinta azul para todo lo que se pulsa y la letra Geist en titulares grandes y apretados.

La densidad es baja en la portada (una banda por producto, centrada) y media en las fichas y el comparador, donde mandan las tablas con números alineados. No hay degradados, texturas, sombras de adorno ni marcos alrededor de las tarjetas: la profundidad se consigue cambiando el tono del gris.

Los datos no confirmados se ven como «—» y los precios siempre llevan «orientativo» y fecha. Mientras no haya fotos propias, el hueco de la foto enseña la valoración por criterios o un dibujo de cámara sin texto.

**Key Characteristics:**
- Blanco y gris #f5f5f7 alternados por bandas a todo el ancho.
- Un solo azul (acento) para botones y enlaces.
- Titulares Geist 600 muy grandes con interletra negativa.
- Botones, buscador y chips en forma de pastilla.
- Tarjetas sin borde ni sombra: solo cambio de tono.
- Números en cifras tabulares; «—» siempre visible.

## Colors

Paleta casi monocroma de grises fríos con un único azul de acción; el verde y el rojo solo dan significado (mejor dato, a favor, en contra, oferta).

### Primary
- **Azul Acción** (acento): todos los botones principales («Ver en Amazon»), enlaces de texto, enlace «Comparador» de la cabecera, contador, anillo de foco y las barras de valoración por criterio. Al pasar el ratón pasa a **Azul Acción Profundo** (acento-hover). Su versión **Azul Niebla** (acento-suave) es el halo del buscador con foco.

### Neutral
- **Blanco Escaparate** (fondo): fondo general, cabecera fija y bandas alternas.
- **Gris Vitrina** (banda): bandas del escaparate, tarjetas, botón secundario y chips.
- **Gris Vitrina Pulsado** (banda-2): el mismo elemento gris al pasar el ratón.
- **Casi Negro** (texto): titulares y texto principal; también el relleno del botón o pestaña seleccionada.
- **Grafito** (texto-2): entradillas, menú, etiquetas de tablas.
- **Gris Nota** (texto-3): fechas, notas al pie, «Orientativo», migas. Cumple 4.5:1 sobre blanco y sobre banda.
- **Línea** (linea) y **Línea Suave** (linea-suave): filetes de 1px que separan filas de tabla, bloques de la ficha y la cabecera. Nunca rodean una tarjeta.

### Colores de significado
- **Verde Mejor** (verde / verde-suave): mejor valor de cada fila del comparador, puntos de «a favor», caja «ideal para».
- **Rojo Contra** (rojo / rojo-suave): puntos de «en contra», caja «no ideal para», chapa de descuento.
- **Amarillo Ejemplo** (aviso-fondo / aviso-texto): marca de producto «Ejemplo», aviso de ejemplo y texto resaltado del buscador.

### Colores de gráfico
Los productos en el radar y el comparador se distinguen con la lista COLORES de `tools/build_site.py`: #0066cc, #d9480f, #2b8a3e, #ae3ec9, #0c8599, #5c5f66. Son colores de datos: solo pintan series del radar y el punto de color junto al nombre de cada columna.

### Named Rules
**La Regla de la Tinta Única.** Todo lo que se pulsa es azul acento, y el azul acento solo se usa para lo que se pulsa (y para las barras de valoración). No hay un segundo color de acción.

**La Excepción de Temporada.** Solo con `<body class="navidad">` (fechas en `esquema.json > sitio > temporada`): franja roja con raya verde y blanca, guirnalda y nieve suave en la portada, antetítulo rojo con estrella dorada y chapas de rebaja en rojo lleno. Todo vive en el bloque «Temporada» al final de `styles.css`; fuera de esas fechas la web vuelve a la Tinta Única. Lo que se pulsa sigue siendo azul, salvo el enlace «Rebajas» del menú y el de la franja.

**Páginas de marca (6/12/2026, dibujo A aprobado: `.superpowers/brainstorm/paginas-marca-2026-12-05/dibujo.html`).**
- El logo de la marca, con su color y sin caja ni fondo, es el título (h1) de su página: 44 px los anchos, 56 px los medios y 64 px los cuadrados, con el nombre al lado.
- La fila de sus productos usa los tintes de categoría, como la fila de la portada.
- «Otras marcas» es el mismo carrusel de la portada.
- Ningún color nuevo.

**Logos de las marcas (5/12/2026, el propietario eligió la opción B del dibujo `.superpowers/brainstorm/marcas-2026-12-05/dibujo-marcas.html`).** En el bloque «Marcas» de la portada (y, desde el 6/12, en las páginas de marca): cada botón lleva el logo de la marca con su color (Sony, en Casi Negro porque viene en blanco). Segunda vuelta (5/12/2026, captura del propietario: «quita los números y hazlo todo de un tamaño, un poco más grandes los logos»): sin número, botones iguales en rejilla de 6 (3 en el móvil), de 76px de alto (64px en el móvil); logo de 32px de alto, 28px si es algo ancho y 20px si es muy ancho, para que pesen igual. El nombre va en el `alt` de la imagen y en el `title`. Sabido y aceptado: TP-Link (azul clarito) y Razer (verde chillón) contrastan poco con el gris de la pastilla. Una marca sin logo sale con su nombre.

**Marcas que se pasan de lado, pie nuevo y Contacto (5/12/2026, dibujo aprobado: `.superpowers/brainstorm/pie-y-carrusel-2026-12-05/dibujo.html`, sacado de capturas del propietario).** Marcas: tarjetas de Gris Vitrina de 170×110 (130×90 en el móvil). **Desde el 5/12/2026, carrusel centrado** (dibujo A aprobado: `.superpowers/brainstorm/marcas-carrusel-2026-12-05/dibujo.html`): la del centro entera, las de al lado a 0,5 y el resto a 0,2, sin agrandar ninguna; movimiento de 500 ms y opacidad de 300 ms; sin fin; los dos bordes se funden con el blanco (máscara, no un degradado de adorno: aprobado con el dibujo). Debajo, centrados: flecha redonda blanca con borde, un punto por marca (gris claro; el actual, alargado y gris oscuro), otra flecha y un botón de pausa sin borde; en el móvil, sin flechas. Pasa sola cada 3 s (lo pidió el propietario) y se para con el ratón o el foco encima. Pie: arriba, logo grande a la izquierda y, a la derecha, «Contacto», «Cómo elegimos» y los iconos de redes (dibujo de línea, en gris oscuro); en medio, entre dos rayas finas, las cifras y los enlaces legales; abajo, los avisos de Amazon. Contacto: rejilla de tarjetas de Gris Vitrina con un dibujo de línea de 56px y el tema debajo (2 por fila en el móvil). Ojo: `.temas`/`.tema` son los grupos de datos de la ficha; los de Contacto se llaman `.contacto-temas`/`.contacto-tema`.

**Buscador, botones especiales, redes y pie oscuro (5/12/2026, dibujo aprobado: `.superpowers/brainstorm/componentes-2026-12-05/dibujo.html`; detalle y licencias en `03-guia/diseno-componentes-2026-12-05.md`).** Ideas de recetas MIT que pegó el propietario, pasadas a nuestro aspecto. Tres excepciones aprobadas con el dibujo, solo en su pieza: el degradado de Instagram (es su color), el brillo del botón de gotas y las sombras y el brillo del botón de metal.
- **Pie oscuro** (#080706) en todas las páginas: frase blanca de 36px y botón de metal «Síguenos en TikTok» (WebGL2, `assets/metal.js`, se carga al acercarse; sin WebGL2, pastilla negra con borde fino); filete #1f1f1f; logo en blanco, lema y redes; columnas Categorías (en dos), Nexora y Legal; cifras y ©; avisos de Amazon. Texto #a3a3a3 y #94a3b8. Las filas suben y aparecen una tras otra (0,5 s, 0,1 s entre filas; sin movimiento si el sistema lo pide).
- **Redes:** círculos blancos de 50px con el dibujo gris; al pasar el ratón se llenan desde abajo del color de la red (TikTok negro, Instagram su degradado, YouTube rojo) y sale su nombre encima en una pastilla del mismo color.
- **Gotas:** solo «Ver precio en Amazon» de la ficha. Al pasar el ratón (o con el foco), brillo azul claro desde abajo y dos gotas que caen y se apagan.

**Tintes de la portada (4/12/2026, petición del propietario: «un poco de color manteniendo lo minimalista»).** Solo en la portada y siempre planos, sin degradados ni sombras:
- «¿Cuánto quieres gastar?» (solo con precios) sobre **Cielo** (#eef4fd; #dfeafa al pasar el ratón), con botones y barra de precio en blanco.
- La **nota** va en pastilla Verde Mejor (verde-suave con texto verde) en la lista, las tarjetas y las comparativas.
- «Mejor nota» va sobre banda gris a todo el ancho, en dos columnas (1-5 y 6-10), con la nota bajo el nombre y el primero en blanco. Desde el 5/12/2026 sin el recuadro verde de la nota: la explicación está en «Cómo funciona», paso 2.
- Cada sección tiene su tinte claro y su tinta (`TINTES_SECCION` en `tools/build_site.py`; 12 desde el 5/12/2026): informática #e9f7f8/#0b7285, gaming #f4eefc/#7b3fc4, accesorios de informática #eef2f6/#475569, telefonía #eef1fe/#3b4cca, relojes y wearables #ebf7f0/#1a7f37, televisión #fdeef1/#c2185b, belleza y salud #fbeefa/#a21caf, hogar #fff4e6/#b35c00, oficina #f7f5e4/#7c6a0a, sonido #f3effe/#6b3fd4, fotografía #edf4ff/#1f5fbf, otras #f2f2f4/#6e6e73. Se usan en la fila de arriba, el mosaico de categorías y las tarjetas de guías y comparativas; la misma tinta marca cada categoría en el menú (cuadradito). Las fotos de fondo blanco se funden con `mix-blend-mode: multiply`; si algo las aísla (un `filter`), el tinte va también detrás de ellas.
- Los tintes no son colores de acción: lo que se pulsa sigue siendo azul (Tinta Única), incluido el círculo «vs» de las comparativas.

**Escala de la nota en los filtros (4/12/2026).** Las barras de «Notas por criterio» van en cinco tramos de color plano, de 0 a 10: #e5534b, #f0883e, #e3b341, #8cc152, #2f9e57. La parte que queda por debajo del mínimo elegido se apaga con un velo blanco. Solo se usan en esas barras.

**La Regla de los Colores de Datos.** Los colores de COLORES identifican productos en gráficos; nunca se usan en botones, fondos, titulares ni chapas.

## Typography

**Display Font:** Geist (con -apple-system, Segoe UI, Roboto, sans-serif)
**Body Font:** Geist, la misma familia

**Character:** Una sola sans moderna y neutra, servida desde la propia web (archivos geist-latin.woff2 y geist-latin-ext.woff2 en `plantilla/`). La personalidad sale del tamaño y del interletrado negativo en titulares, no de una segunda familia.

### Hierarchy
- **Display** (600, clamp 2–3.25rem, 1.08): nombre del producto en cada banda del escaparate. Nunca mayor que el titular de la página.
- **Headline** (600, clamp 2.25–3.75rem, 1.08): h1 de cada página; en la ficha baja a clamp 2.1–3.25rem.
- **Section** (600, clamp 1.6–2.25rem, 1.08): h2 de secciones; en bloques de la ficha clamp 1.5–2rem.
- **Title** (600, 1.15rem): nombres en tarjetas, tarjetas de categoría, h3.
- **Lead** (400, clamp 1.1–1.3rem, 1.45, máx. 60ch): entradillas bajo el h1.
- **Body** (400, 17px; 16px en móvil; 1.5): texto general. Texto de análisis a 1.06rem, 1.6, máx. 68ch.
- **Label** (400–500, 0.8125–0.9375rem): fechas, notas al pie, meta de tarjeta, migas, pie.
- **Score** (500, 3.25rem, -0.04em): nota grande del editor en la ficha, siempre «X,X/10» con el «/10» pequeño y gris.
- **Nota a mano** (600, en azul, inclinada): solo las 2 notas de la parte de arriba de la portada («Toca uno y mira su ficha», «Gratis para ti»). La eligió el propietario el 5/12/2026 («A mano»). Caveat (licencia OFL) cuando esté `plantilla/caveat.woff2`; mientras, la letra a mano del ordenador (Ink Free, Segoe Print, Bradley Hand). La única excepción a «una sola familia».

### Named Rules
**La Regla de las Cifras Tabulares.** Precios, notas y celdas de tablas usan cifras tabulares para que los números queden alineados en columna.

**La Regla del Titular Apretado.** Titulares con peso 600, interlineado 1.08 e interletrado negativo (-0.028em, -0.035em en el escaparate), con equilibrado de líneas. Nada de mayúsculas forzadas.

## Layout

Contenedor central de 1120px de ancho máximo con 20px de margen a cada lado (16px en móvil). Textos largos (avisos, «cómo elegimos») a 720px.

La portada (5/12/2026, boceto aprobado con las recetas del propietario) es una columna de bloques: parte de arriba en un marco de 1440×940 que cabe en la pantalla (titular de 88, notas a mano en azul, fila curva de tarjetas y el buscador en un aro de rayas azul); luego el mosaico de categorías (5 columnas, filas de 200px, piezas de 24px de radio; 2 columnas en móvil), «Cómo funciona» (pestañas en una caja de 32px de radio y, al lado, una tarjeta de cristal flotando: blanco al 62 %, desenfoque de 24px), «Mejor nota» sobre gris, las cifras (3 columnas en una caja blanca de 32px de radio) y las tarjetas de guías y comparativas (3 columnas; 2 en tableta; 1 en móvil). Todos con la misma cabecera centrada: pastilla azul suave, título de 2,1–3rem en 700 y una frase en gris. Bloques con 88px de aire arriba y abajo. Nada se mueve con «reducir movimiento».

La ficha usa dos columnas (1.15fr / 1fr, 56px de hueco) con la imagen fija al hacer scroll; a menos de 900px pasa a una columna. El cuerpo del análisis va a 820px centrado, con bloques separados 72px por un filete.

Puntos de corte: 1100px (menú en desplegable con botón «Menú»), 900px (ficha y franja de confianza a una columna), 760px (móvil: tarjetas con miniatura a la derecha, barra de compra fija abajo, pestañas del comparador deslizables), 430px (el enlace Comparar queda solo con su dibujo). Todo lo que se toca mide al menos 44px en móvil.

## Elevation & Depth

Sistema plano. La profundidad se da con tono: blanco frente a gris #f5f5f7, y gris un paso más oscuro al pasar el ratón. Los separadores son filetes de 1px.

### Shadow Vocabulary
- **Aviso flotante** (`box-shadow: 0 8px 24px rgba(0, 0, 0, .18)`): solo el aviso oscuro que aparece abajo al añadir un producto al comparador, porque flota sobre la página.

### Named Rules
**La Regla del Tono, no el Marco.** Una tarjeta o caja se separa del fondo cambiando de gris, nunca con borde ni sombra. La única sombra del sistema es la del aviso flotante.

## Shapes

Tres radios: 18px (radio) para tarjetas, bandas de valoración, cajas de pros y contras e imágenes grandes; 12px (radio-peq) para cajas pequeñas, miniaturas y avisos; forma de pastilla (980px) para botones, buscador, chips, pestañas, chapas y contador. El anillo de foco es de 2px azul con 3px de separación y esquinas de 8px.

Los dibujos son SVG trazados a mano en el código: logotipo (cuadrado casi negro con una N blanca), flecha de enlace externo (ICONO_EXT), flecha fina «›» hecha con CSS tras los enlaces «Ver más», círculos con marca de verificación o guion en pros y contras, y el contorno de cámara gris (dibujo-pendiente) para las fotos que faltan.

## Components

### Buttons
Sobrios y redondos, como los de una tienda de tecnología.
- **Shape:** pastilla completa (980px), alto mínimo 44px.
- **Primary** («Ver en Amazon» en tarjetas y fichas; «Ver el análisis» en el escaparate): fondo acento, texto blanco, peso 500; si sale de la web, con la flecha ICONO_EXT detrás. Tamaños grande (50px, escaparate) y pequeño (36px, tarjetas; 44px en móvil).
- **Regla del análisis primero:** en el escaparate el botón principal es «Ver el análisis»; «Ver en Amazon» va al lado como secundario.
- **Hover / Focus:** el fondo oscurece a acento-hover en 0.2s; foco con anillo azul de 2px.
- **Secondary** («Comparar»): fondo gris banda (blanco dentro de una tarjeta gris), texto casi negro; hover banda-2.
- **Seleccionado:** fondo casi negro y texto blanco (Comparar activo, pestaña de categoría pulsada).
- **Sin enlace:** «Enlace pendiente» en gris, sin poder pulsarse.
- **Enlace con flecha** («Ver el análisis ›»): texto azul 500 con flecha fina CSS; subrayado al pasar el ratón.

### Chips
- **Style:** pastilla gris banda, 40px (44px en móvil), con casilla nativa teñida de azul.
- **State:** marcado = fondo Casi Negro (texto) y letra blanca, igual que las pestañas, los botones de uso y «En el comparador»: todo lo elegido se marca igual.
- **Chapas:** pastillas pequeñas de 0.75rem: blanca (versiones), roja suave (descuento «−X %»), amarilla (Ejemplo).

### Cards / Containers
- **Corner Style:** 18px.
- **Background:** gris banda; banda-2 al pasar el ratón.
- **Shadow Strategy:** ninguna (ver Elevation & Depth).
- **Border:** ninguno.
- **Internal Padding:** 20px (22–28px en tarjetas de categoría y guía).
- **Contenido de la tarjeta de producto:** imagen 4:3 a sangre (solo si hay foto propia; sin foto la tarjeta es solo texto, sin hueco gris), nombre, nota «X,X/10», marca, «para qué sirve» (en lenguaje llano; el resumen técnico queda en la ficha), precio con «Orientativo · fecha» o «Precio sin confirmar» en gris, y los botones Amazon + Comparar. En móvil la foto pasa a una miniatura cuadrada de 92px a la derecha.

### Inputs / Fields
- **Buscadores (todos, 5/12/2026):** pastilla blanca con borde linea de 1,5px (44px; 58px el de la portada). El texto de ayuda va dentro como etiqueta; al escribir o con el foco, sube al borde en una pastilla azul con letra blanca, el borde se pone azul, entra una lupa redonda azul y sale la ✕ girando. En la caja «Comparar» de la ficha, sin borde propio.
- **Selector de orden:** pastilla gris banda de 40px sin borde.
- **Interruptor «Solo con precio confirmado»:** casilla nativa teñida de Casi Negro, 44px de zona táctil, junto al selector de orden en las categorías.

### Filtros (4/12/2026, ideas de phantom-node y PcComponentes con nuestro aspecto)
- **Barra de arriba del listado:** botón «Filtros» en pastilla blanca con borde Casi Negro y contador azul; buscador «Buscar en…» (el de todos, arriba); atajos en pastillas blancas con borde linea (el elegido, fondo Casi Negro y letra blanca); «Ordenar:» a la derecha con el selector gris banda. En el móvil, en columna y sin el botón ni el selector (los sustituye la barra de abajo).
- **Panel:** buscador de filtros (el de todos); grupos separados por filetes.
- **Casillas en lista:** casilla nativa azul a la izquierda y el número en Gris Nota a la derecha. Las vacías desaparecen.
- **Árbol de categorías:** sangría de 22px por nivel; el padre a medias muestra la casilla azul con «–». En la página de un apartado las filas son enlaces con una casilla dibujada (azul con ✓ el actual, azul con «–» su categoría).
- **Nota Nexora en pastillas:** blancas con borde linea; la elegida, fondo acento-suave, borde y letra azules (es un filtro, no una nota: por eso no va en verde).
- **Grupos de datos:** plegados (`details`), con el nombre del dato y un contador azul de filtros puestos.
- **Barra del móvil (≤900px):** fija abajo, blanca con filete; «Ordenar» (botón secundario) y «Filtrar · N» (botón principal azul). Deja 76px de hueco al final del listado para no tapar la última tarjeta.

### Navigation
- **Cabecera:** blanca, fija arriba, 52px, filete inferior linea-suave. Logo a la izquierda y, a su lado, el botón «Categorías» (pastilla gris banda con tres rayas; Casi Negro mientras está abierto). A la derecha, «Comparador» en azul con contador redondo azul.
- **Menú de categorías (5/12/2026, opción 1 elegida por el propietario):** panel blanco a todo el ancho bajo la cabecera. A la izquierda, sobre gris banda, las 12 categorías con el cuadradito de su tinta (la de la página actual, en blanco y 600). A la derecha, el título de la elegida, «Ver los N productos de …» y sus subcategorías en 3 columnas, con su número en Gris Nota; las vacías, en gris con la pastilla «Pronto»; los títulos de grupo, en mayúsculas pequeñas Gris Nota. Se abre al pulsar; en ordenador cambia de categoría al pasar el ratón; se cierra con Escape o pulsando fuera.
- **Móvil (≤1100px):** botón de texto «Menú» que abre el mismo panel a pantalla completa: primero las 12 en filas con filete; al tocar una, «‹ Todas las categorías» y sus subcategorías en filas. Al final, Rebajas (si las hay) y Comparador. Abierto, tapa la barra fija de abajo. Enlace Comparar con dibujo de columnas.
- **Pastillas de subcategorías:** bajo el título de cada categoría y subcategoría, todas las de esa categoría (la actual en Casi Negro); las vacías, con borde de puntos, texto gris y «Pronto».
- **Pie:** oscuro desde el 5/12/2026 (ver «Buscador, botones especiales, redes y pie oscuro»).

### Banda del escaparate (componente propio)
Un producto a todo el ancho y centrado: nombre en Display, «para qué sirve», línea con nota del editor y precio («Orientativo · fecha»), «Ideal para» y «No es para ti si», botones «Ver el análisis» (principal) + «Ver en Amazon» (secundario), y debajo la foto (16:9, máx. 720px) o, si no hay foto propia, la caja de valoración: barras finas de 4px por criterio (relleno acento sobre linea-suave) con su número, «No aplica» en gris cuando el criterio no tiene sentido para ese producto, y una nota con enlace a «Qué mide cada criterio». Las bandas alternan gris y blanco; la caja interior y el botón secundario toman el tono contrario.

### Radar y tabla del comparador
Radar SVG solo cuando hay varias series (comparador y guías): malla y ejes en Línea, series casi sin relleno (6% de su color de COLORES) con trazo de 2.25px para que se lean al superponerse. La ficha de un producto usa solo las barras por criterio (dos columnas; una en móvil) y un desplegable «¿Qué mide cada criterio?». La tabla compara con primera columna fija, filetes suaves, el mejor valor en verde con un punto, «—» en Gris Nota cuando falta el dato y «No aplica» en Gris Nota cuando el criterio no tiene sentido; la leyenda va en la celda de arriba a la izquierda. En móvil (≤760px) el nombre de cada fila va encima de sus valores, para que quepan 2–3 productos sin deslizar.

## Do's and Don'ts

### Do:
- **Do** usar el azul acento (#0066cc) para cada botón de acción y cada enlace, y solo para eso (además de las barras de valoración).
- **Do** separar zonas alternando blanco (fondo) y gris (banda), y marcar el hover con banda-2.
- **Do** mostrar «—» cuando un dato no está confirmado, en tablas, leyendas y fichas.
- **Do** acompañar cada precio de «orientativo» y la fecha de revisión («Orientativo · 30/11/2026»).
- **Do** usar el contorno de cámara gris (ficha) o la caja de valoración (escaparate) mientras no haya fotos propias en `fotos/<id>-1.jpg`; en tarjetas y comparador, sin foto no se pinta hueco.
- **Do** explicar las palabras técnicas en la ficha (desplegable «Palabras técnicas de esta ficha», desde `datos/esquema.json > glosario`).
- **Do** dibujar los iconos como SVG en el código (ICONO_LOGO, ICONO_EXT, flechas CSS).
- **Do** hacer los cambios de diseño en `plantilla/` (styles.css, app.js) o en `tools/build_site.py` y regenerar con `python tools/build_site.py`; la carpeta `sitio/` se genera sola.
- **Do** mantener toda zona táctil en al menos 44px en móvil.

### Don't:
- **Don't** añadir un segundo color de acción ni usar los colores de COLORES fuera de los gráficos.
- **Don't** usar degradados, texturas ni sombras de adorno; la única sombra es la del aviso flotante.
- **Don't** poner bordes ni sombras alrededor de tarjetas o cajas: cambia el tono.
- **Don't** poner etiquetas pequeñas tipo «antetítulo» encima de los titulares.
- **Don't** usar emojis ni símbolos de texto como iconos.
- **Don't** usar fotos, textos ni reseñas copiados de Amazon.
- **Don't** inventar precios, datos técnicos, notas ni valoraciones de clientes para rellenar un hueco.
- **Don't** editar a mano los HTML de `sitio/`: se pierden al volver a generar la web.

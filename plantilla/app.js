/* Nexora Tech · comportamiento
   Lee window.__DB__ (generado por tools/build_site.py). Todo el contenido
   importante ya está en el HTML; esto solo añade: menú móvil, galería,
   buscador, ordenar, contador del comparador y el propio comparador. */
(function () {
  "use strict";

  // De qué red viene la visita (?de=tiktok): los botones de Amazon usan el ID de seguimiento de esa red
  // y los enlaces de la web conservan «?de=» al navegar. No se guarda nada en el navegador.
  (function () {
    var meta = document.querySelector('meta[name="nexora-ids"]');
    var m = /[?&]de=([a-z0-9-]+)/.exec(location.search);
    if (!meta || !m) return;
    var ids; try { ids = JSON.parse(meta.content); } catch (err) { return; }
    // Solo las redes apuntadas en esquema.json (7/12/2026, análisis de seguridad F301): «?de=constructor»
    // u otros nombres internos de JavaScript no cuentan, así nunca se quita la etiqueta de afiliado.
    var red = m[1], tag = Object.prototype.hasOwnProperty.call(ids, red) ? ids[red] : null;
    if (typeof tag !== "string" || !/^[\w-]+-21$/.test(tag)) return;
    function ajustar(a) {
      if (!a || !a.href) return;
      var url; try { url = new URL(a.href, location.href); } catch (err) { return; }
      if (/(^|\.)amazon\.es$/.test(url.hostname)) {
        url.searchParams.set("tag", tag);
        a.href = url.toString();
      } else if (url.origin === location.origin && /\.html$|\/$/.test(url.pathname) && !url.searchParams.has("de")) {
        url.searchParams.set("de", red);
        a.href = url.toString();
      }
    }
    // Al pulsar (también los enlaces que se pintan después: buscador, comparador...)
    ["click", "auxclick", "contextmenu"].forEach(function (ev) {
      document.addEventListener(ev, function (e) { ajustar(e.target.closest && e.target.closest("a[href]")); }, true);
    });
  })();

  // Temporada (Navidad) y rebajas con fecha de fin: pasada la fecha se quitan solas (la decoración y el tachado),
  // aunque la web no se haya vuelto a generar. Al cargar, en toda la página; después, también en las tarjetas que
  // pinta el buscador, que llegan más tarde (quitarCaducado(rej), revisión del 5/12/2026).
  function hoyISO() {
    var d = new Date(), dos = function (n) { return (n < 10 ? "0" : "") + n; };
    return d.getFullYear() + "-" + dos(d.getMonth() + 1) + "-" + dos(d.getDate());
  }
  function quitarCaducado(raiz) {
    var hasta = document.body && document.body.getAttribute("data-temporada-hasta");
    if (hasta && hoyISO() > hasta) {
      if (raiz === document) document.body.className = "";
      Array.prototype.forEach.call(raiz.querySelectorAll("[data-temporada]"), function (x) { x.hidden = true; });
    }
    Array.prototype.forEach.call(raiz.querySelectorAll("[data-oferta-hasta]"), function (x) {
      if (x.getAttribute("data-oferta-hasta") >= hoyISO()) return;
      Array.prototype.forEach.call(x.querySelectorAll(".precio-antes, .chapa-oferta, .oferta-hasta"), function (y) { y.remove(); });
    });
  }
  quitarCaducado(document);

  var DB = window.__DB__ || { productos: [], categorias: [] };
  // Precios apagados (esquema.json > sitio > mostrar_precios: false): db.js no los trae y no se enseñan.
  var SIN_PRECIOS = DB.precios === false;
  var TXT_AMAZON = SIN_PRECIOS ? "Ver precio en Amazon" : "Ver en Amazon";
  var CLAVE = "nexora-comparar";
  var COLORES = ["#0066cc", "#d9480f", "#2b8a3e", "#ae3ec9", "#0c8599", "#5c5f66"];

  function safe(nombre, fn) {
    try { fn(); } catch (err) { if (window.console) console.warn("[" + nombre + "]", err); }
  }
  function $(sel, raiz) { return (raiz || document).querySelector(sel); }
  function $$(sel, raiz) { return Array.prototype.slice.call((raiz || document).querySelectorAll(sel)); }
  function esc(t) {
    return String(t == null ? "" : t).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function porId(id) { for (var i = 0; i < DB.productos.length; i++) if (DB.productos[i].id === id) return DB.productos[i]; return null; }
  function cat(id) { for (var i = 0; i < DB.categorias.length; i++) if (DB.categorias[i].id === id) return DB.categorias[i]; return null; }
  // Secciones del menú y sus apartados. El comparador compara dentro de un apartado.
  // También con el id de antes del 5/12/2026 («antes»: #sec=moviles lleva a Telefonía).
  function seccion(id) { var ss = DB.secciones || []; for (var i = 0; i < ss.length; i++) if (ss[i].id === id || (ss[i].antes || []).indexOf(id) !== -1) return ss[i]; return null; }
  function apartado(id) {
    var ss = DB.secciones || [];
    for (var i = 0; i < ss.length; i++) for (var j = 0; j < ss[i].apartados.length; j++)
      if (ss[i].apartados[j].id === id) return { a: ss[i].apartados[j], s: ss[i] };
    return null;
  }
  function euros(v) {
    if (v == null) return "Consultar precio";
    var s = v.toFixed(2).split(".");
    var ent = s[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return (s[1] === "00" ? ent : ent + "," + s[1]) + " €";
  }
  function num(v) { return v == null ? "—" : String(v).replace(".", ","); }
  function imgMini(src) { return /-pendiente\.svg$/.test(src || "") ? "assets/img/pendiente-mini.svg" : src; }
  function notaTxt(v) { return v == null ? "—" : Number(v).toFixed(1).replace(".", ","); } // nota general: siempre un decimal
  function fechaES(iso) { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || ""); return m ? m[3] + "/" + m[2] + "/" + m[1] : ""; }
  var ICONO_EXT = '<svg class="icono-ext" viewBox="0 0 12 12" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 2.5h5.5V8M9.5 2.5 2.5 9.5"/></svg>';
  // Precio con la misma forma que bloque_precio() de build_site.py (lo usa el comparador).
  function precioHTML(p) {
    if (SIN_PRECIOS) return "";
    if (p.precio == null) return '<p class="precio precio-sin">Precio sin confirmar</p>';
    // La decide build_site.py (en_oferta): fecha «Hasta» o precio de 7 días o menos.
    var oferta = p.oferta && p.precio_antes > p.precio && !(p.oferta_hasta && p.oferta_hasta < hoyISO());
    return '<p class="precio"><span class="precio-actual">' + euros(p.precio) + "</span>" +
      (oferta ? '<s class="precio-antes">' + euros(p.precio_antes) + '</s><span class="chapa chapa-oferta">−' +
        Math.round(100 * (p.precio_antes - p.precio) / p.precio_antes) + " %</span>" +
        (p.oferta_hasta ? '<span class="oferta-hasta">Oferta hasta el ' + fechaES(p.oferta_hasta) + "</span>" : "") : "") +
      '<span class="precio-nota">Orientativo · ' + fechaES(p.precio_fecha) + "</span></p>";
  }
  // Para buscar sin importar tildes ni mayúsculas («camara» encuentra «Cámara»).
  // Marcas de acento (U+0300 a U+036F), escritas con números: así el código no lleva letras raras
  var ACENTOS = new RegExp("[" + String.fromCharCode(0x300) + "-" + String.fromCharCode(0x36f) + "]", "g");
  function plano(t) {
    t = String(t == null ? "" : t).toLowerCase();
    return t.normalize ? t.normalize("NFD").replace(ACENTOS, "") : t;
  }

  /* --- selección del comparador (guardada en el navegador) -------------- */
  var memoria = []; // por si el navegador no deja guardar (modo privado)
  function leerSel() {
    var v = memoria;
    try { v = JSON.parse(localStorage.getItem(CLAVE) || "[]"); } catch (e) { /* sin almacenamiento */ }
    // Solo productos que siguen existiendo y sin repetidos.
    return (Array.isArray(v) ? v : []).filter(function (x, i, a) { return porId(x) && a.indexOf(x) === i; });
  }
  function guardarSel(lista) {
    memoria = lista.slice();
    try { localStorage.setItem(CLAVE, JSON.stringify(lista)); } catch (e) { /* modo privado */ }
    pintarContador(lista);
  }
  function pintarContador(lista) {
    $$("[data-contador]").forEach(function (el) {
      el.textContent = lista.length;
      el.hidden = lista.length === 0;
    });
    // En pantallas estrechas el menú va plegado: este acceso queda siempre a la vista.
    $$("[data-comparar-movil]").forEach(function (el) {
      el.hidden = lista.length === 0;
      el.setAttribute("aria-label", "Comparador: " + lista.length + (lista.length === 1 ? " producto elegido" : " productos elegidos"));
    });
    $$("[data-comparar]").forEach(function (b) {
      var dentro = lista.indexOf(b.getAttribute("data-comparar")) !== -1;
      b.classList.toggle("activo", dentro);
      b.textContent = dentro ? "En el comparador" : (b.closest(".ficha") ? "Añadir al comparador" : "Comparar");
      if (dentro) b.title = "Pulsa para quitarlo del comparador"; else b.removeAttribute("title");
    });
    pintarBandeja(lista);
  }

  /* --- barra fija del comparador: los elegidos del apartado, a mano en cualquier página --- */
  var bandeja = null, MAX_BANDEJA = 4;
  function apartadoDePagina(lista) {
    var l = $("[data-listado][data-apartado]");
    if (l) return l.getAttribute("data-apartado");
    var f = $("[data-ficha]"), p = f && porId(f.getAttribute("data-ficha"));
    if (p && p.ap) return p.ap;
    var ultimo = lista.length ? porId(lista[lista.length - 1]) : null; // si no, el último que se añadió
    return ultimo ? ultimo.ap : null;
  }
  function pintarBandeja(lista) {
    if ($("[data-comparador]") || !document.body) return; // en el propio comparador no hace falta
    var ap = apartadoDePagina(lista);
    var suyos = lista.filter(function (x) { var p = porId(x); return p && p.ap === ap; });
    if (!bandeja) {
      if (!suyos.length) return;
      bandeja = document.createElement("section");
      bandeja.className = "bandeja";
      bandeja.setAttribute("aria-label", "Productos elegidos para comparar");
      document.body.appendChild(bandeja);
      bandeja.addEventListener("click", function (ev) {
        var q = ev.target.closest ? ev.target.closest("[data-bandeja-quitar]") : null;
        if (q) { guardarSel(leerSel().filter(function (x) { return x !== q.getAttribute("data-bandeja-quitar"); })); return; }
        if (ev.target.closest && ev.target.closest("[data-bandeja-vaciar]")) {
          var dejar = leerSel().filter(function (x) { var p = porId(x); return !p || p.ap !== bandeja._ap; });
          guardarSel(dejar);
          avisar("Comparador vaciado.");
          return;
        }
        if (ev.target.closest && ev.target.closest("[data-bandeja-plegar]")) {
          var plegada = !bandeja.classList.contains("plegada");
          bandeja.classList.toggle("plegada", plegada);
          try { sessionStorage.setItem("nexora-bandeja-plegada", plegada ? "1" : ""); } catch (e) { /* nada */ }
          pintarBandeja(leerSel());
        }
      });
      try { if (sessionStorage.getItem("nexora-bandeja-plegada")) bandeja.classList.add("plegada"); } catch (e) { /* nada */ }
    }
    bandeja._ap = ap;
    bandeja.hidden = !suyos.length;
    document.body.classList.toggle("con-bandeja", !!suyos.length);
    if (!suyos.length) { bandeja.innerHTML = ""; return; }
    var a = apartado(ap), nombreAp = a ? a.a.nombre : "Comparador";
    var plegada = bandeja.classList.contains("plegada");
    var minis = suyos.slice(0, MAX_BANDEJA).map(function (id) {
      var p = porId(id);
      return '<li><a class="bandeja-prod" href="producto-' + esc(id) + '.html"><img src="' + esc(imgMini(p.img)) + '" alt="" width="48" height="36"><span>' + esc(p.nombre) + "</span></a>" +
        '<button type="button" class="bandeja-quitar" data-bandeja-quitar="' + esc(id) + '" aria-label="Quitar ' + esc(p.nombre) + ' del comparador"><svg class="ico" aria-hidden="true" focusable="false"><use href="#i-cerrar"/></svg></button></li>';
    }).join("");
    for (var i = suyos.length; i < 2; i++) minis += '<li class="bandeja-hueco"><span>Añade otro para comparar</span></li>';
    var mas = suyos.length > MAX_BANDEJA ? '<li class="bandeja-mas">+' + (suyos.length - MAX_BANDEJA) + "</li>" : "";
    var ir = suyos.length >= 2
      ? '<a class="btn btn-prim btn-peq" href="comparador.html#c=' + suyos.map(encodeURIComponent).join(",") + '">Comparar ' + suyos.length + "</a>"
      : '<span class="btn btn-prim btn-peq btn-off" aria-disabled="true">Comparar</span>';
    bandeja.innerHTML = '<div class="bandeja-dentro envoltura">' +
      '<button type="button" class="bandeja-titulo" data-bandeja-plegar aria-expanded="' + (plegada ? "false" : "true") + '">' +
      '<svg class="ico" aria-hidden="true" focusable="false"><use href="#i-vs"/></svg><span><b>Comparador</b><small>' + esc(nombreAp) + " · " + suyos.length +
      (suyos.length === 1 ? " elegido" : " elegidos") + "</small></span></button>" +
      (plegada ? "" : '<ul class="bandeja-lista">' + minis + mas + "</ul>") +
      '<div class="bandeja-acciones">' + (plegada ? "" : '<button type="button" class="enlace-boton" data-bandeja-vaciar>Vaciar</button>') + ir + "</div></div>";
  }

  /* --- aviso breve (se lee también con lector de pantalla) -------------- */
  var aviso = null, avisoTimer = null;
  function avisar(texto, enlace) {
    if (!aviso) return;
    clearTimeout(avisoTimer);
    aviso.innerHTML = '<p>' + esc(texto) + (enlace ? ' <a href="' + esc(enlace.href) + '">' + esc(enlace.texto) + "</a>" : "") + "</p>";
    aviso.classList.add("visible");
    avisoTimer = setTimeout(cerrarAviso, 7000);
  }
  function cerrarAviso() {
    if (!aviso) return;
    if (aviso.contains(document.activeElement)) { avisoTimer = setTimeout(cerrarAviso, 3000); return; }
    aviso.classList.remove("visible");
    // Se vacía al terminar de ocultarse, para que su enlace no se pueda enfocar.
    avisoTimer = setTimeout(function () { if (!aviso.classList.contains("visible")) aviso.innerHTML = ""; }, 400);
  }
  safe("aviso", function () {
    aviso = document.createElement("div");
    aviso.className = "aviso-comp";
    aviso.setAttribute("role", "status");
    aviso.setAttribute("aria-live", "polite");
    document.body.appendChild(aviso);
    aviso.addEventListener("mouseenter", function () { clearTimeout(avisoTimer); });
    aviso.addEventListener("mouseleave", function () { avisoTimer = setTimeout(cerrarAviso, 3000); });
  });

  /* --- menú de categorías (7/12/2026, opción 3 del dibujo: tarjetas con foto) ---------- */
  /* Ordenador: «Categorías» abre las 12 tarjetas a la izquierda; al pasar por una, sus subcategorías a la derecha
     (al pulsarla, lleva a su página). Móvil: «Menú» enseña las 12; al tocar una, sus subcategorías, con
     «‹ Todas las categorías» para volver. Se cierra con Escape o al tocar fuera. */
  safe("menu", function () {
    var mega = $("[data-mega]");
    if (!mega) return;
    var botones = $$("[data-mega-btn], [data-menu]");
    var movil = window.matchMedia("(max-width: 1100px)");
    var cats = $$("[data-mega-cat]", mega);
    function panel(id) {
      $$("[data-mega-panel]", mega).forEach(function (p) { p.hidden = p.getAttribute("data-mega-panel") !== id; });
      cats.forEach(function (a) { a.classList.toggle("activa", a.getAttribute("data-mega-cat") === id); });
    }
    var fotosPuestas = false;
    function poner(abierto) {
      if (abierto && !fotosPuestas) {  /* las fotos del menú no se bajan hasta que se abre (llevan data-src) */
        fotosPuestas = true;
        $$("img[data-src]", mega).forEach(function (img) { img.src = img.getAttribute("data-src"); img.removeAttribute("data-src"); });
      }
      mega.classList.toggle("abierto", abierto);
      mega.classList.remove("en-sub");
      botones.forEach(function (b) { b.setAttribute("aria-expanded", abierto ? "true" : "false"); });
      if (abierto && cats.length) {
        var activa = mega.getAttribute("data-activa");
        var hay = cats.some(function (a) { return a.getAttribute("data-mega-cat") === activa; });
        panel(hay ? activa : cats[0].getAttribute("data-mega-cat"));
      }
    }
    botones.forEach(function (b) {
      b.addEventListener("click", function () { poner(!mega.classList.contains("abierto")); });
    });
    cats.forEach(function (a) {
      var id = a.getAttribute("data-mega-cat");
      a.addEventListener("mouseenter", function () { if (!movil.matches) panel(id); });
      a.addEventListener("focus", function () { if (!movil.matches) panel(id); });
      a.addEventListener("keydown", function (ev) {  /* ordenador: Flecha derecha pasa al panel de esta categoría */
        if (movil.matches || ev.key !== "ArrowRight") return;
        panel(id);
        var p = $("[data-mega-panel]:not([hidden]) a[href]", mega);
        if (p) { ev.preventDefault(); p.focus(); }
      });
      a.addEventListener("click", function (ev) {
        if (!movil.matches) return;
        ev.preventDefault();
        panel(id);
        mega.classList.add("en-sub");
        var der = $(".mega-dentro", mega), volver = $("[data-mega-volver]:not([hidden])", $("[data-mega-panel]:not([hidden])", mega) || mega);
        if (der) der.scrollTop = 0;
        if (volver) volver.focus();
      });
    });
    $$("[data-mega-volver]", mega).forEach(function (b) {
      b.addEventListener("click", function () {
        mega.classList.remove("en-sub");
        var a = $(".mega-cat.activa", mega), der = $(".mega-dentro", mega);
        if (der) der.scrollTop = 0;
        if (a) a.focus();
      });
    });
    mega.addEventListener("keydown", function (ev) {  /* ordenador: Flecha izquierda en el panel vuelve a la tarjeta */
      if (movil.matches || ev.key !== "ArrowLeft" || !ev.target.closest || !ev.target.closest("[data-mega-panel]")) return;
      var a = $(".mega-cat.activa", mega);
      if (a) { ev.preventDefault(); a.focus(); }
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key !== "Escape" || !mega.classList.contains("abierto")) return;
      poner(false);
      var b = $(movil.matches ? "[data-menu]" : "[data-mega-btn]");
      if (b) b.focus();
    });
    document.addEventListener("click", function (ev) {
      if (!mega.classList.contains("abierto") || mega.contains(ev.target)) return;
      if (botones.some(function (b) { return b.contains(ev.target); })) return;
      poner(false);
    });
  });

  /* --- marcas de la portada: carrusel centrado (5/12/2026, dibujo A aprobado) --- */
  /* La del centro entera, las de al lado a 0,5 y el resto a 0,2 (styles.css, .centrado). Sin fin: tres copias de la fila
     (las de fuera, aria-hidden) y, al salir de la del medio, salto sin animación a la misma marca del medio.
     Mandos: flechas, puntos, teclado (← → Inicio Fin Intro), arrastre y pinchar una de al lado (viene al centro; la del
     centro abre su búsqueda). Pasa sola cada 3 s; se para con el ratón o el foco encima, fuera de la pantalla y con «Pausar».
     Con «reducir movimiento», sin animaciones ni paso solo. Un paso pedido durante el movimiento se guarda (el último). */
  safe("carrusel", function () {
    var PASO_SOLO = 3000;
    var quieto = !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);
    var PAUSA = '<path d="M9 6v12M15 6v12"/>', SEGUIR = '<path d="M8 5.5v13l10.5-6.5z"/>';
    $$("[data-carrusel]").forEach(function (c) {
      var ventana = $(".marcas-ventana", c), pista = $(".marcas", c), mandos = $(".carrusel-mandos", c), vivo = $("[data-carrusel-vivo]", c);
      var reales = pista ? $$(".marca", pista) : [], N = reales.length;
      if (!ventana || !mandos || !vivo || N < 2) return;
      var nombres = reales.map(function (a) { return a.getAttribute("title") || a.textContent.trim(); });
      var antes = document.createDocumentFragment(), despues = document.createDocumentFragment();
      reales.forEach(function (a) {
        [antes, despues].forEach(function (f) {
          var copia = a.cloneNode(true);
          copia.setAttribute("aria-hidden", "true");
          f.appendChild(copia);
        });
      });
      pista.insertBefore(antes, pista.firstChild);
      pista.appendChild(despues);
      var items = $$(".marca", pista);
      items.forEach(function (a) { a.tabIndex = -1; a.draggable = false; });
      // Las que están fuera de la ventana también, ya cargadas: si no, entrarían en blanco.
      $$("img", pista).forEach(function (img) { img.loading = "eager"; img.draggable = false; });
      ventana.tabIndex = 0;
      ventana.setAttribute("role", "group");
      ventana.setAttribute("aria-roledescription", "carrusel");
      ventana.setAttribute("aria-label", "Marcas: cambia con las flechas y abre la del centro con Intro");
      var izq = $('[data-flecha="-1"]', mandos), der = $('[data-flecha="1"]', mandos), puntos = $$("[data-punto]", mandos), pausa = $("[data-pausa]", mandos);
      mandos.hidden = false;
      c.classList.add("centrado");

      var idx = N, moviendo = false, pendiente = null, x = 0, relojFin = null, relojSolo = null;
      var parado = quieto, encima = false, dentro = false, visible = true, arr = null, ignorarClic = false;
      function real(i) { return ((i % N) + N) % N; }
      function cercano(k) { // de las tres copias, la más cercana a la actual
        var mejor = k;
        [k + N, k + 2 * N].forEach(function (cand) { if (Math.abs(cand - idx) < Math.abs(mejor - idx)) mejor = cand; });
        return mejor;
      }
      function resolver(p) { return p.real != null ? cercano(p.real) - idx : p.paso; }
      function pintar() {
        items.forEach(function (el, i) {
          var d = Math.abs(i - idx);
          el.classList.toggle("activa", d === 0);
          el.classList.toggle("vecina", d === 1);
        });
        puntos.forEach(function (b, k) {
          if (k === real(idx)) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current");
        });
      }
      function colocar() {
        var el = items[idx];
        x = ventana.clientWidth / 2 - el.offsetLeft - el.offsetWidth / 2;
        pista.style.transform = "translate3d(" + x + "px,0,0)";
      }
      function sinAnim(fn) { c.classList.add("sin-anim"); fn(); void pista.offsetWidth; c.classList.remove("sin-anim"); }
      function corre() { return !parado && !encima && !dentro && visible && !arr && !document.hidden; }
      function programar() {
        clearTimeout(relojSolo);
        if (corre()) relojSolo = setTimeout(function () { pedir({ paso: 1 }, false); }, PASO_SOLO);
      }
      // usuario: lo pidió alguien (se anuncia a los lectores de pantalla); el paso solo no se anuncia.
      function pedir(p, usuario) {
        if (moviendo) { pendiente = { p: p, usuario: usuario }; return; }
        mover(resolver(p), usuario);
      }
      function mover(paso, usuario) {
        if (!paso) { colocar(); programar(); return; }
        idx = Math.max(0, Math.min(3 * N - 1, idx + paso));
        pintar();
        if (usuario) vivo.textContent = "Marca " + (real(idx) + 1) + " de " + N + ": " + nombres[real(idx)];
        if (quieto) { colocar(); asentar(); return; }
        moviendo = true;
        colocar();
        clearTimeout(relojFin);
        relojFin = setTimeout(asentar, 650); // por si no llega transitionend
      }
      function asentar() {
        clearTimeout(relojFin);
        moviendo = false;
        if (idx < N || idx >= 2 * N) { // salió de la copia del medio
          idx = N + real(idx);
          sinAnim(function () { pintar(); colocar(); });
        }
        if (pendiente) { var q = pendiente; pendiente = null; mover(resolver(q.p), q.usuario); return; }
        programar();
      }
      pista.addEventListener("transitionend", function (ev) {
        if (ev.target === pista && ev.propertyName === "transform" && moviendo) asentar();
      });

      izq.addEventListener("click", function () { pedir({ paso: -1 }, true); });
      der.addEventListener("click", function () { pedir({ paso: 1 }, true); });
      puntos.forEach(function (b, k) { b.addEventListener("click", function () { pedir({ real: k }, true); }); });
      function pintarPausa() {
        pausa.setAttribute("aria-label", parado ? "Pasar las marcas solas" : "Pausar las marcas");
        $("svg", pausa).innerHTML = parado ? SEGUIR : PAUSA;
      }
      if (quieto) pausa.hidden = true;
      pausa.addEventListener("click", function () { parado = !parado; pintarPausa(); programar(); });

      // Pinchar: la de al lado viene al centro; la del centro abre su búsqueda (el enlace, sin tocar).
      ventana.addEventListener("click", function (ev) {
        if (ignorarClic) { ignorarClic = false; ev.preventDefault(); ev.stopPropagation(); return; }
        var a = ev.target.closest ? ev.target.closest(".marca") : null;
        if (!a || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
        var i = items.indexOf(a);
        if (i !== idx) { ev.preventDefault(); pedir({ paso: i - idx }, true); }
      }, true);
      ventana.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") { ev.preventDefault(); items[idx].click(); return; }
        var p = ev.key === "ArrowRight" ? { paso: 1 } : ev.key === "ArrowLeft" ? { paso: -1 } :
          ev.key === "Home" ? { real: 0 } : ev.key === "End" ? { real: N - 1 } : null;
        if (!p) return;
        ev.preventDefault();
        pedir(p, true);
      });

      // Arrastre (ratón y dedo). touch-action: pan-y deja subir y bajar la página.
      ventana.addEventListener("dragstart", function (ev) { ev.preventDefault(); });
      ventana.addEventListener("pointerdown", function (ev) {
        ignorarClic = false;
        if (moviendo || ev.button > 0) return;
        arr = { id: ev.pointerId, x0: ev.clientX, y0: ev.clientY, base: x, activo: false };
      });
      ventana.addEventListener("pointermove", function (ev) {
        if (!arr || ev.pointerId !== arr.id) return;
        var dx = ev.clientX - arr.x0, dy = ev.clientY - arr.y0;
        if (!arr.activo) {
          if (Math.abs(dx) > 8 && Math.abs(dx) > Math.abs(dy)) {
            arr.activo = true;
            clearTimeout(relojSolo);
            try { ventana.setPointerCapture(ev.pointerId); } catch (e) { /* sin captura */ }
            c.classList.add("arrastrando");
          } else if (Math.abs(dy) > 8) { arr = null; programar(); return; } else return;
        }
        pista.style.transform = "translate3d(" + (arr.base + dx) + "px,0,0)";
      });
      function soltar(ev, cancelado) {
        if (!arr || ev.pointerId !== arr.id) return;
        var a = arr;
        arr = null;
        if (!a.activo) { programar(); return; }
        c.classList.remove("arrastrando");
        ignorarClic = !cancelado;
        var dx = ev.clientX - a.x0;
        if (!cancelado && Math.abs(dx) > ventana.clientWidth / 5) mover(dx < 0 ? 1 : -1, true);
        else { colocar(); programar(); } // vuelve al centro
      }
      ventana.addEventListener("pointerup", function (ev) { soltar(ev, false); });
      ventana.addEventListener("pointercancel", function (ev) { soltar(ev, true); });
      ventana.addEventListener("scroll", function () { ventana.scrollLeft = 0; }); // el foco no debe correr la fila

      // El paso solo se para con el ratón encima de las marcas, con el foco en ellas, fuera de la pantalla y con la pestaña oculta.
      ventana.addEventListener("pointerenter", function (ev) { if (ev.pointerType === "mouse") { encima = true; programar(); } });
      ventana.addEventListener("pointerleave", function (ev) { if (ev.pointerType === "mouse") { encima = false; programar(); } });
      ventana.addEventListener("focusin", function () { dentro = true; programar(); });
      ventana.addEventListener("focusout", function () { dentro = false; programar(); });
      document.addEventListener("visibilitychange", programar);
      if (window.IntersectionObserver) {
        new IntersectionObserver(function (es) { visible = es[es.length - 1].isIntersecting; programar(); }).observe(c);
      }

      // Siempre centrado: al cambiar el tamaño y al cargar la letra y los logos.
      function recolocar() { if (!arr) sinAnim(colocar); }
      if (window.ResizeObserver) new ResizeObserver(recolocar).observe(ventana);
      else window.addEventListener("resize", recolocar);
      if (document.fonts && document.fonts.ready) document.fonts.ready.then(recolocar);
      $$("img", pista).forEach(function (img) { if (!img.complete) img.addEventListener("load", recolocar); });

      pintar();
      pintarPausa();
      sinAnim(colocar);
      programar();
    });
  });

  /* --- buscadores (5/12/2026, dibujo aprobado): la ✕ borra y la lupa busca ------------------- */
  /* Lo demás (la etiqueta que sube, la lupa que entra) es CSS: styles.css > .busca. La ✕ avisa con un «input»
     a quien escucha el campo (portada, listados, filtros, marcas y comparador), como si se hubiera borrado a mano. */
  // Portada · parte de arriba (5/12/2026, dibujo aprobado; idea de la receta «Reelmark hero»). Diez tarjetas altas que pasan
  // solas de derecha a izquierda (50 unidades/s), se pueden arrastrar (siguen al dedo y siguen un poco al soltar) y se ven
  // como el interior de un cilindro. Se paran con el ratón encima, con el foco dentro, con el botón de pausa y con
  // «reducir movimiento». Con el teclado, la tarjeta con foco viene al centro.
  safe("hero", function () {
    var hero = document.querySelector("[data-hero]");
    if (!hero) return;
    var fila = hero.querySelector("[data-hero-fila]");
    if (!fila) return;   // 6/12/2026: una marca con menos de 3 productos con nota y foto no lleva fila
    var cartas = Array.prototype.slice.call(fila.querySelectorAll(".hero-carta"));
    if (!cartas.length) return;
    fila.classList.add("viva");   // sin JavaScript, las tarjetas se quedan en una fila normal (styles.css)
    var dentros = cartas.map(function (c) { return c.querySelector(".hero-carta-dentro"); });
    var pausaBtn = hero.querySelector("[data-hero-pausa]");
    var N = cartas.length, PASO = 196, LARGO = N * PASO, VEL = 50;
    var quieto = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var s = 0, empuje = 0, objetivo = null, pausado = quieto, encima = false, foco = false, visible = true;
    var arr = null, ultimo = 0, k = 1, W = 1440, C = 720, R = 706, Hc = 220, corriendo = false;

    function medir() {
      var movil = window.innerWidth <= 820;
      W = movil ? 640 : 1440; C = W / 2; R = movil ? 306 : 706;
      hero.style.setProperty("--arriba", Math.max(0, hero.getBoundingClientRect().top + window.scrollY) + "px");
      k = fila.clientWidth / W;
      Hc = fila.clientHeight / k / 2;
      fila.style.setProperty("--k", k + "px");
    }
    function esquina(x, y) { return x.toFixed(1) + " " + y.toFixed(1); }
    function dibujar() {
      for (var i = 0; i < N; i++) {
        var t = (((i * PASO - s) % LARGO) + LARGO) % LARGO - LARGO / 2;
        var x = C + t * (1 + 0.083 * Math.pow(t / R, 2));
        var d = Math.abs(x - C) / R;
        var c = cartas[i];
        // Muy lejos del centro no se dibuja (6/12/2026, páginas de marca): con 14 tarjetas o más, la de detrás volvía enorme
        // por el otro lado en el móvil. En la portada (10 tarjetas) esas ya quedan fuera de la pantalla: no cambia nada.
        if (d > 3) { c.style.opacity = "0"; c.style.pointerEvents = "none"; continue; }
        var w = 170 + 48 * d * d;
        var xl = x - w / 2, xr = x + w / 2;
        var hl = 280 + 92 * Math.pow(Math.abs(xl - C) / R, 2.6);
        var hr = 280 + 92 * Math.pow(Math.abs(xr - C) / R, 2.6);
        var H = Math.max(hl, hr), hmin = Math.min(hl, hr);
        var yc = Hc - 12 * d * d;
        // Fuera de la pantalla: transparente, pero se puede alcanzar con el teclado (al tener el foco, viene al centro)
        if (xr * k < -40 || xl * k > fila.clientWidth + 40) { c.style.opacity = "0"; c.style.pointerEvents = "none"; continue; }
        c.style.opacity = ""; c.style.pointerEvents = "";
        var pw = w * k, ph = H * k, r = 15 * k;
        var tl = (H - hl) / 2 * k, tr = (H - hr) / 2 * k, br = (H + hr) / 2 * k, bl = (H + hl) / 2 * k;
        var st = (tr - tl) / pw, sb = (br - bl) / pw;
        c.style.width = pw + "px";
        c.style.height = ph + "px";
        c.style.transform = "translate3d(" + (xl * k).toFixed(1) + "px," + ((yc - H / 2) * k).toFixed(1) + "px,0)";
        c.style.clipPath = "path('M " + esquina(0, tl + r) + " Q " + esquina(0, tl) + " " + esquina(r, tl + st * r) +
          " L " + esquina(pw - r, tr - st * r) + " Q " + esquina(pw, tr) + " " + esquina(pw, tr + r) +
          " L " + esquina(pw, br - r) + " Q " + esquina(pw, br) + " " + esquina(pw - r, br - sb * r) +
          " L " + esquina(r, bl + sb * r) + " Q " + esquina(0, bl) + " " + esquina(0, bl - r) + " Z')";
        var dn = dentros[i];
        dn.style.top = ((H - hmin) / 2 * k) + "px";
        dn.style.height = (hmin * k) + "px";
      }
    }
    function paso(ahora) {
      if (!visible || document.hidden) { corriendo = false; return; }
      var dt = Math.min((ahora - ultimo) / 1000, 0.05); ultimo = ahora;
      if (!arr) {
        if (objetivo !== null) {
          var falta = ((objetivo - s) % LARGO + LARGO * 1.5) % LARGO - LARGO / 2;
          if (Math.abs(falta) < 0.5) { s = objetivo; objetivo = null; } else s += falta * Math.min(1, dt * 8);
        } else {
          s += empuje * dt;
          empuje *= Math.pow(0.05, dt);   // pierde un 95 % por segundo
          if (Math.abs(empuje) < 1) empuje = 0;
          if (!pausado && !encima && !foco) s += VEL * dt;
        }
      }
      dibujar();
      requestAnimationFrame(paso);
    }
    function arrancar() {
      if (corriendo || !visible || document.hidden) return;
      corriendo = true; ultimo = performance.now(); requestAnimationFrame(paso);
    }

    // Arrastrar: sigue al dedo 1:1 y, al soltar, sigue un poco con la velocidad que llevaba
    var movido = false;
    fila.addEventListener("pointerdown", function (e) {
      if (e.button !== 0) return;
      arr = { x: e.clientX, y: e.clientY, s: s, t: performance.now(), vx: 0, lx: e.clientX, decidido: false, id: e.pointerId };
      movido = false; objetivo = null; empuje = 0;
    });
    fila.addEventListener("pointermove", function (e) {
      if (!arr || e.pointerId !== arr.id) return;
      var dx = e.clientX - arr.x;
      if (!arr.decidido) {
        if (Math.abs(dx) < 8 && Math.abs(e.clientY - arr.y) < 8) return;
        if (Math.abs(e.clientY - arr.y) > Math.abs(dx)) { arr = null; return; }   // es mover la página
        arr.decidido = true; movido = true; fila.classList.add("arrastrando");
        try { fila.setPointerCapture(e.pointerId); } catch (err) {}
      }
      var ahora = performance.now(), dtm = Math.max(ahora - arr.t, 1);
      arr.vx = 0.7 * arr.vx + 0.3 * ((e.clientX - arr.lx) / dtm * 1000);
      arr.t = ahora; arr.lx = e.clientX;
      s = arr.s - dx / k;
      if (!corriendo) dibujar();
    });
    function soltar(e) {
      if (!arr) return;
      if (arr.decidido) empuje = -arr.vx / k;
      arr = null; fila.classList.remove("arrastrando");
    }
    fila.addEventListener("pointerup", soltar);
    fila.addEventListener("pointercancel", soltar);
    fila.addEventListener("click", function (e) { if (movido) { e.preventDefault(); e.stopPropagation(); movido = false; } }, true);
    fila.addEventListener("dragstart", function (e) { e.preventDefault(); });

    // Ratón encima o foco dentro: se para; con el teclado, la tarjeta con foco viene al centro
    fila.addEventListener("pointerenter", function (e) { if (e.pointerType === "mouse") encima = true; });
    fila.addEventListener("pointerleave", function () { encima = false; });
    fila.addEventListener("focusin", function (e) {
      foco = true;
      var i = cartas.indexOf(e.target.closest(".hero-carta"));
      if (i >= 0) { objetivo = ((i * PASO - LARGO / 2) % LARGO + LARGO) % LARGO; if (quieto) { s = objetivo; objetivo = null; dibujar(); } }
      fila.scrollLeft = 0; hero.scrollLeft = 0;
    });
    fila.addEventListener("focusout", function () { foco = false; });
    if (pausaBtn) pausaBtn.addEventListener("click", function () {
      pausado = !pausado;
      pausaBtn.setAttribute("aria-label", pausado ? "Pasar los productos solos" : "Pausar los productos");
      pausaBtn.innerHTML = pausado
        ? '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"/></svg>'
        : '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M9 6v12M15 6v12"/></svg>';
    });
    if (pausaBtn) pausaBtn.hidden = quieto;   // sale oculto en el HTML: sin JavaScript no hace nada

    if (window.IntersectionObserver) new IntersectionObserver(function (es) { visible = es[es.length - 1].isIntersecting; arrancar(); }).observe(fila);
    document.addEventListener("visibilitychange", arrancar);
    if (window.ResizeObserver) new ResizeObserver(function () { medir(); dibujar(); }).observe(fila);
    else window.addEventListener("resize", function () { medir(); dibujar(); });
    s = -LARGO / 2 + 4.5 * PASO;   // al entrar, dos tarjetas a cada lado del centro
    medir(); dibujar(); arrancar();

    // Entrada, una vez: sello, las dos líneas del título (salen del desenfoque), la frase, la fila, el buscador, los trazos y las notas
    // Las páginas de marca (data-sin-entrada, 6/12/2026) salen quietas, con todo a la vista.
    if (quieto || !document.documentElement.animate || hero.hasAttribute("data-sin-entrada")) return;
    function entra(sel, marcos, retraso, dur) {
      Array.prototype.forEach.call(hero.querySelectorAll(sel), function (el, i) {
        el.animate(marcos, { duration: dur || 700, delay: retraso + i * 120, easing: "cubic-bezier(.2,.7,.2,1)", fill: "backwards" });
      });
    }
    entra(".hero-sello", [{ opacity: 0, transform: "scale(.8)" }, { opacity: 1, transform: "scale(1)" }], 80, 500);
    entra(".hero-titulo span", [{ opacity: 0, transform: "translateY(28px)", filter: "blur(12px)" }, { opacity: 1, transform: "none", filter: "blur(0)" }], 200, 800);
    entra(".hero-sub", [{ opacity: 0, transform: "translateY(16px)" }, { opacity: 1, transform: "none" }], 520);
    entra(".hero-fila", [{ opacity: 0, transform: "translateY(60px)" }, { opacity: 1, transform: "none" }], 640, 900);
    entra(".hero-busca", [{ opacity: 0, transform: "scale(.9)" }, { opacity: 1, transform: "scale(1)" }], 900, 500);
    entra(".hero-trazo path", [{ strokeDashoffset: 1 }, { strokeDashoffset: 0 }], 1100, 700);
    entra(".hero-nota", [{ opacity: 0 }, { opacity: 1 }], 1250, 600);
  });

  // Portada · «Cómo funciona» (5/12/2026, boceto aprobado; receta «How it Works 03 Kelo»): pestañas de verdad
  // (clic, flechas, Inicio y Fin) y «Buscar ahora», que lleva al buscador de arriba.
  safe("pasos", function () {
    var tabs = $$(".paso-tab");
    if (!tabs.length) return;
    var quieto = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    function elegir(tab, foco) {
      tabs.forEach(function (t) {
        var si = t === tab, panel = document.getElementById(t.getAttribute("aria-controls"));
        t.setAttribute("aria-selected", String(si)); t.tabIndex = si ? 0 : -1;
        if (!panel) return;
        panel.hidden = !si;
        if (si && !quieto) { panel.classList.remove("entra"); void panel.offsetWidth; panel.classList.add("entra"); }
      });
      if (foco) tab.focus();
    }
    tabs.forEach(function (t, i) {
      t.addEventListener("click", function () { elegir(t); });
      t.addEventListener("keydown", function (ev) {
        var j = ev.key === "ArrowRight" ? i + 1 : ev.key === "ArrowLeft" ? i - 1 : ev.key === "Home" ? 0 : ev.key === "End" ? tabs.length - 1 : null;
        if (j === null) return;
        ev.preventDefault(); elegir(tabs[(j + tabs.length) % tabs.length], true);
      });
    });
    $$("[data-ir-buscar]").forEach(function (b) {
      b.addEventListener("click", function () {
        var q = document.getElementById("q");
        if (!q) return;
        q.scrollIntoView({ block: "center", behavior: quieto ? "auto" : "smooth" });
        setTimeout(function () { q.focus({ preventScroll: true }); }, quieto ? 0 : 450);
      });
    });
  });

  // Portada · cifras (5/12/2026, receta «Stats & Metrics Vendo»): cuentan desde 0 al llegar, una sola vez.
  // Sin IntersectionObserver o con «reducir movimiento», se quedan con su valor (ya viene escrito en el HTML).
  safe("cifras", function () {
    var nums = $$("[data-cuenta]");
    if (!nums.length || !window.IntersectionObserver) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    function contar(el) {
      var fin = Number(el.dataset.cuenta), t0 = null;
      function paso(t) {
        if (!t0) t0 = t;
        var k = Math.min((t - t0) / 1600, 1);
        el.textContent = String(Math.round(fin * (1 - Math.pow(1 - k, 3))));
        if (k < 1) requestAnimationFrame(paso);
      }
      requestAnimationFrame(paso);
    }
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (en) { if (en.isIntersecting) { io.unobserve(en.target); contar(en.target); } });
    }, { rootMargin: "0px 0px -8% 0px" });
    nums.forEach(function (n) { if (Number(n.dataset.cuenta) > 0) { n.textContent = "0"; io.observe(n); } });
  });

  // Portada · los bloques nuevos suben al llegar, uno tras otro (5/12/2026, boceto aprobado). Al terminar se quitan las
  // clases, para que cada pieza recupere sus propias transiciones. Nada con «reducir movimiento» ni sin IntersectionObserver.
  safe("sube", function () {
    if (!window.IntersectionObserver || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    var piezas = $$(".cabeza-r, .esc-vista, .esc-lista > li, .pasos-r, .cifras-r, .notas-r > *, .podio-r > li, .ranking > li");
    if (!piezas.length) return;
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (en) {
        if (!en.isIntersecting) return;
        var el = en.target;
        io.unobserve(el);
        el.classList.add("visto");
        setTimeout(function () { el.classList.remove("sube", "visto"); el.style.transitionDelay = ""; },
          900 + (parseFloat(el.style.transitionDelay) || 0) * 1000 + 100);
      });
    }, { rootMargin: "0px 0px -8% 0px" });
    piezas.forEach(function (el) {
      var i = el.parentElement ? Array.prototype.indexOf.call(el.parentElement.children, el) : 0;
      el.classList.add("sube");
      el.style.transitionDelay = Math.min(i, 9) * 0.12 + "s";
      io.observe(el);
    });
  });

  // Portada · escaparate de categorías (9/12/2026, dibujo C): al pasar el ratón o el foco por una categoría de la lista,
  // la foto grande cambia a la suya. Sin JavaScript se ve la primera y la lista funciona igual (son enlaces).
  safe("escaparate", function () {
    $$("[data-escaparate]").forEach(function (caja) {
      var piezas = $$("[data-esc]", caja);
      function activar(k) {
        piezas.forEach(function (x) { x.classList.toggle("on", x.getAttribute("data-esc") === k); });
      }
      $$(".esc-fila", caja).forEach(function (a) {
        var k = a.getAttribute("data-esc");
        a.addEventListener("mouseenter", function () { activar(k); });
        a.addEventListener("focus", function () { activar(k); });
      });
    });
  });

  // Contacto · «Copiar correo» (9/12/2026, dibujo C). Sin portapapeles no pasa nada: el correo sigue a la vista y es un enlace.
  safe("copiar", function () {
    $$("[data-copiar]").forEach(function (b) {
      var aviso = b.parentElement ? $(".contacto-copiado", b.parentElement) : null, reloj;
      b.addEventListener("click", function () {
        if (!navigator.clipboard || !navigator.clipboard.writeText) return;
        navigator.clipboard.writeText(b.getAttribute("data-copiar")).then(function () {
          if (!aviso) return;
          aviso.textContent = "Copiado";
          clearTimeout(reloj);
          reloj = setTimeout(function () { aviso.textContent = ""; }, 2500);
        }, function () {});
      });
    });
  });

  safe("buscadores", function () {
    $$(".busca").forEach(function (b) {
      var campo = $(".busca-campo", b), borrar = $(".busca-borrar", b), lupa = $(".busca-lupa", b);
      if (!campo) return;
      if (borrar) borrar.addEventListener("click", function () {
        campo.value = "";
        campo.dispatchEvent(new Event("input", { bubbles: true }));
        campo.focus();
      });
      if (lupa && lupa.type === "button") lupa.addEventListener("click", function () {
        campo.focus();
        campo.dispatchEvent(new Event("input", { bubbles: true }));
      });
    });
  });

  /* --- pie oscuro (5/12/2026, dibujo aprobado) ------------------------------------------------ */
  /* Las filas aparecen una tras otra al llegar (0,1 s entre fila y fila). El botón de metal (assets/metal.js, WebGL2)
     se carga solo cuando el pie se acerca: quien no baja hasta el final no lo descarga. */
  var VERSION_JS = ((document.currentScript && document.currentScript.src) || "").split("?v=")[1] || "";
  safe("pie", function () {
    var pie = $(".pie");
    if (!pie || !window.IntersectionObserver) return;
    var quieto = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!quieto) {
      $$("[data-sube]", pie).forEach(function (f, i) { f.style.transitionDelay = (i * 0.1) + "s"; });
      pie.classList.add("pie-anima");
      new IntersectionObserver(function (es, o) {
        if (!es.some(function (x) { return x.isIntersecting; })) return;
        pie.classList.add("pie-visto");
        o.disconnect();
      }, { threshold: 0.1 }).observe(pie);
    }
    var metal = $("[data-metal]", pie);
    if (metal && window.WebGL2RenderingContext) {
      new IntersectionObserver(function (es, o) {
        if (!es.some(function (x) { return x.isIntersecting; })) return;
        o.disconnect();
        var s = document.createElement("script");
        s.src = "assets/metal.js" + (VERSION_JS ? "?v=" + VERSION_JS : "");
        document.head.appendChild(s);
      }, { rootMargin: "400px 0px" }).observe(metal);
    }
  });

  /* --- galería de la ficha ---------------------------------------------- */
  /* --- «Vistos hace poco»: las últimas fichas abiertas, guardadas solo en este navegador --- */
  safe("vistos", function () {
    if ($("[data-pagina-marca]")) return;   // 6/12/2026: las páginas de marca no llevan «Vistos hace poco»
    var CLAVE_V = "nexora-vistos", MAX_V = 8, lista = [];
    try { lista = JSON.parse(localStorage.getItem(CLAVE_V) || "[]"); } catch (e) { lista = []; }
    if (!Array.isArray(lista)) lista = [];
    lista = lista.filter(function (x, i, a) { return porId(x) && a.indexOf(x) === i; });
    var ficha = $("[data-ficha]"), actual = ficha ? ficha.getAttribute("data-ficha") : null;
    if (actual && porId(actual)) {
      lista = [actual].concat(lista.filter(function (x) { return x !== actual; })).slice(0, MAX_V);
      try { localStorage.setItem(CLAVE_V, JSON.stringify(lista)); } catch (e) { /* modo privado */ }
    }
    // Se enseña en la portada, las secciones, los apartados y las fichas (sin repetir la ficha abierta).
    var dondeSi = ficha || $("[data-listado]") || /(^|\/)(index\.html)?$|categoria-[^/]*\.html$/.test(location.pathname);
    var main = $("main");
    var ver = lista.filter(function (x) { return x !== actual; });
    if (!dondeSi || !main || !ver.length || $("[data-comparador]")) return;
    var sec = document.createElement("section");
    sec.className = "envoltura vistos";
    sec.setAttribute("aria-labelledby", "vistos-titulo");
    sec.innerHTML = '<div class="vistos-cabeza"><h2 id="vistos-titulo">Vistos hace poco</h2>' +
      '<button type="button" class="enlace-boton" data-vistos-borrar>Borrar la lista</button></div>' +
      '<ul class="vistos-lista">' + ver.map(function (id) {
        var p = porId(id);
        return '<li><a href="producto-' + esc(id) + '.html"><img src="' + esc(imgMini(p.img)) + '" alt="" loading="lazy" width="64" height="48">' +
          '<span class="vistos-texto"><b>' + esc(p.nombre) + "</b><small>" +
          (p.nota != null ? notaTxt(p.nota) + "/10" : "Sin nota") + (SIN_PRECIOS ? "" : " · " + (p.precio != null ? esc(euros(p.precio)) : "—")) +
          "</small></span></a></li>";
      }).join("") + "</ul>";
    main.appendChild(sec);
    $("[data-vistos-borrar]", sec).addEventListener("click", function () {
      try { localStorage.setItem(CLAVE_V, JSON.stringify(actual ? [actual] : [])); } catch (e) { /* nada */ }
      sec.parentNode.removeChild(sec);
      avisar("Lista de vistos borrada.");
    });
  });

  /* --- ficha: menú de partes fijo; marca la parte que se está leyendo --- */
  safe("ficha-nav", function () {
    var nav = $("[data-ficha-nav]");
    if (!nav || !("IntersectionObserver" in window)) return;
    var enlaces = $$("a", nav), partes = enlaces.map(function (a) { return document.getElementById(a.getAttribute("href").slice(1)); });
    var visibles = {};
    function marcar() {
      var actual = null;
      for (var i = 0; i < partes.length; i++) if (partes[i] && visibles[partes[i].id]) { actual = i; break; }
      if (actual == null) return;
      enlaces.forEach(function (a, i) {
        var si = i === actual;
        a.classList.toggle("actual", si);
        if (si) { a.setAttribute("aria-current", "true"); var c = nav.firstElementChild; if (c.scrollWidth > c.clientWidth) c.scrollLeft = a.offsetLeft - 16; }
        else a.removeAttribute("aria-current");
      });
    }
    var obs = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (en) { visibles[en.target.id] = en.isIntersecting; });
      marcar();
    }, { rootMargin: "-120px 0px -55% 0px" });
    partes.forEach(function (p) { if (p) obs.observe(p); });
  });

  /* --- ficha: «Comparar» con buscador para añadir otros del mismo apartado --- */
  safe("comparar-con", function () {
    var caja = $("[data-comparar-con]");
    if (!caja) return;
    var base = caja.getAttribute("data-comparar-con"), MAX = 3, elegidos = [];
    var input = $("[data-comparar-buscar]", caja), lista = $("[data-comparar-lista]", caja);
    var zona = $("[data-comparar-elegidos]", caja), ir = $("[data-comparar-ir]", caja);
    var items = $$("li", lista);
    function pintar() {
      zona.innerHTML = elegidos.map(function (id) {
        var p = porId(id);
        return '<button type="button" class="chip chip-quitar" data-quitar-elegido="' + esc(id) + '" aria-label="Quitar ' + esc(p ? p.nombre : id) + '">' +
          esc(p ? p.nombre : id) + '<svg class="ico" aria-hidden="true" focusable="false"><use href="#i-cerrar"/></svg></button>';
      }).join("");
      ir.href = "comparador.html#c=" + [base].concat(elegidos).map(encodeURIComponent).join(",");
      ir.setAttribute("aria-disabled", elegidos.length ? "false" : "true");
      ir.classList.toggle("btn-off", !elegidos.length);
      input.hidden = elegidos.length >= MAX;
      filtrar();
    }
    function filtrar() {
      var q = plano(input.value.trim()), n = 0;
      items.forEach(function (li) {
        var a = $("a", li), id = a.getAttribute("data-sugerencia");
        var ok = elegidos.indexOf(id) === -1 && elegidos.length < MAX && (!q || plano(a.getAttribute("data-nombre")).indexOf(q) !== -1);
        li.hidden = !ok || n >= 6;
        if (ok) n++;
      });
    }
    lista.addEventListener("click", function (ev) {
      var a = ev.target.closest ? ev.target.closest("[data-sugerencia]") : null;
      if (!a) return;
      ev.preventDefault();
      elegidos.push(a.getAttribute("data-sugerencia"));
      input.value = "";
      pintar();
      if (!input.hidden) input.focus();
    });
    zona.addEventListener("click", function (ev) {
      var b = ev.target.closest ? ev.target.closest("[data-quitar-elegido]") : null;
      if (!b) return;
      elegidos = elegidos.filter(function (x) { return x !== b.getAttribute("data-quitar-elegido"); });
      pintar();
    });
    ir.addEventListener("click", function (ev) { if (!elegidos.length) { ev.preventDefault(); input.focus(); } });
    input.addEventListener("input", filtrar);
    caja.classList.add("con-js");
    pintar();
  });

  safe("galeria", function () {
    var main = $("[data-galeria-main]");
    if (!main) return;
    var botones = $$("[data-galeria-src]");
    botones.forEach(function (b, i) {
      if (i === 0) b.setAttribute("aria-current", "true");
      b.addEventListener("click", function () {
        main.src = b.getAttribute("data-galeria-src");
        botones.forEach(function (x) { x.removeAttribute("aria-current"); });
        b.setAttribute("aria-current", "true");
      });
    });
  });

  /* --- ficha «Bento vivo» (dibujo B, 7/12/2026) ---------------------------------------------------------------
     Sin JavaScript la ficha se ve entera. Aquí solo hay animación: lo que ya se ve al abrir entra con el CSS; lo que
     queda por debajo de la pantalla se esconde (clase bx-pend) y entra al llegar a ello. Las cifras cuentan hasta
     su valor. Con «reducir movimiento» no se hace nada: todo quieto y visible. Con #fin todo sale ya hecho (capturas). */
  safe("ficha-bento", function () {
    var raiz = $("[data-bx]");
    if (!raiz || !window.matchMedia) return;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    var fino = matchMedia("(hover: hover) and (pointer: fine)").matches;
    var raf = window.requestAnimationFrame.bind(window);
    var cifras = $$("[data-cifra]", raiz);
    function dec(el) { return parseInt(el.getAttribute("data-dec") || "0", 10); }
    function formatea(v, d) { return (d ? v.toFixed(d) : String(Math.round(v))).replace(".", ","); }
    function final(el) { el.textContent = formatea(parseFloat(el.getAttribute("data-cifra")), dec(el)); }
    function cuenta(el, retraso) {
      var fin = parseFloat(el.getAttribute("data-cifra")), t0 = null, dur = 1500;
      if (isNaN(fin)) return;
      el.textContent = formatea(0, dec(el));
      function paso(t) {
        if (t0 === null) t0 = t;
        var p = Math.min(1, (t - t0) / dur), k = p === 1 ? 1 : 1 - Math.pow(2, -10 * p);
        el.textContent = formatea(fin * k, dec(el));
        if (p < 1) raf(paso); else final(el);
      }
      setTimeout(function () { raf(paso); }, retraso);
    }
    function cuentaDe(card, d) { $$("[data-cifra]", card).forEach(function (c, j) { cuenta(c, d + 280 + j * 130); }); }

    // Aparecer: lo de abajo espera; lo de arriba ya entra solo (CSS) y solo hay que contar.
    var tarjetas = $$(".rev", raiz), pendientes = [];
    function revelaTodo() {
      pendientes.forEach(function (el) { el.classList.remove("bx-pend"); });
      pendientes = [];
      cifras.forEach(final);
    }
    if (location.hash === "#fin") {
      raiz.classList.add("bx-fin");
    } else {
      try {
        tarjetas.forEach(function (el) {
          if (el.getBoundingClientRect().top > innerHeight * 0.92) { el.classList.add("bx-pend"); pendientes.push(el); }
          else cuentaDe(el, parseInt(el.style.getPropertyValue("--d"), 10) || 0);
        });
        if ("IntersectionObserver" in window) {
          var io = new IntersectionObserver(function (entradas) {
            var visibles = entradas.filter(function (x) { return x.isIntersecting; }).sort(function (a, b) {
              var A = a.boundingClientRect, B = b.boundingClientRect;
              return (A.top - B.top) || (A.left - B.left);
            });
            visibles.forEach(function (x, k) {
              var el = x.target, d = k * 85;
              io.unobserve(el);
              el.style.setProperty("--d", d + "ms");
              el.classList.remove("bx-pend");
              pendientes = pendientes.filter(function (y) { return y !== el; });
              cuentaDe(el, d);
            });
          }, { threshold: 0.1, rootMargin: "0px 0px -6% 0px" });
          pendientes.forEach(function (el) { io.observe(el); });
        } else revelaTodo();
        window.addEventListener("beforeprint", revelaTodo);
      } catch (err) { revelaTodo(); }
    }

    // Brillo que sigue al puntero en cada tarjeta
    if (fino) {
      $$(".bx-card", raiz).forEach(function (c) {
        c.addEventListener("pointermove", function (e) {
          var r = c.getBoundingClientRect();
          c.style.setProperty("--mx", (e.clientX - r.left) + "px");
          c.style.setProperty("--my", (e.clientY - r.top) + "px");
        });
      });
    }

    // Foto 3D: sigue al ratón; en el móvil, gira un poco con el scroll
    var foto = $("[data-foto]", raiz), plato = $("[data-plato]", raiz);
    if (foto && plato) {
      var tx = 0, ty = 0, cx = 0, cy = 0, corre = false, visible = true;
      var pinta = function () {
        cx += (tx - cx) * 0.1; cy += (ty - cy) * 0.1;
        plato.style.transform = "perspective(1000px) rotateX(" + (-cy * 9).toFixed(2) + "deg) rotateY(" + (cx * 11).toFixed(2) + "deg) scale(" +
          (1 + (fino ? Math.min(0.025, Math.hypot(cx, cy) * 0.02) : 0)).toFixed(4) + ")";
        foto.style.setProperty("--px", cx.toFixed(3));
        foto.style.setProperty("--py", cy.toFixed(3));
        if (Math.abs(tx - cx) > 0.002 || Math.abs(ty - cy) > 0.002) raf(pinta); else corre = false;
      };
      var arranca = function () { if (!corre) { corre = true; raf(pinta); } };
      if (fino) {
        foto.addEventListener("pointermove", function (e) {
          var r = foto.getBoundingClientRect();
          tx = ((e.clientX - r.left) / r.width - 0.5) * 2;
          ty = ((e.clientY - r.top) / r.height - 0.5) * 2;
          arranca();
        });
        foto.addEventListener("pointerleave", function () { tx = 0; ty = 0; arranca(); });
      } else if ("IntersectionObserver" in window) {
        new IntersectionObserver(function (es) { visible = es[0].isIntersecting; }).observe(foto);
        var pend = false;
        var alScroll = function () {
          if (pend || !visible) return;
          pend = true;
          raf(function () {
            pend = false;
            var r = foto.getBoundingClientRect(), p = (r.top + r.height / 2) / innerHeight; // 1 abajo, 0 arriba
            ty = Math.max(-1, Math.min(1, (p - 0.5) * 2.4));
            tx = Math.sin(p * Math.PI * 2.2) * 0.9;
            arranca();
          });
        };
        window.addEventListener("scroll", alScroll, { passive: true });
        alScroll();
      }
    }

    // El botón de Amazon de arriba, con un tirón magnético suave
    if (fino) {
      $$(".bx-cab .gotas-env", raiz).forEach(function (b) {
        b.addEventListener("pointermove", function (e) {
          var r = b.getBoundingClientRect();
          b.style.transform = "translate(" + ((e.clientX - r.left - r.width / 2) * 0.12).toFixed(1) + "px," + ((e.clientY - r.top - r.height / 2) * 0.22).toFixed(1) + "px)";
        });
        b.addEventListener("pointerleave", function () { b.style.transform = ""; });
      });
    }

    // Línea de avance arriba
    var prog = $("[data-bx-progreso]", raiz);
    if (prog) {
      var pp = false;
      var avance = function () {
        if (pp) return;
        pp = true;
        raf(function () {
          pp = false;
          var h = document.documentElement.scrollHeight - innerHeight;
          prog.style.transform = "scaleX(" + (h > 0 ? Math.min(1, window.scrollY / h) : 0).toFixed(4) + ")";
        });
      };
      window.addEventListener("scroll", avance, { passive: true });
      avance();
    }
  });

  /* --- botones «comparar» en tarjetas y fichas -------------------------- */
  // Un solo escuchador para toda la página: así también funcionan los botones
  // de los resultados del buscador, que se crean después.
  // El botón solo añade o quita; el enlace «Ver comparación» va en el aviso.
  safe("botones-comparar", function () {
    document.addEventListener("click", function (ev) {
      var b = ev.target.closest ? ev.target.closest("[data-comparar]") : null;
      if (!b || $("[data-comparador]")) return;
      ev.preventDefault();
      var id = b.getAttribute("data-comparar"), p = porId(id);
      if (!p) { location.href = b.href; return; }
      // Cada apartado guarda su propia selección: añadir de otro no borra nada.
      var todos = leerSel();
      var pos = todos.indexOf(id);
      if (pos === -1) todos.push(id); else todos.splice(pos, 1);
      guardarSel(todos);
      var lista = todos.filter(function (x) { return porId(x).ap === p.ap; });
      var ap = apartado(p.ap), grupo = ap ? ap.a.nombre.toLowerCase() : "productos";
      var ver = lista.length >= 2 ? { href: "comparador.html#c=" + lista.join(","), texto: "Ver comparación" } : null;
      if (pos !== -1) avisar("Quitado del comparador: " + p.nombre + ".", ver);
      else if (lista.length === 1) avisar("Añadido al comparador: " + p.nombre + ". Añade otro de " + grupo + " para compararlos.");
      else avisar("Añadido. Tienes " + lista.length + " de " + grupo + " en el comparador.", ver);
    });
    pintarContador(leerSel());
  });

  /* --- ordenar rejilla --------------------------------------------------- */
  safe("ordenar", function () {
    var sel = $("[data-ordenar]"), rej = $("[data-rejilla]");
    if (!sel || !rej) return;
    sel.addEventListener("change", function () {
      var tarjetas = $$(".tarjeta", rej);
      var modo = sel.value;
      tarjetas.sort(function (a, b) {
        var pa = parseFloat(a.dataset.precio) || Infinity, pb = parseFloat(b.dataset.precio) || Infinity;
        var na = parseFloat(a.dataset.nota) || 0, nb = parseFloat(b.dataset.nota) || 0;
        if (modo === "precio-asc") return pa - pb;
        if (modo === "precio-desc") return (pb === Infinity ? -1 : pb) - (pa === Infinity ? -1 : pa);
        return nb - na;
      });
      tarjetas.forEach(function (t) { rej.appendChild(t); });
    });
  });

  /* --- filtro «solo con precio confirmado» -------------------------------- */
  safe("solo-precio", function () {
    var chk = $("[data-solo-precio]");
    if (!chk) return;
    chk.addEventListener("change", function () {
      $$("[data-rejilla] .tarjeta").forEach(function (t) { t.hidden = chk.checked && !t.getAttribute("data-precio"); });
      // Apartados y gamas que se quedan sin tarjetas visibles también se ocultan.
      $$("[data-grupo]").forEach(function (g) {
        g.hidden = !$$(".tarjeta", g).some(function (t) { return !t.hidden; });
      });
    });
  });

  /* --- buscador de la portada ------------------------------------------- */
  /* --- filtros de un apartado (columna izquierda; en el móvil, panel que se abre) ---
     Orden: ordenar, precio (dos tiradores), marca, datos con número (mínimo y máximo),
     datos de sí/no o de tipo (grupos por tema) y nota mínima por criterio.
     Un producto al que le falta un dato no se esconde por ese filtro mientras esté marcada
     «Incluir los que no tienen el dato». Todo se guarda en la dirección de la página. */
  safe("filtros", function () {
    var raiz = $("[data-listado]"), datosEl = $("#datos-filtros");
    if (!raiz || !datosEl) return;
    var D = JSON.parse(datosEl.textContent);
    var panel = $("[data-filtros]", raiz), rej = $("[data-rejilla-filtros]", raiz);
    var tarjetas = $$(".tarjeta", rej);
    // «Ordenar» va en la barra de arriba (y en la del móvil); en Rebajas, dentro del panel
    var orden = $("[data-f-orden]", raiz), ordenMovil = $("[data-f-orden-movil]", raiz);
    var ordenInicial = orden && orden.options.length ? orden.options[0].value : "nota"; // el primero de la lista
    var pmin = $('[data-f-precio="min"]', panel), pmax = $('[data-f-precio="max"]', panel);
    var precioDoble = $("[data-doble-precio]", panel);
    var sinDato = $("[data-f-sindato]", panel);
    var casillas = $$('input[type="checkbox"][data-f]', panel);
    var padres = $$("input[data-padre]", panel);                // árbol de categorías
    var notas = $$("input[data-f-nota]", panel);                // Nota Nexora en pastillas
    var rangos = $$('input[type="range"][data-f]', panel);      // nota mínima por criterio
    var abrirBotones = $$("[data-filtros-abrir]", raiz);
    var copiar = $("[data-filtros-copiar]", raiz);
    var barritasPrecio = $("[data-precio-barritas]", panel);
    var buscaLista = $("[data-buscar-lista]", raiz), buscaFiltro = $("[data-buscar-filtro]", panel);
    var filtroNada = $("[data-filtro-nada]", panel);
    var atajos = $$("[data-atajo]", raiz);
    var conBarraMovil = !!$("[data-barra-movil]", raiz);
    var pantallaMovil = window.matchMedia ? window.matchMedia("(max-width: 900px)") : { matches: false };

    function sinAcentos(t) { return String(t).toLowerCase().normalize("NFD").replace(ACENTOS, ""); }
    // Lo que dice una opción, sin su número: si no, buscar «5» dejaría las opciones que tienen 5 productos
    function textoOpcion(li) { return $$(".opcion-texto", li).map(function (t) { return t.textContent; }).join(" "); }

    // Marca: con muchas, buscador y caja con barra para bajar (las de más productos salen primero; lo hace build_site.py)
    var cajaMarcas = $("[data-marcas]", panel);
    var listaM = cajaMarcas ? $(".opciones", cajaMarcas) : null, buscaM = cajaMarcas ? $("[data-marca-buscar]", cajaMarcas) : null;
    if (buscaM) buscaM.addEventListener("input", function () {
      var q = sinAcentos(buscaM.value.trim());
      $$("li", listaM).forEach(function (li) {
        li.classList.toggle("no-coincide", !!q && sinAcentos(textoOpcion(li)).indexOf(q) === -1);
      });
      listaM.scrollTop = 0; // lo que encuentra, arriba de la caja
    });

    function numES(v) { return String(Math.round(v * 100) / 100).replace(".", ","); }
    function conUnidad(v, u) { return numES(v) + (u ? (u === '"' ? u : " " + u) : ""); }
    function valores(el) { return JSON.parse(el.getAttribute("data-valores")); }
    // Barra sencilla (nota mínima de un criterio)
    function inicio(r) { return r.getAttribute("data-modo") === "min" ? 0 : +r.max; }
    function rangoActivo(r) { return +r.value !== inicio(r); }
    function llevaAlgo(g) { return $$("input:checked", g).length > 0 || $$('input[type="range"][data-f]', g).some(rangoActivo); }
    function textoRango(r) {
      if (!rangoActivo(r)) return "Cualquiera";
      return (r.getAttribute("data-modo") === "min" ? "Al menos " : "Como mucho ") + conUnidad(valores(r)[+r.value], r.getAttribute("data-unidad"));
    }
    // Precio (solo si la web enseña precios): dos tiradores y dos cajas
    function extremos(dv) { return { lo: $('[data-extremo="min"]', dv), hi: $('[data-extremo="max"]', dv) }; }
    function pintarPista(lo, hi) {
      var max = +hi.max - +hi.min || 1, a = (lo.value - lo.min) / max * 100, b = (hi.value - hi.min) / max * 100;
      lo.parentNode.style.setProperty("--a", a + "%");
      lo.parentNode.style.setProperty("--b", b + "%");
    }
    function precio(input) { var v = parseFloat(String(input ? input.value : "").replace(",", ".")); return isNaN(v) ? null : v; }
    function notaMin() { var r = notas.filter(function (x) { return x.checked; })[0]; return r ? +r.value : 0; }
    function textoBusca() { return buscaLista ? buscaLista.value.trim() : ""; }
    function estado() {
      var st = { grupos: {}, rangos: [], pmin: precio(pmin), pmax: precio(pmax), sinDato: !sinDato || sinDato.checked,
                 notaMin: notaMin(), q: sinAcentos(textoBusca()) };
      casillas.forEach(function (c) {
        if (!c.checked) return;
        var k = c.getAttribute("data-f");
        (st.grupos[k] = st.grupos[k] || []).push(c.value);
      });
      rangos.forEach(function (r) { if (rangoActivo(r)) st.rangos.push({ k: r.getAttribute("data-f"), v: valores(r)[+r.value] }); });
      return st;
    }
    function valorDe(d, k) { return k === "marca" ? d.marca : d.f[k]; }
    // ¿Cumple todos los filtros? «saltar»: un grupo que no se mira (para contar sus propias opciones).
    function cumple(d, st, saltar) {
      if (st.q && sinAcentos((d.nombre || "") + " " + (d.marca || "")).indexOf(st.q) === -1) return false;
      if (st.pmin != null || st.pmax != null) {
        if (d.precio == null) { if (!st.sinDato) return false; }
        else if ((st.pmin != null && d.precio < st.pmin) || (st.pmax != null && d.precio > st.pmax)) return false;
      }
      if (st.notaMin) {
        var nn = d.f["c:_nota"];
        if (nn == null) { if (!st.sinDato) return false; }
        else if (nn < st.notaMin) return false;
      }
      for (var k in st.grupos) {
        if (k === saltar) continue;
        var v = valorDe(d, k);
        if (v == null && k !== "marca" && k !== "ap" && k !== "sec") { if (!st.sinDato) return false; continue; }
        if (st.grupos[k].indexOf(v) === -1) return false;
      }
      for (var j = 0; j < st.rangos.length; j++) {
        var r = st.rangos[j], m = d.f[r.k];
        if (m == null) { if (!st.sinDato) return false; continue; }
        if (m < r.v) return false;
      }
      return true;
    }
    function nombreOpcion(c) {
      var t = $(".opcion-texto", c.closest(".opcion"));
      var texto = t ? t.childNodes[0].textContent.trim() : c.value;
      if (c.getAttribute("data-f") === "ap" && c.closest("[data-arbol]")) return texto; // «Mandos», sin «Categoría:»
      if (c.getAttribute("data-f") === "g:gama") return texto; // «Gama alta», sin «Gama:» delante
      var caja = c.closest("[data-nombre]") || c.closest("fieldset");
      var titulo = "";
      if (caja) titulo = caja.getAttribute("data-nombre") || ($("legend", caja) ? $("legend", caja).textContent.trim() : "");
      return titulo ? titulo + ": " + texto : texto;
    }
    function activos() {
      var out = [];
      if (textoBusca()) out.push({ texto: "Busca: " + textoBusca(), quitar: function () { buscaLista.value = ""; } });
      casillas.forEach(function (c) { if (c.checked) out.push({ texto: nombreOpcion(c), quitar: function () { c.checked = false; } }); });
      if (notaMin()) out.push({ texto: "Nota Nexora: " + notaMin() + " o más", quitar: function () { notas.forEach(function (x) { x.checked = x.value === "0"; }); } });
      rangos.forEach(function (r) {
        if (rangoActivo(r)) out.push({ texto: "Nota en " + r.getAttribute("data-etiqueta").toLowerCase() + ": " + textoRango(r).toLowerCase(), quitar: function () { r.value = inicio(r); } });
      });
      if (precio(pmin) != null) out.push({ texto: "Desde " + numES(precio(pmin)) + " €", quitar: function () { pmin.value = ""; } });
      if (precio(pmax) != null) out.push({ texto: "Hasta " + numES(precio(pmax)) + " €", quitar: function () { pmax.value = ""; } });
      if (sinDato && !sinDato.checked) out.push({ texto: "Sin los que no tienen el dato", quitar: function () { sinDato.checked = true; } });
      return out;
    }
    function ordenar() {
      var modo = orden ? orden.value : "nota";
      var crit = modo.indexOf("crit-") === 0 ? "c:" + modo.slice(5) : null;
      var info = function (t) {
        var d = D[t.dataset.producto] || {}, c = crit && d.f ? d.f[crit] : null;
        return { p: d.precio, n: d.nota == null ? -1 : d.nota, f: d.nuevo || "", r: d.desc || 0, l: d.lanz || "", c: c == null ? -1 : c };
      };
      tarjetas.slice().sort(function (a, b) {
        var x = info(a), y = info(b);
        if (crit && x.c !== y.c) return y.c - x.c;
        if (modo === "lanzamiento" && x.l !== y.l) return x.l < y.l ? 1 : -1;
        if (modo === "descuento" && x.r !== y.r) return y.r - x.r;
        if (modo === "nuevo" && x.f !== y.f) return x.f < y.f ? 1 : -1;
        if (modo === "precio-asc" || modo === "precio-desc") {
          if (x.p == null && y.p != null) return 1;
          if (y.p == null && x.p != null) return -1;
          if (x.p != null && y.p != null && x.p !== y.p) return modo === "precio-asc" ? x.p - y.p : y.p - x.p;
        }
        return y.n - x.n || (x.p == null ? 1e9 : x.p) - (y.p == null ? 1e9 : y.p);
      }).forEach(function (t) { rej.appendChild(t); });
    }
    // Precio: los tiradores y las cajas van a la par
    function precioDesdeCajas() {
      if (!precioDoble) return;
      var x = extremos(precioDoble), lo = precio(pmin), hi = precio(pmax);
      x.lo.value = lo == null ? x.lo.min : Math.max(+x.lo.min, Math.min(lo, +x.lo.max));
      x.hi.value = hi == null ? x.hi.max : Math.max(+x.hi.min, Math.min(hi, +x.hi.max));
      pintarPista(x.lo, x.hi);
    }
    function precioDesdeTiradores(cual) {
      var x = extremos(precioDoble);
      if (+x.lo.value > +x.hi.value) { if (cual === x.lo) x.hi.value = x.lo.value; else x.lo.value = x.hi.value; }
      pmin.value = +x.lo.value > +x.lo.min ? x.lo.value : "";
      pmax.value = +x.hi.value < +x.hi.max ? x.hi.value : "";
    }
    var cajaActivos = $("[data-filtros-activos]", raiz);
    // Rebajas: bloques que dependen de otro (Apartado y Marca dependen de Sección): ocultos hasta
    // elegir algo arriba, y entonces solo con las opciones relacionadas. Lo que se oculta se desmarca.
    function dependientes() {
      $$("[data-depende]", panel).forEach(function (bl) {
        var claves = bl.getAttribute("data-depende").split(","), sel = {};
        claves.forEach(function (k) {
          sel[k] = casillas.filter(function (c) { return c.checked && c.getAttribute("data-f") === k; }).map(function (c) { return c.value; });
        });
        var k = claves[0], elegidos = sel[k];
        var pista = $('[data-depende-pista="' + k + '"]', panel);
        if (pista) pista.hidden = elegidos.length > 0;
        bl.hidden = !elegidos.length;
        function encaja(d) {
          return claves.every(function (kk) { return !sel[kk].length || sel[kk].indexOf(valorDe(d, kk)) !== -1; });
        }
        $$('input[type="checkbox"][data-f]', bl).forEach(function (c) {
          var kk = c.getAttribute("data-f"), rel = false;
          if (elegidos.length) for (var id in D) if (encaja(D[id]) && valorDe(D[id], kk) === c.value) { rel = true; break; }
          c.closest("li").hidden = !rel;
          if (!rel) c.checked = false;
        });
      });
    }
    function apsElegidos() {
      return casillas.filter(function (c) { return c.checked && c.getAttribute("data-f") === "ap"; }).map(function (c) { return c.value; });
    }
    // Página de una sección: la marca sigue a la categoría (data-sigue="ap") y los datos técnicos de
    // cada apartado (data-aps) salen al elegirlo; con varios, solo los que tienen en común.
    function seguirCategoria() {
      var elegidos = apsElegidos();
      $$("[data-sigue]", panel).forEach(function (bl) {
        var k = bl.getAttribute("data-sigue");
        $$('input[type="checkbox"][data-f]', bl).forEach(function (c) {
          var kk = c.getAttribute("data-f"), rel = !elegidos.length;
          if (!rel) for (var id in D) if (elegidos.indexOf(valorDe(D[id], k)) !== -1 && valorDe(D[id], kk) === c.value) { rel = true; break; }
          c.closest("li").hidden = !rel;
          if (!rel) c.checked = false;
        });
      });
      $$("[data-aps]", panel).forEach(function (g) {
        // data-solo: los filtros de un apartado, solo con él marcado; si no, los comunes a dos o más
        var lista = g.getAttribute("data-aps").split(" ");
        var ver = g.hasAttribute("data-solo") ? elegidos.length === 1 && elegidos[0] === lista[0]
          : elegidos.length >= 2 && elegidos.every(function (a) { return lista.indexOf(a) !== -1; });
        g.hidden = !ver;
        if (!ver) $$("input[data-f]", g).forEach(function (c) { c.checked = false; });
      });
      var pista = $("[data-campos-pista]", panel);
      if (pista) pista.hidden = elegidos.length > 0;
    }
    // Árbol: cada padre, marcado (todos sus hijos), a medias (algunos) o vacío; su número, la suma de sus hijos.
    function hijosDe(p) {
      var ids = p.getAttribute("data-hijos").split(" ");
      return casillas.filter(function (c) { return c.getAttribute("data-f") === "ap" && ids.indexOf(c.value) !== -1; });
    }
    function pintarArbol() {
      padres.forEach(function (p) {
        var hijos = hijosDe(p), n = hijos.filter(function (c) { return c.checked; }).length, suma = 0;
        p.checked = n > 0 && n === hijos.length;
        p.indeterminate = n > 0 && n < hijos.length;
        hijos.forEach(function (c) { var k = $("[data-cuenta]", c.closest(".opcion")); suma += k ? +k.textContent || 0 : 0; });
        var op = p.closest(".opcion"), cuenta = $("[data-cuenta-padre]", op);
        if (cuenta) cuenta.textContent = suma;
        op.classList.toggle("opcion-vacia", suma === 0 && !n);
      });
    }
    // Atajos: un toque pone exactamente su filtro (y quita los de los demás atajos); «Todos» los quita.
    var clavesAtajos = {};
    atajos.forEach(function (a) {
      try { a._f = JSON.parse(a.getAttribute("data-atajo")) || {}; } catch (e) { a._f = {}; }
      for (var k in a._f) clavesAtajos[k] = true;
    });
    function listaDe(v) { return v == null ? [] : [].concat(v).map(String); }
    function ponerAtajo(f) {
      casillas.forEach(function (c) {
        var k = c.getAttribute("data-f");
        if (clavesAtajos[k]) c.checked = listaDe(f[k]).indexOf(c.value) !== -1;
      });
      aplicar();
    }
    function pintarAtajos(st) {
      atajos.forEach(function (a) {
        var igual = true;
        for (var k in clavesAtajos) {
          if (listaDe(a._f[k]).sort().join("\u0001") !== (st.grupos[k] || []).slice().sort().join("\u0001")) { igual = false; break; }
        }
        a.setAttribute("aria-pressed", igual ? "true" : "false");
      });
    }
    atajos.forEach(function (a) { a.addEventListener("click", function () { ponerAtajo(a._f); }); });

    function aplicar() {
      dependientes();
      seguirCategoria();
      var st = estado(), visibles = 0;
      tarjetas.forEach(function (t) {
        var d = D[t.dataset.producto], ok = !d || cumple(d, st);
        t.hidden = !ok;
        if (ok) visibles++;
      });
      // Cuántos saldrían con cada opción (respetando el resto de filtros); sin productos, apagada.
      casillas.forEach(function (c) {
        var k = c.getAttribute("data-f"), n = 0;
        for (var id in D) if (valorDe(D[id], k) === c.value && cumple(D[id], st, k)) n++;
        var op = c.closest(".opcion"), cuenta = $("[data-cuenta]", op);
        if (cuenta) cuenta.textContent = n;
        op.classList.toggle("opcion-vacia", n === 0 && !c.checked);
      });
      // Si cambian las marcas que se ven (al elegir un apartado u otro filtro), la caja de marcas vuelve arriba, donde
      // están las de más productos (2.ª revisión del 5/12/2026). Al marcar una marca no cambian, y la caja no se mueve.
      if (listaM) {
        var firmaM = $$("li", listaM).map(function (li) { return li.hidden || $(".opcion-vacia", li) ? 0 : 1; }).join("");
        if (listaM._firma != null && firmaM !== listaM._firma) listaM.scrollTop = 0;
        listaM._firma = firmaM;
      }
      pintarArbol();
      pintarAtajos(st);
      // Un bloque de casillas sin ninguna opción con productos: fuera entero
      $$("fieldset.filtro, [data-grupo-filtro]", panel).forEach(function (f) {
        var ops = $$(".opcion", f);
        if (!ops.length || $("input[type=range]", f)) return;
        f.classList.toggle("filtro-sin-opciones", ops.every(function (o) { return o.classList.contains("opcion-vacia"); }));
      });
      rangos.forEach(function (r) {
        var out = r.parentNode.querySelector("output");
        if (out) out.textContent = textoRango(r);
        r.style.setProperty("--relleno", (1 - r.value / r.max) * 100 + "%");
        r.classList.toggle("activo", rangoActivo(r));
      });
      if (precioDoble) precioDesdeCajas();
      // Barritas del precio: las de los tramos que entran, en color
      if (barritasPrecio) {
        var bLo = precio(pmin), bHi = precio(pmax);
        $$("i", barritasPrecio).forEach(function (b) {
          var de = +b.getAttribute("data-de"), a = +b.getAttribute("data-a");
          b.classList.toggle("dentro", (bLo == null || a >= bLo) && (bHi == null || de <= bHi));
        });
      }
      // Grupos plegados: cuántos filtros puestos lleva cada uno
      $$("[data-grupo-filtro]", panel).forEach(function (g) {
        var n = $$("input:checked", g).length + $$('input[type="range"][data-f].activo', g).length, b = $("[data-grupo-n]", g);
        if (b) { b.hidden = !n; b.textContent = n; }
      });
      var lista = activos();
      $$("[data-filtros-total]").forEach(function (el) { el.textContent = visibles; });
      $$("[data-filtros-palabra]").forEach(function (el) { el.textContent = visibles === 1 ? "producto" : "productos"; });
      $$("[data-filtros-limpiar]", raiz).forEach(function (b) { if (!b.closest("[data-filtros-vacio]")) b.hidden = !lista.length; });
      $$("[data-filtros-n]", raiz).forEach(function (n) { n.hidden = !lista.length; n.textContent = lista.length; });
      var puestos = $("[data-filtros-puestos]", panel);
      if (puestos) { puestos.hidden = !lista.length; puestos.textContent = " · " + lista.length + (lista.length === 1 ? " puesto" : " puestos"); }
      var fF = $("[data-franja-filtros]", raiz), fP = $("[data-franja-productos]", raiz);
      if (fF) fF.textContent = lista.length + (lista.length === 1 ? " filtro" : " filtros");
      if (fP) fP.textContent = visibles + (visibles === 1 ? " producto" : " productos");
      var franja = $("[data-franja]", raiz);
      if (franja) franja.hidden = !lista.length; // sin filtros puestos no tapa los productos
      $("[data-filtros-vacio]", raiz).hidden = visibles > 0;
      if (cajaActivos) {
        cajaActivos.hidden = !lista.length;
        cajaActivos.innerHTML = lista.map(function (a, i) {
          return '<button type="button" class="chip chip-quitar" data-quitar="' + i + '" aria-label="Quitar filtro ' + esc(a.texto) + '">' + esc(a.texto) +
            '<svg class="ico" aria-hidden="true" focusable="false"><use href="#i-cerrar"/></svg></button>';
        }).join("") + (lista.length ? '<button type="button" class="enlace-boton" data-borrar-todo>Borrar todo</button>' : "") +
          // En el móvil la franja de abajo no sale (está la barra de «Ordenar» y «Filtrar»): el enlace va aquí
          (lista.length && conBarraMovil ? '<button type="button" class="enlace-boton copiar-movil" data-copiar-movil>Copiar enlace</button>' : "");
        cajaActivos._lista = lista;
      }
      if (ordenMovil && orden) ordenMovil.value = orden.value;
      ordenar();
      guardarURL();
    }
    function limpiar() {
      casillas.forEach(function (c) { c.checked = false; });
      notas.forEach(function (x) { x.checked = x.value === "0"; });
      rangos.forEach(function (r) { r.value = inicio(r); });
      if (buscaLista) buscaLista.value = "";
      if (pmin) pmin.value = "";
      if (pmax) pmax.value = "";
      if (sinDato) sinDato.checked = true;
      aplicar();
    }
    raiz.addEventListener("change", function (ev) {
      var t = ev.target;
      if (t.type === "search") return; // los buscadores van con «input»
      if (t === ordenMovil && orden) orden.value = ordenMovil.value;
      if (t.hasAttribute && t.hasAttribute("data-padre")) hijosDe(t).forEach(function (c) { c.checked = t.checked; });
      aplicar();
    });
    panel.addEventListener("input", function (ev) {
      var t = ev.target;
      if (t.type === "range" && t.closest("[data-doble-precio]")) precioDesdeTiradores(t);
      if (t.type === "range" || t.type === "number") aplicar();
    });
    if (buscaLista) buscaLista.addEventListener("input", aplicar);
    $$("[data-filtros-limpiar]", raiz).forEach(function (b) { b.addEventListener("click", limpiar); });
    if (cajaActivos) cajaActivos.addEventListener("click", function (ev) {
      if (!ev.target.closest) return;
      if (ev.target.closest("[data-borrar-todo]")) { limpiar(); return; }
      if (ev.target.closest("[data-copiar-movil]")) { copiarEnlace(); return; }
      var b = ev.target.closest("[data-quitar]");
      if (!b || !cajaActivos._lista) return;
      cajaActivos._lista[+b.getAttribute("data-quitar")].quitar();
      aplicar();
    });

    // Buscador de filtros: solo quedan los grupos y opciones que coinciden (sin acentos ni mayúsculas).
    // Los grupos plegados que coinciden se abren; al vaciarlo, vuelven a como estaban (abiertos si les
    // marcaste algo mientras buscabas). No cambia los filtros.
    if (buscaFiltro) buscaFiltro.addEventListener("input", function () {
      var q = sinAcentos(buscaFiltro.value.trim()), alguno = false;
      panel.classList.toggle("buscando-filtro", !!q);
      $$("[data-nombre]", panel).forEach(function (bl) {
        var lis = $$("li", bl);
        if (!q) {
          bl.classList.remove("no-coincide");
          lis.forEach(function (li) { li.classList.remove("no-coincide-op"); });
          if (bl.tagName === "DETAILS" && bl._antes != null) { bl.open = bl._antes || llevaAlgo(bl); bl._antes = null; }
          return;
        }
        var porNombre = sinAcentos(bl.getAttribute("data-nombre")).indexOf(q) !== -1, porOpcion = false;
        lis.forEach(function (li) {
          var si = porNombre || sinAcentos(textoOpcion(li)).indexOf(q) !== -1;
          li.classList.toggle("no-coincide-op", !si);
          if (si && !porNombre) porOpcion = true;
        });
        var coincide = porNombre || porOpcion;
        bl.classList.toggle("no-coincide", !coincide);
        if (bl.tagName === "DETAILS") {
          if (bl._antes == null) bl._antes = bl.open;
          bl.open = coincide;
        }
        if (coincide && !bl.hidden) alguno = true;
      });
      if (listaM) listaM.scrollTop = 0; // las marcas que coinciden, arriba de la caja
      if (filtroNada) filtroNada.hidden = !q || alguno;
    });

    // Panel de filtros. Ordenador: se ve de entrada y el botón «Filtros» lo esconde o lo enseña.
    // Móvil: se abre a pantalla completa y se cierra con «Ver N productos», la X o Escape.
    var quienAbrio = null;
    function poner(abierto) {
      panel.classList.toggle("abierto", abierto);
      document.body.classList.toggle("filtros-abiertos", abierto);
      abrirBotones.forEach(function (b) { if (!b.classList.contains("btn-filtros")) b.setAttribute("aria-expanded", abierto ? "true" : "false"); });
      if (abierto) { var x = $(".filtros-cerrar", panel); if (x) x.focus(); }
      else if (quienAbrio && document.activeElement && panel.contains(document.activeElement)) quienAbrio.focus();
    }
    abrirBotones.forEach(function (b) {
      b.addEventListener("click", function () {
        quienAbrio = b;
        if (pantallaMovil.matches || !b.classList.contains("btn-filtros")) { poner(!panel.classList.contains("abierto")); return; }
        var cerrado = raiz.classList.toggle("panel-cerrado");
        b.setAttribute("aria-expanded", cerrado ? "false" : "true");
      });
    });
    // Páginas de marca, móvil (6/12/2026): al cerrar el panel («Ver N productos» o la X), la página baja sola a los resultados
    var bajarAlCerrar = !!(raiz.hasAttribute("data-pagina-marca") && window.matchMedia);
    var resultados = bajarAlCerrar ? $(".listado-resultados", raiz) : null;
    $$("[data-filtros-cerrar]", panel).forEach(function (b) {
      b.addEventListener("click", function () {
        poner(false);
        if (!bajarAlCerrar || !resultados || !window.matchMedia("(max-width: 900px)").matches) return;
        var quieto = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        setTimeout(function () { resultados.scrollIntoView({ behavior: quieto ? "auto" : "smooth", block: "start" }); }, 20);
      });
    });
    document.addEventListener("keydown", function (ev) { if (ev.key === "Escape" && panel.classList.contains("abierto")) poner(false); });

    // Los filtros se guardan en la dirección (#marca=Sony&nota=8&q=mando…): el enlace se puede compartir
    // y al volver atrás desde una ficha siguen puestos. Los enlaces viejos se traducen: #c:_nota= pasa a
    // «Nota Nexora» y #modelo= (Móviles) a «Buscar en…»; lo demás que ya no existe (#n:…) se ignora.
    function aURL() {
      var partes = [], grupos = {};
      if (orden && orden.value !== ordenInicial) partes.push("orden=" + encodeURIComponent(orden.value));
      if (precio(pmin) != null) partes.push("desde=" + precio(pmin));
      if (precio(pmax) != null) partes.push("hasta=" + precio(pmax));
      if (sinDato && !sinDato.checked) partes.push("sindato=0");
      if (notaMin()) partes.push("nota=" + notaMin());
      if (textoBusca()) partes.push("q=" + encodeURIComponent(textoBusca()));
      casillas.forEach(function (c) {
        if (!c.checked) return;
        var k = c.getAttribute("data-f");
        (grupos[k] = grupos[k] || []).push(encodeURIComponent(c.value));
      });
      for (var k in grupos) partes.push(encodeURIComponent(k) + "=" + grupos[k].join(","));
      rangos.forEach(function (r) {
        if (rangoActivo(r)) partes.push(encodeURIComponent(r.getAttribute("data-f")) + "=" + valores(r)[+r.value]);
      });
      return partes.join("&");
    }
    function guardarURL() {
      var h = aURL(), dir = location.pathname + location.search + (h ? "#" + h : "");
      if (history.replaceState) history.replaceState(null, "", dir);
    }
    function cercano(vals, v, porDefecto) {
      var mejor = porDefecto, dist = Infinity;
      if (!isNaN(v)) vals.forEach(function (x, i) { if (Math.abs(x - v) < dist) { dist = Math.abs(x - v); mejor = i; } });
      return mejor;
    }
    function leerURL() {
      var h = location.hash.replace(/^#/, "");
      if (h.indexOf("=") === -1) return false; // #ap-… y otros anclas no son filtros
      var q = {};
      h.split("&").forEach(function (par) {
        var i = par.indexOf("=");
        if (i > 0) { try { q[decodeURIComponent(par.slice(0, i))] = par.slice(i + 1); } catch (e) { /* trozo roto */ } }
      });
      if (orden) orden.value = q.orden && $('option[value="' + q.orden.replace(/[^a-z0-9_-]/g, "") + '"]', orden) ? q.orden : ordenInicial;
      if (pmin) pmin.value = q.desde && !isNaN(+q.desde) ? q.desde : "";
      if (pmax) pmax.value = q.hasta && !isNaN(+q.hasta) ? q.hasta : "";
      if (sinDato) sinDato.checked = q.sindato !== "0";
      var nota = q.nota === "7" || q.nota === "8" ? q.nota : "0";
      if (nota === "0" && q["c:_nota"]) { var vieja = parseFloat(q["c:_nota"]); nota = vieja >= 8 ? "8" : vieja >= 7 ? "7" : "0"; }
      notas.forEach(function (x) { x.checked = x.value === nota; });
      // Un enlace con #nota=8 en una marca sin «8 o más» (Garmin, Soundcore): queda «Todas», sin filtro fantasma (6/12/2026)
      if (notas.length && !notas.some(function (x) { return x.checked; })) notas.forEach(function (x) { x.checked = x.value === "0"; });
      var texto = q.q || (q.modelo ? q.modelo.split(",")[0] : "");
      if (buscaLista) { try { buscaLista.value = texto ? decodeURIComponent(texto) : ""; } catch (e) { buscaLista.value = ""; } }
      casillas.forEach(function (c) {
        var v = q[c.getAttribute("data-f")], lista = [];
        if (v) v.split(",").forEach(function (x) { try { lista.push(decodeURIComponent(x)); } catch (e) { /* nada */ } });
        c.checked = lista.indexOf(c.value) !== -1;
      });
      rangos.forEach(function (r) { r.value = cercano(valores(r), parseFloat(q[r.getAttribute("data-f")]), inicio(r)); });
      // Abre los grupos que llevan algo marcado
      $$("[data-grupo-filtro]", panel).forEach(function (g) {
        if (llevaAlgo(g)) g.open = true;
      });
      return true;
    }
    window.addEventListener("hashchange", function () { if (leerURL()) aplicar(); });
    function copiarEnlace() {
      var dir = location.href;
      function hecho() { avisar("Enlace copiado. Pégalo donde quieras: se abrirá con estos mismos filtros."); }
      function aMano() {
        var t = document.createElement("textarea");
        t.value = dir; t.setAttribute("readonly", ""); t.style.position = "fixed"; t.style.opacity = "0";
        document.body.appendChild(t); t.select();
        var ok = false;
        try { ok = document.execCommand("copy"); } catch (e) { /* sin permiso */ }
        document.body.removeChild(t);
        if (ok) hecho(); else avisar("No se ha podido copiar solo. Copia la dirección de la barra del navegador.");
      }
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(dir).then(hecho, aMano);
      else aMano();
    }
    if (copiar) copiar.addEventListener("click", copiarEnlace);
    leerURL();
    raiz.classList.add("con-js");
    aplicar();
  });

  safe("buscar", function () {
    var input = $("[data-buscar]"), caja = $("[data-resultados]"), rej = $("[data-rejilla-busqueda]");
    var cuenta = $("[data-resultados-cuenta]");
    if (!input || !caja || !rej) return;
    var form = input.form;
    if (form) form.hidden = false; // sin JavaScript el buscador no sirve: queda oculto
    var originales = {};
    $$(".tarjeta").forEach(function (t) { if (!originales[t.dataset.producto]) originales[t.dataset.producto] = t; });
    // Secciones que ya tienen productos, para proponer algo si no hay resultados.
    var conProductos = DB.secciones || [];
    // Un solo molde (5/12/2026): las tarjetas las hace build_site.py y llegan en assets/tarjetas.js.
    // Se piden al tocar el buscador, no al abrir la página: quien no busca no las descarga. Mientras llegan, los
    // resultados esperan sin pintarse (un momento; con la página ya pedida, al pulsar una marca de la portada).
    // Si no llegan (sin conexión), cada resultado es su nombre con el enlace a la ficha, hasta volver al buscador.
    // Si tardan más de 4 s (red lenta o colgada), también, y al llegar salen las tarjetas (2.ª revisión del 5/12/2026).
    var pidiendo = false, sinTarjetas = false, tarda = false;
    function pedirTarjetas() {
      if (pidiendo || window.__TARJETAS__) return;
      pidiendo = true;
      tarda = false;
      var s = document.createElement("script");
      var reloj = setTimeout(function () { tarda = true; repintar(); }, 4000);
      s.src = "assets/tarjetas.js?v=" + encodeURIComponent(DB.version || "");
      s.onload = function () { clearTimeout(reloj); pidiendo = false; sinTarjetas = !window.__TARJETAS__; repintar(); };
      s.onerror = function () { clearTimeout(reloj); pidiendo = false; sinTarjetas = true; s.remove(); repintar(); };
      document.head.appendChild(s);
    }
    // Solo se vuelve a pintar lo que espera (o enseña nombres de reserva): «Sin resultados» o unas tarjetas ya
    // completas se quedan como están y no se pierde el foco.
    function repintar() {
      if (input.value.trim().length >= 2 && (rej.hasAttribute("aria-busy") || rej.querySelector(".tarjeta-espera"))) buscar();
    }
    input.addEventListener("focus", function () { sinTarjetas = false; pedirTarjetas(); }); // otro intento
    function buscar() {
      var original = input.value.trim(), q = plano(original);
      rej.innerHTML = "";
      rej.removeAttribute("aria-busy");
      if (q.length < 2) { caja.hidden = true; if (cuenta) cuenta.textContent = ""; return []; }
      var palabras = q.split(/\s+/);
      var hits = DB.productos.filter(function (p) {
        var c = cat(p.categoria);
        var texto = plano([p.nombre, p.marca, p.resumen, p.para_que, c ? c.nombre : ""].join(" "));
        return palabras.every(function (w) { return texto.indexOf(w) !== -1; });
      });
      caja.hidden = false;
      var dice = hits.length ? hits.length + (hits.length === 1 ? " resultado" : " resultados") : "Sin resultados";
      if (cuenta && cuenta.textContent !== dice) cuenta.textContent = dice; // igual: que el lector no lo repita
      if (!hits.length) {
        // Con pocas categorías se enlazan todas; con muchas, basta con una pista.
        // Sin resultados: siempre una salida a cada categoría.
        var cats = conProductos.map(function (c) {
          return '<a class="btn btn-sec btn-peq" href="categoria-' + esc(c.id) + '.html">' + esc(c.corto) + "</a>";
        }).join("");
        rej.innerHTML = '<div class="vacia"><p>No hemos encontrado nada con «' + esc(original) + "».</p>" +
          "<p>Prueba con una marca o con un uso, como «viajes» o «deporte», o entra en una categoría:</p>" +
          '<div class="vacia-cats">' + cats + "</div></div>";
        return hits;
      }
      // Todos los resultados, con la tarjeta de la página o la de tarjetas.js. Mientras llega, nada (al llegar se
      // vuelve a pintar); si no llega o tarda más de 4 s, el nombre con su enlace.
      if (!sinTarjetas) pedirTarjetas();
      var hechas = window.__TARJETAS__ || {}, espera = pidiendo && !tarda;
      if (espera && hits.some(function (p) { return !originales[p.id] && !hechas[p.id]; })) rej.setAttribute("aria-busy", "true");
      hits.forEach(function (p) {
        if (originales[p.id]) rej.appendChild(originales[p.id].cloneNode(true));
        else if (hechas[p.id]) rej.insertAdjacentHTML("beforeend", hechas[p.id]);
        else if (!espera) rej.insertAdjacentHTML("beforeend", '<p class="tarjeta-espera"><a href="producto-' + esc(p.id) + '.html">' + esc(p.nombre) + "</a></p>");
      });
      quitarCaducado(rej);
      pintarContador(leerSel());
      return hits;
    }
    input.addEventListener("input", buscar);
    // En el móvil, el teclado tapa media pantalla: subimos el buscador para
    // que los resultados aparezcan justo debajo y a la vista.
    input.addEventListener("focus", function () {
      if (!window.matchMedia || !matchMedia("(max-width: 760px)").matches) return;
      if (input.getBoundingClientRect().top < window.innerHeight * 0.3) return;
      setTimeout(function () { input.scrollIntoView({ block: "start" }); }, 250);
    });
    function verResultados() {
      var quieto = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (!caja.hidden) { input.blur(); caja.scrollIntoView({ behavior: quieto ? "auto" : "smooth", block: "start" }); }
    }
    if (form) form.addEventListener("submit", function (ev) {
      // Al pulsar Intro: muestra los resultados y cierra el teclado del móvil.
      ev.preventDefault();
      buscar();
      verResultados();
    });
    // index.html?q=Sony: llega con la búsqueda hecha. Hasta el 6/12/2026 lo usaban los botones de Marcas de la portada
    // (ahora llevan a marca-<slug>.html); se queda para los enlaces viejos y para quien enlace una búsqueda.
    var qURL = /[?&]q=([^&#]*)/.exec(location.search);
    if (qURL) {
      try { input.value = decodeURIComponent(qURL[1].replace(/\+/g, " ")).slice(0, 80); } catch (e) { /* dirección rota */ }
      buscar();
      verResultados();
    }
  });

  // Portada: «¿Cuánto quieres gastar?». Cada botón es un enlace a su apartado; con JavaScript
  // elige el apartado y la barra cuenta cuántos productos entran hasta ese precio.
  safe("presupuesto", function () {
    var caja = $("[data-presupuesto]"), botones = $$("[data-precio-ap]");
    if (!caja || !botones.length) return;
    var barritas = $("[data-barritas]", caja), tope = $("[data-tope]", caja);
    var texto = $("[data-presupuesto-texto]", caja), ver = $("[data-presupuesto-ver]", caja);
    var N_BARRAS = 10, boton = null, precios = [], pasos = [], total = 0;
    function pintar() {
      if (!pasos.length) { // apartado sin ningún precio confirmado
        texto.textContent = "Aún sin precios confirmados";
        ver.href = boton.getAttribute("href");
        ver.textContent = "Ver los " + total + " ›";
        return;
      }
      var hasta = pasos[+tope.value];
      var n = precios.filter(function (v) { return v <= hasta; }).length;
      var cuenta = n + (n === 1 ? " entra" : " entran");
      texto.innerHTML = "<b>Hasta " + esc(euros(hasta)) + "</b> · " + cuenta;
      tope.setAttribute("aria-valuetext", "Hasta " + euros(hasta) + ", " + cuenta);
      // sindato=0: sin él, la página del apartado enseñaría también los que no tienen precio
      ver.href = boton.getAttribute("href") + "#hasta=" + hasta + "&sindato=0";
      ver.textContent = (n === 1 ? "Ver este" : "Ver estos " + n) + " ›";
      var min = precios[0], ancho = (precios[precios.length - 1] - min) / N_BARRAS;
      $$("i", barritas).forEach(function (b, i) { b.classList.toggle("dentro", min + i * ancho <= hasta); });
    }
    function elegir(b) {
      boton = b;
      botones.forEach(function (x) { if (x === b) x.setAttribute("aria-current", "true"); else x.removeAttribute("aria-current"); });
      var ap = b.getAttribute("data-precio-ap");
      var suyos = DB.productos.filter(function (p) { return p.ap === ap; });
      total = suyos.length;
      precios = suyos.map(function (p) { return p.precio; })
        .filter(function (v) { return typeof v === "number"; }).sort(function (x, y) { return x - y; });
      pasos = precios.filter(function (v, i) { return i === 0 || v !== precios[i - 1]; });
      tope.hidden = barritas.hidden = !pasos.length;
      tope.max = Math.max(0, pasos.length - 1);
      tope.value = Math.floor((pasos.length - 1) / 2); // empieza en el precio del medio
      tope.disabled = pasos.length < 2;
      // Barritas: cuántos productos hay en cada tramo de precio (10 tramos iguales)
      var cuentas = [], i;
      for (i = 0; i < N_BARRAS; i++) cuentas.push(0);
      if (precios.length) {
        var min = precios[0], ancho = (precios[precios.length - 1] - min) / N_BARRAS;
        precios.forEach(function (v) { cuentas[ancho ? Math.min(N_BARRAS - 1, Math.floor((v - min) / ancho)) : 0]++; });
      }
      var mayor = Math.max.apply(null, cuentas) || 1;
      var desde = precios[0], tramo = precios.length ? (precios[precios.length - 1] - desde) / N_BARRAS : 0;
      barritas.innerHTML = cuentas.map(function (c, i) {
        // Al pasar el ratón: cuántos hay en ese tramo de precio
        var nota = c + (c === 1 ? " producto" : " productos") + " entre " + euros(Math.floor(desde + i * tramo)) + " y " + euros(Math.ceil(desde + (i + 1) * tramo));
        return '<i style="height:' + Math.round(100 * c / mayor) + '%" title="' + esc(nota) + '"></i>';
      }).join("");
      pintar();
    }
    botones.forEach(function (b) {
      b.addEventListener("click", function (ev) {
        if (ev.button || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return; // abrir en otra pestaña sigue funcionando
        ev.preventDefault();
        elegir(b);
      });
    });
    tope.addEventListener("input", pintar);
    caja.hidden = false;
    var inicial = $("[data-precio-ap][aria-current]") || botones[0];
    elegir(inicial);
    if (inicial !== botones[0]) { // en el móvil, que el botón marcado se vea en su fila
      var fila = inicial.parentNode;
      fila.scrollLeft = inicial.offsetLeft - botones[0].offsetLeft;
    }
  });

  /* --- comparador «Bento vivo» (dibujo B, aprobado el 7/12/2026) ---------------------------------------------
     La página trae la estructura y el pie; aquí se pintan secciones, apartados, productos, radar y tabla con los datos
     de db.js, para cualquier apartado y con 2, 3 o más productos. Las animaciones son clases de styles.css (solo sin
     «reducir movimiento»); lo que queda por debajo de la pantalla espera (bx-pend) y entra al llegar, como en la ficha.
     Con #c=a,b&fin todo sale ya hecho (capturas). */
  function valorTexto(campo, v) {
    if (v == null || v === "") return "—";
    if (v === false) return "No tiene";
    if (v === true) return "Sí";
    if (campo.tipo === "numero") return num(v) + (campo.unidad === '"' ? '"' : " " + (campo.unidad || ""));
    return String(v);
  }

  safe("comparador", function () {
    var raiz = $("[data-comparador]");
    if (!raiz) return;
    var selector = $("[data-selector]", raiz), res = $("[data-comparador-res]", raiz), apCaja = $("[data-ap-tabs]", raiz);
    var filaSec = $("[data-fila-sec]", raiz), bloqueAp = $("[data-bloque-ap]", raiz), statCaja = $("[data-stat]", raiz);
    var ctxCaja = $("[data-ctx]", raiz), vivo = $("[data-vivo]", raiz), nTxt = $("[data-n-txt]", raiz);
    var anim = !(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);
    var fino = !!(window.matchMedia && matchMedia("(hover: hover) and (pointer: fine)").matches);
    var raf = window.requestAnimationFrame.bind(window);
    var arranque = true, apActual = null, secActual = null, elegidos = [], radarDe = null, esqueleto = false, primera = true;
    var CIRC_S = 163.36;
    var CK = '<span class="cx-ck" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg></span>';
    var cards, radarCard, radarCaja, legCaja, medCaja, tabCaja, tabWrap, deslizaP, ejemploP;
    // Productos de un apartado: de más caro a más barato, como en las secciones (sin precios, por nota).
    function deAp(id) {
      return DB.productos.filter(function (p) { return p.ap === id; }).sort(function (a, b) {
        if (SIN_PRECIOS) return (b.nota == null ? -1 : b.nota) - (a.nota == null ? -1 : a.nota);
        return (b.precio == null ? -1 : b.precio) - (a.precio == null ? -1 : a.precio);
      });
    }
    function selDe(id) { return leerSel().filter(function (x) { return porId(x).ap === id; }); }
    // «porDefecto»: la selección la puso la web como ejemplo, no el visitante.
    // Mientras sea así, no se guarda ni cambia la dirección de la página.
    var porDefecto = false;
    function colorDe(i) { return COLORES[i % COLORES.length]; }

    function leerHash() {
      var h = location.hash.replace(/^#/, ""), out = {};
      h.split("&").forEach(function (par) {
        var kv = par.split("=");
        if (!kv[0]) return;
        try { out[kv[0]] = decodeURIComponent(kv[1] || ""); } catch (e) { out[kv[0]] = ""; }
      });
      return out;
    }
    function enlaceActual() {
      return location.href.split("#")[0] + "#" + (elegidos.length ? "c=" + elegidos.join(",") : "ap=" + apActual);
    }
    function escribirHash() {
      if (porDefecto) return;
      var h = elegidos.length ? "c=" + elegidos.join(",") : "ap=" + apActual;
      if (history.replaceState) history.replaceState(null, "", "#" + h); else location.hash = h;
      // Se guarda lo de este apartado sin tocar lo elegido en los demás.
      var otras = leerSel().filter(function (x) { return porId(x).ap !== apActual; });
      guardarSel(otras.concat(elegidos));
    }

    /* ---------- cifras que cuentan y aparición al llegar ---------- */
    function dec(el) { return parseInt(el.getAttribute("data-dec") || "0", 10); }
    function formatea(v, d) { return (d ? v.toFixed(d) : String(Math.round(v))).replace(".", ","); }
    function cuenta(el, retraso, desde) {
      var fin = parseFloat(el.getAttribute("data-cifra")), ini = desde || 0, t0 = null, dur = 1400;
      if (isNaN(fin) || !anim || rapido) return;
      el.textContent = formatea(ini, dec(el));
      function paso(t) {
        if (t0 === null) t0 = t;
        var p = Math.min(1, (t - t0) / dur), k = p === 1 ? 1 : 1 - Math.pow(2, -10 * p);
        el.textContent = formatea(ini + (fin - ini) * k, dec(el));
        if (p < 1) raf(paso); else el.textContent = formatea(fin, dec(el));
      }
      setTimeout(function () { raf(paso); }, retraso || 0);
    }
    function cuentaDe(cont, base) { $$("[data-cifra]", cont).forEach(function (c, j) { cuenta(c, (base || 0) + 280 + j * 60); }); }
    var io = null, rapido = leerHash().fin !== undefined;
    if (rapido) raiz.classList.add("bx-fin");
    if (anim && !rapido && "IntersectionObserver" in window) {
      io = new IntersectionObserver(function (entradas) {
        entradas.filter(function (x) { return x.isIntersecting; }).sort(function (a, b) {
          var A = a.boundingClientRect, B = b.boundingClientRect;
          return (A.top - B.top) || (A.left - B.left);
        }).forEach(function (x, k) {
          var el = x.target, d = k * 85;
          io.unobserve(el);
          el.style.setProperty("--d", d + "ms");
          el.classList.remove("bx-pend");
          cuentaDe(el, d);
        });
      }, { threshold: 0.1, rootMargin: "0px 0px -6% 0px" });
    }
    // Lo que ya se ve entra solo (CSS) y cuenta; lo de debajo espera a que se llegue.
    function revela(lista) {
      if (!anim) return;
      lista.forEach(function (el) {
        if (io && el.getBoundingClientRect().top > innerHeight * 0.92) { el.classList.add("bx-pend"); io.observe(el); }
        else cuentaDe(el, parseInt(el.style.getPropertyValue("--d"), 10) || 0);
      });
    }

    /* ---------- botones de sección y apartado: número de productos, marcados y marca que se desliza ---------- */
    function nEnAp(id) { return DB.productos.filter(function (p) { return p.ap === id; }).length; }
    function nEnSec(s) { return s.apartados.reduce(function (t, a) { return t + nEnAp(a.id); }, 0); }
    function etiqueta(b, nombre, total, marcados) {
      b.innerHTML = "<span>" + esc(nombre) + "</span><i>" + total + "</i>" + (marcados ? "<em>" + marcados + "</em>" : "");
    }
    // Cada botón dice cuántos productos hay y cuántos tienes elegidos en él.
    function contarPestanas() {
      var sel = leerSel();
      $$("[data-sec-tab]", raiz).forEach(function (b) {
        var s = seccion(b.getAttribute("data-sec-tab"));
        if (!b.hasAttribute("data-nombre")) b.setAttribute("data-nombre", b.textContent);
        etiqueta(b, b.getAttribute("data-nombre"), s ? nEnSec(s) : 0, sel.filter(function (x) { var a = apartado(porId(x).ap); return a && a.s.id === b.getAttribute("data-sec-tab"); }).length);
      });
      $$("[data-ap-tab]", raiz).forEach(function (b) {
        var a = apartado(b.getAttribute("data-ap-tab"));
        etiqueta(b, a ? a.a.nombre : "", nEnAp(b.getAttribute("data-ap-tab")), sel.filter(function (x) { return porId(x).ap === b.getAttribute("data-ap-tab"); }).length);
      });
    }
    function ind(fila, instante) {
      var i = $(".cx-ind", fila), b = $('[aria-pressed="true"]', fila);
      if (!i) return;
      fila.classList.add("cx-js");
      if (!b || !b.offsetWidth) { i.style.width = "0px"; return; }
      if (instante) i.classList.add("sin-t");
      i.style.width = b.offsetWidth + "px"; i.style.height = b.offsetHeight + "px";
      i.style.transform = "translate(" + b.offsetLeft + "px," + b.offsetTop + "px)";
      if (instante) { void i.offsetWidth; i.classList.remove("sin-t"); }
    }
    function indTodo(inst) { ind(filaSec, inst); ind(apCaja, inst); }
    if (window.ResizeObserver) { var ro = new ResizeObserver(function () { indTodo(true); }); ro.observe(filaSec); ro.observe(apCaja); }
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { indTodo(true); });
    window.addEventListener("load", function () { indTodo(true); });
    function indicador(fila) { var i = document.createElement("span"); i.className = "cx-ind"; i.setAttribute("aria-hidden", "true"); fila.insertBefore(i, fila.firstChild); }
    indicador(filaSec);

    // Botones de los apartados de una sección (si tiene más de uno).
    function pintarApartados(secId) {
      secActual = secId;
      $$("[data-sec-tab]", raiz).forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-sec-tab") === secId ? "true" : "false"); });
      var s = seccion(secId);
      apCaja.innerHTML = s.apartados.map(function (a, k) {
        return '<button type="button" class="cx-b" style="--k:' + k + '" aria-pressed="false" data-ap-tab="' + esc(a.id) + '"></button>';
      }).join("");
      indicador(apCaja);
      bloqueAp.hidden = s.apartados.length < 2;
      contarPestanas();
    }
    // Al pulsar una sección se abre el apartado donde ya tengas productos elegidos; si no, el primero.
    function elegirSeccion(secId) {
      var s = seccion(secId), mejor = s.apartados[0].id, max = 0;
      s.apartados.forEach(function (a) { var n = selDe(a.id).length; if (n > max) { max = n; mejor = a.id; } });
      elegirAp(mejor, false);
    }
    function elegirAp(id, mantener) {
      var info = apartado(id), cambioSec = info.s.id !== secActual;
      if (cambioSec) pintarApartados(info.s.id);
      apActual = id;
      $$("[data-ap-tab]", raiz).forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-ap-tab") === id ? "true" : "false"); });
      var prods = deAp(id);
      if (!mantener) {
        // Si ya habías elegido productos de este apartado, vuelven; si no, se enseña un ejemplo.
        var guardados = selDe(id);
        if (guardados.length >= 2) { elegidos = guardados; porDefecto = false; }
        else {
          elegidos = guardados.slice();
          // Ejemplo: el mejor, uno de en medio y el último (con precio confirmado si hay precios).
          var conPrecio = prods.filter(function (p) { return p.precio != null; });
          var base = conPrecio.length >= 3 ? conPrecio : prods;
          var muestra = [base[0], base[Math.floor(base.length / 2)], base[base.length - 1]].concat(prods);
          muestra.forEach(function (p) { if (p && elegidos.length < (guardados.length ? 2 : 3) && elegidos.indexOf(p.id) === -1) elegidos.push(p.id); });
          porDefecto = true;
        }
      }
      selector.innerHTML = prods.length ? prods.map(function (p, k) {
        return '<label class="cx-chip" style="--k:' + k + '"><input type="checkbox" value="' + esc(p.id) + '"' + (elegidos.indexOf(p.id) !== -1 ? " checked" : "") +
          '><span class="cx-chip-i"><span class="cx-punto" aria-hidden="true"></span>' + esc(p.nombre) + CK + "</span></label>";
      }).join("") : '<p class="nota-pie">Aún no hay productos en este apartado.</p>';
      // Contexto de arriba: Sección › Apartado
      ctxCaja.innerHTML = "<span>" + esc(info.s.corto) + '</span><i aria-hidden="true"></i><span>' + esc(info.a.nombre) + "</span>";
      if (!primera) { ctxCaja.classList.remove("cambia"); void ctxCaja.offsetWidth; ctxCaja.classList.add("cambia"); }
      pintar(true);
      contarPestanas();
      ind(filaSec, arranque || !cambioSec);
      ind(apCaja, arranque || cambioSec);
    }

    /* ---------- estructura de los resultados (una vez) ---------- */
    function armaRes() {
      res.innerHTML =
        '<p class="nota-pie cx-ejemplo" data-ejemplo hidden></p>' +
        '<div class="cx-cards" data-cards></div>' +
        '<p class="cx-aviso bx-card cx-aviso-cero">Marca al menos dos productos para ver la comparación.</p>' +
        '<p class="cx-aviso bx-card cx-aviso-dato">Marca otro producto para ver la comparación.</p>' +
        '<section class="bx-card cx-radar-c cx-solo2 rev" aria-label="Radar de notas"><h2 class="bx-t">Notas, de 0 a 10</h2><div class="cx-radar-caja">' +
          '<div data-radar></div><ul class="cx-leg" data-leg></ul><p class="cx-nota-pie">Cuanto más lejos del centro llega la forma, mejor nota.</p></div></section>' +
        '<section class="bx-card cx-med cx-solo2 rev" aria-label="Nota media"><h2 class="bx-t">Nota media</h2><ul class="cx-anillos" data-med></ul></section>' +
        '<section class="bx-card cx-tab cx-solo2 rev" aria-label="Lado a lado"><h2 class="bx-t">Lado a lado</h2>' +
          '<p class="cx-ley">El mejor dato de cada fila va en verde y con un punto. «—» es un dato que no hemos podido confirmar en una fuente fiable.</p>' +
          '<p class="cx-desliza" data-desliza><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg><span></span></p>' +
          '<div class="cx-tab-wrap" data-tabla-wrap><div class="cx-caja" tabindex="0" role="region" aria-label="Tabla de comparación (se desliza hacia los lados)" data-caja></div></div></section>';
      cards = $("[data-cards]", res); radarCard = $(".cx-radar-c", res); radarCaja = $("[data-radar]", res); legCaja = $("[data-leg]", res);
      medCaja = $("[data-med]", res); tabCaja = $("[data-caja]", res); tabWrap = $("[data-tabla-wrap]", res); deslizaP = $("[data-desliza]", res); ejemploP = $("[data-ejemplo]", res);
      tabCaja.addEventListener("scroll", pista, { passive: true });
      esqueleto = true; radarDe = null;
      revela($$(".rev", res));
    }
    function pista() {
      if (!tabCaja) return;
      var sobra = tabCaja.scrollWidth > tabCaja.clientWidth + 4;
      deslizaP.classList.toggle("ver", sobra);
      tabWrap.classList.toggle("mas-der", sobra && tabCaja.scrollLeft + tabCaja.clientWidth < tabCaja.scrollWidth - 6);
    }
    window.addEventListener("resize", pista);

    /* ---------- tarjetas de productos ---------- */
    function cartaHTML(p, i, d) {
      var conFoto = !/pendiente(-mini)?\.svg$/.test(p.img || "");
      var boton = p.url ? '<a class="cx-btn" data-mag href="' + esc(p.url) + '" target="_blank" rel="sponsored nofollow noopener">' + TXT_AMAZON + ICONO_EXT + "</a>" :
        '<span class="btn btn-off btn-peq">Enlace pendiente</span>';
      return '<article class="bx-card cx-prod rev' + (conFoto ? "" : " cx-sin-foto") + '" data-id="' + esc(p.id) + '" style="--c:' + colorDe(i) + (d ? ";--d:" + d + "ms" : "") + '">' +
        '<span class="cx-barra-c" aria-hidden="true"></span>' +
        (conFoto ? '<div class="cx-foto"><img src="' + esc(p.img) + '" alt="" loading="lazy"></div>' : "") +
        '<div class="cx-cuerpo"><h3><span class="cx-punto" aria-hidden="true"></span><a href="producto-' + esc(p.id) + '.html">' + esc(p.nombre) + "</a></h3>" +
        precioHTML(p) + '<div class="cx-acc">' + boton +
        '<button type="button" class="cx-quitar" data-quitar="' + esc(p.id) + '" aria-label="Quitar ' + esc(p.nombre) + ' de la comparación">Quitar</button></div></div></article>';
    }
    function fichaMas(n) {
      var t = n === 0 ? "Marca dos o más productos de la lista" : n === 1 ? "Marca otro producto para compararlos" : "Añade otro producto a la comparación";
      return '<button type="button" class="cx-mas" data-mas style="grid-column:span ' + (3 - n) + '"><b aria-hidden="true">+</b><span>' + t + "</span></button>";
    }
    function cartasNuevas(prods) {
      salidaPend = null;
      var h = prods.map(function (p, i) { return cartaHTML(p, i, i * 85); }).join("");
      cards.innerHTML = h + (prods.length < 3 ? fichaMas(prods.length) : "");
      revela($$(".cx-prod", cards));
    }
    function curCartas() { var o = {}; $$(".cx-prod", cards).forEach(function (c) { o[c.getAttribute("data-id")] = c; }); return o; }
    // Al marcar o quitar: la que sale se desvanece y las demás se recolocan suave.
    var salidaPend = null; // reordena que espera a que acabe el desvanecimiento
    function cartasCambian() {
      if (salidaPend) salidaPend(); // un cambio rápido termina antes el anterior: un solo estado final
      var cur = curCartas();
      var salen = Object.keys(cur).filter(function (id) { return elegidos.indexOf(id) < 0; });
      function reordena() {
        if (salidaPend === reordena) salidaPend = null;
        var prods = elegidos.map(porId).filter(Boolean); // siempre lo marcado AHORA
        cur = curCartas();
        $$(".cx-prod", cards).forEach(function (c) { if (c.getAnimations) c.getAnimations().forEach(function (a) { if (a.id === "sale") a.cancel(); }); });
        var antes = {};
        Object.keys(cur).forEach(function (id) { if (elegidos.indexOf(id) >= 0) antes[id] = cur[id].getBoundingClientRect(); });
        $$(".cx-mas", cards).forEach(function (x) { x.remove(); });
        Object.keys(cur).forEach(function (id) { if (elegidos.indexOf(id) < 0) cur[id].remove(); });
        prods.forEach(function (p, i) {
          var c = cur[p.id];
          if (!c) { var t = document.createElement("div"); t.innerHTML = cartaHTML(p, i, 0); c = t.firstChild; cur[p.id] = c; }
          c.style.setProperty("--c", colorDe(i));
          cards.appendChild(c);
        });
        cards.insertAdjacentHTML("beforeend", prods.length < 3 ? fichaMas(prods.length) : "");
        if (anim && !rapido) prods.forEach(function (p) {
          var c = cur[p.id];
          if (!antes[p.id] || !c.animate) return;
          var l = c.getBoundingClientRect(), dx = antes[p.id].left - l.left, dy = antes[p.id].top - l.top;
          if (dx || dy) c.animate([{ transform: "translate(" + dx + "px," + dy + "px)" }, { transform: "none" }], { duration: 700, easing: "cubic-bezier(.16,1,.3,1)" });
        });
      }
      if (anim && salen.length && cards.animate) {
        var hechas = 0;
        salen.forEach(function (id) {
          var a = cur[id].animate([{ opacity: 1, filter: "blur(0px)", transform: "scale(1)" }, { opacity: 0, filter: "blur(10px)", transform: "scale(.95)" }],
            { duration: 260, easing: "ease-in", fill: "forwards", id: "sale" });
          a.onfinish = function () { if (++hechas === salen.length && salidaPend === reordena) reordena(); };
        });
        salidaPend = reordena;
      } else reordena();
    }

    /* ---------- radar ---------- */
    function radarHTML(c, todos) {
      var ejes = c.ejes, n = ejes.length, cx = 180, cy = 180, r = 118;
      function pt(i, v) { var a = -Math.PI / 2 + 2 * Math.PI * i / n; return [cx + r * v / 10 * Math.cos(a), cy + r * v / 10 * Math.sin(a)]; }
      function pts(f) { return ejes.map(function (e, i) { return pt(i, f(i)).map(function (x) { return x.toFixed(1); }).join(","); }).join(" "); }
      var largo = ejes.reduce(function (m, e) { return Math.max(m, String(e.etiqueta).length); }, 0);
      var pad = Math.min(130, Math.max(40, Math.round(largo * 7.2 - 20)));
      var s = '<svg class="cx-radar" viewBox="' + (-pad) + ' -24 ' + (360 + 2 * pad) + ' 408" role="img" aria-label="Valoraciones superpuestas">';
      [2, 4, 6, 8, 10].forEach(function (nv, k) { s += '<polygon class="cx-rg" style="--k:' + k + '" points="' + pts(function () { return nv; }) + '"/>'; });
      ejes.forEach(function (e, i) {
        var p = pt(i, 10), l = pt(i, 12.4), anc = Math.abs(l[0] - cx) < 8 ? "middle" : (l[0] > cx ? "start" : "end");
        s += '<line class="cx-eje" x1="' + cx + '" y1="' + cy + '" x2="' + p[0].toFixed(1) + '" y2="' + p[1].toFixed(1) + '"/>' +
          '<text class="cx-lab" x="' + l[0].toFixed(1) + '" y="' + (l[1] + 5).toFixed(1) + '" text-anchor="' + anc + '">' + esc(e.etiqueta) + "</text>";
      });
      todos.forEach(function (p) {
        var idx = elegidos.indexOf(p.id);
        s += '<g class="cx-pol' + (idx >= 0 ? " on" : "") + '" data-id="' + esc(p.id) + '" style="--c:' + colorDe(Math.max(0, idx)) + ";--s:" + Math.max(0, idx) + '"><polygon points="' +
          pts(function (i) { return (p.punt && p.punt[ejes[i].id]) || 0; }) + '"/>' +
          ejes.map(function (e, i) { var q = pt(i, (p.punt && p.punt[e.id]) || 0); return '<circle cx="' + q[0].toFixed(1) + '" cy="' + q[1].toFixed(1) + '" r="4.2"/>'; }).join("") + "</g>";
      });
      return s + "</svg>";
    }
    function pintaRadar(c, prods) {
      var rad = $(".cx-radar", radarCaja);
      if (!rad || radarDe !== apActual) {
        radarCard.style.setProperty("--b", ".35s");
        radarCaja.innerHTML = radarHTML(c, deAp(apActual));
        radarDe = apActual;
        setTimeout(function () { radarCard.style.setProperty("--b", "0s"); }, 2600);
      } else {
        radarCard.style.setProperty("--b", "0s");
        $$(".cx-pol", rad).forEach(function (g) {
          var idx = elegidos.indexOf(g.getAttribute("data-id")), on = idx >= 0;
          if (on) g.style.setProperty("--c", colorDe(idx));
          if (on !== g.classList.contains("on")) { g.style.setProperty("--s", 0); g.style.setProperty("--c", colorDe(Math.max(0, idx))); g.classList.toggle("on", on); }
        });
      }
      legCaja.innerHTML = prods.map(function (p, i) { return '<li data-id="' + esc(p.id) + '" style="--c:' + colorDe(i) + ";--k:" + i + '"><span class="cx-punto" aria-hidden="true"></span>' + esc(p.nombre) + "</li>"; }).join("");
    }

    /* ---------- nota media y tabla lado a lado ---------- */
    function cifraTxt(v, d) { return '<span data-cifra="' + v + '"' + (d ? ' data-dec="' + d + '"' : "") + ">" + formatea(parseFloat(v), d) + "</span>"; }
    function medHTML(prods) {
      var notas = prods.map(function (p) { return p.nota; });
      var validas = notas.filter(function (v) { return v != null; });
      var mejor = validas.length ? Math.max.apply(null, validas) : null, cuantos = notas.filter(function (v) { return v === mejor; }).length;
      return prods.map(function (p, i) {
        var m = p.nota, off = m == null ? 326.73 : 326.73 * (1 - m / 10);
        return '<li style="--c:' + colorDe(i) + ";--k:" + i + '"><div class="cx-ani"><svg viewBox="0 0 120 120" aria-hidden="true"><circle class="bx-pista" cx="60" cy="60" r="52"/>' +
          '<circle class="cx-arco" cx="60" cy="60" r="52" style="--o:' + off.toFixed(2) + '"/></svg>' +
          '<p class="cx-ani-n"><b>' + (m == null ? "—" : cifraTxt(Number(m).toFixed(1), 1)) + "</b><small>sobre 10</small></p></div>" +
          '<p class="cx-ani-t"><span><span class="cx-punto" aria-hidden="true"></span>' + esc(p.nombre) + "</span>" +
          (cuantos === 1 && m === mejor && prods.length > 1 ? '<span class="cx-tag">Mejor nota</span>' : "") + "</p></li>";
      }).join("");
    }
    function tablaHTML(c, prods) {
      var NA = "no-aplica", k = 0; // criterio que no tiene sentido para ese producto
      function vacio(v) { return v == null || v === ""; }
      function celdaSin(v) {
        return v === NA ? '<td class="cx-sd" title="Este criterio no tiene sentido para este producto y no cuenta en su nota">No aplica</td>' :
          '<td class="cx-sd" title="Dato sin confirmar en una fuente fiable">—</td>';
      }
      function filaNum(etq, vals, mejor, fmt, nota) {
        var validos = vals.filter(function (v) { return typeof v === "number"; }), obj = null;
        if (mejor && validos.length >= 2) {
          obj = mejor === "max" ? Math.max.apply(null, validos) : Math.min.apply(null, validos);
          if (validos.every(function (v) { return v === obj; })) obj = null;
        }
        var f = '<tr style="--k:' + (k++) + '"><th scope="row">' + esc(etq) + "</th>";
        vals.forEach(function (v, i) {
          if (v === NA || vacio(v)) { f += celdaSin(v); return; }
          var m = obj !== null && v === obj;
          f += '<td class="' + (nota ? "cx-nota" : "") + (m ? " cx-mejor" : "") + '" style="--c:' + colorDe(i) + ";--v:" + (nota ? v / 10 : 0) + '"><span class="cx-v">' +
            (m ? '<span class="cx-pt" aria-hidden="true"></span>' : "") + fmt(v) + "</span>" + (nota && v > 0 ? '<span class="cx-bar" aria-hidden="true"></span>' : "") + "</td>";
        });
        return f + "</tr>";
      }
      function grupo(t) { return '<tr class="grupo"><th colspan="' + (prods.length + 1) + '">' + esc(t) + "</th></tr>"; }
      var t = '<table class="cx-tabla" style="--n:' + prods.length + '"><thead><tr><th scope="col"><span class="sr">Característica</span></th>';
      prods.forEach(function (p, i) {
        // Sin foto propia no se pinta el hueco gris (igual que en las tarjetas).
        var conFoto = !/pendiente(-mini)?\.svg$/.test(p.img || "");
        t += '<th scope="col" style="--c:' + colorDe(i) + '"><span class="cx-ch">' + (conFoto ? '<img src="' + esc(imgMini(p.img)) + '" alt="" width="56" height="56" loading="lazy">' : "") +
          '<b><span class="cx-punto" aria-hidden="true"></span><a href="producto-' + esc(p.id) + '.html">' + esc(p.nombre) + "</a></b></span></th>";
      });
      t += "</tr></thead><tbody>";
      if (!SIN_PRECIOS) t += filaNum("Precio orientativo", prods.map(function (p) { return p.precio; }), "min", euros);
      c.grupos.forEach(function (g) {
        var filas = "";
        g.campos.forEach(function (campo) {
          var vals = prods.map(function (p) { return p.specs[campo.id]; });
          if (vals.every(vacio)) return; // fila sin ningún dato: no se muestra
          if (campo.tipo === "numero") filas += filaNum(campo.etiqueta, vals, campo.mejor, function (v) { return esc(valorTexto(campo, v)); });
          else {
            filas += '<tr style="--k:' + (k++) + '"><th scope="row">' + esc(campo.etiqueta) + "</th>";
            vals.forEach(function (v) { filas += vacio(v) ? celdaSin(v) : "<td>" + esc(valorTexto(campo, v)) + "</td>"; });
            filas += "</tr>";
          }
        });
        if (filas) t += grupo(g.nombre) + filas;
      });
      t += grupo("Nuestra valoración (0 a 10)");
      t += filaNum("Nota media", prods.map(function (p) { return p.nota; }), "max", function (v) { return cifraTxt(Number(v).toFixed(1), 1); }, true);
      c.ejes.forEach(function (ej) {
        var vals = prods.map(function (p) { return (p.na || []).indexOf(ej.id) >= 0 ? NA : p.punt[ej.id]; });
        if (vals.every(function (v) { return vacio(v) || v === NA; })) return;
        t += filaNum(ej.etiqueta, vals, "max", function (v) { return v === 0 ? "No lo hace" : cifraTxt(v, String(v).indexOf(".") >= 0 ? String(v).split(".")[1].length : 0); }, true);
      });
      return t + "</tbody></table>";
    }

    /* ---------- cuadro de arriba: cuántos productos marcados ---------- */
    function pintaStat() {
      var n = elegidos.length, tot = deAp(apActual).length;
      if (!$(".cx-stat-anillo", statCaja)) {
        statCaja.innerHTML = '<div class="cx-stat-anillo"><svg viewBox="0 0 64 64" aria-hidden="true"><circle class="bx-pista" cx="32" cy="32" r="26"/><circle class="cx-arco-s" cx="32" cy="32" r="26"/></svg>' +
          '<p class="cx-stat-n" data-stat-n></p></div><p class="t"><span data-stat-t></span><small data-stat-de></small></p>';
        statCaja.hidden = false;
      }
      var b = $("[data-stat-n]", statCaja), antes = parseFloat(b.getAttribute("data-cifra")) || 0;
      b.setAttribute("data-cifra", n);
      if (!primera && anim && antes !== n) cuenta(b, 0, antes); else b.textContent = n;
      $(".cx-arco-s", statCaja).style.strokeDashoffset = (CIRC_S * (1 - (tot ? Math.min(1, n / tot) : 0))).toFixed(2);
      $("[data-stat-t]", statCaja).textContent = n === 1 ? "producto marcado" : "productos marcados";
      $("[data-stat-de]", statCaja).textContent = "de " + tot + " en este apartado";
    }

    // Todo lo que cambia al elegir o quitar un producto. «completo»: apartado nuevo, se pinta de cero.
    function pintar(completo) {
      escribirHash();
      var info = apartado(apActual), c = info ? cat(info.a.cat) : null;
      // Un apartado con datos propios (Robots aspiradores, Barras de sonido) compara esos, no los de su categoría
      if (c && info.a.grupos) c = { id: c.id, nombre: c.nombre, corto: c.corto, ejes: c.ejes, grupos: info.a.grupos };
      if (!c) { res.innerHTML = '<p class="vacia">Aún no hay productos para comparar.</p>'; esqueleto = false; return; }
      if (!esqueleto) armaRes();
      var prods = elegidos.map(porId).filter(Boolean);
      res.setAttribute("data-n", Math.min(prods.length, 2));
      // chips y contadores
      $$(".cx-chip input", selector).forEach(function (i) {
        var idx = elegidos.indexOf(i.value);
        i.checked = idx >= 0;
        if (idx >= 0) i.parentNode.style.setProperty("--c", colorDe(idx)); else i.parentNode.style.removeProperty("--c");
      });
      if (nTxt) nTxt.textContent = prods.length + " de " + deAp(apActual).length;
      pintaStat();
      ejemploP.hidden = !porDefecto || prods.length < 2;
      ejemploP.textContent = "Selección de ejemplo: marca o desmarca arriba los productos que quieras comparar.";
      if (completo) cartasNuevas(prods); else cartasCambian();
      pintaRadar(c, prods);
      if (prods.length >= 2) {
        medCaja.innerHTML = medHTML(prods);
        tabCaja.innerHTML = tablaHTML(c, prods);
        deslizaP.lastChild.textContent = "Desliza la tabla hacia los lados para ver los " + prods.length + " productos.";
        $$(".cx-tabla", tabCaja).forEach(function (t) { cuentaDe(t, 220); });
        cuentaDe(medCaja, 200);
        pista();
      }
      if (vivo) vivo.textContent = prods.length + (prods.length === 1 ? " producto marcado" : " productos marcados");
      if (!completo) { contarPestanas(); indTodo(true); }
      primera = false;
    }

    function alterna(id) {
      var i = elegidos.indexOf(id);
      porDefecto = false;
      if (i >= 0) elegidos.splice(i, 1); else elegidos.push(id);
      pintar(false);
    }

    /* ---------- clics y teclado (de los botones y las casillas de siempre) ---------- */
    raiz.addEventListener("click", function (ev) {
      var t = ev.target.closest ? ev.target : ev.target.parentNode, b;
      if ((b = t.closest("[data-sec-tab]"))) return elegirSeccion(b.getAttribute("data-sec-tab"));
      if ((b = t.closest("[data-ap-tab]"))) return elegirAp(b.getAttribute("data-ap-tab"), false);
      if ((b = t.closest("[data-quitar]"))) return alterna(b.getAttribute("data-quitar"));
      if (t.closest("[data-mas]")) {
        var libre = $$(".cx-chip input", selector).filter(function (i) { return !i.checked; })[0];
        selector.scrollIntoView({ behavior: anim ? "smooth" : "auto", block: "center" });
        if (libre) setTimeout(function () { libre.focus({ preventScroll: true }); }, anim ? 450 : 0);
      }
    });
    raiz.addEventListener("change", function (ev) {
      var i = ev.target;
      if (!i.matches || !i.matches(".cx-chip input")) return;
      if (i.checked !== (elegidos.indexOf(i.value) >= 0)) alterna(i.value);
    });
    raiz.addEventListener("mouseover", function (ev) {
      var li = ev.target.closest && ev.target.closest(".cx-leg li"), rd = $(".cx-radar", raiz);
      if (!rd) return;
      $$(".cx-pol", rd).forEach(function (g) { g.classList.toggle("hl", !!li && g.getAttribute("data-id") === li.getAttribute("data-id")); });
      rd.classList.toggle("hay-hl", !!li);
    });
    // Brillo que sigue al puntero en las tarjetas y botón con tirón (solo con ratón y sin «reducir movimiento»)
    if (fino && anim) {
      raiz.addEventListener("pointermove", function (ev) {
        var c = ev.target.closest && ev.target.closest(".bx-card");
        if (c) { var r = c.getBoundingClientRect(); c.style.setProperty("--mx", (ev.clientX - r.left) + "px"); c.style.setProperty("--my", (ev.clientY - r.top) + "px"); }
        var b = ev.target.closest && ev.target.closest("[data-mag]");
        if (b) { var q = b.getBoundingClientRect(); b.style.transform = "translate(" + ((ev.clientX - q.left - q.width / 2) * 0.1).toFixed(1) + "px," + ((ev.clientY - q.top - q.height / 2) * 0.2).toFixed(1) + "px)"; }
      });
      raiz.addEventListener("pointerout", function (ev) { var b = ev.target.closest && ev.target.closest("[data-mag]"); if (b) b.style.transform = ""; });
    }
    // Línea de avance arriba
    var prog = $("[data-cx-progreso]", raiz);
    if (prog && anim) {
      var pp = false;
      var avance = function () {
        if (pp) return;
        pp = true;
        raf(function () { pp = false; var h = document.documentElement.scrollHeight - innerHeight; prog.style.transform = "scaleX(" + (h > 0 ? Math.min(1, window.scrollY / h) : 0).toFixed(4) + ")"; });
      };
      window.addEventListener("scroll", avance, { passive: true });
      avance();
    }

    var copiar = $("[data-copiar]");
    if (copiar) copiar.addEventListener("click", function () {
      var url = enlaceActual(), tx = $("[data-copiar-t]", copiar) || copiar;
      function fallo() { window.prompt("Copia este enlace:", url); }
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(url).then(function () {
          tx.textContent = "¡Enlace copiado!"; copiar.classList.add("hecho");
          setTimeout(function () { tx.textContent = "Copiar enlace de esta comparación"; copiar.classList.remove("hecho"); }, 2500);
        }, fallo);
      } else fallo();
    });

    $$("[data-sec-tab]", raiz).forEach(function (b) { b.setAttribute("data-nombre", b.textContent); });

    // Estado inicial: #c=ids  >  #ap=id  >  #sec=id  >  #cat=id (enlaces antiguos)  >  lo guardado  >  primer apartado
    if (!(DB.secciones || []).length) { res.innerHTML = '<p class="vacia">Aún no hay productos para comparar.</p>'; return; }
    var h = leerHash();
    var ids = (h.c ? h.c.split(",") : (h.ap || h.sec || h.cat ? [] : leerSel())).filter(function (x, i, a) { return porId(x) && apartado(porId(x).ap) && a.indexOf(x) === i; });
    if (ids.length) {
      // Sin enlace: se abre el apartado del último producto que añadiste.
      var a0 = porId(h.c ? ids[0] : ids[ids.length - 1]).ap;
      elegidos = ids.filter(function (x) { return porId(x).ap === a0; });
      if (elegidos.length < 2) {
        // Solo había uno: se completa con otro como ejemplo, sin guardarlo.
        deAp(a0).forEach(function (p) { if (elegidos.length < 2 && elegidos.indexOf(p.id) === -1) elegidos.push(p.id); });
        porDefecto = true;
      }
      elegirAp(a0, true);
    } else if (h.ap && apartado(h.ap)) {
      elegirAp(h.ap, false);
    } else if (seccion(h.sec || h.cat)) {
      elegirSeccion(seccion(h.sec || h.cat).id);
    } else {
      // Enlace antiguo a una categoría: su primer apartado con productos.
      var deCat = null;
      (DB.secciones || []).forEach(function (s) { s.apartados.forEach(function (a) { if (!deCat && a.cat === h.cat) deCat = a.id; }); });
      elegirAp(deCat || DB.secciones[0].apartados[0].id, false);
    }
    // Lo de arriba (cabecera, «Qué comparar», pie) entra con el CSS; lo de abajo espera.
    revela($$(".rev", raiz).filter(function (el) { return !res.contains(el); }));
    indTodo(true);
    arranque = false;
    setTimeout(function () { var e = $(".cx-elige", raiz); if (e) e.style.setProperty("--d", "0ms"); }, 2500);
  });
})();

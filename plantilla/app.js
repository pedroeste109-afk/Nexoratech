/* Nexora Tech · comportamiento
   Lee window.__DB__ (generado por tools/build_site.py). Todo el contenido
   importante ya está en el HTML; esto solo añade: menú móvil, galería,
   buscador, ordenar, contador del comparador y el propio comparador. */
(function () {
  "use strict";

  // Temporada (Navidad): pasada la fecha de fin se quita sola, aunque la web no se haya vuelto a generar.
  (function () {
    var hasta = document.body && document.body.getAttribute("data-temporada-hasta");
    if (!hasta) return;
    var d = new Date(), dos = function (n) { return (n < 10 ? "0" : "") + n; };
    if (d.getFullYear() + "-" + dos(d.getMonth() + 1) + "-" + dos(d.getDate()) <= hasta) return;
    document.body.className = "";
    Array.prototype.forEach.call(document.querySelectorAll("[data-temporada]"), function (x) { x.hidden = true; });
  })();

  var DB = window.__DB__ || { productos: [], categorias: [] };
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
  function seccion(id) { var ss = DB.secciones || []; for (var i = 0; i < ss.length; i++) if (ss[i].id === id) return ss[i]; return null; }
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
  // Misma tarjeta que genera build_site.py, para productos que no salen en la página.
  function precioHTML(p) {
    if (p.precio == null) return '<p class="precio precio-sin">Precio sin confirmar</p>';
    var oferta = p.precio_antes && p.precio_antes > p.precio;
    return '<p class="precio"><span class="precio-actual">' + euros(p.precio) + "</span>" +
      (oferta ? '<s class="precio-antes">' + euros(p.precio_antes) + '</s><span class="chapa chapa-oferta">−' +
        Math.round(100 * (p.precio_antes - p.precio) / p.precio_antes) + " %</span>" : "") +
      '<span class="precio-nota">Orientativo · ' + fechaES(p.precio_fecha) + "</span></p>";
  }
  function tarjetaHTML(p) {
    var url = "producto-" + esc(p.id) + ".html";
    var sinFoto = /pendiente(-mini)?\.svg$/.test(p.img || "");
    return '<article class="tarjeta' + (sinFoto ? " sin-foto" : "") + '" data-producto="' + esc(p.id) + '">' +
      (sinFoto ? "" : '<a class="tarjeta-img" href="' + url + '" tabindex="-1" aria-hidden="true"><img src="' + esc(imgMini(p.img)) + '" alt="" loading="lazy" width="800" height="600"></a>') +
      '<div class="tarjeta-cuerpo"><h3 class="tarjeta-titulo"><a href="' + url + '">' + esc(p.nombre) + "</a></h3>" +
      '<p class="tarjeta-meta">' +
      (p.marca && p.nombre.toLowerCase().indexOf(p.marca.toLowerCase()) === -1 ? "<span>" + esc(p.marca) + "</span>" : "") +
      (p.ejemplo ? '<span class="chapa chapa-ejemplo">Ejemplo</span>' : "") +
      (p.nver >= 2 ? '<span class="chapa chapa-versiones">' + p.nver + " versiones</span>" : "") +
      (p.nota != null ? '<span class="nota" title="Nota media del editor">' + notaTxt(p.nota) + "<small>/10</small></span>" : "") + "</p>" +
      (p.para_que ? '<p class="tarjeta-paraque">' + esc(p.para_que) + "</p>" : '<p class="tarjeta-resumen">' + esc(p.resumen) + "</p>") + precioHTML(p) +
      '<div class="tarjeta-acciones">' +
      (p.url ? '<a class="btn btn-amazon btn-peq" href="' + esc(p.url) + '" target="_blank" rel="sponsored nofollow noopener">Ver en Amazon' + ICONO_EXT + "</a>"
             : '<span class="btn btn-amazon btn-peq btn-off" aria-disabled="true">Enlace pendiente</span>') +
      '<a class="btn btn-sec btn-peq" href="comparador.html#c=' + esc(p.id) + '" data-comparar="' + esc(p.id) + '" data-cat="' + esc(p.categoria) + '">Comparar</a>' +
      "</div></div></article>";
  }
  // Para buscar sin importar tildes ni mayúsculas («camara» encuentra «Cámara»).
  function plano(t) {
    t = String(t == null ? "" : t).toLowerCase();
    return t.normalize ? t.normalize("NFD").replace(/[̀-ͯ]/g, "") : t;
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

  /* --- menú móvil -------------------------------------------------------- */
  safe("menu", function () {
    var btn = $("[data-menu]"), menu = $("#menu");
    if (!btn || !menu) return;
    function poner(abierto) {
      menu.classList.toggle("abierto", abierto);
      btn.setAttribute("aria-expanded", abierto ? "true" : "false");
    }
    btn.addEventListener("click", function () { poner(!menu.classList.contains("abierto")); });
    // Se cierra con Escape o al tocar fuera.
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && menu.classList.contains("abierto")) { poner(false); btn.focus(); }
    });
    document.addEventListener("click", function (ev) {
      if (menu.classList.contains("abierto") && !menu.contains(ev.target) && !btn.contains(ev.target)) poner(false);
    });
  });

  /* --- galería de la ficha ---------------------------------------------- */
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
    function buscar() {
      var original = input.value.trim(), q = plano(original);
      rej.innerHTML = "";
      if (q.length < 2) { caja.hidden = true; if (cuenta) cuenta.textContent = ""; return []; }
      var palabras = q.split(/\s+/);
      var hits = DB.productos.filter(function (p) {
        var c = cat(p.categoria);
        var texto = plano([p.nombre, p.marca, p.resumen, p.para_que, c ? c.nombre : ""].join(" "));
        return palabras.every(function (w) { return texto.indexOf(w) !== -1; });
      });
      caja.hidden = false;
      if (cuenta) cuenta.textContent = hits.length ? hits.length + (hits.length === 1 ? " resultado" : " resultados") : "Sin resultados";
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
      // Todos los resultados: si la tarjeta no está en la portada, se crea desde los datos.
      hits.forEach(function (p) {
        if (originales[p.id]) rej.appendChild(originales[p.id].cloneNode(true));
        else rej.insertAdjacentHTML("beforeend", tarjetaHTML(p));
      });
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
    // Botones de uso («Viajes», «Deporte»…): escriben la palabra en el buscador.
    var usos = $("[data-usos]");
    if (usos) {
      usos.hidden = false;
      var marcarUso = function () {
        var q = plano(input.value.trim());
        $$("[data-uso]", usos).forEach(function (b) { b.setAttribute("aria-pressed", plano(b.textContent) === q ? "true" : "false"); });
      };
      input.addEventListener("input", marcarUso);
      usos.addEventListener("click", function (ev) {
        var b = ev.target.closest ? ev.target.closest("[data-uso]") : null;
        if (!b) return;
        var quitar = b.getAttribute("aria-pressed") === "true";
        input.value = quitar ? "" : b.textContent;
        buscar();
        marcarUso();
        if (!quitar) verResultados();
      });
    }
  });

  /* --- comparador -------------------------------------------------------- */
  function radarSVG(ejes, series) {
    var tam = 360, cx = tam / 2, cy = tam / 2, r = tam / 2 - 62, n = ejes.length;
    function pt(i, v) {
      var a = -Math.PI / 2 + 2 * Math.PI * i / n;
      return [cx + r * v / 10 * Math.cos(a), cy + r * v / 10 * Math.sin(a)];
    }
    var h = '<svg class="radar" viewBox="0 0 ' + tam + " " + tam + '" role="img" aria-label="Valoraciones superpuestas">';
    [2, 4, 6, 8, 10].forEach(function (nv) {
      h += '<polygon class="radar-grid" points="' + ejes.map(function (_, i) { return pt(i, nv).join(","); }).join(" ") + '"/>';
    });
    ejes.forEach(function (ej, i) {
      var p = pt(i, 10), l = pt(i, 12.6);
      var anc = Math.abs(l[0] - cx) < 8 ? "middle" : (l[0] > cx ? "start" : "end");
      h += '<line class="radar-eje" x1="' + cx + '" y1="' + cy + '" x2="' + p[0] + '" y2="' + p[1] + '"/>';
      h += '<text class="radar-label" x="' + l[0] + '" y="' + (l[1] + 4) + '" text-anchor="' + anc + '">' + esc(ej.etiqueta) + "</text>";
    });
    series.forEach(function (s) {
      h += '<polygon class="radar-serie" style="--c:' + s.color + '" points="' +
        ejes.map(function (ej, i) { return pt(i, s.punt[ej.id] || 0).join(","); }).join(" ") + '"><title>' + esc(s.nombre) + "</title></polygon>";
    });
    return h + "</svg>";
  }

  function valorTexto(campo, v) {
    if (v == null || v === "") return "—";
    if (v === false) return "No tiene";
    if (campo.tipo === "numero") return num(v) + (campo.unidad === '"' ? '"' : " " + (campo.unidad || ""));
    return String(v);
  }

  safe("comparador", function () {
    var raiz = $("[data-comparador]");
    if (!raiz) return;
    var selector = $("[data-selector]", raiz), res = $("[data-comparador-res]", raiz), apCaja = $("[data-ap-tabs]", raiz);
    var apActual = null, secActual = null, elegidos = [];
    // Productos de un apartado: de más caro a más barato, como en las secciones.
    function deAp(id) {
      return DB.productos.filter(function (p) { return p.ap === id; }).sort(function (a, b) {
        return (b.precio == null ? -1 : b.precio) - (a.precio == null ? -1 : a.precio);
      });
    }
    function selDe(id) { return leerSel().filter(function (x) { return porId(x).ap === id; }); }
    // «porDefecto»: la selección la puso la web como ejemplo, no el visitante.
    // Mientras sea así, no se guarda ni cambia la dirección de la página.
    var porDefecto = false;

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
      contarPestanas();
    }
    // Cada pestaña dice cuántos productos tienes elegidos en ella.
    function contarPestanas() {
      var sel = leerSel();
      function poner(b, n) {
        if (!b.hasAttribute("data-nombre")) b.setAttribute("data-nombre", b.textContent);
        b.textContent = b.getAttribute("data-nombre") + (n ? " (" + n + ")" : "");
      }
      $$("[data-sec-tab]", raiz).forEach(function (b) {
        poner(b, sel.filter(function (x) { var a = apartado(porId(x).ap); return a && a.s.id === b.getAttribute("data-sec-tab"); }).length);
      });
      $$("[data-ap-tab]", raiz).forEach(function (b) {
        poner(b, sel.filter(function (x) { return porId(x).ap === b.getAttribute("data-ap-tab"); }).length);
      });
    }
    // Botones de los apartados de una sección (si tiene más de uno).
    function pintarApartados(secId) {
      secActual = secId;
      $$("[data-sec-tab]", raiz).forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-sec-tab") === secId ? "true" : "false"); });
      var s = seccion(secId);
      if (!apCaja) return;
      apCaja.innerHTML = s.apartados.map(function (a) {
        return '<button type="button" aria-pressed="false" data-ap-tab="' + esc(a.id) + '">' + esc(a.nombre) + "</button>";
      }).join("");
      apCaja.hidden = s.apartados.length < 2;
      $$("[data-ap-tab]", apCaja).forEach(function (b) {
        b.addEventListener("click", function () { elegirAp(b.getAttribute("data-ap-tab"), false); });
      });
    }
    // Al pulsar una sección se abre el apartado donde ya tengas productos elegidos; si no, el primero.
    function elegirSeccion(secId) {
      var s = seccion(secId), mejor = s.apartados[0].id, max = 0;
      s.apartados.forEach(function (a) { var n = selDe(a.id).length; if (n > max) { max = n; mejor = a.id; } });
      elegirAp(mejor, false);
    }
    function elegirAp(id, mantener) {
      var info = apartado(id);
      if (info.s.id !== secActual) pintarApartados(info.s.id);
      apActual = id;
      $$("[data-ap-tab]", raiz).forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-ap-tab") === id ? "true" : "false"); });
      var prods = deAp(id);
      if (!mantener) {
        // Si ya habías elegido productos de este apartado, vuelven; si no, se enseña un ejemplo.
        var guardados = selDe(id);
        if (guardados.length >= 2) { elegidos = guardados; porDefecto = false; }
        else {
          elegidos = guardados.slice();
          // Ejemplo: el más caro, uno de en medio y el más barato (con precio confirmado).
          var conPrecio = prods.filter(function (p) { return p.precio != null; });
          var base = conPrecio.length >= 3 ? conPrecio : prods;
          var muestra = [base[0], base[Math.floor(base.length / 2)], base[base.length - 1]].concat(prods);
          muestra.forEach(function (p) { if (p && elegidos.length < (guardados.length ? 2 : 3) && elegidos.indexOf(p.id) === -1) elegidos.push(p.id); });
          porDefecto = true;
        }
      }
      selector.innerHTML = prods.length ? prods.map(function (p) {
        return '<label class="chip"><input type="checkbox" value="' + esc(p.id) + '"' + (elegidos.indexOf(p.id) !== -1 ? " checked" : "") + "> " + esc(p.nombre) + "</label>";
      }).join("") : '<p class="nota-pie">Aún no hay productos en este apartado.</p>';
      $$("input", selector).forEach(function (inp) {
        inp.addEventListener("change", function () {
          porDefecto = false;
          if (inp.checked) { if (elegidos.indexOf(inp.value) === -1) elegidos.push(inp.value); }
          else elegidos = elegidos.filter(function (x) { return x !== inp.value; });
          pintar();
        });
      });
      pintar();
    }

    function pintar() {
      escribirHash();
      contarPestanas();
      var info = apartado(apActual), c = info ? cat(info.a.cat) : null;
      var prods = elegidos.map(porId).filter(Boolean);
      if (!c) { res.innerHTML = '<p class="vacia">Aún no hay productos para comparar.</p>'; return; }
      if (prods.length < 2) { res.innerHTML = '<p class="vacia">Marca al menos dos productos para ver la comparación.</p>'; return; }
      var ejemplo = porDefecto ? '<p class="nota-pie comp-ejemplo">Selección de ejemplo: marca o desmarca arriba los productos que quieras comparar.</p>' : "";
      var series = prods.map(function (p, i) { return { nombre: p.nombre, punt: p.punt, color: COLORES[i % COLORES.length] }; });
      var h = ejemplo + '<div class="radar-caja">' + radarSVG(c.ejes, series) + '<div><ul class="radar-series">' +
        series.map(function (s) { return '<li style="--c:' + s.color + '">' + esc(s.nombre) + "</li>"; }).join("") + '</ul><p class="nota-pie radar-explica">Nota del editor de 0 a 10 en cada criterio: cuanto más lejos del centro llega la forma, mejor.</p></div></div>';

      // La leyenda va en la celda de arriba a la izquierda, que antes quedaba vacía.
      h += '<div class="tabla-comp-caja"><table class="tabla-comp" style="--n:' + prods.length + '"><thead><tr><th scope="col" class="celda-leyenda"><span class="sr">Característica</span>' +
        '<p class="nota-pie leyenda-tabla">El mejor dato de cada fila va en verde y con un punto. «—» es un dato que no hemos podido confirmar en una fuente fiable.</p></th>';
      prods.forEach(function (p, i) {
        // Sin foto propia no se pinta el hueco gris (igual que en las tarjetas).
        var conFoto = !/pendiente(-mini)?\.svg$/.test(p.img || "");
        h += '<th scope="col" class="col-cab" style="--c:' + COLORES[i % COLORES.length] + '">' + (conFoto ? '<img src="' + esc(imgMini(p.img)) + '" alt="" loading="lazy">' : "") +
          '<a class="nombre" href="producto-' + esc(p.id) + '.html"><span class="marca-color"></span>' + esc(p.nombre) + "</a>" +
          precioHTML(p) +
          (p.url ? '<a class="btn btn-amazon btn-peq" href="' + esc(p.url) + '" target="_blank" rel="sponsored nofollow noopener">Ver en Amazon' + ICONO_EXT + '</a>' :
            '<span class="btn btn-off btn-peq">Enlace pendiente</span>') +
          '<p><button type="button" class="quitar" data-quitar="' + esc(p.id) + '">Quitar</button></p></th>';
      });
      h += "</tr></thead><tbody>";

      var NA = "no-aplica"; // criterio que no tiene sentido para ese producto
      function filaNum(etiqueta, vals, mejor, fmt) {
        var validos = vals.filter(function (v) { return typeof v === "number"; });
        var obj = null;
        if (mejor && validos.length >= 2) {
          obj = mejor === "max" ? Math.max.apply(null, validos) : Math.min.apply(null, validos);
          if (validos.every(function (v) { return v === obj; })) obj = null;
        }
        var f = "<tr><th scope=\"row\">" + esc(etiqueta) + "</th>";
        vals.forEach(function (v) {
          if (v === NA) { f += '<td class="no-aplica" title="Este criterio no tiene sentido para este producto y no cuenta en su nota">No aplica</td>'; return; }
          f += '<td class="' + (obj !== null && v === obj ? "mejor" : (v == null ? "sin-dato" : "")) + '"' + (v == null ? ' title="Dato sin confirmar en una fuente fiable"' : "") + '>' + esc(fmt(v)) + "</td>";
        });
        return f + "</tr>";
      }

      function vacio(v) { return v == null || v === ""; }
      function grupo(t) { return '<tr class="grupo"><th colspan="' + (prods.length + 1) + '">' + esc(t) + "</th></tr>"; }
      if (prods.some(function (p) { return p.para_que; })) {
        h += '<tr class="fila-paraque"><th scope="row">¿Para qué sirve?</th>';
        prods.forEach(function (p) { h += "<td>" + esc(p.para_que || "—") + "</td>"; });
        h += "</tr>";
      }
      h += filaNum("Precio orientativo", prods.map(function (p) { return p.precio; }), "min", euros);
      c.grupos.forEach(function (g) {
        var filas = "";
        g.campos.forEach(function (campo) {
          var vals = prods.map(function (p) { return p.specs[campo.id]; });
          if (vals.every(vacio)) return; // fila sin ningún dato: no se muestra
          if (campo.tipo === "numero") filas += filaNum(campo.etiqueta, vals, campo.mejor, function (v) { return valorTexto(campo, v); });
          else {
            filas += '<tr><th scope="row">' + esc(campo.etiqueta) + "</th>";
            vals.forEach(function (v) { filas += vacio(v) ? '<td class="sin-dato" title="Dato sin confirmar en una fuente fiable">—</td>' : "<td>" + esc(valorTexto(campo, v)) + "</td>"; });
            filas += "</tr>";
          }
        });
        if (filas) h += grupo(g.nombre) + filas;
      });
      h += grupo("Nuestra valoración (0 a 10)");
      h += filaNum("Nota media", prods.map(function (p) { return p.nota; }), "max", notaTxt);
      c.ejes.forEach(function (ej) {
        var vals = prods.map(function (p) { return (p.na || []).indexOf(ej.id) >= 0 ? NA : p.punt[ej.id]; });
        if (vals.every(function (v) { return vacio(v) || v === NA; })) return;
        h += filaNum(ej.etiqueta, vals, "max", function (v) { return v === 0 ? "No lo hace" : num(v); });
      });
      h += "</tbody></table></div>";
      res.innerHTML = h;
      // Si la tabla no cabe (móvil), se avisa de que se puede deslizar.
      var caja = $(".tabla-comp-caja", res);
      if (caja && caja.scrollWidth > caja.clientWidth + 4) {
        var pista = document.createElement("p");
        pista.className = "desliza";
        pista.textContent = "Desliza la tabla hacia los lados para ver los " + prods.length + " productos.";
        caja.parentNode.insertBefore(pista, caja);
      }
      $$("[data-quitar]", res).forEach(function (b) {
        b.addEventListener("click", function () {
          var id = b.getAttribute("data-quitar");
          porDefecto = false;
          elegidos = elegidos.filter(function (x) { return x !== id; });
          var inp = $('input[value="' + id + '"]', selector);
          if (inp) inp.checked = false;
          pintar();
        });
      });
    }

    $$("[data-sec-tab]", raiz).forEach(function (b) {
      b.addEventListener("click", function () { elegirSeccion(b.getAttribute("data-sec-tab")); });
    });

    var copiar = $("[data-copiar]");
    if (copiar) copiar.addEventListener("click", function () {
      var url = enlaceActual();
      function fallo() { window.prompt("Copia este enlace:", url); }
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(url).then(function () {
          copiar.textContent = "¡Enlace copiado!";
          setTimeout(function () { copiar.textContent = "Copiar enlace de esta comparación"; }, 2500);
        }, fallo);
      } else fallo();
    });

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
      elegirSeccion(h.sec || h.cat);
    } else {
      // Enlace antiguo a una categoría: su primer apartado con productos.
      var deCat = null;
      (DB.secciones || []).forEach(function (s) { s.apartados.forEach(function (a) { if (!deCat && a.cat === h.cat) deCat = a.id; }); });
      elegirAp(deCat || DB.secciones[0].apartados[0].id, false);
    }
  });
})();

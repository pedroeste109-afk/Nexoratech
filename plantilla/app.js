/* Nexora Tech · comportamiento
   Lee window.__DB__ (generado por tools/build_site.py). Todo el contenido
   importante ya está en el HTML; esto solo añade: menú móvil, galería,
   buscador, ordenar, contador del comparador y el propio comparador. */
(function () {
  "use strict";

  var DB = window.__DB__ || { productos: [], categorias: [] };
  var CLAVE = "nexora-comparar";
  var COLORES = ["#6d5dfc", "#00a8a8", "#f0663a", "#d43f8d", "#3b82f6", "#16a34a"];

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
  function euros(v) {
    if (v == null) return "Consultar precio";
    var s = v.toFixed(2).split(".");
    var ent = s[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return (s[1] === "00" ? ent : ent + "," + s[1]) + " €";
  }
  function num(v) { return v == null ? "—" : String(v).replace(".", ","); }

  /* --- selección del comparador (guardada en el navegador) -------------- */
  function leerSel() {
    try { var v = JSON.parse(localStorage.getItem(CLAVE) || "[]"); return Array.isArray(v) ? v : []; } catch (e) { return []; }
  }
  function guardarSel(lista) {
    try { localStorage.setItem(CLAVE, JSON.stringify(lista)); } catch (e) { /* modo privado */ }
    pintarContador(lista);
  }
  function pintarContador(lista) {
    $$("[data-contador]").forEach(function (el) {
      el.textContent = lista.length;
      el.hidden = lista.length === 0;
    });
    $$("[data-comparar]").forEach(function (b) {
      var dentro = lista.indexOf(b.getAttribute("data-comparar")) !== -1;
      b.classList.toggle("activo", dentro);
      b.textContent = dentro ? "✓ En el comparador" : (b.closest(".ficha") ? "+ Añadir al comparador" : "+ Comparar");
    });
  }

  /* --- menú móvil -------------------------------------------------------- */
  safe("menu", function () {
    var btn = $("[data-menu]"), menu = $("#menu");
    if (!btn || !menu) return;
    btn.addEventListener("click", function () {
      var abierto = menu.classList.toggle("abierto");
      btn.setAttribute("aria-expanded", abierto ? "true" : "false");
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
  safe("botones-comparar", function () {
    $$("[data-comparar]").forEach(function (b) {
      b.addEventListener("click", function (ev) {
        if ($("[data-comparador]")) return;
        ev.preventDefault();
        var id = b.getAttribute("data-comparar");
        var c = b.getAttribute("data-cat");
        var lista = leerSel().filter(function (x) { var p = porId(x); return p && p.categoria === c; });
        var pos = lista.indexOf(id);
        if (pos === -1) lista.push(id); else lista.splice(pos, 1);
        guardarSel(lista);
        if (pos === -1 && lista.length >= 2) {
          b.textContent = "✓ Añadido · ver comparación";
          b.addEventListener("click", function ir() { location.href = "comparador.html#c=" + leerSel().join(","); }, { once: true });
        }
      });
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

  /* --- buscador de la portada ------------------------------------------- */
  safe("buscar", function () {
    var input = $("[data-buscar]"), caja = $("[data-resultados]"), rej = $("[data-rejilla-busqueda]");
    if (!input || !caja || !rej) return;
    var originales = {};
    $$(".tarjeta").forEach(function (t) { if (!originales[t.dataset.producto]) originales[t.dataset.producto] = t; });
    input.addEventListener("input", function () {
      var q = input.value.trim().toLowerCase();
      rej.innerHTML = "";
      if (q.length < 2) { caja.hidden = true; return; }
      var hits = DB.productos.filter(function (p) {
        return (p.nombre + " " + p.marca + " " + p.resumen).toLowerCase().indexOf(q) !== -1;
      });
      caja.hidden = false;
      if (!hits.length) { rej.innerHTML = '<p class="vacia">No hemos encontrado nada con «' + esc(q) + '».</p>'; return; }
      hits.forEach(function (p) { if (originales[p.id]) rej.appendChild(originales[p.id].cloneNode(true)); });
    });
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
    if (campo.tipo === "numero") return num(v) + (campo.unidad === '"' ? '"' : " " + (campo.unidad || ""));
    return String(v);
  }

  safe("comparador", function () {
    var raiz = $("[data-comparador]");
    if (!raiz) return;
    var selector = $("[data-selector]", raiz), res = $("[data-comparador-res]", raiz);
    var catActual = null, elegidos = [];

    function leerHash() {
      var h = location.hash.replace(/^#/, ""), out = {};
      h.split("&").forEach(function (par) { var kv = par.split("="); if (kv[0]) out[kv[0]] = decodeURIComponent(kv[1] || ""); });
      return out;
    }
    function escribirHash() {
      var h = elegidos.length ? "c=" + elegidos.join(",") : "cat=" + catActual;
      if (history.replaceState) history.replaceState(null, "", "#" + h); else location.hash = h;
      guardarSel(elegidos.slice());
    }
    function elegirCat(id, mantener) {
      catActual = id;
      $$("[data-cat-tab]", raiz).forEach(function (b) { b.setAttribute("aria-selected", b.getAttribute("data-cat-tab") === id ? "true" : "false"); });
      if (!mantener) elegidos = [];
      var prods = DB.productos.filter(function (p) { return p.categoria === id; });
      if (!mantener && prods.length >= 2) elegidos = prods.slice(0, Math.min(3, prods.length)).map(function (p) { return p.id; });
      selector.innerHTML = prods.length ? prods.map(function (p) {
        return '<label class="chip"><input type="checkbox" value="' + esc(p.id) + '"' + (elegidos.indexOf(p.id) !== -1 ? " checked" : "") + "> " + esc(p.nombre) + "</label>";
      }).join("") : '<p class="nota-pie">Aún no hay productos en esta categoría.</p>';
      $$("input", selector).forEach(function (inp) {
        inp.addEventListener("change", function () {
          if (inp.checked) { if (elegidos.indexOf(inp.value) === -1) elegidos.push(inp.value); }
          else elegidos = elegidos.filter(function (x) { return x !== inp.value; });
          pintar();
        });
      });
      pintar();
    }

    function pintar() {
      escribirHash();
      var c = cat(catActual);
      var prods = elegidos.map(porId).filter(Boolean);
      if (prods.length < 2) { res.innerHTML = '<p class="vacia">Marca al menos dos productos para ver la comparación.</p>'; return; }
      var series = prods.map(function (p, i) { return { nombre: p.nombre, punt: p.punt, color: COLORES[i % COLORES.length] }; });
      var h = '<div class="radar-caja">' + radarSVG(c.ejes, series) + '<ul class="radar-series">' +
        series.map(function (s) { return '<li style="--c:' + s.color + '">' + esc(s.nombre) + "</li>"; }).join("") + "</ul></div>";

      h += '<div class="tabla-comp-caja"><table class="tabla-comp"><thead><tr><th scope="col"><span class="sr">Característica</span></th>';
      prods.forEach(function (p, i) {
        h += '<th scope="col" class="col-cab" style="--c:' + COLORES[i % COLORES.length] + '"><img src="' + esc(p.img) + '" alt="" loading="lazy">' +
          '<a class="nombre" href="producto-' + esc(p.id) + '.html"><span class="marca-color"></span>' + esc(p.nombre) + "</a>" +
          '<div class="precio"><span class="precio-actual">' + euros(p.precio) + "</span></div>" +
          (p.url ? '<a class="btn btn-amazon btn-peq" href="' + esc(p.url) + '" target="_blank" rel="sponsored nofollow noopener">Ver en Amazon ↗</a>' :
            '<span class="btn btn-off btn-peq">Enlace pendiente</span>') +
          '<p><button type="button" class="quitar" data-quitar="' + esc(p.id) + '">Quitar</button></p></th>';
      });
      h += "</tr></thead><tbody>";

      function filaNum(etiqueta, vals, mejor, fmt) {
        var validos = vals.filter(function (v) { return typeof v === "number"; });
        var obj = null;
        if (mejor && validos.length >= 2) {
          obj = mejor === "max" ? Math.max.apply(null, validos) : Math.min.apply(null, validos);
          if (validos.every(function (v) { return v === obj; })) obj = null;
        }
        var f = "<tr><th scope=\"row\">" + esc(etiqueta) + "</th>";
        vals.forEach(function (v) { f += '<td class="' + (obj !== null && v === obj ? "mejor" : (v == null ? "sin-dato" : "")) + '"' + (v == null ? ' title="La marca no publica este dato"' : "") + '>' + esc(fmt(v)) + "</td>"; });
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
            vals.forEach(function (v) { filas += vacio(v) ? '<td class="sin-dato" title="La marca no publica este dato">—</td>' : "<td>" + esc(valorTexto(campo, v)) + "</td>"; });
            filas += "</tr>";
          }
        });
        if (filas) h += grupo(g.nombre) + filas;
      });
      h += grupo("Nuestra valoración (0 a 10)");
      h += filaNum("Nota media", prods.map(function (p) { return p.nota; }), "max", num);
      c.ejes.forEach(function (ej) {
        var vals = prods.map(function (p) { return p.punt[ej.id]; });
        if (vals.every(vacio)) return;
        h += filaNum(ej.etiqueta, vals, "max", function (v) { return v === 0 ? "No lo hace" : num(v); });
      });
      h += "</tbody></table></div>";
      res.innerHTML = h;
      $$("[data-quitar]", res).forEach(function (b) {
        b.addEventListener("click", function () {
          var id = b.getAttribute("data-quitar");
          elegidos = elegidos.filter(function (x) { return x !== id; });
          var inp = $('input[value="' + id + '"]', selector);
          if (inp) inp.checked = false;
          pintar();
        });
      });
    }

    $$("[data-cat-tab]", raiz).forEach(function (b) {
      b.addEventListener("click", function () { elegirCat(b.getAttribute("data-cat-tab"), false); });
    });

    var copiar = $("[data-copiar]");
    if (copiar) copiar.addEventListener("click", function () {
      var url = location.href;
      if (navigator.clipboard) navigator.clipboard.writeText(url).then(function () { copiar.textContent = "¡Enlace copiado!"; }, function () {});
    });

    // Estado inicial: #c=ids  >  #cat=id  >  lo guardado  >  primera categoría con productos
    var h = leerHash();
    var ids = (h.c ? h.c.split(",") : leerSel()).filter(function (x) { return porId(x); });
    var primera = null;
    for (var i = 0; i < DB.categorias.length; i++) {
      var id = DB.categorias[i].id;
      if (DB.productos.some(function (p) { return p.categoria === id; })) { primera = id; break; }
    }
    if (ids.length) {
      var c0 = porId(ids[0]).categoria;
      elegidos = ids.filter(function (x) { return porId(x).categoria === c0; });
      if (elegidos.length < 2) {
        DB.productos.forEach(function (p) { if (p.categoria === c0 && elegidos.length < 2 && elegidos.indexOf(p.id) === -1) elegidos.push(p.id); });
      }
      elegirCat(c0, true);
    } else {
      elegirCat(h.cat && cat(h.cat) ? h.cat : (primera || DB.categorias[0].id), false);
    }
  });
})();

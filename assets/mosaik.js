(function () {
  "use strict";
  var root = document.getElementById("mosaik");
  if (!root) return;
  var MON = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
  var NAME = { e: "Erfüllt", b: "Beschlossen, gilt noch nicht", g: "Gebrochen oder Frist verfehlt", o: "Offen" };
  var GLYPH = { e: "✓", b: "◐", g: "✕", o: "" };
  var RANG = { e: 0, b: 1, g: 2, o: 3 };
  function el(tag, cls, txt) { var n = document.createElement(tag); if (cls) n.className = cls; if (txt != null) n.textContent = txt; return n; }
  function mlabel(m) { return MON[parseInt(m.slice(5), 10) - 1] + " " + m.slice(0, 4); }
  function fehler() { root.querySelector(".mlade").textContent = "Die Zusagen konnten nicht geladen werden. Bitte später noch einmal versuchen oder die Listen der Parteien nutzen."; }
  fetch(root.getAttribute("data-json")).then(function (r) { return r.json(); }).then(start).catch(fehler);

  function start(D) {
    var Z = D.z, N = D.monate.length, LAST = N - 1;
    var mi = LAST, partei = -1, ordnung = "status", sel = -1, timer = null, btns = [], aktiv = null;
    var feld = document.getElementById("m-feld"), detail = document.getElementById("m-detail"), range = document.getElementById("m-range");
    var count = document.getElementById("m-count"), sr = document.getElementById("m-sr"), hinweis = document.getElementById("m-hinweis"), play = document.getElementById("m-play");
    root.querySelector(".mlade").hidden = true; root.querySelector(".mbedien").hidden = false;
    range.max = LAST; range.value = LAST;

    function st(z) { return z.h.charAt(mi); }
    function sname(z) { var s = st(z); return (s === "o" && mi < LAST) ? "Noch nicht erfüllt" : NAME[s]; }
    function labelOf(z) { return D.parteien[z.p] + ": " + z.x + ". Stand " + mlabel(D.monate[mi]) + ": " + sname(z) + "."; }

    // Schalter
    function schalter(box, liste, aktivFn, onWahl) {
      box.textContent = "";
      liste.forEach(function (it) {
        var b = el("button", "mchip", it[1]); b.type = "button"; b.setAttribute("aria-pressed", aktivFn(it[0]) ? "true" : "false");
        b.addEventListener("click", function () { onWahl(it[0]); }); box.appendChild(b);
      });
    }
    function schalterNeu() {
      schalter(document.getElementById("m-partei"), [[-1, "Beide"]].concat(D.parteien.map(function (n, i) { return [i, n]; })), function (v) { return v === partei; }, function (v) { partei = v; render(); ansage(); schalterNeu(); });
      var o = [["status", "Nach Status"]]; if (D.themen.length) o.push(["thema", "Nach Thema"]);
      schalter(document.getElementById("m-ordnung"), o, function (v) { return v === ordnung; }, function (v) { ordnung = v; render(); ansage(); schalterNeu(); });
    }

    function zahlen() {
      var teile = D.parteien.map(function (n, p) {
        var all = 0, e = 0; Z.forEach(function (z) { if (z.p === p) { all++; if (st(z) === "e") e++; } });
        return n + " " + e + " von " + all + " erfüllt";
      });
      var c = { e: 0, b: 0, g: 0, o: 0 }; Z.forEach(function (z) { if (partei < 0 || z.p === partei) c[st(z)]++; });
      return "Stand " + mlabel(D.monate[mi]) + ": " + teile.join(", ") + ". Angezeigt: " + c.e + " erfüllt, " + c.b + " beschlossen, " + c.g + " gebrochen oder Frist verfehlt, " + c.o + (mi < LAST ? " noch nicht erfüllt." : " offen.");
    }
    function ansage() { sr.textContent = zahlen() + (partei >= 0 ? " Gefiltert: " + D.parteien[partei] + "." : "") + " Ordnung: " + (ordnung === "status" ? "nach Status" : "nach Thema") + "."; }

    function render() {
      var rows = [];
      Z.forEach(function (z, i) { if (partei < 0 || z.p === partei) rows.push(i); });
      rows.sort(function (a, b) {
        if (ordnung === "thema") { var d = Z[a].t - Z[b].t; if (d) return d; }
        var r = RANG[st(Z[a])] - RANG[st(Z[b])]; return r || a - b;
      });
      feld.textContent = ""; btns = []; var frag = document.createDocumentFragment(), lastT = -2, grp = null;
      rows.forEach(function (i) {
        var z = Z[i];
        if (ordnung === "thema" && z.t !== lastT) {
          lastT = z.t; var h = el("h3", "mgrp", (D.themen[z.t] || "Ohne Thema")); frag.appendChild(h);
        }
        var b = el("button", "mq " + st(z)); b.type = "button"; b.setAttribute("data-i", i); b.tabIndex = -1;
        b.setAttribute("aria-label", labelOf(z)); b.setAttribute("aria-pressed", i === sel ? "true" : "false");
        var g = el("span", "mg", GLYPH[st(z)]); g.setAttribute("aria-hidden", "true"); b.appendChild(g);
        frag.appendChild(b); btns.push(b);
      });
      feld.appendChild(frag);
      var f = btns.filter(function (b) { return +b.getAttribute("data-i") === sel; })[0] || (aktiv && btns.filter(function (b) { return b.getAttribute("data-i") === aktiv; })[0]) || btns[0];
      if (f) { f.tabIndex = 0; aktiv = f.getAttribute("data-i"); }
      count.textContent = zahlen();
      hinweis.hidden = mi === LAST;
      document.getElementById("m-monat").textContent = mlabel(D.monate[mi]);
      range.setAttribute("aria-valuetext", mlabel(D.monate[mi]));
      if (sel >= 0) zeige(sel, false);
    }

    function zeige(i, fokus) {
      sel = i; var z = Z[i];
      btns.forEach(function (b) { b.setAttribute("aria-pressed", +b.getAttribute("data-i") === i ? "true" : "false"); });
      detail.textContent = ""; detail.hidden = false;
      var k = el("div", "mdk"); k.appendChild(el("strong", null, D.parteien[z.p])); k.appendChild(document.createTextNode(" · " + (D.kapitel[z.c] || "") + (z.t >= 0 && D.themen[z.t] ? " · " + D.themen[z.t] : "")));
      var x = el("button", "mx", "Schließen"); x.type = "button"; x.addEventListener("click", function () { var f = btns.filter(function (b) { return +b.getAttribute("data-i") === sel; })[0]; sel = -1; detail.hidden = true; detail.textContent = ""; btns.forEach(function (b) { b.setAttribute("aria-pressed", "false"); }); if (f) f.focus(); });
      var kopf = el("div", "mdkopf"); kopf.appendChild(k); kopf.appendChild(x); detail.appendChild(kopf);
      detail.appendChild(el("p", "mdt", z.x));
      var p = el("p", "mds"); p.appendChild(el("strong", null, "Stand " + mlabel(D.monate[mi]) + ": ")); p.appendChild(document.createTextNode((GLYPH[st(z)] ? GLYPH[st(z)] + " " : "") + sname(z)));
      var ab = z.h.indexOf("e"); if (ab >= 0 && st(z) === "e" && ab > 0) p.appendChild(document.createTextNode(" (seit dem Stand " + mlabel(D.monate[ab]) + ")"));
      detail.appendChild(p);
      if (z.m) { detail.appendChild(el("span", "lab", "Prüfmaßstab")); detail.appendChild(el("p", null, z.m)); }
      if (z.a) { detail.appendChild(el("span", "lab", "Rechtsakt · Beleg")); detail.appendChild(el("p", null, z.a)); }
      var l = el("a", "mehr", "Zur Zusage →"); l.href = z.u; detail.appendChild(l);
    }

    feld.addEventListener("click", function (ev) {
      var b = ev.target.closest ? ev.target.closest("button.mq") : null; if (!b) return;
      btns.forEach(function (x) { x.tabIndex = -1; }); b.tabIndex = 0; aktiv = b.getAttribute("data-i"); zeige(+aktiv, false);
    });
    feld.addEventListener("focusin", function (ev) {
      var b = ev.target; if (!b.classList || !b.classList.contains("mq")) return;
      btns.forEach(function (x) { x.tabIndex = -1; }); b.tabIndex = 0; aktiv = b.getAttribute("data-i");
    });
    feld.addEventListener("keydown", function (ev) {
      var b = ev.target; if (!b.classList || !b.classList.contains("mq")) return;
      var i = btns.indexOf(b), ziel = null, key = ev.key;
      if (key === "ArrowRight") ziel = btns[i + 1]; else if (key === "ArrowLeft") ziel = btns[i - 1];
      else if (key === "Home") ziel = btns[0]; else if (key === "End") ziel = btns[btns.length - 1];
      else if (key === "ArrowDown" || key === "ArrowUp") {
        var r = b.getBoundingClientRect(), best = null, bd = 1e9, dy = key === "ArrowDown" ? 1 : -1;
        btns.forEach(function (c) {
          var q = c.getBoundingClientRect(), v = (q.top - r.top) * dy; if (v < 4) return;
          var d = v * 1000 + Math.abs(q.left - r.left); if (d < bd) { bd = d; best = c; }
        });
        ziel = best;
      } else return;
      ev.preventDefault(); if (ziel) ziel.focus();
    });

    range.addEventListener("input", function () { mi = +range.value; render(); });
    range.addEventListener("change", function () { ansage(); });
    play.addEventListener("click", function () {
      if (timer) { stop(); return; }
      if (mi >= LAST) { mi = 0; range.value = 0; render(); }
      play.textContent = "Pause"; play.setAttribute("aria-pressed", "true");
      timer = setInterval(function () { if (mi >= LAST) { stop(); return; } mi++; range.value = mi; render(); }, 600);
    });
    function stop() { clearInterval(timer); timer = null; play.textContent = "Zeitreise abspielen"; play.setAttribute("aria-pressed", "false"); ansage(); }

    schalterNeu(); render(); ansage();
  }
})();

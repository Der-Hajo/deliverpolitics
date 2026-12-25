(function () {
  "use strict";
  var root = document.getElementById("suche");
  if (!root) return;
  function el(tag, cls, txt) { var n = document.createElement(tag); if (cls) n.className = cls; if (txt != null) n.textContent = txt; return n; }
  var QUELLEN = JSON.parse(root.getAttribute("data-quellen"));
  var STAT = { e: ["Erfüllt", "ok"], b: ["Beschlossen, gilt noch nicht", "be"], g: ["Gebrochen oder Frist verfehlt", "br"], o: ["Offen", "of"] };
  var STATWAHL = [["", "Alle"], ["e", "Erfüllt"], ["b", "Beschlossen"], ["g", "Gebrochen oder Frist verfehlt"], ["o", "Offen"]];
  var pOrder = [], alle = [], filt = { par: "", partei: "", status: "" }, treffer = [], zeige = 30, MAX = 30;
  var q = document.getElementById("s-q"), zaehl = document.getElementById("s-count"), liste = document.getElementById("s-liste"), mehr = document.getElementById("s-mehr");
  // Umlaute vereinheitlichen: „Bürgergeld“, „Burgergeld“ und „Buergergeld“ finden dasselbe
  function norm(t) { return String(t || "").toLowerCase().replace(/ß/g, "ss").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/ae/g, "a").replace(/oe/g, "o").replace(/ue/g, "u"); }

  function laden() {
    return Promise.all(QUELLEN.map(function (Q, i) {
      return fetch(Q.json).then(function (r) { return r.json(); }).then(function (D) {
        D.parteien.forEach(function (n) { if (pOrder.indexOf(n) < 0) pOrder.push(n); });
        D.z.forEach(function (z) {
          var st = z.h.charAt(z.h.length - 1), partei = D.parteien[z.p], thema = D.themen[z.t] || "", kap = D.kapitel[z.c] || "";
          alle.push({ par: Q.id, parName: Q.name, partei: partei, thema: thema, kap: kap, x: z.x, m: z.m || "", a: z.a || "", st: st, u: Q.id + "/" + z.u,
                      such: norm([z.x, kap, thema, partei, z.m, z.a].join(" ")) });
        });
      });
    }));
  }

  function chips(box, liste, aktivFn, onWahl, label) {
    box.textContent = "";
    liste.forEach(function (it) {
      var b = el("button", null, it[1]); b.type = "button"; b.setAttribute("aria-pressed", aktivFn(it[0]) ? "true" : "false");
      b.addEventListener("click", function () { onWahl(it[0]); }); box.appendChild(b);
    });
  }
  function parteien() {
    var m = {}; alle.forEach(function (z) { if (!filt.par || z.par === filt.par) m[z.partei] = 1; });
    return pOrder.filter(function (n) { return m[n]; });
  }
  function schalter() {
    chips(document.getElementById("s-par"), [["", "Alle"]].concat(QUELLEN.map(function (Q) { return [Q.id, Q.name]; })), function (v) { return v === filt.par; },
      function (v) { filt.par = v; if (filt.partei && parteien().indexOf(filt.partei) < 0) filt.partei = ""; aktual(); });
    chips(document.getElementById("s-partei"), [["", "Alle"]].concat(parteien().map(function (n) { return [n, n]; })), function (v) { return v === filt.partei; },
      function (v) { filt.partei = v; aktual(); });
    chips(document.getElementById("s-status"), STATWAHL, function (v) { return v === filt.status; }, function (v) { filt.status = v; aktual(); });
  }

  function suchen() {
    var w = norm(q.value).split(/\s+/).filter(Boolean);
    treffer = alle.filter(function (z) {
      if (filt.par && z.par !== filt.par) return false;
      if (filt.partei && z.partei !== filt.partei) return false;
      if (filt.status && z.st !== filt.status) return false;
      for (var i = 0; i < w.length; i++) if (z.such.indexOf(w[i]) < 0) return false;
      return true;
    });
  }
  function zeichne() {
    liste.textContent = "";
    treffer.slice(0, zeige).forEach(function (z) {
      var li = el("li", "sl-" + STAT[z.st][1]);
      var k = el("div", "skopf"); k.appendChild(el("strong", null, STAT[z.st][0])); k.appendChild(document.createTextNode(" · " + z.partei + " · " + z.parName + (z.thema ? " · " + z.thema : ""))); li.appendChild(k);
      li.appendChild(el("p", "sx", z.x));
      var det = el("details"); det.appendChild(el("summary", null, "Prüfmaßstab und Beleg"));
      det.appendChild(el("span", "lab", "Prüfmaßstab")); det.appendChild(el("p", null, z.m || "–"));
      det.appendChild(el("span", "lab", "Rechtsakt · Beleg")); det.appendChild(el("p", null, z.a || "–"));
      li.appendChild(det);
      var l = el("a", "mehr", "Zur Zusage →"); l.href = z.u; li.appendChild(l);
      liste.appendChild(li);
    });
    mehr.hidden = treffer.length <= zeige;
    mehr.textContent = "Weitere " + Math.min(MAX, treffer.length - zeige) + " anzeigen";
  }
  var zt = null;
  function melden() {
    var t = treffer.length + " von " + alle.length + " Zusagen" + (treffer.length > zeige ? " (die ersten " + zeige + " sind zu sehen)" : "") + ".";
    if (!treffer.length) t = "Keine Zusage gefunden. Versuche einen anderen Begriff oder nimm einen Filter heraus.";
    zaehl.textContent = t;
  }
  function aktual() {
    zeige = MAX; schalter(); suchen(); zeichne(); melden();
    try { var u = new URL(location.href); if (q.value) u.searchParams.set("q", q.value); else u.searchParams.delete("q"); history.replaceState(null, "", u); } catch (e) {}
  }
  q.addEventListener("input", function () { clearTimeout(zt); zt = setTimeout(aktual, 150); });
  document.getElementById("s-form").addEventListener("submit", function (ev) { ev.preventDefault(); aktual(); });
  mehr.addEventListener("click", function () { zeige += MAX; zeichne(); melden(); });

  laden().then(function () {
    root.querySelector(".mlade").hidden = true; root.querySelector(".sbedien").hidden = false;
    try { var v = new URL(location.href).searchParams.get("q"); if (v) q.value = v; } catch (e) {}
    aktual();
  }).catch(function () { root.querySelector(".mlade").textContent = "Die Zusagen konnten nicht geladen werden. Bitte später noch einmal versuchen."; });
})();

(function () {
  "use strict";
  var NAMEN = { ok: "Erfüllt", be: "Beschlossen, noch nicht in Kraft", br: "Gebrochen oder Frist verfehlt", of: "Offen" };
  function el(tag, cls, txt) { var n = document.createElement(tag); if (cls) n.className = cls; if (txt != null) n.textContent = txt; return n; }

  // 1. Frag dich selbst
  var sec = document.getElementById("spiel");
  if (sec) {
    sec.hidden = false;
    var box = document.getElementById("sbox"), daten = null, runde = 0, richtig = 0, RUNDEN = 10, cur = null;
    function ziehe() {
      var ok = daten.filter(function (z) { return z.s === "ok"; }), rest = daten.filter(function (z) { return z.s !== "ok"; });
      var pool = Math.random() < 0.5 ? ok : rest;
      return pool[Math.floor(Math.random() * pool.length)];
    }
    function frage() {
      cur = ziehe(); box.textContent = ""; box.setAttribute("aria-live", "polite");
      var k = el("div", "sk1"); k.appendChild(el("span", null, "Runde " + (runde + 1) + " von " + RUNDEN)); k.appendChild(el("span", null, richtig + " richtig"));
      box.appendChild(k);
      box.appendChild(el("div", "smeta", "Kapitel: " + cur.k));
      box.appendChild(el("div", "sver", cur.v));
      box.appendChild(el("h3", "sfrage", cur.t));
      var opt = el("div", "sopt");
      ["ok", "be", "br", "of"].forEach(function (s) {
        var b = el("button", s, NAMEN[s]); b.type = "button"; b.setAttribute("data-s", s);
        b.addEventListener("click", function () { antwort(s, opt); }); opt.appendChild(b);
      });
      box.appendChild(opt);
    }
    function antwort(s, opt) {
      var gut = s === cur.s; if (gut) richtig++; runde++;
      opt.querySelectorAll("button").forEach(function (b) {
        b.disabled = true;
        var bs = b.getAttribute("data-s"), tag = "";
        if (bs === cur.s) { b.classList.add("richtig"); tag = bs === s ? "Dein Tipp · richtig" : "Richtig"; }
        else if (bs === s) { b.classList.add("falsch"); tag = "Dein Tipp · falsch"; }
        if (tag) { b.appendChild(el("span", "stag", tag)); }
      });
      var r = el("div", "sres");
      var p = el("p"); p.appendChild(el("strong", null, gut ? "Richtig. " : "Nicht ganz. ")); p.appendChild(document.createTextNode(gut ? "Stand: " + cur.l + "." : "Du hast „" + NAMEN[s] + "“ gewählt. Stand: " + cur.l + "."));
      r.appendChild(p);
      var a = el("span", "lab", "Prüfmaßstab"); r.appendChild(a); r.appendChild(el("p", null, cur.m));
      if (cur.a) { r.appendChild(el("span", "lab", "Rechtsakt · Beleg")); r.appendChild(el("p", null, cur.a)); }
      var l = el("a", "mehr", "Zur Zusage →"); l.href = cur.u; r.appendChild(l); r.appendChild(document.createTextNode(" "));
      var n = el("button", "sbtn", runde >= RUNDEN ? "Ergebnis ansehen" : "Nächste Zusage"); n.type = "button"; n.style.marginLeft = "16px";
      n.addEventListener("click", runde >= RUNDEN ? ende : frage); r.appendChild(n); box.appendChild(r); n.focus();
    }
    function ende() {
      box.textContent = "";
      box.appendChild(el("h3", "sfrage", richtig + " von " + RUNDEN + " richtig"));
      box.appendChild(el("p", "smeta", "Alle Zusagen mit Prüfmaßstab und Beleg stehen bei den Parteien und Themen."));
      var b = el("button", "sbtn", "Noch einmal"); b.type = "button"; b.addEventListener("click", function () { runde = 0; richtig = 0; frage(); }); box.appendChild(b); b.focus();
    }
    document.getElementById("sstart").addEventListener("click", function () {
      var b = this; b.disabled = true; b.textContent = "Lädt …";
      fetch("assets/zusagen-start.json").then(function (r) { return r.json(); }).then(function (d) { daten = d; frage(); })
        .catch(function () { b.disabled = false; b.textContent = "Spiel starten"; box.appendChild(el("p", "smeta", "Die Zusagen konnten nicht geladen werden. Bitte später noch einmal versuchen.")); });
    });
  }

  // 2. Dein Thema
  var dt = document.getElementById("dthema");
  if (dt) {
    dt.hidden = false;
    var chips = dt.querySelectorAll(".tchips button"), panels = dt.querySelectorAll(".tpanel");
    function wahl(t) {
      chips.forEach(function (c) { c.setAttribute("aria-pressed", c.getAttribute("data-t") === t ? "true" : "false"); });
      panels.forEach(function (p) { p.hidden = p.getAttribute("data-t") !== t; });
    }
    chips.forEach(function (c) { c.addEventListener("click", function () { wahl(c.getAttribute("data-t")); }); });
    if (chips.length) wahl(chips[0].getAttribute("data-t"));
  }
})();

(function () {
  "use strict";
  var root = document.getElementById("tour");
  if (!root) return;
  function el(tag, cls, txt) { var n = document.createElement(tag); if (cls) n.className = cls; if (txt != null) n.textContent = txt; return n; }
  var steps = [].slice.call(root.querySelectorAll(".ts")), last = steps.length - 1, cur = 0;
  root.classList.add("js");
  var prog = root.querySelector(".tprog"), nav = root.querySelector(".tnav");
  prog.textContent = ""; steps.forEach(function () { prog.appendChild(el("i")); });
  var prev = el("button", "tprev", "Zurück"), next = el("button", "sbtn tnext", "Weiter"), zaehl = el("span", "tzaehl");
  prev.type = "button"; next.type = "button"; nav.textContent = ""; nav.appendChild(prev); nav.appendChild(zaehl); nav.appendChild(next);
  function zeige(n, fokus) {
    cur = Math.max(0, Math.min(last, n));
    steps.forEach(function (s, k) { s.hidden = k !== cur; });
    [].forEach.call(prog.children, function (d, k) { d.className = k <= cur ? "an" : ""; });
    zaehl.textContent = "Schritt " + (cur + 1) + " von " + (last + 1);
    prev.style.visibility = cur === 0 ? "hidden" : "visible"; next.style.display = cur === last ? "none" : "";
    if (fokus) { var h = steps[cur].querySelector("h2"); if (h) h.focus(); window.scrollTo(0, root.getBoundingClientRect().top + window.pageYOffset - 16); }
  }
  prev.addEventListener("click", function () { zeige(cur - 1, true); });
  next.addEventListener("click", function () { zeige(cur + 1, true); });
  zeige(0, false);

  // Schritt 1 und 2: eine zufällige Zusage (erfüllt oder offen), für beide Parteien gleich wahrscheinlich
  var bsp = document.getElementById("t-bsp"), pruef = document.getElementById("t-pruef");
  fetch(root.getAttribute("data-json")).then(function (r) { return r.json(); }).then(function (d) {
    var pool = d.filter(function (z) { return (z.s === "ok" || z.s === "of") && z.m && z.a && z.t.length <= 120; });
    var ok = pool.filter(function (z) { return z.s === "ok"; }), of = pool.filter(function (z) { return z.s === "of"; });
    var wahl = Math.random() < 0.5 ? ok : of, z = wahl[Math.floor(Math.random() * wahl.length)];
    bsp.textContent = "";
    bsp.appendChild(el("div", "smeta", z.p + " · Kapitel: " + z.k));
    bsp.appendChild(el("div", "sver", z.v));
    bsp.appendChild(el("h3", "sfrage", z.t));
    var opt = el("div", "sopt"), res = el("div", "sres"); res.hidden = true;
    var AUSW = [["ok", "Schon umgesetzt"], ["of", "Noch nicht umgesetzt"]];
    AUSW.forEach(function (a) {
      var b = el("button", a[0], a[1]); b.type = "button"; b.setAttribute("data-s", a[0]);
      b.addEventListener("click", function () {
        var gut = a[0] === z.s;
        opt.querySelectorAll("button").forEach(function (x) {
          x.disabled = true; var xs = x.getAttribute("data-s"), tag = "";
          if (xs === z.s) { x.classList.add("richtig"); tag = xs === a[0] ? "Dein Tipp · richtig" : "Richtig"; }
          else if (xs === a[0]) { x.classList.add("falsch"); tag = "Dein Tipp · falsch"; }
          if (tag) x.appendChild(el("span", "stag", tag));
        });
        var p = el("p"); p.appendChild(el("strong", null, gut ? "Richtig. " : "Nicht ganz. "));
        p.appendChild(document.createTextNode(gut ? "Stand: " + z.l + "." : "Du hast „" + a[1] + "“ gewählt. Stand: " + z.l + "."));
        res.textContent = ""; res.appendChild(p);
        var w = el("button", "sbtn", "Weiter zur Prüfung"); w.type = "button"; w.addEventListener("click", function () { zeige(1, true); });
        res.appendChild(w); res.hidden = false; w.focus();
      });
      opt.appendChild(b);
    });
    bsp.appendChild(opt); bsp.appendChild(res);
    pruef.textContent = "";
    pruef.appendChild(el("div", "smeta", z.p + " · Kapitel: " + z.k));
    pruef.appendChild(el("div", "sver", z.v));
    pruef.appendChild(el("h3", "sfrage", z.t));
    pruef.appendChild(el("span", "lab", "Prüfmaßstab")); pruef.appendChild(el("p", null, z.m));
    pruef.appendChild(el("span", "lab", "Rechtsakt · Beleg")); pruef.appendChild(el("p", null, z.a));
    var st = el("p"); st.appendChild(el("strong", null, "Stand: ")); st.appendChild(document.createTextNode(z.l + ". ")); var l = el("a", "mehr", "Zur Zusage →"); l.href = z.u; st.appendChild(l); pruef.appendChild(st);
  }).catch(function () {
    bsp.textContent = "Die Beispiel-Zusage konnte nicht geladen werden. Du kannst trotzdem mit „Weiter“ fortfahren.";
    pruef.textContent = "Zu jeder Zusage steht vorab fest, wann sie als erfüllt gilt (Prüfmaßstab), und welcher Rechtsakt das belegt.";
  });

  // Schritt 4: Thema wählen
  var chips = root.querySelectorAll(".tchips button"), panels = root.querySelectorAll(".tpanel");
  function thema(t) {
    chips.forEach(function (c) { c.setAttribute("aria-pressed", c.getAttribute("data-t") === t ? "true" : "false"); });
    panels.forEach(function (p) { p.hidden = p.getAttribute("data-t") !== t; });
  }
  chips.forEach(function (c) { c.addEventListener("click", function () { thema(c.getAttribute("data-t")); }); });
  if (chips.length) thema(chips[0].getAttribute("data-t"));
})();

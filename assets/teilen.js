(function () {
  "use strict";
  var root = document.getElementById("teilen");
  if (!root) return;
  function el(tag, cls, txt) { var n = document.createElement(tag); if (cls) n.className = cls; if (txt != null) n.textContent = txt; return n; }
  root.classList.add("js");
  // Parlament wählen
  var chips = root.querySelectorAll(".tchips button"), gruppen = root.querySelectorAll(".tpar");
  function wahl(id) {
    chips.forEach(function (c) { c.setAttribute("aria-pressed", c.getAttribute("data-p") === id ? "true" : "false"); });
    gruppen.forEach(function (g) { g.hidden = g.getAttribute("data-p") !== id; });
  }
  chips.forEach(function (c) { c.addEventListener("click", function () { wahl(c.getAttribute("data-p")); }); });
  if (chips.length) wahl(chips[0].getAttribute("data-p"));

  var status = document.getElementById("t-status");
  function meldung(t) { status.textContent = ""; setTimeout(function () { status.textContent = t; }, 30); }

  function kopieren(text, ok) {
    function fallback() {
      var ta = el("textarea"); ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select(); var gut = false;
      try { gut = document.execCommand("copy"); } catch (e) { gut = false; }
      document.body.removeChild(ta); ok(gut);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(function () { ok(true); }, fallback); else fallback();
  }

  function umbruch(ctx, text, x, y, breite, hoehe) {
    var w = text.split(" "), zeile = "";
    w.forEach(function (wort) {
      var t = zeile ? zeile + " " + wort : wort;
      if (ctx.measureText(t).width > breite && zeile) { ctx.fillText(zeile, x, y); y += hoehe; zeile = wort; } else zeile = t;
    });
    if (zeile) { ctx.fillText(zeile, x, y); y += hoehe; }
    return y;
  }

  function bild(k) {
    var d = k.dataset, P = JSON.parse(d.parteien), zwei = P.length > 1;
    var B = zwei ? 1200 : 1080, H = zwei ? 800 : 1080, c = document.createElement("canvas"); c.width = B; c.height = H;
    var x = c.getContext("2d"), serif = "Georgia, 'Times New Roman', serif", sans = "Arial, Helvetica, sans-serif", R = 72;
    x.fillStyle = "#ffffff"; x.fillRect(0, 0, B, H);
    x.strokeStyle = "#1a2330"; x.lineWidth = 6; x.strokeRect(24, 24, B - 48, H - 48);
    x.fillStyle = "#5b6672"; x.font = "600 30px " + sans; x.textBaseline = "alphabetic";
    var y = umbruch(x, (d.ebene + " · Stand " + d.stand).toUpperCase(), R, 120, B - 2 * R, 40);
    var spalte = (B - 2 * R - (zwei ? 60 : 0)) / P.length;
    P.forEach(function (q, i) {
      var x0 = R + i * (spalte + 60);
      x.fillStyle = "#1a2330"; x.font = "700 " + (zwei ? 64 : 84) + "px " + serif; x.fillText(q.partei, x0, y + 50);
      x.font = "400 " + (zwei ? 200 : 260) + "px " + serif; x.fillText(q.pct + " %", x0, y + (zwei ? 260 : 330));
      var by = y + (zwei ? 300 : 380); x.fillStyle = "#dfe4e8"; x.fillRect(x0, by, spalte, 36);
      x.fillStyle = "#2a6f5c"; x.fillRect(x0, by, spalte * (q.k / q.n), 36);
      x.fillStyle = "#1a2330"; x.font = "400 " + (zwei ? 38 : 46) + "px " + sans;
      umbruch(x, q.k + " von " + q.n + " Zusagen erfüllt", x0, by + (zwei ? 90 : 110), spalte, zwei ? 48 : 60);
    });
    x.fillStyle = "#5b6672"; x.font = "400 30px " + sans;
    umbruch(x, "Quelle: DeliverPolitics, " + d.url.replace("https://", "") + ". Gezählt wird der Anteil der Zusagen, die nach geltendem Recht erfüllt sind. Alle Zusagen zählen gleich.", R, H - (zwei ? 130 : 150), B - 2 * R, 42);
    return c;
  }

  root.querySelectorAll(".kkarte").forEach(function (k) {
    var tools = k.querySelector(".ktools"), text = k.querySelector(".kzitat").textContent.trim();
    var b1 = el("button", "sbtn", "Text kopieren"), b2 = el("button", "kzweit", "Als Bild speichern");
    b1.type = "button"; b2.type = "button"; tools.appendChild(b1); tools.appendChild(b2);
    var name = k.getAttribute("data-datei");
    b1.addEventListener("click", function () { kopieren(text, function (gut) { meldung(gut ? "Text kopiert." : "Kopieren nicht möglich. Bitte den Text markieren und selbst kopieren."); }); });
    b2.addEventListener("click", function () {
      var c = bild(k);
      c.toBlob(function (blob) {
        if (!blob) { meldung("Das Bild konnte nicht erzeugt werden."); return; }
        var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); document.body.removeChild(a);
        setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000); meldung("Bild gespeichert.");
      }, "image/png");
    });
  });
})();

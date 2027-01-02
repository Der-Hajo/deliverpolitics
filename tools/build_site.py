#!/usr/bin/env python3
"""Erzeugt die statische Website (reines HTML/CSS, ohne Server-Code) aus den CSV-Daten.

Aufruf (im Repo-Ordner):  python3 tools/build_site.py --stand 2026-10 --out ../site-build
--stand  letzter ausgewiesener Monat (JJJJ-MM); Stichtag ist dessen Monatsletzter.
--out    Zielordner AUSSERHALB des Repos; er wird vor dem Lauf gelöscht und neu erzeugt.
Ergebnis: Ordner, dessen Inhalt in den Repo-Ordner übernommen wird (ohne tools/, CNAME, README.md, CHANGELOG.md).
Eingaben: tools/daten/ (CSV, befunde.json), tools/entscheidungen.md, tools/datenschutz.html, tools/icon/, programme/ (PDF-Kopien).
"""
import datetime as dt
import posixpath, argparse, calendar, collections, csv, html, json, os, re, shutil

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(BASE, "tools", "daten")
DOMAIN = "deliverpolitics.org"         # nur für die Zitierhilfe
KONTAKT = "feedback@deliverpolitics.org"

MON = ["Jan.", "Feb.", "Mär.", "Apr.", "Mai", "Jun.", "Jul.", "Aug.", "Sep.", "Okt.", "Nov.", "Dez."]
MONL = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
# Parlamente und gemessene Parteien stehen in den Daten (parlamente.csv, indizes.csv), nicht im Code.
PARLAMENTE = sorted(csv.DictReader(open(os.path.join(D, "parlamente.csv"), encoding="utf-8")), key=lambda r: int(r["sortierung"]))
HP = PARLAMENTE[0]            # Hauptparlament (Bund): groß auf der Startseite, eigener Punkt in der Hauptnavigation
LAENDER = [r for r in PARLAMENTE if r["ebene"] == "Land"]  # Landesparlamente (auch „in Vorbereitung“)
INDIZES = list(csv.DictReader(open(os.path.join(D, "indizes.csv"), encoding="utf-8-sig")))

def setze(P):
    """Stellt das Parlament ein, dessen Seiten erzeugt werden (ein Lauf je Parlament)."""
    global PARL, PDIR, IDX, PARLSEITEN, KERN, HAUPT, WAHLTAG, NAECHSTE_WAHL, ENDE_WP
    PARL = P; PDIR = P["parlament_id"]; HAUPT = P is HP
    IDX = {r["kuerzel"]: dict(index_id=r["index_id"], name=r["name"], slug=r["slug"], prog=r["prog"], url=r["url"], url_label=r["url_label"], pdf=r["pdf"], basis=r["basis"])
           for r in INDIZES if r["parlament"] == PDIR and not r["index_id"].endswith("-KERN")}
    KERN = any(r["parlament"] == PDIR and r["index_id"].endswith("-KERN") for r in INDIZES)  # gibt es den Index Kernversprechen (E36)?
    PARLSEITEN = {"index.html", "kernversprechen.html", "gesamtprogramm.html", "themen.html", "aenderungen.html", "mosaik.html"} | {c["slug"] + ".html" for c in IDX.values()}
    WAHLTAG = P["wahltag"]
    NAECHSTE_WAHL = P["naechste_wahl"]  # voraussichtlich; Bund: frühestens 46, spätestens 48 Monate nach Beginn der Wahlperiode (Art. 39 GG)
    ENDE_WP = P["ende_wp"]              # voraussichtliches Ende der Wahlperiode (JJJJ-MM), Ende der Zeitachse

setze(HP)

# Hinweis zu Absichtssätzen („wollen“, „planen“, „sollen“), freigegeben 12.11.2026 (E5, E29).
# Allgemeine Sätze gelten für alle Parlamente; Beispiel und Zahlen je Land (nur Zahlen, ohne Programmlänge).
W_SATZ1 = ("Gezählt werden nur Sätze, mit denen sich eine Partei festlegt: „Wir führen … ein“, „Wir schaffen …“, „… wird fortgeführt“. "
           "Sätze mit „wollen“, „planen“ oder „sollen“ zählen nicht, auch wenn sie ein konkretes Instrument oder eine Zahl nennen. "
           "Sie beschreiben eine Absicht, keine Zusage.")
W_SATZ3 = ("Die Regel gilt für alle Parteien gleich, im Bund wie im Land. Ein Programm mit vielen Absichtssätzen hat weniger gezählte Zusagen. "
           "Über die Qualität des Programms sagt das nichts. Ob eine Absicht später trotzdem umgesetzt wird, zeigt der Index nicht.")
W_BEISPIEL = {"baden-wuerttemberg-18": "Die CDU nennt eine Anhebung des Ausgleichsstocks auf 350 Mio. Euro, die Grünen eine Polizeizulage von mindestens 228 Euro im Monat. "
                                       "Beides steht als Absicht im Programm und wird deshalb nicht gemessen.",
              "rheinland-pfalz-19": "Die CDU nennt eine Hilfsfrist von zehn Minuten im Rettungsdienst, die SPD mehr Tempo-30-Zonen. "
                                    "Beides steht als Absicht im Programm und wird deshalb nicht gemessen."}
W_ZAHLEN = {"baden-wuerttemberg-18": "Im Programm der Grünen stehen rund 180 solcher Absichtssätze, im Programm der CDU rund 70.",
            "rheinland-pfalz-19": "Im Programm der SPD stehen rund 160 solcher Absichtssätze, im Programm der CDU rund 85."}
# Übereinstimmung der zwei unabhängigen Themen-Codierungen (Hauptthema, E38) je Parlament
CAP_UEB = {"bund-21": 94, "baden-wuerttemberg-18": 92, "rheinland-pfalz-19": 96}

def w_hinweis(pid):
    """Hinweistext „Warum manche konkreten Vorhaben nicht zählen“ für die Übersicht eines Landesparlaments."""
    mitte = (f"<p style=\"font-size:15px;color:var(--ink2);margin:8px 0 0\">Ein Beispiel aus jedem Programm: {e(W_BEISPIEL[pid])} {e(W_ZAHLEN[pid])}</p>"
             if pid in W_BEISPIEL else "")
    return (f"<p style=\"font-size:15px;color:var(--ink2);margin:8px 0 0\">{e(W_SATZ1)}</p>{mitte}"
            f"<p style=\"font-size:15px;color:var(--ink2);margin:8px 0 0\">{e(W_SATZ3)}</p>")

def pk(tid):
    """Schlüssel der Partei (kuerzel in indizes.csv = Präfix der Kennungen) zu einer Vorhaben- oder Teilzusagen-ID."""
    return max((k for k in IDX if tid.startswith(k + "-")), key=len)

e = lambda s: html.escape(str(s), quote=True)
de = lambda d: f"{d[8:10]}.{d[5:7]}.{d[:4]}"
pct = lambda x: ("%.1f" % x).replace(".", ",")
def num(v):
    return f"{round(100 * float(v))} %"
def stichtag_str(m):
    y, mo = int(m[:4]), int(m[5:]); return f"{y}-{mo:02d}-{calendar.monthrange(y, mo)[1]:02d}"
def mlabel(m): return f"{MON[int(m[5:]) - 1]} {m[:4]}"

def load():
    items = sorted(csv.DictReader(open(os.path.join(D, "items.csv"), encoding="utf-8")), key=lambda r: r["item_id"])
    tzs = [t for t in csv.DictReader(open(os.path.join(D, "teilzusagen.csv"), encoding="utf-8")) if t["status_zuschnitt"] == "aktiv"]
    ih = {(r["item_id"], r["month"]): r for r in csv.DictReader(open(os.path.join(D, "item_history.csv"), encoding="utf-8"))}
    kh = {(r["index_id"], r["month"]): r for r in csv.DictReader(open(os.path.join(D, "kpi_history.csv"), encoding="utf-8"))}
    return items, tzs, ih, kh

def status(t, st):
    ea, en, fr = t["erfuellt_ab"], t["entfallen_ab"], t["frist"]
    if t["typ_zusage"] == "Bestand":
        if en and en <= st: return "gebrochen seit " + de(en), "br"
        if not ea: return "nicht erfüllt", ""  # Bestandszusage, deren Maßstab (z. B. Mittel über Vorwahlansatz) nicht belegt ist
        return "erfüllt (Bestand)", "ok"
    if ea and ea <= st and (not en or en > st):
        return "erfüllt seit " + de(ea) + (" (befristet)" if en else ""), "ok"
    if ea and ea > st: return "beschlossen, gilt ab " + de(ea), "be"
    if t["bewertung"].startswith("beschlossen"):  # letzter Verfahrensschritt mit Datum (Spalte verfahrensstand, ergänzt 02.12.2026)
        return ("beschlossen (" + t["verfahrensstand"] + "), Verkündung ausstehend" if t.get("verfahrensstand") else "beschlossen, Verkündung ausstehend"), "be"
    if fr and fr < st: return "Frist verfehlt", "br"
    if fr: return "offen · Frist " + de(fr), ""
    return "offen", ""

def sauber(b):
    """Entfernt interne Prüfvermerke (… prüfen) aus Belegtexten."""
    b = re.sub(r"\s*\([^()]*prüfen[^()]*\)", "", b)
    b = re.sub(r"\s*[;–]\s*[^;()–]*prüfen[^;()–]*", "", b)
    # interne Versionsvermerke (v1/v2) nicht veröffentlichen
    b = re.sub(r"\s*\((?:v1|v2|v1/v2)\)", "", b)
    b = re.sub(r"[;,]\s*v[12](?:/v2)?(?=\))", "", b)
    b = re.sub(r"\((?:v1|v2|v1/v2)[;,]\s*", "(", b)
    b = re.sub(r"\s*–\s*Aktualisierung gegenüber v2", "", b)
    return b.strip(" ;–")

def beleg(t, prev):
    b = re.sub(r"\s*\((v1|v2)\)", "", t["rechtsakt"]).strip()
    # interne Prüfvermerke nicht veröffentlichen
    b = re.sub(r"\s*\([^()]*prüfen[^()]*\)", "", b)
    b = sauber(b)
    if b.startswith("dto.") and prev: b = prev + b[4:]
    if not b or b == "–":
        b = ("Kein gegenläufiges Handeln Deutschlands bekannt (E32)." if HAUPT else "Kein gegenläufiger Rechtsakt bekannt (E33).") if t["typ_zusage"] == "Bestand" else "Kein Beleg für eine beschlossene Maßnahme."
    return b[:1].upper() + b[1:]

def proglink(cfg, rel="", satz=False):
    """Programmtitel, verlinkt auf die Seite der Partei, plus Link auf die Kopie auf dieser Website."""
    t = f'<a href="{e(cfg["url"])}" rel="noopener">{e(cfg["prog"])}</a>' if cfg["url"] else e(cfg["prog"])
    return t + f' <span style="white-space:nowrap">(<a href="{rel}{cfg["pdf"]}">Kopie als PDF</a>)</span>'

# Flaggen nur für veröffentlichte Parlamente (Entscheidung 12.11.2026); jedes weitere Land bekommt seine Flagge bei Veröffentlichung.
# Vor jeder neuen Flagge gegen das amtliche Muster des Landes prüfen (Gesetz und Anlage): Streifen und Farben, Wappen (Position, Größe), Seitenverhältnis.
# Belegt: Bundesflagge 3:5 (Anordnung über die deutschen Flaggen 1996, I Nr. 1). BW: schwarz-gold, Landesflagge ohne Wappen. RLP: laut Wappen- und Flaggengesetz § 3 Abs. 1
# schwarz-rot-gold MIT Landeswappen oben an der Stange. Das Wappen wird erst gezeigt, wenn die Nutzung geklärt ist (siehe unten). Seitenverhältnis BW/RLP: amtlich nicht belegt.
# Dritter Eintrag: Kürzel, wenn die amtliche Flagge ein Wappen trägt, das hier nicht ohne Genehmigung gezeigt wird. Dann erscheint statt der (sonst falschen) Flagge
# ein Feld gleicher Größe mit dem Kürzel. Gilt für jedes Land, dessen Flagge ein Wappen enthält (RLP; ggf. Berlin).
# Seitenverhältnis 5:3 gilt amtlich nur für den Bund; für BW ist im Landeshoheitszeichengesetz (Entwurf 2020) kein festes Verhältnis genannt, 5:3 ist dort eine Annahme.
FLAGGEN = {"bund-21": ("Bundesflagge", ["#000000", "#DD0000", "#FFCE00"], None),
           "baden-wuerttemberg-18": ("Landesflagge Baden-Württemberg", ["#000000", "#FFCE00"], None),
           "rheinland-pfalz-19": ("Rheinland-Pfalz (Kürzel RP; die Landesflagge trägt das Landeswappen)", None, "RP"),
           # Sachsen-Anhalt: Landesflagge aus zwei Längsstreifen Gelb und Schwarz, ohne Wappen (§ 2 Abs. 1 Hoheitszeichengesetz LSA, Landesverfassung Art. 1 Abs. 2); das Wappen führt nur die Landesdienstflagge (§ 2 Abs. 2).
           # Gelb oben, Schwarz unten (Flaggenlexika; die Anlage zum Gesetz war nicht lesbar). Seitenverhältnis amtlich nicht belegt, 5:3 ist eine Annahme.
           "sachsen-anhalt-9": ("Landesflagge Sachsen-Anhalt", ["#FFCE00", "#000000"], None)}
def flagge(pid, kl=""):
    """Flagge als waagerechte Streifen (ohne Bilddatei) oder, wenn sie ein Wappen trägt, Kürzel-Feld; leer, wenn für das Parlament nichts hinterlegt ist."""
    if pid not in FLAGGEN: return ""
    lab, farben, kz = FLAGGEN[pid]
    if kz:
        return f'<span class="flagge kurz{" " + kl if kl else ""}" role="img" aria-label="{e(lab)}"><span aria-hidden="true">{e(kz)}</span></span>'
    return (f'<span class="flagge{" " + kl if kl else ""}" role="img" aria-label="{e(lab)}">'
            + "".join(f'<span style="background:{f}"></span>' for f in farben) + '</span>')
def _icon(pfade, g=28, sw=1.6):
    return f'<svg width="{g}" height="{g}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="{sw}" aria-hidden="true">{pfade}</svg>'
I_BUND = '<path d="M3 21h18"></path><path d="M5 21V10"></path><path d="M9.5 21V10"></path><path d="M14.5 21V10"></path><path d="M19 21V10"></path><path d="M3 10h18"></path><path d="M12 3l9 5H3z"></path>'
I_LAND = '<path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0113 0c0 5.4-6.5 11-6.5 11z"></path><circle cx="12" cy="10" r="2.5"></circle>'
I_ZERLEGEN = '<rect x="4" y="3" width="16" height="18"></rect><line x1="8" y1="8" x2="16" y2="8"></line><line x1="8" y1="12" x2="16" y2="12"></line><line x1="8" y1="16" x2="13" y2="16"></line>'
I_PRUEFEN = '<path d="M12 3v18"></path><path d="M5 7h14"></path><path d="M5 7l-3 7h6z"></path><path d="M19 7l-3 7h6z"></path>'
I_ZAEHLEN = '<path d="M4 20V10"></path><path d="M10 20V4"></path><path d="M16 20v-7"></path><path d="M2 20h20"></path>'
THEMEN_DA = False  # wird in lauf() gesetzt: gibt es für das Parlament Themen (themen_cap.csv)?


START_JS = r"""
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
"""

TOUR_JS = r"""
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

  // Schritt 1 und 2: dieselbe Zusage aus einer kleinen festen Auswahl (je Partei zwei erfüllte, eine offene)
  var bsp = document.getElementById("t-bsp"), pruef = document.getElementById("t-pruef");
  fetch(root.getAttribute("data-json")).then(function (r) { return r.json(); }).then(function (d) {
    var ids = JSON.parse(root.getAttribute("data-auswahl") || "[]");
    var pool = d.filter(function (z) { return ids.indexOf(z.u) >= 0 && (z.s === "ok" || z.s === "of"); });
    if (!pool.length) pool = d.filter(function (z) { return (z.s === "ok" || z.s === "of") && z.m && z.a && z.t.length <= 80; });
    var z = pool[Math.floor(Math.random() * pool.length)];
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
        res.appendChild(el("p", "smeta", "Mit „Weiter“ siehst du, woran der Stand festgemacht wird."));
        res.hidden = false; next.focus();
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
"""

TEILEN_JS = r"""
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
"""

SUCHE_JS = r"""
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
                      g0: norm([z.x, partei].join(" ")), g1: norm([z.x, partei, z.m, z.a].join(" ")), such: norm([z.x, kap, thema, partei, z.m, z.a].join(" ")) });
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
    function alleIn(t) { for (var i = 0; i < w.length; i++) if (t.indexOf(w[i]) < 0) return false; return true; }
    // In Prüfmaßstab, Beleg, Kapitel und Thema zählt nur der Wortanfang („Rente“ findet „Renten“, aber nicht „Referentenentwurf“)
    var rx = w.map(function (t) { return new RegExp("(^|[^a-z0-9])" + t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")); });
    function wortanf(t) { for (var i = 0; i < rx.length; i++) if (!rx[i].test(t)) return false; return true; }
    treffer = [];
    alle.forEach(function (z) {
      if (filt.par && z.par !== filt.par) return;
      if (filt.partei && z.partei !== filt.partei) return;
      if (filt.status && z.st !== filt.status) return;
      // Reihenfolge: Treffer im Text der Zusage, dann in Prüfmaßstab oder Beleg, zuletzt nur über Kapitel oder Thema
      var g = alleIn(z.g0) ? 0 : wortanf(z.g1) ? 1 : wortanf(z.such) ? 2 : -1;
      if (g >= 0) { z.g = g; treffer.push(z); }
    });
    treffer.sort(function (a, b) { return a.g - b.g; });  // stabil: innerhalb einer Gruppe bleibt die Reihenfolge des Programms
  }
  function zeichne() {
    liste.textContent = "";
    var vorher = -1;
    treffer.slice(0, zeige).forEach(function (z) {
      if (z.g === 2 && vorher !== 2) { var zw = el("li", "szw"); zw.appendChild(el("h2", null, "Weitere Zusagen aus passenden Themen")); zw.appendChild(el("p", null, "Der Suchbegriff steht hier nicht in der Zusage selbst, sondern im Kapitel oder im Thema.")); liste.appendChild(zw); }
      vorher = z.g;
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
"""

MOSAIK_JS = r"""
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
"""

CSS = """
:root{--bg:#F6F7F7;--ink:#16191C;--ink2:#39424A;--mut:#5F6A72;--line:#DEE3E6;--line2:#BFC9CE;--card:#FFFFFF;--acc:#2F5D62;--acc2:#1F4F47;--ok:#28695E;--be:#875C08;--br:#B0362A;--no:#AAB4BA;--soft:#E9EDEF;--landbg:#E4EEEC;--bund:#1F3A5F;--bund2:#162C49;--bundbg:#E8EDF3;--bundband:#F3F6F9}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:system-ui,-apple-system,"Segoe UI",sans-serif;line-height:1.5}
a{color:var(--acc);text-underline-offset:3px}a:hover{color:var(--ink)}
a:focus-visible,summary:focus-visible,.btn:focus-visible,label:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.skip{position:absolute;left:-9999px;top:0;background:var(--ink);color:var(--bg);padding:10px 16px;z-index:10}.skip:focus{left:16px;top:8px}
.mono{font-variant-numeric:tabular-nums}
.id{font-family:ui-monospace,"Cascadia Mono",Consolas,Menlo,monospace;font-size:12.5px;letter-spacing:0}
.serif{font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif}
.label{font-size:12px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--mut)}
.beta{background:var(--ink);color:#fff;font-size:14px}
.beta div{max-width:1180px;margin:0 auto;padding:10px 24px;display:flex;flex-wrap:wrap;gap:6px 16px;align-items:center;justify-content:center}
.beta a{color:#fff}
.beta .tag{font-size:12px;font-weight:600;letter-spacing:.06em;border:1px solid #fff;padding:2px 8px}
.wrap{max-width:1180px;margin:0 auto;padding:0 24px}
main.wrap{padding-bottom:64px}
header.top{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 16px;padding:28px 0 20px;border-bottom:3px solid var(--ink)}
header.top.ohne{border-bottom:0}
.brand{color:var(--ink);text-decoration:none;font-weight:700;font-size:26px;letter-spacing:.04em}
nav.main{display:flex;flex-wrap:wrap;gap:4px 28px}
nav.main a{color:var(--ink);text-decoration:none;font-size:17px;padding:8px 0 4px;border-bottom:3px solid transparent}
nav.main a:hover{border-bottom-color:var(--line2)}
nav.main a[aria-current]{font-weight:700;border-bottom-color:var(--ink)}
.crumb{font-size:12.5px;color:var(--mut);padding:18px 0 0;display:flex;gap:8px;flex-wrap:wrap}
.crumb a{color:var(--mut)}
h1{font-weight:600;margin:0}
h2{font-weight:600;margin:0}
.lead{font-size:17px;color:var(--ink2);max-width:62ch}
.card{background:var(--card);border:1px solid var(--line);padding:24px 26px}
.plain{border-top:1px solid var(--line2);padding-top:18px}
.big{font-weight:600;font-variant-numeric:tabular-nums;letter-spacing:-.03em;line-height:1}
.kvd.ok{background:var(--ok)}.kvd.be{background:var(--be)}.kvd.br{background:var(--br)}.kvd.of{background:var(--line);box-shadow:inset 0 0 0 1px var(--line2)}
.gbar{display:flex;gap:2px;width:100%}
.gseg{position:relative;display:block;min-width:4px;cursor:pointer;background:var(--line)}
.gseg.ok{background:var(--ok)}.gseg.be{background:var(--be)}.gseg.br{background:var(--br)}.gseg.of{background:var(--line);box-shadow:inset 0 0 0 1px var(--line2)}
.gseg.nz,.kvd.nz{background:repeating-linear-gradient(45deg,#16191C,#16191C 3px,#8C99A3 3px,#8C99A3 6px)}
.gseg:hover,.gseg:focus-within{outline:2px solid var(--ink);outline-offset:1px;z-index:30}
.gpop{display:none;position:absolute;top:100%;left:0;padding-top:8px;z-index:30;width:min(360px,86vw);cursor:auto;text-align:left;white-space:normal}
.gseg.r .gpop{left:auto;right:0}
.gseg:hover .gpop,.gseg:focus-within .gpop{display:block}
.gseg:hover .gpop,.gseg:focus-within .gpop{animation:gpe .45s step-end}
@keyframes gpe{from{pointer-events:none}to{pointer-events:auto}}
.gin{display:block;background:var(--card);border:1px solid var(--line2);box-shadow:0 6px 18px rgba(0,0,0,.14);padding:10px 12px;max-height:300px;overflow:auto;font-family:system-ui,-apple-system,"Segoe UI",sans-serif;font-size:13.5px;line-height:1.35;color:var(--ink);font-weight:400;letter-spacing:0;text-transform:none}
.gin b{display:block;font-weight:600;margin-bottom:4px}
.gli{display:block;padding:5px 0;border-top:1px solid var(--line)}
.gli .gst{color:var(--mut);white-space:nowrap}
.gw{display:inline-block;vertical-align:middle}
@media (min-width:721px){.scroll{overflow:visible}}
.kvd{display:inline-block;width:12px;height:12px;border-radius:2px;margin-right:6px;vertical-align:-1px}
.kvl{margin-top:12px;font-size:14px}.kvl summary{cursor:pointer;color:var(--acc)}.kvl ul{list-style:none;padding:0;margin:8px 0 0}.kvl li{padding:4px 0;border-top:1px solid var(--line)}
.metaz{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 20px;margin:24px 0 0;padding:10px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line);font-size:13px;color:var(--mut)}
.sandz{display:inline-flex;align-items:center;gap:8px;font-size:13.5px;color:var(--ink2)}
.bil .bz{margin-top:18px}.bil .bz+.bz{padding-top:16px;border-top:1px solid var(--line)}
.bkopf{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 16px;margin-bottom:10px}.bkopf .label{flex-basis:100%}.bsub{font-size:14.5px;color:var(--ink2)}
.bnote{font-size:13.5px;color:var(--mut);margin-top:7px}
.sbar{display:flex;background:var(--line)}.sbar .ok{background:var(--ok)}.sbar .be{background:var(--be)}.sbar .br{background:var(--br)}
.kbar{display:flex;gap:1px;background:var(--card)}
.kbar a{flex:1;position:relative;background:var(--line);min-width:2px}
.kbar a.ok{background:var(--ok)}.kbar a.be{background:var(--be)}.kbar a.br{background:var(--br)}
.kbar a:hover,.kbar a:focus{outline:2px solid var(--ink);outline-offset:1px;z-index:4}
.kbar .tip{display:none;position:absolute;bottom:calc(100% + 8px);left:50%;transform:translateX(-50%);width:240px;background:var(--ink);color:#fff;font-size:13.5px;line-height:1.35;padding:8px 10px;border-radius:4px;z-index:5;pointer-events:none;text-align:left}
.kbar a.l .tip{left:0;transform:none}.kbar a.r .tip{left:auto;right:0;transform:none}
.kbar .tip b{display:block;font-weight:600;margin-top:4px;color:#E3E8EA}
.kbar a:hover .tip,.kbar a:focus .tip{display:block}
@media (hover:none){.hovtip{display:none}}
.auf{margin-top:12px;border-top:1px solid var(--line)}.auf>summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:10px;padding:14px 0;font-size:15.5px;color:var(--acc)}.auf>summary::-webkit-details-marker{display:none}
.auf .pm{display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;border:1px solid var(--acc);border-radius:3px;font-weight:600;flex:none}.auf .pm::before{content:"+"}.auf[open] .pm::before{content:"−"}
.auf>summary:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
.tabs{display:flex;gap:4px;flex-wrap:wrap;font-size:16px}
.tabs a{padding:12px 16px;color:var(--ink2);text-decoration:none;border-bottom:4px solid transparent}
.tabs a:hover{color:var(--ink);border-bottom-color:var(--line2)}
.tabs a[aria-current]{color:var(--ink);font-weight:700;border-bottom-color:var(--ink)}
.subw{display:flex;flex-wrap:wrap;align-items:center;gap:0 20px;border-bottom:1px solid var(--line);padding-top:6px}
.subw .subtitel{font-weight:600;font-size:15px;color:var(--ink)}
.spotgrid{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:28px;align-items:start}
.spotbild img{width:100%;height:auto;display:block;border:1px solid var(--line)}
.mz{display:grid;grid-template-columns:auto minmax(0,1fr);gap:10px;padding:9px 0;border-top:1px solid var(--line);font-size:15px}
.ptag{font-size:11.5px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--ink2);border:1px solid var(--line2);border-radius:3px;padding:1px 6px;height:fit-content;margin-top:2px}
.teil{margin-top:14px}.teil label{display:block;font-size:14.5px;margin-bottom:6px}
.teil textarea{width:100%;box-sizing:border-box;font:inherit;font-size:14.5px;line-height:1.45;color:var(--ink);background:var(--card);border:1px solid var(--line2);border-radius:3px;padding:10px 12px;resize:vertical}
.teil textarea:focus{outline:2px solid var(--ink);outline-offset:1px}
.lgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:16px}
.lk{background:var(--card);border:1px solid var(--line);padding:18px 20px}
.lgrid.kompakt .lk{padding:14px 16px}.lgrid.kompakt .lk .serif{font-size:18px!important}
.lstatus{display:inline-block;margin-top:12px;font-size:12px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--ink2);border:1px dashed var(--line2);border-radius:3px;padding:2px 8px}
.lsub{text-transform:none;letter-spacing:0;font-weight:400;color:var(--mut)}
.tz2{display:grid;grid-template-columns:230px minmax(0,1fr);gap:6px 20px;padding:12px 0;border-bottom:1px solid var(--line);align-items:center}
.tzn{font-weight:600;font-size:15.5px}
.tp{display:grid;grid-template-columns:72px minmax(0,1fr) 150px;gap:12px;align-items:center;margin:3px 0}
.tpn{font-size:13.5px;color:var(--ink2);white-space:nowrap}.tw{font-size:13.5px;color:var(--mut)}.tw b{color:var(--ink);font-size:15px;margin-right:4px}.tw.klein,.tw.klein b{color:var(--mut);font-weight:400}
.legz{display:flex;flex-wrap:wrap;gap:6px 20px;font-size:14px;margin-top:14px;color:var(--ink2)}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:24px}
.facts{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:13.5px;color:var(--ink2)}
.note{font-size:13.5px;color:var(--mut);max-width:84ch}
a.cardlink{display:block;text-decoration:none;color:inherit}
a.cardlink:hover{border-color:var(--line2)}
.bar{display:inline-block;height:8px;border:1px solid var(--line2);vertical-align:middle;background:var(--card)}
.bar span{display:block;height:100%;background:var(--ok)}
.bar.x{border-style:dotted}
details.v{border-bottom:1px solid var(--line)}
details.v summary{list-style:none;cursor:pointer;display:grid;grid-template-columns:76px minmax(0,1fr) 92px 140px 20px;gap:16px;align-items:center;padding:15px 4px;min-height:56px}
details.v summary::-webkit-details-marker{display:none}
details.v summary:hover{background:var(--card)}
details.v summary .sign::before{content:"+"}
details.v[open] summary .sign::before{content:"–"}
.vbody{background:var(--card);border-top:1px solid var(--line);padding:6px 20px 20px}
.tz{display:grid;grid-template-columns:44px minmax(0,1fr) 230px;gap:14px;padding:9px 0;border-bottom:1px solid #EEF1F2;font-size:14.5px}
.st,.badge{font-size:13.5px;color:var(--mut);white-space:nowrap;display:inline-flex;align-items:center;gap:8px}
.st{white-space:normal;align-items:baseline}.st::before{transform:translateY(1px)}
.st::before,.badge::before{content:"";flex:none;width:10px;height:10px;border-radius:50%;background:var(--no)}
.ok .st,.ok .badge{color:var(--ok);font-weight:600}.ok .st::before,.ok .badge::before{background:var(--ok)}
.be .st,.be .badge{color:var(--be);font-weight:600}.be .st::before,.be .badge::before{background:var(--be)}
.br .st,.br .badge{color:var(--br);font-weight:600}.br .st::before,.br .badge::before{background:var(--br)}
a.brlink{color:var(--br)}
.typ{font-size:12px;color:var(--mut);margin-left:6px}
.typ.kern{color:var(--acc);border:1px solid var(--acc);border-radius:3px;padding:0 4px;font-weight:600;font-size:11px;vertical-align:1px}
.thead{display:grid;grid-template-columns:76px minmax(0,1fr) 92px 140px 20px;gap:16px;padding:12px 4px;border-bottom:1px solid var(--line)}
.scroll{overflow-x:auto}
.sr{position:absolute;opacity:0;width:1px;height:1px}
.sortbar{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;margin-top:14px;font-size:14px;color:var(--mut)}
.sortbar label{cursor:pointer;padding:6px 12px;border:1px solid var(--line2);color:var(--ink2)}
#s-kap:checked~.sortbar label[for=s-kap],#s-ant:checked~.sortbar label[for=s-ant]{background:var(--ink);border-color:var(--ink);color:var(--bg)}
#s-kap:focus-visible~.sortbar label[for=s-kap],#s-ant:focus-visible~.sortbar label[for=s-ant]{outline:2px solid var(--acc);outline-offset:2px}
.vlist{display:flex;flex-direction:column}
#s-ant:checked~.scroll .vlist>details{order:var(--o)}
.tzd{border-bottom:1px solid var(--line)}
.tzd summary{list-style:none;cursor:pointer;display:grid;grid-template-columns:52px minmax(0,1fr) 230px 16px;gap:16px;align-items:baseline;padding:14px 4px}
.tzd summary::-webkit-details-marker{display:none}
.tzd summary:hover{background:var(--card)}
.tzd summary .sign::before{content:"+";color:var(--mut)}
.tzd[open] summary .sign::before{content:"–"}
.tzd .tzbody{padding:0 4px 16px 72px;font-size:14px;color:var(--ink2)}
.tzd .tzbody .label{margin-right:8px}
.tzd:target summary{background:var(--card)}
.lc{display:grid;grid-template-columns:110px 120px 1fr;gap:16px;padding:13px 0;border-bottom:1px solid var(--line);font-size:15px}
.ch{display:grid;grid-template-columns:100px 130px minmax(0,1fr) 190px;gap:16px;padding:12px 0;border-bottom:1px solid var(--line);font-size:15px;align-items:baseline}
.steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:0 32px;border-top:1px solid var(--line2)}
.steps>div{padding:18px 0;border-bottom:1px solid var(--line)}
.steps p{font-size:15px;color:var(--ink2);margin:8px 0 0}
.btn{display:inline-flex;align-items:center;min-height:44px;padding:10px 16px;border:1px solid var(--line2);color:var(--ink);text-decoration:none;font-size:14px}
.btn.on{background:var(--ink);border-color:var(--ink);color:var(--bg)}
.prose{max-width:76ch;font-size:15.5px;color:var(--ink2)}
.prose h2{font-family:Georgia,serif;font-size:22px;color:var(--ink);margin:36px 0 8px}
.prose details.dec{border-bottom:1px solid var(--line);max-width:76ch}
.prose details.dec summary{list-style:none;cursor:pointer;display:flex;gap:14px;align-items:baseline;padding:12px 4px;font-family:Georgia,serif;font-size:18px;color:var(--ink)}
.prose details.dec summary::-webkit-details-marker{display:none}
.prose details.dec summary:hover{background:var(--card)}
.prose details.dec summary::after{content:"+";margin-left:auto;color:var(--mut);font-family:system-ui,sans-serif}
.prose details.dec[open] summary::after{content:"–"}
.prose details.dec summary .id{min-width:42px;color:var(--mut)}
.prose .decbody{padding:0 4px 14px 60px}
.prose h3{font-size:17px;color:var(--ink);margin:24px 0 6px}
footer.foot{border-top:1px solid var(--line);padding:24px;text-align:center;font-size:14px;color:var(--mut);line-height:1.9}
footer.foot a{color:var(--acc)}
/* ---- Erscheinungsbild 11/2026: Startseite und Parlamentsübersichten ---- */
.band{background:var(--bundband);border-top:8px solid var(--bund);border-bottom:1px solid var(--line)}
.band.kopf{background:var(--card)}
.band.kopf.neutral{border-top-color:var(--line2)}.ebene.neutral{color:var(--ink2);border-color:var(--ink2)}
.blatt{background:#fff;border:1px solid var(--line);padding:28px 30px;margin-top:24px;scroll-margin-top:12px}.blatt:last-child{margin-bottom:56px}
.blatt>h2.bt{font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif;font-size:28px;margin:0 0 14px;color:var(--ink)}
.schritte{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr));gap:16px;margin:18px 0}
.schritte>div{border:1px solid var(--line);padding:18px 20px;display:flex;flex-direction:column;gap:8px}.schritte b{font-family:Georgia,serif;font-size:20px}.schritte span{font-size:15px;color:var(--ink2)}
.band.land{background:var(--landbg);border-top-color:var(--acc);border-bottom:0}
.band.land.kopf{background:var(--card);border-bottom:1px solid var(--line)}
.bandin{max-width:1180px;margin:0 auto;padding:40px 24px 56px;display:flex;flex-direction:column;gap:28px}
.band.kopf .bandin{padding:28px 24px 0;gap:24px}
.pfad{font-size:14px;color:var(--mut);display:flex;gap:8px;flex-wrap:wrap}
.pkopf{display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:16px}
.pk1{display:flex;flex-direction:column;gap:8px;min-width:0}
.ebene{align-self:flex-start;background:#fff;color:var(--bund);border:1.5px solid var(--bund);font-size:13px;font-weight:700;letter-spacing:.1em;padding:3px 9px}
.ebene.land{background:#fff;color:var(--acc2);border:1.5px solid var(--acc);padding:3px 9px}
.ptit{display:flex;align-items:center;gap:16px}.ptit svg{color:var(--acc);flex:none}
.ptit h1,.ptit h2,.ptit h3{font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif;font-weight:700;margin:0;line-height:1.05}
.ptit h1{font-size:56px}.ptit h2{font-size:44px}.ptit h3{font-size:30px}
.pmeta{font-size:16px;color:var(--ink2)}.lkopf .pmeta{font-size:15px}
.flagge{display:flex;flex-direction:column;width:60px;aspect-ratio:5/3;border:1px solid var(--line2);box-sizing:content-box;flex:none}
.flagge span{display:block;flex:1}.flagge.kl{width:48px}.flagge.gr{width:66px}
.wpz{display:flex;flex-direction:column;gap:6px;min-width:260px;font-size:14px;color:var(--ink2)}
.wpb{display:flex;height:8px;background:var(--soft)}.wpb span{display:block;background:var(--bund)}.wpb.land span{background:var(--acc)}
.h26,.h28,.h34{font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif;font-weight:700;margin:0;line-height:1.2}
.h26{font-size:26px}.h28{font-size:28px}.h34{font-size:34px}
.sub{font-size:14px;color:var(--mut)}.sub15{font-size:15px;color:var(--mut)}
.pbox{border:1px solid var(--line)}
.prow{display:flex;flex-wrap:wrap;gap:16px 24px;align-items:center;padding:22px 24px;border-bottom:1px solid var(--line);color:var(--ink);text-decoration:none}
.prow:hover{background:#FAFBFB;color:var(--ink)}.prow:hover .pn{text-decoration:underline}
.prow .pn{font-family:Georgia,serif;font-size:26px;font-weight:700;flex:0 0 130px}
.prow .pb{flex:1 1 380px;min-width:0;display:flex;flex-direction:column;gap:12px}
.pbz{display:flex;flex-direction:column;gap:5px}
.pbl{display:flex;justify-content:space-between;gap:12px;font-size:13px;color:var(--mut)}.pbl>span:last-child{white-space:nowrap}
.stk{display:flex;height:18px;background:var(--soft)}.stk>span{display:block}.stk>.br{margin-left:auto}.stk.h8{height:8px}.stk.h10{height:10px}.stk.h20{height:20px}
.stk .ok,.vb .ok,.tb .ok,.leg i.ok,.kach i.ok{background:var(--ok)}.stk .be,.vb .be,.leg i.be,.kach i.be{background:var(--be)}.stk .br,.vb .br,.leg i.br,.kach i.br{background:var(--br)}
.prow .pp{font-family:Georgia,serif;font-size:52px;line-height:1;flex:0 0 120px;text-align:right}
.prow .ps{display:flex;flex-direction:column;gap:4px;align-items:flex-end;font-size:13px;color:var(--ink2)}
.leg{display:flex;gap:8px 20px;flex-wrap:wrap;padding:12px 24px;font-size:14px;color:var(--ink2)}
.leg span{display:inline-flex;align-items:center;gap:6px}.leg i{width:12px;height:12px;display:inline-block;flex:none}
.leg i.nz{background:repeating-linear-gradient(45deg,#16191C,#16191C 3px,#8C99A3 3px,#8C99A3 6px)}.leg i.of{background:var(--soft);border:1px solid var(--line2)}.leg i.of2{background:#DCE3E6}.leg .kurve{color:var(--mut)}
.duo{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(340px,100%),1fr));gap:40px}
.spalte{display:flex;flex-direction:column;gap:10px;min-width:0}
.tliste{display:flex;flex-direction:column;gap:2px;margin-top:6px}
.trow{display:grid;grid-template-columns:minmax(120px,240px) minmax(0,1fr) 56px;gap:12px;align-items:center;padding:6px 0;color:var(--ink);text-decoration:none;font-size:15px}
.trow:hover{color:var(--ink)}.trow:hover>span:first-child{text-decoration:underline}
.tb{display:flex;height:14px}.tb span{display:block}.tb .rest{background:#C9D8D5}
.tpz{text-align:right;font-variant-numeric:tabular-nums;color:var(--ink2)}
.mehr{font-weight:600}
.tl{display:flex;flex-direction:column;margin-top:6px;border-left:2px solid var(--ink)}.tl.land{border-left-color:var(--acc)}.tl.be{border-left-color:var(--be)}
.tli{display:flex;gap:16px;padding:11px 0 11px 20px;color:var(--ink);text-decoration:none;position:relative}
.tli::before{content:"";position:absolute;left:-9px;top:17px;width:12px;height:12px;border-radius:50%;background:var(--ok);border:2px solid var(--tlbg,#fff);box-sizing:content-box}
.tl.be .tli::before{background:var(--be)}.tli.br::before{background:var(--br)}
.tli:hover{color:var(--ink)}.tli:hover .tlt>span:first-child{text-decoration:underline}
.tld{font-family:ui-monospace,"Cascadia Mono",Consolas,Menlo,monospace;font-size:14px;color:var(--mut);min-width:52px;padding-top:2px;flex:none}.tld.lang{min-width:84px}
.tlt{display:flex;flex-direction:column;gap:3px;font-size:16px;line-height:1.35;min-width:0}.tlw{font-size:13px;color:var(--mut)}
.knopf{align-self:flex-start;background:var(--bund);color:#fff;padding:12px 20px;text-decoration:none;font-weight:600;min-height:44px;display:inline-flex;align-items:center}
.knopf:hover{color:#fff;background:var(--bund2)}.knopf.land{background:var(--acc)}.knopf.land:hover{background:var(--acc2)}
.hero2{padding:52px 0 28px;display:flex;flex-direction:column;gap:16px;max-width:800px}
.hero2 h1{font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif;font-size:64px;line-height:1.02;font-weight:700}
.hero2 p{hyphens:manual;margin:0;font-size:20px;line-height:1.5;color:var(--ink2)}.hero2 a{font-weight:600;font-size:17px}
.ecards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));gap:16px;padding-bottom:20px}
.ecard{background:var(--bundbg);color:var(--ink);border:2px solid var(--bund);padding:22px 26px;display:flex;flex-direction:column;gap:10px;text-decoration:none}
.ecard:hover{color:var(--ink);background:#DCE4EE}
.ecard .ek{display:flex;align-items:center;gap:10px}.ecard .ekt{font-size:13px;letter-spacing:.1em;font-weight:700}
.ecard .ef{margin-left:auto;display:flex;gap:6px}.ecard .flagge{border-color:var(--mut)}
.ecard .et{font-family:Georgia,serif;font-size:30px;font-weight:700}.ecard .es{font-size:16px;color:var(--ink2)}.ecard .ew{font-weight:600}
.ecard .ekt,.ecard .ew{color:var(--bund)}.ecard svg{color:var(--bund)}
.ecard.land{background:var(--landbg);color:var(--ink);border:2px solid var(--acc);padding:22px 26px}.ecard.land:hover{color:var(--ink);background:#D9E7E4}
.ecard.land .ekt,.ecard.land .ew{color:var(--acc2)}.ecard.land .es{color:var(--ink2)}.ecard.land .flagge{border-color:var(--mut)}.ecard.land svg{color:var(--acc)}
.liefs{margin:0 0 56px}.liefs h2{margin:0 0 6px}.liefs .sl{color:var(--ink2);margin:0 0 16px}.liefs .mehr{display:inline-block;margin-top:10px}
.lief{display:flex;gap:14px;overflow-x:auto;scroll-snap-type:x mandatory;padding:0 0 10px;scrollbar-width:thin}
.lk{flex:0 0 min(80%,320px);scroll-snap-align:start;background:#fff;border:1px solid var(--line);border-top:4px solid var(--ok);padding:16px;display:flex;flex-direction:column;gap:8px;text-decoration:none;color:var(--ink);min-width:0}
.lk:hover{background:var(--soft);color:var(--ink)}.lkd{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--mut);font-weight:600}
.lkt{font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif;font-size:19px;line-height:1.3;font-weight:700}.lkm{margin-top:auto;font-weight:600;color:var(--bund);font-size:15px}
.ezahlen{display:flex;gap:28px;flex-wrap:wrap;margin:2px 0}.ezahlen span{display:flex;flex-direction:column;font-size:14px;color:var(--ink2)}
.ezahlen b{font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif;font-size:46px;line-height:1;font-weight:400;color:var(--ink)}
.mosaik{margin:8px 0 24px}.mzeile{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;margin:0 0 10px}.mlab{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);font-weight:600}
.mchips{display:flex;gap:8px;flex-wrap:wrap}.mchip{font:inherit;font-size:15px;min-height:44px;padding:0 14px;border:1px solid var(--ink);background:#fff;color:var(--ink);cursor:pointer}.mchip[aria-pressed=true]{background:var(--ink);color:#fff}
.mzeit{display:flex;gap:16px;align-items:center;flex-wrap:wrap;margin:14px 0 4px}.mzeit .mlab{text-transform:none;letter-spacing:0;font-size:17px;color:var(--ink)}
#m-range{width:100%;height:44px;accent-color:var(--bund)}.mcount{margin:2px 0 6px;font-weight:600}.mhinweis,.mtipp{margin:0 0 10px;font-size:14px;color:var(--mut)}.mlade{margin:16px 0}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.mleg{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:14px;margin:6px 0 12px}.mleg span{display:inline-flex;align-items:center;gap:6px}.mleg .mq{width:22px;height:22px;display:inline-flex;flex:none}
.mfeld{display:grid;grid-template-columns:repeat(auto-fill,minmax(28px,1fr));gap:4px;margin:0 0 12px}
.mgrp{grid-column:1/-1;font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif;font-size:19px;margin:16px 0 2px}.mgrp:first-child{margin-top:0}
.mq{aspect-ratio:1;border:1px solid transparent;padding:0;cursor:pointer;display:flex;align-items:center;justify-content:center;min-width:24px;color:#fff;font:inherit;font-size:14px;font-weight:700;line-height:1}.mq .mg,.mq b{font-size:17px}
.mq.e{background:var(--ok)}.mq.b{background:var(--be)}.mq.g{background:var(--br)}.mq.o{background:var(--soft);border-color:var(--line2);color:var(--ink)}.mq b,.mq .mg{font-weight:700}
.mq[aria-pressed=true]{outline:3px solid var(--ink);outline-offset:1px;position:relative;z-index:1}.mq:focus-visible{outline:3px solid #1B5BD6;outline-offset:2px;position:relative;z-index:2}
.mdetail{z-index:5;position:sticky;bottom:0;background:#fff;border:2px solid var(--ink);padding:14px 18px;margin:0 0 16px;max-height:60vh;overflow:auto;box-shadow:0 -6px 16px rgba(0,0,0,.08)}
.mdkopf{display:flex;justify-content:space-between;gap:12px;align-items:flex-start}.mdk{font-size:14px;color:var(--ink2)}.mx{font:inherit;font-weight:600;background:#fff;border:1px solid var(--ink);padding:0 12px;min-height:44px;cursor:pointer;flex:none}
.mdt{font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif;font-size:21px;line-height:1.3;font-weight:700;margin:8px 0}.mds{margin:0 0 8px}.mdetail p{margin:0 0 8px}.mdetail .lab{display:block;font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);font-weight:600}
@media (prefers-reduced-motion:reduce){.mdetail{scroll-behavior:auto}}
.tour{max-width:760px;margin:24px 0 56px}.tour .sbox .lab{margin-top:12px}.tour .ts{padding:4px 0 8px}.tour.js .ts[hidden]{display:none}
.tour h2{margin:6px 0 14px}.tour h2:focus{outline:none}.tk{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);font-weight:600}
.tprog{display:flex;gap:4px;margin:0 0 20px}.tprog i{flex:1;height:4px;background:var(--line)}.tprog i.an{background:var(--ink)}
.tnav{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:20px}.tzaehl{font-size:14px;color:var(--mut)}
.tprev{font:inherit;font-weight:600;min-height:44px;padding:0 20px;background:#fff;color:var(--ink);border:1px solid var(--line2);cursor:pointer}
.tour .sbox .lab,.tour .sres .lab{display:block;font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);font-weight:600}
.tzahl{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:0 0 12px}.tzahl>div{background:#fff;border:1px solid var(--line);padding:16px 18px}
.tzahl b{display:block;font:400 44px/1.1 Georgia,"Times New Roman",serif}.tzahl span{display:block;font-size:15px;color:var(--ink2)}
.tlinks{display:grid;gap:10px;margin:12px 0 0}.tlinks a{display:block;background:#fff;border:1px solid var(--line);padding:14px 18px;font-weight:600;color:var(--ink)}
.tour .tdt{margin:0}.tour .tdt .tchips{margin-top:12px}
.tkarten{max-width:900px;margin:24px 0 56px}.tkarten .tchips{margin-bottom:20px}
.kgrid{display:grid;grid-template-columns:1fr 1fr;gap:20px}
.kkarte{background:#fff;border:1px solid var(--ink);padding:22px 24px;display:flex;flex-direction:column;gap:10px}
.kkarte .kkl{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);font-weight:600}
.kkarte h2{font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif;font-size:32px;margin:0}
.kkarte .kkz{font-family:Georgia,"Times New Roman",serif;font-size:72px;line-height:1;margin:4px 0}
.kkarte .kkb{height:14px;background:var(--line)}.kkarte .kkb i{display:block;height:100%;background:var(--ok)}
.kkarte .kteile{display:grid;grid-template-columns:1fr;gap:10px}.kkarte.beide{grid-column:1/-1}.kkarte.beide .kteile{grid-template-columns:1fr 1fr;gap:28px}.kteil{display:flex;flex-direction:column;gap:10px}.kkarte .kkn{font-size:17px;margin:0}.kkarte .kkq{font-size:13.5px;color:var(--mut);margin:0}
.kzitat{hyphens:none;overflow-wrap:anywhere;background:var(--soft,#eef1f3);padding:12px 14px;font-size:15px;line-height:1.5;margin:6px 0 0;user-select:all}
.ktools{display:flex;gap:10px;flex-wrap:wrap;margin-top:4px}
.kzweit{font:inherit;font-weight:600;min-height:44px;padding:0 18px;background:#fff;color:var(--ink);border:1px solid var(--ink);cursor:pointer}
@media (max-width:640px){.kgrid{grid-template-columns:1fr}.kkarte .kkz{font-size:60px}}
.suche{max-width:820px;margin:24px 0 56px}.suche .sgrp{margin:0 0 14px}.suche .sgrp>span{display:block;font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);font-weight:600;margin:0 0 6px}
.suche #s-q{font:inherit;font-size:18px;width:100%;min-height:52px;padding:0 14px;border:1px solid var(--ink);background:#fff;color:var(--ink);margin:0 0 16px}
.suche .tchips{margin:0}.suche #s-count{font-weight:600;margin:16px 0 8px}
.suche ol{list-style:none;margin:0;padding:0}.suche li{background:#fff;border:1px solid var(--line);border-left:8px solid var(--line2);padding:14px 18px;margin:0 0 10px}
.suche li.sl-ok{border-left-color:var(--ok)}.suche li.sl-be{border-left-color:var(--be)}.suche li.sl-br{border-left-color:var(--br)}
.suche .skopf{font-size:14px;color:var(--mut)}.suche .skopf strong{color:var(--ink)}.suche .sx{font-weight:600;margin:6px 0 8px;hyphens:manual}
.suche details{margin:0 0 8px}.suche summary{cursor:pointer;color:var(--ink2);font-size:15px;min-height:32px}.suche details .lab{display:block;font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);font-weight:600;margin-top:8px}
.suche details p{margin:2px 0 0}.suche li.szw{background:none;border:0;padding:18px 0 4px}.suche li.szw h2{font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif;font-size:22px;margin:0 0 4px}.suche li.szw p{margin:0;color:var(--mut);font-size:15px}
.spiel,.dthema{margin:0 0 56px}.spiel h2,.dthema h2{margin:0 0 6px}.spiel .sl,.dthema .sl{color:var(--ink2);margin:0 0 16px;max-width:62ch}
.sbox{background:#fff;border:1px solid var(--line);padding:20px 24px}
.sk1{display:flex;justify-content:space-between;gap:12px;font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);font-weight:600}
.sver{font-size:17px;font-weight:600;margin:10px 0 0;color:var(--ink2)}.sfrage{margin-top:2px!important}.sfrage{font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif;font-size:24px;line-height:1.3;font-weight:700;margin:8px 0 4px}.smeta{font-size:14px;color:var(--mut)}
.sopt{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:14px 0 0}
.sopt button{font:inherit;font-weight:600;text-align:left;background:#fff;color:var(--ink);border:1px solid var(--line2);border-left:8px solid var(--line2);padding:12px 14px;min-height:48px;cursor:pointer}
.sopt button.ok{border-left-color:var(--ok)}.sopt button.be{border-left-color:var(--be)}.sopt button.br{border-left-color:var(--br)}.sopt button.of{border-left-color:var(--line2)}
.sopt button:hover:not(:disabled){background:var(--soft)}.sopt button:disabled{cursor:default;opacity:.6}.sopt button.richtig{opacity:1;border-color:var(--ink);border-left-color:var(--ink)}.sopt button.falsch{opacity:1;border-style:dashed;border-color:var(--ink)}
.stag{display:block;font-size:13px;font-weight:700;letter-spacing:.04em;margin-top:2px;color:var(--ink)}
.sres{border-top:1px solid var(--line);margin-top:16px;padding-top:12px}.sres p{margin:0 0 8px}.sres .lab{display:block;font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);font-weight:600}
.sbtn{font:inherit;font-weight:600;background:var(--bund);color:#fff;border:0;padding:12px 20px;min-height:44px;cursor:pointer}.sbtn:hover{background:var(--bund2)}
.tchips{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 16px}.tchips button{font:inherit;font-size:15px;min-height:44px;padding:0 14px;border:1px solid var(--ink);background:#fff;color:var(--ink);cursor:pointer}
.tchips button[aria-pressed=true]{background:var(--ink);color:#fff}.dthema .tz2{border-bottom:0;padding-top:0}.dthema .sbox .mehr{display:inline-block;margin-top:8px}
@media (max-width:640px){.sopt{grid-template-columns:1fr}.sbox{padding:16px}.sfrage{font-size:21px}}
@media (prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}
.neu{background:#fff;border:1px solid var(--line);padding:16px 24px;display:flex;gap:12px 28px;flex-wrap:wrap;align-items:center;margin-bottom:56px;font-size:16px}
.neu .nl{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);font-weight:600}
.neu .nz{display:flex;align-items:center;gap:8px}.neu .mehr{margin-left:auto}
.marke{background:#fff;color:var(--bund);border:1.5px solid var(--bund);font-size:12px;font-weight:700;letter-spacing:.06em;padding:2px 7px}
.marke.land{background:#fff;color:var(--acc2);border:1.5px solid var(--acc);padding:2px 7px}
.lzahl{display:flex;flex-direction:column;gap:8px;font-size:14px;color:var(--ink2)}
.lseg{display:flex;gap:6px}.lseg span{width:34px;height:12px;display:block;box-sizing:border-box;border:1.5px dashed var(--mut)}.lseg .an{background:var(--acc);border:0}
.lart{background:#fff;border:2px solid var(--acc)}
.lkopf{display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:16px;padding:22px 24px;border-bottom:1px solid var(--line)}
.lkopf .pk1{gap:6px}.lkopf .ptit{gap:14px}
.lart .prow{padding:20px 24px}.lart .leg{border-bottom:1px solid var(--line)}.lart .duo{padding:28px 24px}.lfuss{padding:0 24px 24px;display:flex;flex-wrap:wrap;gap:12px 0}.lfuss .mehr{margin-left:0!important;margin-right:20px}
.vorb{display:flex;flex-direction:column;gap:12px}
.vtit{margin:0;font-size:14px;letter-spacing:.08em;text-transform:uppercase;color:var(--ink2);font-weight:700}
.vgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(230px,100%),1fr));gap:12px}
.vk{background:var(--bg);border:1.5px dashed var(--mut);padding:16px 18px;display:flex;flex-direction:column;gap:6px}
.vk b{font-family:Georgia,serif;font-size:20px;color:var(--ink2)}.vk span{font-size:14px;color:var(--ink2)}
.soz{padding:56px 0 64px;display:flex;flex-direction:column;gap:16px}.soz>span{font-size:16px;color:var(--ink2)}
.sgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(260px,100%),1fr));gap:16px}
.sk{background:#fff;border:1px solid var(--line);padding:24px;display:flex;flex-direction:column;gap:10px}
.sk svg{color:var(--acc)}.sk b{font-family:Georgia,serif;font-size:22px}.sk span{color:var(--ink2);line-height:1.5}
.pcards{padding:40px 0 8px;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(340px,100%),1fr));gap:20px}
.pcard{background:#fff;border:1px solid var(--line);padding:28px;display:flex;flex-direction:column;gap:18px}
.pc1{display:flex;justify-content:space-between;align-items:baseline;gap:6px 12px;flex-wrap:wrap}
.pc1 h2{font-family:Georgia,serif;font-size:32px;font-weight:700}.pc1 span{font-size:14px;color:var(--ink2)}
.pc2{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap}.pc2 .pz{font-family:Georgia,serif;font-size:76px;line-height:.95}.pc2 .pv{font-size:16px;color:var(--ink2)}
.kach{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
.kach a{border:1px solid var(--line);padding:10px 12px;display:flex;flex-direction:column;gap:4px;color:var(--ink);text-decoration:none;min-height:44px}
.kach a:hover{border-color:var(--ink)}
.kach .kl{display:flex;align-items:center;gap:6px;font-size:13px;color:var(--ink2)}.kach i{width:10px;height:10px;display:inline-block;flex:none}.kach i.of{background:var(--line2)}
.kach .kn{font-family:Georgia,serif;font-size:26px}
@media (max-width:520px){.kach{grid-template-columns:repeat(2,minmax(0,1fr))}}
.pkern{display:flex;flex-direction:column;gap:6px;border-top:1px solid var(--line);padding-top:16px}
.pkern .pbl{font-size:14px;color:var(--ink2);flex-wrap:wrap}.pkern strong{color:var(--ink)}
.abs{padding:48px 0 8px;display:flex;flex-direction:column;gap:12px;position:relative}.abs.ende{padding-bottom:64px}
.cbox{background:#fff;border:1px solid var(--line);padding:24px;overflow-x:auto}.cbox svg{width:100%;min-width:860px;height:auto;display:block}
.vvk{display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:16px}.vvk>div:first-child{display:flex;flex-direction:column;gap:6px}
.vvw{display:flex;gap:12px 20px;flex-wrap:wrap}.seg{display:flex}
.seg label{min-height:44px;padding:0 16px;font-size:15px;cursor:pointer;border:1px solid var(--ink);background:#fff;color:var(--ink);display:inline-flex;align-items:center}.seg label+label{border-left:0}
.vvbox{background:#fff;border:1px solid var(--line)}
.vvl{display:none;flex-direction:column}
#vp-0:checked~.vvbox .vp-0,#vp-1:checked~.vvbox .vp-1,#vp-2:checked~.vvbox .vp-2,#vp-3:checked~.vvbox .vp-3{display:flex}
#vp-0:checked~.vvk label[for=vp-0],#vp-1:checked~.vvk label[for=vp-1],#vp-2:checked~.vvk label[for=vp-2],#vp-3:checked~.vvk label[for=vp-3],#vs-p:checked~.vvk label[for=vs-p],#vs-g:checked~.vvk label[for=vs-g]{background:var(--ink);color:#fff}
#vp-0:focus-visible~.vvk label[for=vp-0],#vp-1:focus-visible~.vvk label[for=vp-1],#vp-2:focus-visible~.vvk label[for=vp-2],#vp-3:focus-visible~.vvk label[for=vp-3],#vs-p:focus-visible~.vvk label[for=vs-p],#vs-g:focus-visible~.vvk label[for=vs-g]{outline:2px solid var(--acc);outline-offset:2px}
#vs-g:checked~.vvbox .vvl>.vrow{order:var(--o)}
.vrow{display:grid;grid-template-columns:minmax(200px,320px) minmax(120px,1fr) 96px 20px;gap:16px;align-items:center;padding:11px 20px;border-bottom:1px solid #EEF1F2;color:var(--ink);text-decoration:none;min-height:44px;font-size:16px}
a.vrow:hover{background:#FAFBFB;color:var(--ink)}a.vrow:hover>span:first-child{text-decoration:underline}
.vb{display:flex;height:14px}.vb span{display:block}.vb .of{background:#DCE3E6}
.vz{text-align:right;font-size:14px;color:var(--ink2);font-variant-numeric:tabular-nums}.vp{color:var(--acc);font-weight:700}
.vrow.aus{color:var(--mut)}.vrow.aus .vz{color:var(--mut)}
.grau{--tlbg:var(--bg)}
/* ---- Erscheinungsbild 11/2026, Etappe 2: Kopfband aller Parlamentsseiten, Parteiliste, Vorhaben-Seiten ---- */
.band.kopf.flach .bandin{padding:20px 24px 0;gap:14px}
.kzeile{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px 16px}
.kz1{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.kz1 .ebene{align-self:center}
.kname{font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif;font-size:24px;font-weight:700;color:var(--ink);text-decoration:none}.kname:hover{text-decoration:underline}
.kstand{font-size:14px;color:var(--ink2)}.flagge.xs{width:36px}.flagge.kurz{align-items:center;justify-content:center;background:#1a1a1a;border-color:#1a1a1a;color:#fff;font:700 18px/1 var(--sans, system-ui, sans-serif);letter-spacing:.04em}.flagge.kurz.kl{font-size:15px}.flagge.kurz.gr{font-size:20px}.flagge.kurz.xs{font-size:12px}.flagge.kurz span{flex:none}
.seite>.pfad{padding:24px 0 0}.seite{padding-bottom:64px}
.h48{font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif;font-weight:700;font-size:48px;line-height:1.08;margin:0}
.lab{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);font-weight:600}
.lead18{margin:0;font-size:18px;line-height:1.5;color:var(--ink2);max-width:62ch}
.khead{padding:24px 0 8px;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(300px,100%),1fr));gap:32px;align-items:start}
.kh1{display:flex;flex-direction:column;gap:14px;min-width:0}
.plinks{display:flex;flex-wrap:wrap;gap:6px 24px;align-items:baseline}
.pc2 .pz.kl{font-size:68px;white-space:nowrap}
.kach div{border:1px solid var(--line);padding:10px 12px;display:flex;flex-direction:column;gap:4px}
.stk.h12{height:12px}
.stk.mo{overflow:visible}.stk.mo .gseg{min-width:3px}.stk.mo .gseg.of{background:transparent;box-shadow:none}.stk.mo .gseg.br{margin-left:auto}
.prow{position:relative}.prow a.pn{color:var(--ink);text-decoration:none}.prow a.pn::after{content:"";position:absolute;inset:0;z-index:1}.prow .stk.mo{position:relative;z-index:2}.stk.mo:hover,.stk.mo:focus-within{position:relative;z-index:40}
.note2{margin:6px 0 0;font-size:14px;line-height:1.5;color:var(--ink2);max-width:800px}.note2.ende{margin:16px 0 0}
.knopf.hell{background:#fff;color:var(--ink);border:1px solid var(--ink)}.knopf.hell:hover{background:var(--soft);color:var(--ink)}
.anker{position:absolute;top:0;left:0}.abs[id],.anker{scroll-margin-top:8px}
.umsch{cursor:pointer;align-self:auto;font-weight:400;font-size:15px;padding:0 16px}.umsch .zu{display:none}
#alle:checked~.vvk .umsch .au{display:none}#alle:checked~.vvk .umsch .zu{display:inline}
#alle:focus-visible~.vvk .umsch,.kap>input:focus-visible~.kk .klab{outline:2px solid var(--acc);outline-offset:2px}
.hw-f{display:none}
.chips{display:flex;gap:8px;flex-wrap:wrap}
.chip{min-height:44px;padding:0 14px;font-size:15px;display:inline-flex;align-items:center;gap:8px;border:1px solid var(--ink);background:#fff;color:var(--ink);text-decoration:none}
a.chip:hover{background:var(--soft);color:var(--ink)}.chip.leer{border-color:var(--line2);color:var(--mut)}
.chip i{width:10px;height:10px;display:inline-block;flex:none;border:1px solid #fff}.chip span{font-variant-numeric:tabular-nums;opacity:.8}
.chip i.ok,.zs i,.z.ok .zs i,.zk.ok .zs i{background:var(--ok)}.chip i.be,.be>.zs i,.be .zk1>.zs i{background:var(--be)}.chip i.br,.br>.zs i,.br .zk1>.zs i{background:var(--br)}.chip i.of,.of>.zs i,.of .zk1>.zs i{background:var(--line2)}
.chip.alle,#erfuellt:target~.chips .c-ok,#beschlossen:target~.chips .c-be,#gebrochen:target~.chips .c-br,#offen:target~.chips .c-of{background:var(--ink);color:#fff}
:is(#erfuellt,#beschlossen,#gebrochen,#offen):target~.chips .alle{background:#fff;color:var(--ink)}
:is(#erfuellt,#beschlossen,#gebrochen,#offen):target~.vvk .hw-a,:is(#erfuellt,#beschlossen,#gebrochen,#offen):target~.vvk .umsch{display:none}
:is(#erfuellt,#beschlossen,#gebrochen,#offen):target~.vvk .hw-f{display:inline}
.klist{background:#fff;border:1px solid var(--line)}.klist .leg{padding:12px 20px}
.kap{border-bottom:1px solid var(--line);scroll-margin-top:8px}
.kk{display:flex;align-items:stretch;flex-wrap:wrap}
.klab{flex:1 1 420px;min-width:0;min-height:56px;padding:10px 20px;display:grid;grid-template-columns:20px 76px minmax(0,1fr);gap:8px 12px;align-items:center;font-size:16px;cursor:pointer}
.klab:hover .kt{text-decoration:underline}
.kz{color:var(--acc);font-weight:700}.kz::before{content:"+"}
.kid,.zn{font-family:ui-monospace,"Cascadia Mono",Consolas,Menlo,monospace;color:var(--mut)}.kid{font-size:14px}.zn{font-size:13px}
.kt{font-weight:600}.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.kb{flex:0 1 300px;min-width:200px;display:flex;align-items:center;gap:12px;padding:8px 20px}.kb .stk{flex:1}
.kv{font-size:14px;color:var(--ink2);font-variant-numeric:tabular-nums;white-space:nowrap}
.kzv{display:inline-flex;align-items:center;min-height:44px;padding:8px 20px;font-size:15px;font-weight:600;white-space:nowrap}
.zl{display:none}
.kap>input:checked~.zl,.kap:target>.zl,#alle:checked~.klist .zl,:is(#erfuellt,#beschlossen,#gebrochen,#offen):target~.klist .zl{display:block}
#alle:checked~.klist .kap>input:checked~.zl,:is(#erfuellt,#beschlossen,#gebrochen,#offen):target~.klist .kap>input:checked~.zl{display:none}
.kap>input:checked~.kk .kz::before,.kap:target .kz::before,#alle:checked~.klist .kz::before,:is(#erfuellt,#beschlossen,#gebrochen,#offen):target~.klist .kz::before{content:"–"}
#alle:checked~.klist .kap>input:checked~.kk .kz::before,:is(#erfuellt,#beschlossen,#gebrochen,#offen):target~.klist .kap>input:checked~.kk .kz::before{content:"+"}
#erfuellt:target~.klist :is(.z:not(.ok),.kap:not(.hat-ok)),#beschlossen:target~.klist :is(.z:not(.be),.kap:not(.hat-be)),#gebrochen:target~.klist :is(.z:not(.br),.kap:not(.hat-br)),#offen:target~.klist :is(.z:not(.of),.kap:not(.hat-of)){display:none}
.z{display:flex;flex-wrap:wrap;gap:4px 20px;align-items:baseline;padding:11px 20px 11px 52px;border-top:1px solid #EEF1F2;color:var(--ink);text-decoration:none;min-height:44px}
.z:hover{background:#FAFBFB;color:var(--ink)}.z:hover .zt{text-decoration:underline}
.z .zn{flex:0 0 52px}.zt{flex:1 1 320px;min-width:0;font-size:16px;line-height:1.4}
.mks{display:inline-flex;gap:8px;flex-wrap:wrap;margin-left:8px;vertical-align:1px}
.mk{font-size:12px;font-weight:700;letter-spacing:.06em;color:var(--ink2);text-decoration:none;white-space:nowrap}
.zs{display:inline-flex;align-items:center;gap:8px;font-size:14px;font-weight:600;white-space:nowrap;flex:0 0 auto;color:var(--ok)}
.zs i{width:10px;height:10px;display:inline-block;flex:none}
.be>.zs,.be .zk1>.zs{color:var(--be)}.br>.zs,.br .zk1>.zs{color:var(--br)}.of>.zs,.of .zk1>.zs{color:var(--mut)}
.leg.frei{padding:0}
.zkl{display:flex;flex-direction:column;gap:12px}
.zk{background:#fff;border:1px solid var(--line);padding:20px 24px;display:flex;flex-direction:column;gap:14px;scroll-margin-top:12px}
.zk:target{border-color:var(--ink);box-shadow:0 0 0 1px var(--ink)}
.zk1{display:flex;justify-content:space-between;align-items:flex-start;gap:12px 20px;flex-wrap:wrap}
.zk2{display:flex;gap:14px;align-items:baseline;flex:1 1 420px;min-width:0}.zk2 .zn{font-size:14px;flex:none}
.zk3{display:flex;flex-direction:column;gap:8px;min-width:0}.zk3 h3{margin:0;font-size:18px;line-height:1.35;font-weight:600}
.zk3 .mks{margin:0}.zk3 .mk{border:1.5px solid var(--mut);padding:2px 7px}.zk3 .mk.kern{border-color:var(--ink);color:var(--ink)}
.zk .zs{font-size:15px}.zk .zs i{width:12px;height:12px}
.zk4{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(260px,100%),1fr));gap:16px 32px;border-top:1px solid #EEF1F2;padding-top:14px}
.zk4>div{display:flex;flex-direction:column;gap:4px;font-size:15px;line-height:1.45;min-width:0}.zk4 .lab{font-size:12px}.zk4 .mehr{align-self:flex-start}
.vverl{display:flex;flex-direction:column;gap:4px;border-top:1px solid var(--line);padding-top:14px;font-size:14px;color:var(--ink2)}
.vverl svg{width:100%;height:68px;display:block}.vvl2{display:flex;justify-content:space-between;font-size:13px;color:var(--mut)}
.zit{background:#fff;border:1px solid var(--line);padding:20px 24px;display:flex;flex-direction:column;gap:8px}.zit .lab{font-size:12px}
.zitt{font-family:ui-monospace,"Cascadia Mono",Consolas,Menlo,monospace;font-size:14px;line-height:1.5;overflow-wrap:anywhere}
.zq{color:var(--mut);font-size:13px}.zu2{display:block;font-size:13.5px;color:var(--mut);margin-top:2px}
.kvh{font-family:Georgia,"Iowan Old Style","Palatino Linotype",serif;font-size:22px;font-weight:700;margin:14px 0 0;scroll-margin-top:12px}
.klist>.z:first-child{border-top:0}.klist>.z{padding-left:20px}.klist>.z .zn{flex-basis:92px}
.regeln{font-size:15px;color:var(--ink2);margin:0;padding-left:18px;display:flex;flex-direction:column;gap:6px;max-width:84ch}
.seite .auf{margin-top:4px}
.tbox{padding:4px 20px 0}.tbox .leg{padding:12px 0}.tbox .tz2:last-of-type{border-bottom:1px solid var(--line)}
.umon{padding-top:36px;scroll-margin-top:8px}.ubox{padding:0 20px}.ubox .ch:last-child{border-bottom:0}
.weiter{padding:32px 0 0;display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap}.weiter .knopf{align-self:auto}
h1,h2,h3,h4,p,li{hyphens:auto;-webkit-hyphens:auto}.zitt{hyphens:none}
.wisch{display:none;margin:0 0 6px;font-size:14px;color:var(--mut)}
@media (max-width:640px){
 nav.main{flex-wrap:nowrap;overflow-x:auto;gap:2px 14px;white-space:nowrap}
 .tabs{display:flex;flex-wrap:wrap;gap:0;text-align:center;font-size:13.5px}.tabs a{padding:10px 8px;flex:1 1 auto}
 .wisch{display:block}.cbox{direction:rtl;padding:16px 12px}.cbox svg{direction:ltr;min-width:720px}
 .zs,.st{white-space:normal;flex:0 1 auto;min-width:0}
 .blatt{padding:20px 18px}.blatt>h2.bt{font-size:24px}
 header.top{padding:18px 0 12px}.brand{font-size:21px}
 nav.main a{font-size:15px;padding:8px 0 4px}
 .subw .subtitel{flex-basis:100%;padding-top:8px}
 .bandin{padding:28px 16px 40px}.band.kopf .bandin{padding:20px 16px 0}
 .ptit h1{font-size:40px}.ptit h2{font-size:34px}.ptit h3{font-size:25px}.ptit{gap:12px}
 .hero2{padding:32px 0 20px}.hero2 h1{font-size:42px}.hero2 p{font-size:18px}
 .wpz{min-width:0;width:100%}
 .prow{padding:18px 16px}.lart .prow{padding:18px 16px}.prow .pn{flex:1 1 auto}.prow .pp{flex:0 0 auto;font-size:44px;order:-1;margin-left:auto}.prow .pn{order:-2}.prow .ps{display:none}
 .leg{padding:12px 16px}.lkopf{padding:18px 16px}.lart .duo{padding:24px 16px}.lfuss{padding:0 16px 20px}
 .trow{grid-template-columns:minmax(0,1fr) 48px;gap:4px 12px}.trow .tb{grid-column:1/-1;grid-row:2}
 .neu{padding:14px 16px;margin-bottom:40px}.neu .mehr{margin-left:0}
 .pcard{padding:20px}.pc2 .pz{font-size:60px}.abs h2{font-size:28px}.cbox{padding:14px}
 .vrow{grid-template-columns:minmax(0,1fr) 76px 12px;gap:6px 12px;padding:11px 14px}.vrow .vb{grid-column:1/-1;grid-row:2}
 .seg label{padding:0 12px;font-size:14px}
 .band.kopf.flach .bandin{padding:16px 16px 0}.kname{font-size:21px}.seite>.pfad{padding-top:18px}
 .h48{font-size:36px}.pc2 .pz.kl{font-size:52px}
 .klab{padding:10px 14px;grid-template-columns:16px minmax(0,1fr);flex-basis:100%}.klab .kid{display:none}.kb{padding:4px 14px 8px 42px;flex:1 1 200px;min-width:0}.kzv{padding:4px 14px 8px}
 .z{padding:11px 14px 11px 42px}.z .zn{flex-basis:100%}.zk{padding:16px}.zk2{flex-basis:100%}.zit{padding:16px}
 .big.xl{font-size:56px!important}
 h1.hero{font-size:40px!important}
 .tz{grid-template-columns:40px minmax(0,1fr)}
 .tz .st{grid-column:2}
 .tzd summary{grid-template-columns:40px minmax(0,1fr) 16px}
 .tzd summary .st{grid-column:2;grid-row:2}
 .tzd .tzbody{padding-left:60px}
 .ch,.lc{grid-template-columns:1fr!important;gap:2px}
 .wrap{padding:0 16px}
 .tz2{grid-template-columns:1fr}
 .tp{grid-template-columns:58px minmax(0,1fr) 108px;gap:8px}.tpn{font-size:12.5px}.tw{font-size:12.5px}
 .spotgrid{grid-template-columns:1fr}
 .gpop{position:fixed;left:16px!important;right:16px!important;top:auto;bottom:16px;width:auto;padding-top:0}
 .gin{max-height:55vh}
 main{overflow-wrap:anywhere}
}
"""

LEAD_SLUG = "cdu-csu.html"  # wird in main() auf die führende Partei gesetzt


def sanduhr(stichtag_iso, w=96, h=160):
    """Sanduhr als SVG: Anteil der vergangenen Zeit vom Wahltag bis zur voraussichtlichen nächsten Wahl.
    Die Sandhöhe ist proportional zur Zeit gezeichnet (nicht volumentreu), damit der Anteil ablesbar ist."""
    a, z, s_ = (dt.date.fromisoformat(x) for x in (WAHLTAG, NAECHSTE_WAHL, stichtag_iso))
    p = max(0.0, min(1.0, (s_ - a).days / (z - a).days))
    mon = (s_.year - a.year) * 12 + s_.month - a.month - (1 if s_.day < a.day else 0)
    ges = (z.year - a.year) * 12 + z.month - a.month
    W, cx, top, mid, bot, hw = 120, 60, 16, 100, 184, 42
    ho = (mid - top) * (1 - p)            # Sandhöhe oben (über der Taille)
    hu = (bot - mid) * p                  # Sandhöhe unten
    wo = hw * ho / (mid - top)            # Breite der Sandoberfläche oben
    yu = bot - hu; wu = hw * (yu - mid) / (bot - mid)
    sand = "#BCA77A"
    svg = (f'<svg viewBox="0 0 {W} 200" width="{w}" height="{h}" role="img" aria-label="Sanduhr: {mon} von {ges} Monaten der Wahlperiode vergangen ({round(100 * p)} %)">'
           f'<rect x="{cx - hw - 8}" y="8" width="{2 * hw + 16}" height="8" rx="2" fill="#39424A"/>'
           f'<rect x="{cx - hw - 8}" y="{bot}" width="{2 * hw + 16}" height="8" rx="2" fill="#39424A"/>'
           f'<path d="M{cx - hw},{top} L{cx + hw},{top} L{cx + 3},{mid} L{cx + hw},{bot} L{cx - hw},{bot} L{cx - 3},{mid} Z" fill="#FFFFFF" stroke="#BFC9CE" stroke-width="2"/>'
           + (f'<path d="M{cx - wo:.1f},{mid - ho:.1f} L{cx + wo:.1f},{mid - ho:.1f} L{cx},{mid - 1} Z" fill="{sand}"/>' if ho > 0.5 else "")
           + (f'<path d="M{cx - hw + 2},{bot - 1} L{cx + hw - 2},{bot - 1} L{cx + wu:.1f},{yu:.1f} L{cx - wu:.1f},{yu:.1f} Z" fill="{sand}"/>' if hu > 0.5 else "")
           + (f'<line x1="{cx}" y1="{mid - 1}" x2="{cx}" y2="{yu:.1f}" stroke="{sand}" stroke-width="2"/>' if 0 < p < 1 else "")
           + '</svg>')
    return svg, mon, ges, p

TABORD = []   # wird in lauf() gesetzt: Parteien in der Reihenfolge der Reiter (führende zuerst)
KOPF = {}     # wird in lauf() gesetzt: Angaben für das Kopfband (Stand)

def seitenkopf(marke, titel, meta, abschnitte=()):
    """Kopfband für Seiten außerhalb der Parlamente (So messen wir, Projekt, Daten, Spotlight): wie die Parlamentsseiten,
    neutral gefärbt; Reiter springen zu den Abschnitten der Seite (Entscheidung Hajo 02.12.2026)."""
    reiter = ("<nav class=\"tabs\" aria-label=\"Abschnitte\">" + "".join(
        f'<a href="#{a}"{" aria-current=\"true\"" if i == 0 else ""}>{e(l)}</a>' for i, (a, l) in enumerate(abschnitte)) + "</nav>") if abschnitte else ""
    return (f'<section class="band kopf neutral"><div class="bandin"><nav class="pfad" aria-label="Pfad"><a href="_aktuell.html">Start</a><span>›</span>'
            f'<span style="color:var(--ink)">{e(titel)}</span></nav><div class="pkopf"><div class="pk1"><span class="ebene neutral">{e(marke)}</span>'
            f'<span class="ptit"><h1>{e(titel)}</h1></span><span class="pmeta">{meta}</span></div></div>{reiter}</div></section>')

def page(title, body, rel="", cur="", og=None, ogalt=None, pub=None, frei=False, tab=None, pfad=None, skript=False):
    # frei=True: Seite mit Bändern über die ganze Breite; der Inhalt bringt seine .wrap-Bereiche selbst mit.
    # Parlamentsseiten: Die Übersicht setzt ihr Kopfband selbst (Platzhalter @@TABS@@ für die Reiter). Alle anderen Seiten des Parlaments
    # bekommen hier das flache Kopfband (Ebene, Flagge, Name, Stand, Reiter) und darunter den Pfad „Start › [Länder ›] Parlament › …“.
    # tab = Datei des aktiven Reiters (Standard: cur); pfad = weitere Glieder des Pfads als (Text, Adresse oder None).
    # Reiter (Entscheidung 15.11.2026): Übersicht · je Partei einer · Kernversprechen · Themen · Updates.
    # Dateinamen hier im flachen Erzeugungs-Layout; LAYOUT (unten) verschiebt sie an ihre endgültigen Adressen
    parl = cur in PARLSEITEN or cur == "vorhaben"
    top = [("_aktuell.html", "Aktuell", cur in ("_aktuell.html", "befunde.html")), ("index.html" if HAUPT else HP["parlament_id"] + "/index.html", HP["name"], parl and HAUPT)]
    if LAENDER: top.append(("laender.html", "Länder", cur == "laender.html" or (parl and not HAUPT)))
    top += [("methodik.html", "So messen wir", cur == "methodik.html"), ("ueber.html", "Projekt", cur == "ueber.html")]
    navh = "".join(f'<a href="{rel}{h}"{" aria-current=\"page\"" if an else ""}>{t}</a>' for h, t, an in top)
    if parl:
        sl = [("index.html", "Übersicht")] + [(IDX[q]["slug"] + ".html", IDX[q]["name"]) for q in (TABORD or IDX)]
        if KERN: sl.append(("kernversprechen.html", "Kernversprechen"))
        if THEMEN_DA: sl.append(("themen.html", "Themen"))
        sl.append(("mosaik.html", "Mosaik"))
        sl.append(("aenderungen.html", "Updates"))
        akt = tab or cur
        tabs = (f'<nav class="tabs" aria-label="Bereiche {e(PARL["name"])}">'
                + "".join(f'<a href="{rel}{h}"{" aria-current=\"page\"" if h == akt else ""}>{e(t)}</a>' for h, t in sl) + '</nav>')
        if "@@TABS@@" in body: body = body.replace("@@TABS@@", tabs)
        else:
            bund = PARL["ebene"] == "Bund"; lkl = "" if bund else " land"
            glieder = [("Start", "_aktuell.html")] + ([] if bund else [("Länder", "laender.html")]) + [(PARL["name"], "index.html")] + list(pfad or [])
            pf = "<span>›</span>".join(f'<a href="{rel}{h}">{e(t)}</a>' if h and i < len(glieder) - 1 else f'<span style="color:var(--ink)">{e(t)}</span>' for i, (t, h) in enumerate(glieder))
            body = (f'<section class="band kopf flach{lkl}"><div class="bandin"><div class="kzeile"><span class="kz1"><span class="ebene{lkl}">{"BUND" if bund else "LAND"}</span>{flagge(PDIR, "xs")}'
                    f'<a class="kname" href="{rel}index.html">{"Bundestag" if bund else e(PARL["name"])}</a></span>'
                    f'<span class="kstand">{PARL["wahlperiode"]}. Wahlperiode · Stand {KOPF.get("std", "")}</span></div>{tabs}</div></section>\n'
                    f'<div class="wrap grau seite"><nav class="pfad" aria-label="Pfad">{pf}</nav>\n{body}\n</div>')
            frei = True
    ohne = frei and cur != "_aktuell.html"  # Kopfband folgt direkt: keine Linie unter der Hauptnavigation
    return f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title) if cur == "_aktuell.html" else e(title) + " – DeliverPolitics"}</title>
<meta name="description" content="@@DESC@@">
<link rel="canonical" href="@@URL@@">
{JSONLD if cur == "_aktuell.html" else ""}
<meta name="author" content="Hajo Warmbier">
<meta property="og:type" content="{"article" if pub else "website"}">{f'<meta property="article:published_time" content="{pub}"><meta property="article:author" content="Hajo Warmbier">' if pub else ""}
<meta property="og:site_name" content="DeliverPolitics">
<meta property="og:locale" content="de_DE">
<meta property="og:title" content="{e(title) if cur == "_aktuell.html" else e(title) + " – DeliverPolitics"}">
<meta property="og:description" content="@@DESC@@">
<meta property="og:url" content="@@URL@@">
<meta property="og:image" content="https://{DOMAIN}/{og or "og.png"}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{e(ogalt) if ogalt else "@@OGALT@@"}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{rel}favicon.ico" sizes="any">
<link rel="icon" href="{rel}favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{rel}apple-touch-icon.png">
<link rel="stylesheet" href="{rel}assets/style.css">
</head>
<body>
<a class="skip" href="#inhalt">Zum Inhalt springen</a>
<div class="beta"><div><span class="tag">BETA</span><span>Methodik in Erprobung</span><a href="{rel}ueber.html#feedback">Feedback geben</a></div></div>
<div class="wrap"><header class="top{" ohne" if ohne else ""}"><a href="{rel}_aktuell.html" class="brand serif">DELIVERPOLITICS</a><nav class="main" aria-label="Hauptnavigation">{navh}</nav></header></div>
<main id="inhalt"{"" if frei else ' class="wrap"'}>
{body}
</main>
<footer class="foot">Unabhängig · werbefrei · <a href="{rel}ueber.html#offenlegung">Offenlegung</a> · <a href="{rel}ueber.html#ki">Erstellt mit Unterstützung von KI</a> · <a href="{rel}befunde.html">Alle Spotlights</a> · <a href="{rel}daten.html">Daten (CSV)</a> · <a href="{rel}impressum.html">Impressum</a> · <a href="{rel}datenschutz.html">Datenschutz</a></footer>{(chr(10) + chr(60) + "script src=" + chr(34) + rel + "assets/" + (skript if isinstance(skript, str) else "start.js") + chr(34) + " defer>" + chr(60) + "/script>") if skript else ""}
</body>
</html>
"""

JSONLD = ""  # wird in main() mit aktuellen Werten gefüllt
OGDESC = "Versprochen. Gehalten? Wie viel die Parteien von ihrem Wahlprogramm umgesetzt haben – jede Zusage gegen geltendes Recht geprüft, Monat für Monat."
OGALT = "DeliverPolitics – Delivery Index"
FONTS = {"serif": "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
         "sb": "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf",
         "rg": "/usr/share/fonts/opentype/inter/Inter-Regular.otf"}

def og_bild(ziel, eintraege, stand):
    """Vorschaubild 1200×630 für geteilte Links. eintraege: [(Name, Prozent gerundet, k, n)]. Gibt False zurück, wenn Pillow oder Schriften fehlen."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        F = lambda k, sz: ImageFont.truetype(FONTS[k], sz)
        F("serif", 10); F("sb", 10); F("rg", 10)
    except Exception:
        return False
    W, H = 1200, 630
    BG, INK, MUT, LINE, OK = "#F6F7F7", "#16191C", "#5F6A72", "#DEE3E6", "#28695E"
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 10], fill=OK)
    d.text((72, 58), "DELIVERPOLITICS", font=F("serif", 30), fill=INK)
    d.text((72, 110), "Versprochen. Gehalten?", font=F("serif", 62), fill=INK)
    d.text((72, 192), "Wie viel ist umgesetzt? Delivery Index, 21. Wahlperiode", font=F("rg", 28), fill=MUT)
    x0, bw, gap = 72, 495, 66
    for i, (name, pr, k, n) in enumerate(eintraege[:2]):
        x = x0 + i * (bw + gap); y = 268
        d.rectangle([x, y, x + bw, y + 262], fill="#FFFFFF", outline=LINE, width=2)
        d.text((x + 32, y + 26), name, font=F("serif", 36), fill=INK)
        d.text((x + 32, y + 72), f"{pr} %", font=F("sb", 96), fill=INK)
        by = y + 196; d.rectangle([x + 32, by, x + bw - 32, by + 12], fill=LINE)
        d.rectangle([x + 32, by, x + 32 + round((bw - 64) * k / n), by + 12], fill=OK)
        d.text((x + 32, by + 24), f"{k} von {n} Zusagen erfüllt", font=F("rg", 24), fill=MUT)
    d.text((72, 562), f"Stand {stand} · jede Zusage mit Prüfmaßstab und Quelle", font=F("rg", 24), fill=MUT)
    t = DOMAIN; tw = d.textlength(t, font=F("sb", 24)); d.text((W - 72 - tw, 562), t, font=F("sb", 24), fill=OK)
    im.save(ziel, optimize=True)
    return True

def _umbruch(d, text, font, breite):
    zeilen, z = [], ""
    for w in text.split():
        t = (z + " " + w).strip()
        if d.textlength(t, font=font) <= breite: z = t
        else: zeilen.append(z); z = w
    if z: zeilen.append(z)
    return zeilen

def befund_bild(ziel, b, punkte, idx, fmt):
    """Grafik zu einem Befund. fmt: 'quadrat' 1080×1080, 'story' 1080×1920, 'quer' 1200×630.
    idx: [(Name, Prozent gerundet, Anteil 0–1)] in Reihenfolge der Darstellung."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        F = lambda k, sz: ImageFont.truetype(FONTS[k], round(sz))
        F("serif", 10); F("sb", 10); F("rg", 10)
    except Exception:
        return False
    W, H = {"quadrat": (1080, 1080), "story": (1080, 1920), "quer": (1200, 630)}[fmt]
    BG, INK, MUT, LINE, OK, BE = "#F6F7F7", "#16191C", "#5F6A72", "#DEE3E6", "#28695E", "#875C08"
    quer = fmt == "quer"
    k = {"quadrat": 1.0, "story": 1.3, "quer": 0.7}[fmt]
    M = 72 if not quer else 72
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 12], fill=OK)
    # Kopf
    yk = 64 if fmt != "story" else 120
    d.text((M, yk), "DELIVERPOLITICS", font=F("serif", 30 if not quer else 26), fill=INK)
    lab = f"SPOTLIGHT · {b['_parl'].upper() + ' · ' if b.get('_parl') else ''}{b['monat'].upper()}"; f_l = F("sb", 24 if not quer else 21)
    logo_b = d.textlength("DELIVERPOLITICS", font=F("serif", 30 if not quer else 26))
    if b.get("_parl") and M + logo_b + 32 + d.textlength(lab, font=f_l) > W - M:
        # zu breit (Land): Parlament in eine zweite Zeile unter Spotlight und Monat
        for i_, z_ in enumerate((f"SPOTLIGHT · {b['monat'].upper()}", b["_parl"].upper())):
            d.text((W - M - d.textlength(z_, font=f_l), yk + 4 + i_ * round(f_l.size * 1.35)), z_, font=f_l, fill=OK)
    else:
        d.text((W - M - d.textlength(lab, font=f_l), yk + 4), lab, font=f_l, fill=OK)
    # Fuß: Indexwerte mit Balken
    f_n, f_v, f_u = F("sb", 26 * min(k, 1.15) if not quer else 20), F("sb", 26 * min(k, 1.15) if not quer else 20), F("sb", 28 * min(k, 1.15) if not quer else 22)
    if quer:
        yb = H - 70
        d.line([(M, yb - 22), (W - M, yb - 22)], fill=LINE, width=2)
        d.text((M, yb), "Delivery Index: " + " · ".join(f"{n} {pr} %" + (f" (Kern {kp} %)" if kp is not None else "") for n, pr, _, kp in idx), font=F("rg", 21), fill=INK)
        d.text((W - M - d.textlength(DOMAIN, font=f_u), yb), DOMAIN, font=f_u, fill=OK)
        fuss_oben = yb - 40
    else:
        zh = round(f_n.size * 2.4)
        yb = H - (64 if fmt == "quadrat" else 260) - len(idx) * zh - round(f_u.size * 1.6)
        d.line([(M, yb - 28), (W - M, yb - 28)], fill=LINE, width=2)
        y = yb
        lw = d.textlength("CDU/CSU", font=f_n) + 24
        for n, pr, ant, kp in idx:
            d.text((M, y), n, font=f_n, fill=INK)
            bx0, bx1 = M + lw, W - M - d.textlength("100 %  ·  Kern 100 %" if kp is not None else "100 %", font=f_v) - 20
            by = y + f_n.size * 0.35
            d.rectangle([bx0, by, bx1, by + 12], fill=LINE); d.rectangle([bx0, by, bx0 + (bx1 - bx0) * ant, by + 12], fill=OK)
            t = f"{pr} %" + (f"  ·  Kern {kp} %" if kp is not None else ""); d.text((W - M - d.textlength(t, font=f_v), y), t, font=f_v, fill=INK)
            y += zh
        d.text((M, y - zh * 0.2), "Delivery Index (Balken: Gesamtprogramm) · " + DOMAIN, font=F("sb", f_u.size * 0.8), fill=OK)
        fuss_oben = yb - 28
    # Inhalt: erst messen, dann vertikal mittig zwischen Kopf und Fuß
    viele = len(punkte) > 2
    sk = (0.75 if not quer else 0.8) if viele else 1.0  # ab 3 Punkten kleiner und zweispaltig
    f_h = F("serif", (76 * k if not quer else 56) * (0.8 if viele else 1))
    f_t, f_x, f_p = F("sb", (36 * k if not quer else 30) * sk), F("rg", (28 * k if not quer else 22) * sk), F("sb", (22 * k if not quer else 17) * sk)
    r = round((26 * k if not quer else 20) * sk)
    spalten = 2 if (quer or viele) else 1
    sw = (W - 2 * M - (spalten - 1) * 40) // spalten
    def zeichne(d, y):
        for z in _umbruch(d, b["titel"], f_h, W - 2 * M):
            d.text((M, y), z, font=f_h, fill=INK); y += round(f_h.size * 1.12)
        y += round(34 * k); y0 = y; yend = y; zeile_ende = y
        for i, (pt, partei) in enumerate(punkte):
            if spalten == 2 and i % 2 == 0 and i > 0:
                y0 = zeile_ende + round(30 * k * sk)
            x = M + (i % spalten) * (sw + 40)
            yy = y0 if spalten == 2 else y
            cx, cy = x + r, yy + r
            if pt.get("_kl") == "be":  # beschlossen, gilt noch nicht: Ocker, Uhrzeiger statt Haken
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=BE)
                d.line([(cx, cy - r * .55), (cx, cy), (cx + r * .4, cy + r * .25)], fill="white", width=max(3, round(r * .2)), joint="curve")
            else:
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=OK)
                d.line([(cx - r * .45, cy + r * .02), (cx - r * .1, cy + r * .38), (cx + r * .48, cy - r * .35)], fill="white", width=max(3, round(r * .22)), joint="curve")
            tx = x + 2 * r + round(22 * k if not quer else 14); tw = x + sw - tx
            d.text((tx, yy - 2), partei.upper(), font=f_p, fill=BE if pt.get("_kl") == "be" else OK); yy += round(f_p.size * 1.5)
            for z in _umbruch(d, pt["titel"], f_t, tw):
                d.text((tx, yy), z, font=f_t, fill=INK); yy += round(f_t.size * 1.2)
            yy += 6
            for z in _umbruch(d, pt["text"], f_x, tw):
                d.text((tx, yy), z, font=f_x, fill=MUT); yy += round(f_x.size * 1.35)
            yend = max(yend, yy); zeile_ende = max(zeile_ende, yy)
            if spalten == 1: y = yy + round(44 * k)
        return yend
    kopf_unten = yk + (70 if not quer else 50)
    hoehe = zeichne(ImageDraw.Draw(Image.new("RGB", (W, H))), 0)
    ystart = kopf_unten + max(0, (fuss_oben - kopf_unten - hoehe) // 2)
    zeichne(d, ystart)
    im.save(ziel, optimize=True)
    return True

STICHTAG_UEBER = {}   # Parlament -> abweichender Stichtag (JJJJ-MM-TT), z. B. für ein neu aufgenommenes Land mit Stand mitten im Monat

def lauf(MONTH, OUT, EXTERN):
    """Erzeugt die Seiten des eingestellten Parlaments. Hauptlauf (Bund): ganze Website; EXTERN = Ergebnisse der übrigen Parlamente.
    Lauf für ein weiteres Parlament: nur dessen Ordner; gibt Kennzahlen für Startseite, Länderseite und Methodik zurück."""
    ST = STICHTAG_UEBER.get(PDIR) or f"{MONTH}-{calendar.monthrange(int(MONTH[:4]), int(MONTH[5:]))[1]:02d}"; STD = de(ST)
    if os.path.exists(OUT): shutil.rmtree(OUT)
    for sub in ("assets", "vorhaben", "daten", "programme"): os.makedirs(os.path.join(OUT, sub))
    fehlende_pdf = []
    for cfg in IDX.values():  # Kopien der Wahlprogramme aus <BASE>/programme/
        quelle = os.path.join(BASE, cfg["pdf"])
        os.makedirs(os.path.dirname(os.path.join(OUT, cfg["pdf"])), exist_ok=True)
        if os.path.exists(quelle): shutil.copyfile(quelle, os.path.join(OUT, cfg["pdf"]))
        else: fehlende_pdf.append(cfg["pdf"])
    open(os.path.join(OUT, "assets/style.css"), "w", encoding="utf-8").write(CSS.strip() + "\n")
    items, tzs, ih, kh = load()
    # nur das eingestellte Parlament
    ixids = {c["index_id"] for c in IDX.values()}
    items = [i for i in items if i["index_id"] in ixids]; iset = {i["item_id"] for i in items}
    tzs = [t for t in tzs if t["item_id"] in iset]
    kh = {k: v for k, v in kh.items() if k[0] in ixids or (k[0].endswith("-KERN") and k[0][:-5] in ixids)}
    # Prüfung (Befund 12.11.2026, CDU-09-T17): Die Spalte „bewertung“ und der aus Typ, Daten und Frist berechnete Status müssen übereinstimmen.
    # Geprüft wird der aktuelle Stand (letzter Monat in kpi_history.csv); frühere Stände lassen sich weiterhin nachbauen.
    if MONTH == max(m for (_, m) in kh):
        def bkl(b):
            if b.startswith("erfüllt"): return "ok"
            if b.startswith("beschlossen"): return "be"
            if b.startswith("gebrochen") or "Frist verfehlt" in b: return "br"
            if b.startswith("nicht erfüllt"): return ""
            return "?"
        ab = [f'  {t["tz_id"]}: bewertung „{t["bewertung"]}“, berechnet „{status(t, ST)[0]}“' for t in tzs if bkl(t["bewertung"]) != status(t, ST)[1]]
        if ab:
            raise SystemExit(f"Abbruch – in teilzusagen.csv weichen bewertung und berechneter Status voneinander ab ({PDIR}, Stand {STD}):\n" + "\n".join(ab)
                             + "\nBitte typ_zusage, erfuellt_ab, entfallen_ab, frist oder bewertung berichtigen.")
    global THEMEN_DA
    _pcap = os.path.join(D, "themen_cap.csv")
    THEMEN_DA = os.path.exists(_pcap) and bool({r["tz_id"] for r in csv.DictReader(open(_pcap, encoding="utf-8"))} & {t["tz_id"] for t in tzs})
    KERNSET = {k["tz_id"] for k in csv.DictReader(open(os.path.join(D, "kernversprechen.csv"), encoding="utf-8"))}
    # Einheitlicher Statusbalken (Nr. 34): höchstens vier Abschnitte (erfüllt, beschlossen, offen, gebrochen);
    # Mouseover, Antippen oder Tab-Fokus zeigt die Zusagen des Abschnitts als Liste mit Links (nur CSS).
    GRUPPEN_B = [("ok", "erfüllt"), ("be", "beschlossen, gilt noch nicht"), ("", "offen"), ("nz", "nicht erfüllbar"), ("br", "gebrochen oder Frist verfehlt")]
    def zrows(tl):
        # E41: Offene Zusagen, die allein eine andere Ebene beschließen kann, bilden im Balken den Abschnitt „nicht erfüllbar“ (Status und Prozentwerte bleiben)
        def zeile(t):
            txt, cl = status(t, ST)
            if cl == "" and ZUST.get(t["tz_id"], {}).get("zustaendigkeit") == "Bund_EU": cl = "nz"
            return (t["tz_id"], t["text_de"], txt, cl)
        return [zeile(t) for t in tl]
    def zlink_tz(tid, rel=""):
        it = tid.rsplit("-", 1)
        return f'{rel}vorhaben/{it[0].lower()}.html#{it[1].lower()}'
    def gbalken(rows, h=14, rel=""):
        n = len(rows)
        if not n: return f'<span class="gbar" style="height:{h}px"><span class="gseg of" style="flex:1 1 0"></span></span>'
        segs, pos, zus = [], 0, []
        for cl, lab in GRUPPEN_B:
            g = [r for r in rows if r[3] == cl]
            if not g: continue
            mitte = (pos + len(g) / 2) / n; pos += len(g); zus.append(f"{len(g)} {lab}")
            li = "".join(f'<span class="gli"><a href="{zlink_tz(tid, rel)}">{e(txt)}</a>' + (f' <span class="gst">· {e(st)}</span>' if cl else "") + "</span>" for tid, txt, st, _ in g)
            segs.append(f'<span class="gseg {cl or "of"}{" r" if mitte > 0.5 else ""}" style="flex:{len(g)} 1 0" tabindex="0" aria-label="{len(g)} {lab}: Liste anzeigen">'
                        f'<span class="gpop"><span class="gin"><b>{len(g)} {lab}</b>{li}</span></span></span>')
        return f'<span class="gbar" style="height:{h}px" role="group" aria-label="{e(", ".join(zus))}">{"".join(segs)}</span>'
    months = sorted({m for (_, m) in kh if m <= MONTH})
    # Zuständigkeit je Zusage (Entwurf E41): Hinweis „Wer entscheidet?“ nur bei Zusagen, die das Land nicht allein einlösen kann; ändert keinen Status
    _zp = os.path.join(D, "zustaendigkeit.csv")
    ZUST = {r["tz_id"]: r for r in csv.DictReader(open(_zp, encoding="utf-8"))} if os.path.exists(_zp) else {}
    def zust_hinweis(tid, offen=False):
        z = ZUST.get(tid)
        if not z or z["zustaendigkeit"] == "Land": return ""
        bund = not tid.startswith(("RP-", "BW-", "ST-"))   # Bundestag: eigene Ebene ist der Bund (E41 Nr. 6)
        eig, andere = ("Bund", "EU oder Länder") if bund else ("Land", "Bund oder EU")
        kopf = f"{eig} und {andere} gemeinsam." if z["zustaendigkeit"] == "gemeinsam" else f"Allein {andere}."
        nz = ""
        if offen and z["zustaendigkeit"] == "Bund_EU":
            nz = (f' <b>Nicht erfüllbar:</b> Darüber entscheidet nach geltendem Recht allein {andere.replace("EU oder Länder", "die EU oder die Länder").replace("Bund oder EU", "der Bund oder die EU")}. '
                  f'Die {"Bundesregierung" if bund else "Landesregierung"} kann es nicht selbst beschließen, nur {"im Rat" if bund else "im Bundesrat"} darauf hinwirken. Beschließt die zuständige Ebene es doch, zählt die Zusage als erfüllt.')
        return f'<div><span class="lab">Wer entscheidet?</span><span>{kopf} {e(z["rechtsgrundlage"])}.{nz} Der Status wird nach dem Prüfmaßstab bestimmt; die Zuständigkeit ändert ihn nicht.</span></div>'
    # Hinweis zum Stand für ein Land, dessen Regierung erst kurz im Amt ist (Sachsen-Anhalt: Amtsantritt 08.12.2026)
    STANDNOTE = {"sachsen-anhalt-9": "Die Landesregierung ist erst seit dem 08.12.2026 im Amt, am Stichtag also drei Wochen. Fristen laufen ab diesem Tag (E21). "
                                     "Dass fast alle Zusagen ohne Beleg sind, liegt daran, dass in dieser Zeit kaum Rechtsakte entstanden sind. Das amtliche Vorschriftenverzeichnis des Landes (Stand 28.12.2026) führt seit dem 08.12.2026 "
                                     "noch keine Vorschrift der neuen Regierung; später veröffentlichte Erlasse werden nachgetragen. Jeder Eintrag „kein Beleg“ gilt für den Stand vom 29.12.2026."}.get(PDIR, "")
    STANDNOTE_H = f'<p class="note" style="margin:10px 0 0;max-width:76ch"><b>Zum Stand:</b> {e(STANDNOTE)}</p>' if STANDNOTE else ""
    stat = {}; BELEG = {}
    # beste amtliche Quelle je Teilzusage (für den Link am Beleg)
    RANG = {"bgbl": 0, "drucksache": 1, "amtlich": 2}
    QURL = {}
    for r in sorted(csv.DictReader(open(os.path.join(D, "quellen.csv"), encoding="utf-8-sig")), key=lambda r: RANG.get(r["art"], 9)):
        if r["url"] and r["art"] in RANG: QURL.setdefault(r["tz_id"], (r["url"], r["fundstelle"]))
    def qlink(tid):
        if tid not in QURL: return ""
        u, f = QURL[tid]
        return f' <a href="{e(u)}" rel="noopener" style="white-space:nowrap">{e(f or "Quelle")} ↗</a>'
    for p, cfg in IDX.items():
        k = kh[(cfg["index_id"], MONTH)]
        mine = [t for t in tzs if t["item_id"].startswith(p + "-")]
        c = collections.Counter(); brl = []; okl = []; bel = []
        for t in mine:
            s, cl = status(t, ST); c[cl] += 1
            if cl == "br": brl.append((t, s))
            if cl == "ok": okl.append((t, s))
            if cl == "be": bel.append((t, s))
            if t["typ_zusage"] == "Bestand": c["B"] += 1
            if t["typ_zusage"] == "Bestand" and cl == "ok": c["Bok"] += 1
        stat[p] = dict(tl=mine, kpi=float(k["actual_exact"]), rund=k["actual"], n=len(mine), k=int(k["erfuellt"]), items=int(k["items"]), c=c, br=brl, ok=okl, be=bel,
                       start=float(kh[(cfg["index_id"], months[0])]["actual_exact"]), status=k["status"])

    # Reihenfolge: führende Partei (höherer Index) zuerst
    ORD = sorted(IDX, key=lambda q: -stat[q]["kpi"])
    global LEAD_SLUG; LEAD_SLUG = IDX[ORD[0]]["slug"] + ".html"
    global TABORD, KOPF; TABORD = list(ORD); KOPF = dict(std=STD)
    # Strukturierte Daten (schema.org) für Suchmaschinen: Website-Name, Schreibweisen, Datensatz
    global JSONLD
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": "DeliverPolitics",
           "alternateName": ["Deliver Politics", "DeliverPolitics Delivery Index", "Delivery Index"],
           "url": f"https://{DOMAIN}/", "inLanguage": "de"},
          {"@context": "https://schema.org", "@type": "Dataset", "name": "Delivery Index – Umsetzung der Wahlprogramme von SPD und CDU/CSU (21. Wahlperiode)",
           "alternateName": "DeliverPolitics Delivery Index",
           "description": "Monatlicher Index, wie viele Zusagen aus den Wahlprogrammen 2025 von SPD und CDU/CSU umgesetzt sind – jede Zusage mit Prüfmaßstab und amtlichem Beleg; dazu ein zweiter Index für die Kernversprechen, die die Parteien selbst herausgestellt haben. " + ", ".join(f"{IDX[q]['name']} {pct(stat[q]['kpi'])} %" for q in ORD) + f" (Stand {STD}).",
           "url": f"https://{DOMAIN}/", "inLanguage": "de", "creator": {"@type": "Person", "name": "Hajo Warmbier"},
           "temporalCoverage": f"2025-02-23/{ST}", "spatialCoverage": "Deutschland", "isAccessibleForFree": True,
           "keywords": ["Wahlversprechen", "Wahlprogramm", "Bundestag", "SPD", "CDU/CSU", "Umsetzung", "Delivery Index"],
           "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"https://{DOMAIN}/daten/{f}"} for f in ("teilzusagen.csv", "kpi_history.csv", "kernversprechen.csv")]}]
    for x_ in EXTERN:  # je weiterem Parlament ein eigener Datensatz (ergänzt 02.12.2026)
        P_ = x_["P"]; namen_ = " und ".join(x_["IDX"][q]["name"] for q in x_["ORD"])
        ld.append({"@context": "https://schema.org", "@type": "Dataset", "name": f"Delivery Index {P_['name']} – Umsetzung der Wahlprogramme von {namen_} ({P_['wahlperiode']}. Wahlperiode)",
                   "description": f"Monatlicher Index, wie viele Zusagen aus den Wahlprogrammen von {namen_} im Landtag {P_['name']} umgesetzt sind – jede Zusage mit Prüfmaßstab und amtlichem Beleg. "
                                  + ", ".join(f"{x_['IDX'][q]['name']} {pct(x_['stat'][q]['kpi'])} %" for q in x_["ORD"]) + f" (Stand {x_['std']}).",
                   "url": f"https://{DOMAIN}/{P_['parlament_id']}/", "inLanguage": "de", "creator": {"@type": "Person", "name": "Hajo Warmbier"},
                   "temporalCoverage": f"{P_['wahltag']}/{ST}", "spatialCoverage": P_["name"], "isAccessibleForFree": True,
                   "keywords": ["Wahlversprechen", "Wahlprogramm", "Landtag", P_["name"]] + [x_["IDX"][q]["name"] for q in x_["ORD"]] + ["Umsetzung", "Delivery Index"],
                   "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"https://{DOMAIN}/daten/{f}"} for f in ("teilzusagen.csv", "kpi_history.csv")]})
    JSONLD = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in ld)


    # ---------- Belege und Statusänderungen je Zusage (die Seiten der Parteien und der Vorhaben entstehen weiter unten)
    changes = collections.defaultdict(list)
    for it in items:
        if it["status"] != "aktiv": continue
        prev = ""
        for t in (t for t in tzs if t["item_id"] == it["item_id"]):
            b = beleg(t, prev); prev = b.split(";")[0] if not b.startswith("Kein") else prev
            BELEG[t["tz_id"]] = b
            if t["typ_zusage"] == "Handlung" and t["erfuellt_ab"] and t["erfuellt_ab"] <= ST:
                changes[t["erfuellt_ab"][:7]].append((t["erfuellt_ab"], t["tz_id"], t["text_de"], "erfüllt", b))
            if t["entfallen_ab"] and t["entfallen_ab"] <= ST:
                changes[t["entfallen_ab"][:7]].append((t["entfallen_ab"], t["tz_id"], t["text_de"], "dauerhaft gebrochen" if t["typ_zusage"] == "Bestand" else "entfallen", b))
    # ---------- Änderungen
    allc = sorted([c for m in changes for c in changes[m]], reverse=True)
    secs = []
    for m in sorted(changes, reverse=True):
        i = months.index(m); pm = months[i - 1] if i else m
        def kv(p):
            a_ = float(kh[(IDX[p]["index_id"], m)]["actual_exact"]); b_ = float(kh[(IDX[p]["index_id"], pm)]["actual_exact"]); d = a_ - b_
            return f"{pct(a_)} % ({'± 0' if abs(d) < .05 else ('+ ' if d > 0 else '− ') + pct(abs(d))})"
        def chquelle(tid, b):
            kurz = (re.search(r"BGBl\. \d{4} I Nr\. \d+[a-z]?", b) or [b[:70]])[0]
            if tid in QURL:
                u, f = QURL[tid]
                return f'<a href="{e(u)}" rel="noopener">{e(f or kurz)} ↗</a>'
            return e(kurz)
        rr = "".join(f'<div class="ch"><span class="mono" style="font-size:13px;color:var(--mut)">{de(d)}</span><a class="id" href="vorhaben/{tid.rsplit("-", 1)[0].lower()}.html#{tid.rsplit("-", 1)[1].lower()}">{e(tid.rsplit("-", 1)[0] + " " + tid.rsplit("-", 1)[1])}</a><span>{e(x[:1].upper() + x[1:])} – {e(art)}</span><span style="font-size:13px;color:var(--ink2)">{chquelle(tid, b)}</span></div>' for d, tid, x, art, b in sorted(changes[m]))
        secs.append(f'<section id="m{m}" class="abs umon"><div style="display:flex;flex-wrap:wrap;gap:6px 24px;align-items:baseline"><h2 class="h28">{MONL[int(m[5:]) - 1]} {m[:4]}</h2><span class="sub">{" · ".join(IDX[q]["name"] + " " + kv(q) for q in ORD)}</span></div><div class="klist ubox">{rr}</div></section>')
    MK = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]
    jahre = sorted({m[:4] for m in changes}, reverse=True)
    jump = "".join(f'<div style="display:flex;flex-wrap:wrap;gap:4px 14px;align-items:baseline"><span style="font-weight:600;min-width:44px">{j}</span>'
                   + "".join(f'<a href="#m{m}">{MK[int(m[5:]) - 1]}</a>' for m in sorted((m for m in changes if m[:4] == j), reverse=True)) + '</div>' for j in jahre)
    body = f"""<section class="khead" style="grid-template-columns:1fr"><div class="kh1"><h1 class="h48">Updates</h1><p class="lead18">Jede Statusänderung einer Zusage, mit dem Tag, ab dem sie gilt, und dem Beleg. Korrekturen und Änderungen der Methodik stehen unter <a href="methodik.html#korrekturen">So messen wir</a>.</p>
<nav aria-label="Monate" style="display:flex;flex-direction:column;gap:6px;font-size:15px">{jump}</nav></div></section>
{''.join(secs)}
"""
    KORR = """<section id="korrekturen" class="plain" style="margin-top:48px;max-width:76ch"><h2 class="serif" style="font-size:24px;margin-bottom:8px">Korrekturen</h2>
<p style="font-size:15px;color:var(--ink2);margin:0">Die Werte bis September 2026 sind rückwirkend berechnet, ab Oktober 2026 werden sie monatlich festgestellt. Korrekturen und Änderungen der Methodik erscheinen hier mit Datum und Begründung.</p>
<div class="ch" style="grid-template-columns:110px minmax(0,1fr);margin-top:12px"><span class="mono" style="font-size:13px;color:var(--mut)">02.01.2027</span><span><b>Präzisierung:</b> Sachsen-Anhalt, Forderung VI.7 („Qualifikation statt Quote“): Der Frauenvorrang bei gleichwertiger Qualifikation (§§ 4 und 5 Frauenfördergesetz) zählt als Quote, weil das Programm auch „verdeckte“ Geschlechterquoten ablehnt. Der Prüfmaßstab nennt ihn jetzt ausdrücklich. Status und Werte ändern sich nicht, die Zusage ist offen.</span></div>
<div class="ch" style="grid-template-columns:110px minmax(0,1fr);margin-top:12px"><span class="mono" style="font-size:13px;color:var(--mut)">29.12.2026</span><span><b>Methodik:</b> Bestandszusagen gelten als erfüllt, bis ein Bruch belegt ist, auch wenn der Maßstab ein Haushaltsansatz ist (<a href="methodik.html#e23">E23</a>, <a href="methodik.html#e32">E32</a>). Dadurch zählen jetzt als erfüllt: Grüne BW 1.1 T21, CDU BW 14 T3, SPD Rheinland-Pfalz 02.11 T7 (Weinrecht, kein Bruch) und 06.01 T1 (Wohnraumförderung 350 Mio. €; der Haushaltsentwurf 2027/28 liegt darunter, ist aber nicht beschlossen, ein beschlossener Haushalt unter 350 Mio. € wäre der Bruch). „Fortsetzen“ ohne Steigerung ist Bestand: CDU/CSU CDU-15 T26 (Aktionsplan Gesundheitswesen), CDU BW 22 T1 (Landesmittel an Kommunen). Sätze mit „fortführen und ausbauen“ werden nicht geteilt (<a href="methodik.html#e26">E26</a>).</span></div>
<div class="ch" style="grid-template-columns:110px minmax(0,1fr);margin-top:12px"><span class="mono" style="font-size:13px;color:var(--mut)">29.12.2026</span><span><b>Methodik:</b> Fristen wie „im ersten Regierungsjahr“ beginnen mit dem Amtsantritt der Regierung, wiederkehrende Zusagen werden je Jahr gewertet (<a href="methodik.html#e21">E21</a>). Rechtsakte zwischen Wahltag und Amtsantritt zählen nur bei Beteiligung der Partei (<a href="methodik.html#e4">E4</a>): CDU-12 T7 gilt für die CDU/CSU erst ab dem 17. Sanktionspaket vom 20.05.2025. Ein verbindlicher Satz an anderer Stelle des Programms genügt (<a href="methodik.html#e5">E5</a>, E12, E28). Für Sachsen-Anhalt sind die 17 Kapitel die Vorhaben und die 323 Forderungen Fundstellen (<a href="methodik.html#e25">E25</a>).</span></div>
<div class="ch" style="grid-template-columns:110px minmax(0,1fr);margin-top:12px"><span class="mono" style="font-size:13px;color:var(--mut)">29.12.2026</span><span><b>Korrektur:</b> Vier Zusagen in Baden-Württemberg sind ausgeschlossen, weil im Programm nur „wollen“, „sollen“ oder „setzen auf“ steht: Grüne 1.1 T6, 4.2 T12, 4.3 T15 und CDU 23 T2 (<a href="methodik.html#e5">E5</a>). Bei der CDU Rheinland-Pfalz ist eine Zusage ergänzt, die im Kurzprogramm steht (RP-CDU 08c T4, Winterregen speichern, Grundwasserneubildung durch gesteuerte Versickerung verbessern; noch nicht erfüllt). Oktober und November 2026 korrigiert: CDU/CSU 29,9 → 30,1 % (Oktober, 101 von 335) und 30,1 → 30,4 % (November, 102 von 335); Grüne BW 13,6 → 14,2 % (31 von 218); CDU BW 10,5 → 11,4 % (29 von 255); SPD Rheinland-Pfalz 19,6 → 20,2 % (68 von 337); CDU Rheinland-Pfalz 20 von 266 Zusagen (7,5 % unverändert). SPD Bund unverändert. Die CDU/CSU-Monatswerte Februar bis April 2025 bleiben unverändert (eine Zusage weniger durch CDU-12 T7, eine mehr durch CDU-15 T26), ab Mai 2025 liegen sie eine Zusage höher.</span></div>
<div class="ch" style="grid-template-columns:110px minmax(0,1fr);margin-top:12px"><span class="mono" style="font-size:13px;color:var(--mut)">29.12.2026</span><span><b>Berichtigung:</b> Auf der Seite Rheinland-Pfalz stand, die Wahlprogramme enthielten keine Kurzfassung, aus der sich Kernversprechen ergeben. Das traf nicht zu: Das Programm der CDU hat ein Kurzprogramm, das der SPD zusammenfassende Abschnitte. Die <a href="kernversprechen.html">Kernversprechen</a> sind jetzt ausgewertet (<a href="methodik.html#e36">E36</a>): CDU 3 von 71 (4,2 %), SPD 4 von 31 (12,9 %). Baden-Württemberg hat keinen eigenen Kernwert, weil die Programme nicht zusammenfassen.</span></div>
<div class="ch" style="grid-template-columns:110px minmax(0,1fr);margin-top:12px"><span class="mono" style="font-size:13px;color:var(--mut)">29.12.2026</span><span><b>Hinweis:</b> Die Regeltexte nennen nicht mehr nur den Bund (Zurechnung ab Wahltag des jeweiligen Parlaments, Beginn der Reihe im Monat des Wahltags), die Kopfzeile nennt E1–E41, und in Rheinland-Pfalz sind 3 Abschnitte der CDU und 12 der SPD ohne wertbare Zusage ausgewiesen. In den Daten heißt „offen“ „nicht erfüllt“, nach verfehlter Frist „nicht erfüllt, Frist verfehlt“; „kein Beleg“ ist ein interner Vermerk.</span></div>
<div class="ch" style="grid-template-columns:110px minmax(0,1fr);margin-top:12px"><span class="mono" style="font-size:13px;color:var(--mut)">26.12.2026</span><span><b>Methodik:</b> <a href="methodik.html#e41">E41</a> („Wer entscheidet?“, „Nicht erfüllbar“) gilt auch für Bundestag und Landtag Baden-Württemberg. Status und Prozentwerte ändern sich nicht.</span></div>
<div class="ch" style="grid-template-columns:110px minmax(0,1fr);margin-top:12px"><span class="mono" style="font-size:13px;color:var(--mut)">25.12.2026</span><span><b>Neu:</b> Rheinland-Pfalz (19. Wahlperiode, SPD und CDU) ist aufgenommen, Stand 30.11.2026; E40 gilt entsprechend. Regel <a href="methodik.html#e41">E41</a> „Zuständigkeit je Zusage“ eingeführt.</span></div>
<div class="ch" style="grid-template-columns:110px minmax(0,1fr);margin-top:12px"><span class="mono" style="font-size:13px;color:var(--mut)">02.12.2026</span><span><b>Methodik:</b> Spotlights erscheinen getrennt je Parlament; ein Spotlight zeigt nur Zusagen und Werte des Bundes oder eines Landes, die Ausgewogenheit gilt je Parlament (<a href="methodik.html#e35">E35</a> Nr. 6).</span></div>
<div class="ch" style="grid-template-columns:110px minmax(0,1fr);margin-top:12px"><span class="mono" style="font-size:13px;color:var(--mut)">13.11.2026</span><span><b>Korrektur:</b> Die Zusage CDU-09 T17 („keine Entlassung von Beamten und Soldaten durch Verwaltungsakt ohne richterlichen Beschluss“) war als erfüllte Bestandszusage gezählt, obwohl sie als nicht erfüllt bewertet ist. Oktober 2026 korrigiert: CDU/CSU 30,1 → 29,9 % (100 statt 101 von 335 Zusagen), Werte rückwirkend ab Februar 2025. SPD und Kernversprechen unverändert.</span></div>
<div class="ch" style="grid-template-columns:110px minmax(0,1fr);margin-top:12px"><span class="mono" style="font-size:13px;color:var(--mut)">08.11.2026</span><span><b>Methodik:</b> Zusagen zählen jetzt unabhängig davon, ob EU, Bund oder Länder sie beschließen müssen; erfüllt, wenn der Rechtsakt gilt (<a href="methodik.html#e40">E40</a>). Bisher zählten Maßnahmen, die nur die EU beschließen kann, nicht (<a href="methodik.html#e27">E27</a>). Dadurch kommen 17 Teilzusagen hinzu (CDU/CSU 11, SPD 6), Werte rückwirkend ab Februar 2025. Oktober 2026 korrigiert: CDU/CSU 28,4 → 30,1 %, SPD 36,9 → 37,4 %. Kernversprechen unverändert.</span></div>
<div class="ch" style="grid-template-columns:110px minmax(0,1fr);margin-top:12px"><span class="mono" style="font-size:13px;color:var(--mut)">21.10.2026</span><span><b>Methodik:</b> zweiter Index <a href="kernversprechen.html">Kernversprechen</a> eingeführt (<a href="methodik.html#e36">E36</a>), Werte rückwirkend ab Februar 2025. Die Werte des Gesamtprogramms ändern sich dadurch nicht.</span></div></section>"""
    open(os.path.join(OUT, "aenderungen.html"), "w", encoding="utf-8").write(page(f"Updates {PARL['name']}", body, "", "aenderungen.html", pfad=[("Updates", None)]))

    SAND = sanduhr(ST, 24, 40)
    # ---------- Start
    # Demnächst wirksam: beschlossene Zusagen beider Parteien, nächste zuerst
    bald = sorted(((t, IDX[q]) for q in ORD for t, _ in stat[q]["be"]), key=lambda x: (x[0]["erfuellt_ab"] or "9999-99-99", x[0]["tz_id"]))
    bald_mehr = " · ".join(f'<a href="{IDX[q]["slug"]}.html#beschlossen">{IDX[q]["name"]} ({len(stat[q]["be"])})</a>' for q in ORD if stat[q]["be"])
    # Kernversprechen (E36): Teilmenge des Gesamtprogramms; ein Abschnitt je Kernversprechen im Balken
    TZM = {t["tz_id"]: t for t in tzs}
    KVROWS = list(csv.DictReader(open(os.path.join(D, "kernversprechen.csv"), encoding="utf-8")))
    def tzlink(tid):
        t = TZM[tid]; return f'vorhaben/{t["item_id"].lower()}.html#{tid.rsplit("-", 1)[1].lower()}'
    KS = {}
    khk = lambda kid, m: kh.get((kid, m), {"actual_exact": "0", "actual": "0"})
    for q, cfg in IDX.items():
        kid = cfg["index_id"] + "-KERN"
        rows = [dict(k, cl=status(TZM[k["tz_id"]], ST)[1], st=status(TZM[k["tz_id"]], ST)[0]) for k in KVROWS if k["index_id"] == kid]
        rows.sort(key=lambda k: (["ok", "be", "", "br"].index(k["cl"]), k["kv_id"]))
        c = collections.Counter(k["cl"] for k in rows)
        KS[q] = dict(id=kid, rows=rows, n=len(rows), c=c, k=c["ok"], kpi=float(khk(kid, MONTH)["actual_exact"]), rund=khk(kid, MONTH)["actual"],
                     start=float(khk(kid, months[0])["actual_exact"]), B=sum(1 for k in rows if TZM[k["tz_id"]]["typ_zusage"] == "Bestand" and k["cl"] == "ok"))
    # ---------- Themen nach CAP-Codebuch (E38): je Thema ein Balken je Partei
    CAPNAME = {1: "Wirtschaftspolitik & Steuern", 2: "Bürgerrechte", 3: "Gesundheit", 4: "Landwirtschaft", 5: "Arbeit", 6: "Bildung", 7: "Umwelt & Klima", 8: "Energie",
               9: "Migration", 10: "Verkehr", 12: "Recht & Kriminalität", 13: "Soziales & Rente", 14: "Wohnen & Stadtentwicklung", 15: "Wirtschaft, Finanzmarkt & Sport",
               16: "Verteidigung", 17: "Wissenschaft & Technologie", 18: "Außenhandel", 19: "Außenpolitik & Europa", 20: "Staat & Verwaltung",
               21: "Denkmäler & öffentliche Flächen", 23: "Kultur"}
    THEMEN_HTML = ""
    pcap = os.path.join(D, "themen_cap.csv")
    if os.path.exists(pcap) and {r["tz_id"] for r in csv.DictReader(open(pcap, encoding="utf-8"))} & {t["tz_id"] for t in tzs}:
        TL = collections.defaultdict(list)
        CAPM = {r["tz_id"]: int(r["cap_major"]) for r in csv.DictReader(open(pcap, encoding="utf-8"))}
        TC = collections.defaultdict(collections.Counter); TP = collections.defaultdict(collections.Counter)
        for t in tzs:
            if t["tz_id"] not in CAPM: continue
            m = CAPM[t["tz_id"]]; cl = status(t, ST)[1]; TC[m][cl] += 1; TP[(m, pk(t["tz_id"]))][cl] += 1; TL[(m, pk(t["tz_id"]))].append(t)
        haupt = [m for m in TC if sum(TC[m].values()) >= 10]; weitere = sorted(m for m in TC if m not in haupt)
        def tsum(ms, q=None):
            c = collections.Counter()
            for m in ms: c.update(TP[(m, q)] if q else TC[m])
            return c
        reihen = sorted(haupt, key=lambda m: (-TC[m]["ok"] / sum(TC[m].values()), CAPNAME[m])) + (["w"] if weitere else [])
        def tzeile(m):
            name = CAPNAME[m] if m != "w" else "Weitere Themen"
            zz = ""
            for q in ORD:
                c = tsum(weitere, q) if m == "w" else TP[(m, q)]; n = sum(c.values())
                wert = (f'<span class="tw{" klein" if n < 5 else ""}"><b>{round(100 * c["ok"] / n)} %</b> {c["ok"]} von {n}</span>' if n else '<span class="tw klein">keine Zusage</span>')
                zz += f'<div class="tp"><span class="tpn">{e(IDX[q]["name"])}</span>{gbalken(zrows([t for mm in (weitere if m == "w" else [m]) for t in TL[(mm, q)]]), 12)}{wert}</div>'
            return f'<div class="tz2" id="t{m}"><div class="tzn">{e(name)}</div><div>{zz}</div></div>'
        THEMEN_HTML = f"""<section class="khead" style="grid-template-columns:1fr" id="themen"><div class="kh1"><h1 class="h48">Themen</h1>
<p class="lead18">Alle Zusagen des Gesamtprogramms, nach Themen des internationalen Codebuchs des Comparative Agendas Project; sortiert nach dem Anteil erfüllter Zusagen {"beider" if len(IDX) == 2 else "aller"} Parteien zusammen. Prozent = erfüllte Zusagen.</p></div></section>
<section class="abs" style="padding-top:24px"><div class="klist tbox">{"".join(tzeile(m) for m in reihen)}@@LEG4@@</div>
<p class="note2">Weitere Themen: {", ".join(CAPNAME[m] for m in weitere)} (je unter 10 Zusagen). Nicht fett gesetzte Werte: unter 5 Zusagen, wenig aussagekräftig. Sport gehört im CAP-Codebuch zum Hauptthema „Wirtschaft, Finanzmarkt &amp; Sport“ (Domestic Commerce). Jede Zusage wurde zweifach unabhängig codiert (Übereinstimmung {CAP_UEB[PDIR]} %); die Themen ändern keinen Indexwert. <a href="methodik.html#e38">Regel E38 →</a></p></section>"""
    # ---------- Bausteine des Erscheinungsbilds 11/2026 (Startseite, Länderseite, Übersicht des Parlaments)
    mon_name = f"{MONL[int(MONTH[5:]) - 1]} {MONTH[:4]}"
    BUND_E = PARL["ebene"] == "Bund"
    IM, ZU = ("im Bund", "zum Bund") if BUND_E else (f"in {e(PARL['name'])}", f"zu {e(PARL['name'])}")
    PTITEL = "Bundestag" if BUND_E else e(PARL["name"])
    PMETA = ("" if BUND_E else e(PARL["langname"].split()[0]) + " · ") + f"{PARL['wahlperiode']}. Wahlperiode · Wahltag {de(WAHLTAG)} · Stand {STD}"
    LKL = "" if BUND_E else " land"
    WPZ = (f'<div class="wpz"><span>{SAND[1]} von {SAND[2]} Monaten der Wahlperiode vergangen</span>'
           f'<span class="wpb{LKL}" aria-hidden="true"><span style="width:{100 * SAND[1] / SAND[2]:.1f}%"></span></span></div>')
    REIHE = {q: [float(kh[(IDX[q]["index_id"], m)]["actual_exact"]) for m in months] for q in IDX}
    YMAX = max(20, 10 * int(-(-(max(max(r) for r in REIHE.values()) + 1) // 10)))  # Obergrenze der Verlaufsachsen, auf volle 10 % gerundet
    ERF = [c for c in allc if c[3] == "erfüllt"]          # durch Handeln erfüllt, neueste zuerst
    NEU_MONAT = [c for c in ERF if c[0][:7] == MONTH]     # im Monat des Stands wirksam geworden
    def delta(q):
        d = stat[q]["kpi"] - stat[q]["start"]
        return f"{'+' if d >= 0 else '−'}{pct(abs(d))} Punkte seit Wahltag"
    def stk(c, n, kl="", tl=None, rel=""):
        """Gestapelter Balken: erfüllt und beschlossen links, gebrochen oder Frist verfehlt am rechten Rand (Entscheidung 15.11.2026), dazwischen offen.
        Gilt für alle Balken, die auf 100 % der Zusagen gerechnet sind (Parteien, Kernversprechen, Kapitel)."""
        if tl is None:  # Pflicht seit 02.12.2026: jeder Balken braucht die Liste der Zusagen für das Mouseover (Nr. 34)
            raise SystemExit("Abbruch – stk() ohne Liste der Zusagen aufgerufen: Balken hätte kein Mouseover. Bitte tl (und rel) mitgeben.")
        # mit Liste (Nr. 34): Mouseover, Antippen oder Tab-Fokus zeigt die Zusagen des Abschnitts als Links
        rows = zrows(tl); n = len(rows); segs, pos, zus = [], 0, []
        for cl, lab in GRUPPEN_B:
            g = [r for r in rows if r[3] == cl]
            if not g: continue
            mitte = (pos + len(g) / 2) / n; pos += len(g); zus.append(f"{len(g)} {lab}")
            li = "".join(f'<span class="gli"><a href="{zlink_tz(tid, rel)}">{e(gross(txt))}</a>' + (f' <span class="gst">· {e(st)}</span>' if cl else "") + "</span>" for tid, txt, st, _ in g)
            segs.append(f'<span class="gseg {cl or "of"}{" r" if mitte > 0.5 else ""}" style="width:{100 * len(g) / n:.2f}%" tabindex="0" aria-label="{len(g)} {lab}: Liste anzeigen">'
                        f'<span class="gpop"><span class="gin"><b>{len(g)} {lab}</b>{li}</span></span></span>')
        return f'<span class="stk mo{" " + kl if kl else ""}" role="group" aria-label="{e(", ".join(zus))}">{"".join(segs)}</span>'
    def ktl(q):
        return [TZM[k["tz_id"]] for k in KS[q]["rows"]]
    def spark(q):
        r = REIHE[q]; n = len(r)
        pts = " ".join(f"{(k * 150 / (n - 1) if n > 1 else 75):.1f},{46 - v / YMAX * 42:.1f}" for k, v in enumerate(r))
        return (f'<svg width="150" height="48" viewBox="0 0 150 48" role="img" aria-label="Verlauf {e(IDX[q]["name"])}: von {pct(r[0])} auf {pct(r[-1])} Prozent">'
                f'<line x1="0" y1="47" x2="150" y2="47" stroke="#DEE3E6" stroke-width="1"></line>'
                f'<polyline points="{pts}" fill="none" stroke="#28695E" stroke-width="2.5" stroke-linejoin="round"></polyline></svg>')
    def parteizeile(q, pre):
        cfg, s, c = IDX[q], stat[q], stat[q]["c"]
        det = f"{c['be']} beschlossen · {c['br']} gebrochen" if c["be"] + c["br"] else "erfüllt"
        kern = (f'<span class="pbz"><span class="pbl"><span>Kernversprechen · von der Partei selbst herausgestellt</span><span>{KS[q]["k"]} von {KS[q]["n"]}</span></span>'
                f'{stk(KS[q]["c"], KS[q]["n"], "h8", ktl(q), pre) if KS[q]["n"] else ""}</span>') if KERN else ""
        return (f'<div class="prow"><a class="pn" href="{pre}{cfg["slug"]}.html">{e(cfg["name"])}</a>'
                f'<span class="pb"><span class="pbz"><span class="pbl"><span>Gesamtprogramm · {det}</span><span>{s["k"]} von {s["n"]}</span></span>{stk(c, s["n"], "", s["tl"], pre)}</span>{kern}</span>'
                f'<span class="pp">{s["rund"]} %</span><span class="ps">{spark(q)}<span>{delta(q)}</span></span></div>')
    HAT_BE = any(stat[q]["c"]["be"] for q in IDX); HAT_BR = any(stat[q]["c"]["br"] for q in IDX)
    HAT_NZ = any(r[3] == "nz" for q in IDX for r in zrows(stat[q]["tl"]))   # E41: Abschnitt „nicht erfüllbar“ nur, wo es solche Fälle gibt
    NZ_TIP = ("Darüber entscheidet nach geltendem Recht allein " + ("die EU oder die Länder. Die Bundesregierung kann es nicht selbst beschließen, nur im Rat darauf hinwirken. " if HAUPT else "der Bund oder die EU. Die Landesregierung kann es nicht selbst beschließen, nur im Bundesrat darauf hinwirken. ") + "Beschließt die zuständige Ebene es doch, zählt die Zusage als erfüllt.")
    def legende(kurve=True, offen="of"):
        return ('<div class="leg"><span><i class="ok"></i>erfüllt</span>' + ('<span><i class="be"></i>beschlossen</span>' if HAT_BE else "")
                + ('<span><i class="br"></i>gebrochen oder Frist verfehlt</span>' if HAT_BR else "") + f'<span><i class="{offen}"></i>offen</span>' + (f'<span title="{e(NZ_TIP)}"><i class="nz"></i>nicht erfüllbar</span>' if HAT_NZ else "")
                + ('<span class="kurve">Kurve: Verlauf seit dem Wahltag</span>' if kurve else "") + '</div>')
    def themen_top(pre, hl):
        """Die zehn größten Themen des Parlaments: Balkenlänge = Zahl der Zusagen, dunkler Teil = erfüllt."""
        if not THEMEN_DA: return ""
        top = sorted(TC, key=lambda m: (-sum(TC[m].values()), CAPNAME[m]))[:10]
        mx = sum(TC[top[0]].values())
        def zeile(m):
            n = sum(TC[m].values()); ok = TC[m]["ok"]
            return (f'<a class="trow" href="{pre}themen.html#{"t" + str(m) if m in haupt else "tw"}" title="{ok} von {n} Zusagen erfüllt"><span>{e(CAPNAME[m])}</span>'
                    f'<span class="tb" aria-hidden="true"><span class="ok" style="width:{100 * ok / mx:.2f}%"></span><span class="rest" style="width:{100 * (n - ok) / mx:.2f}%"></span></span>'
                    f'<span class="tpz">{round(100 * ok / n)} %</span></a>')
        return (f'<div class="spalte"><h{hl} class="h26">Wo {IM} geliefert wird</h{hl}>'
                f'<span class="sub">{"Beide" if len(IDX) == 2 else "Alle"} Regierungsparteien · Balkenlänge = Zahl der Zusagen, dunkler Teil = erfüllt</span>'
                f'<div class="tliste">{"".join(zeile(m) for m in top)}</div><a class="mehr" href="{pre}themen.html">Alle Themen {IM} →</a></div>')
    def tlzeile(d, tid, txt, wer, pre, lang, kl=""):
        return (f'<a class="tli{" " + kl if kl else ""}" href="{pre}vorhaben/{tid.rsplit("-", 1)[0].lower()}.html#{tid.rsplit("-", 1)[1].lower()}"><span class="tld{" lang" if lang else ""}">{d}</span>'
                f'<span class="tlt"><span>{e(txt[:1].upper() + txt[1:])}</span><span class="tlw">{wer}</span></span></a>')
    def zuletzt(pre, hl, kurz, hkl="h26", mehr=""):
        """Die vier neuesten Statusänderungen (erfüllt, gebrochen, entfallen – Entscheidung 13.11.2026); gebrochene mit rotem Punkt.
        Liegen alle im Monat des Stands, heißt es „im <Monat>“, sonst „seit dem Wahltag“."""
        letzte = allc[:4]; im_m = bool(letzte) and all(c[0][:7] == MONTH for c in letzte)
        lang = not (kurz and im_m)
        liste = "".join(tlzeile(de(d) if lang else de(d)[:6], tid, x, f'{e(IDX[pk(tid)]["name"])} · {e(art)}', pre, lang, "" if art == "erfüllt" else "br") for d, tid, x, art, b in letzte)
        return (f'<div class="spalte"><h{hl} class="{hkl}">Zuletzt {IM} geändert</h{hl}>'
                f'<span class="sub">Statusänderungen {"im " + mon_name if im_m else "seit dem Wahltag"}</span>'
                + (f'<div class="tl{LKL}">{liste}</div>' if letzte else '<p class="note">Seit dem Wahltag gab es noch keine Statusänderung.</p>') + mehr + '</div>')
    def startteile(pre, hl):
        """Zeilen der Parteien, Legende und die Spalten Themen/Zuletzt geändert für Startseite und Länderseite (pre = Pfad zum Ordner des Parlaments)."""
        return dict(zeilen="".join(parteizeile(q, pre) for q in ORD), legende=legende(),
                    duo=f'<div class="duo">{themen_top(pre, hl)}{zuletzt(pre, hl, True, mehr=f'<a class="mehr" href="{pre}{"updates" if pre else "aenderungen"}.html">Alle Updates {IM} →</a>')}</div>')

    # ---------- Seiten der Parteien (Parteiliste) und der Vorhaben – Erscheinungsbild 11/2026, Etappe 2 (Entscheidungen 8 und 9 vom 13.11.2026)
    gross = lambda x: x[:1].upper() + x[1:]
    zus = lambda n: f"{n} Zusage" + ("" if n == 1 else "n")
    PGEN = {q: "der " + IDX[q]["name"] + ("n" if IDX[q]["name"].endswith("e") else "") for q in IDX}   # „der SPD“, „der Grünen“
    PWORT = {q: IDX[q]["prog"].split()[0] for q in IDX}                                                 # „Wahlprogramm“, „Regierungsprogramm“
    LEG4 = legende(False, "of2")
    THEMEN_HTML = THEMEN_HTML.replace("@@LEG4@@", LEG4)
    FILTER = [("ok", "erfuellt", "erfüllt"), ("be", "beschlossen", "beschlossen"), ("br", "gebrochen", "gebrochen oder Frist verfehlt"), ("of", "offen", "offen")]
    def marken(t, tag="span"):
        m = (['<span class="mk kern">KERNVERSPRECHEN</span>'] if t["tz_id"] in KERNSET else []) + (['<span class="mk">BESTAND</span>'] if t["typ_zusage"] == "Bestand" else [])
        return f'<{tag} class="mks">{"".join(m)}</{tag}>' if m else ""
    def zitat(text):
        return f'<section class="abs"><div class="zit"><span class="lab">Zitierhilfe</span><span class="zitt">{text}</span></div></section>'
    for p, cfg in IDX.items():
        s, c = stat[p], stat[p]["c"]
        akt = [i for i in items if i["item_id"].startswith(p + "-") and i["status"] == "aktiv"]
        aus = [i for i in items if i["item_id"].startswith(p + "-") and i["status"] != "aktiv"]
        kaps = []
        for n_it, it in enumerate(akt):
            iid = it["item_id"]; slug = iid.lower()
            tl = [t for t in tzs if t["item_id"] == iid]
            h = ih[(iid, MONTH)]
            cc = collections.Counter(status(t, ST)[1] or "of" for t in tl)
            # --- Zeile der Parteiliste: Kapitel zugeklappt (Balken + „x von y“), Aufklappen zeigt die Zusagen
            zl = ""
            for t in tl:
                st_, cl = status(t, ST); n = t["tz_id"].rsplit("-", 1)[1]
                zl += (f'<a class="z {cl or "of"}" href="vorhaben/{slug}.html#{n.lower()}"><span class="zn">{n}</span>'
                       f'<span class="zt">{e(gross(t["text_de"]))}{marken(t)}</span><span class="zs"><i></i>{e(gross(st_))}</span></a>')
            kaps.append(f'<div class="kap {" ".join("hat-" + k for k in ("ok", "be", "br", "of") if cc[k])}" id="{slug}"><input type="checkbox" id="k-{slug}" class="sr">'
                        f'<div class="kk"><label for="k-{slug}" class="klab"><span class="kz" aria-hidden="true"></span><span class="kid">{e(iid)}</span><span class="kt">{e(it["title_de"])}</span><span class="vh"> – Zusagen ein- oder ausblenden</span></label>'
                        f'<span class="kb">{stk(cc, len(tl), "h12", tl)}<span class="kv">{cc["ok"]} von {len(tl)}</span></span>'
                        f'<a class="kzv" href="vorhaben/{slug}.html" aria-label="Zum Vorhaben {e(iid)}">Zum Vorhaben →</a></div><div class="zl">{zl}</div></div>')
            # --- Vorhaben-Seite: Prüfmaßstab und Beleg bei jeder Zusage sofort sichtbar
            nb = sum(1 for t in tl if t["typ_zusage"] == "Bestand"); nk = sum(1 for t in tl if t["tz_id"] in KERNSET)
            davon = " und ".join(x for x in ((f"{nb} Bestandszusage" + ("" if nb == 1 else "n")) if nb else "", f"{nk} Kernversprechen" if nk else "") if x)
            hist = [(int(ih[(iid, m)]["erfuellt"]), int(ih[(iid, m)]["gesamt"])) for m in months]; nh = len(hist)
            yy = lambda a_, b_: 66 - (a_ / b_ if b_ else 0) * 60
            pts = " ".join(f"{k * 600 / nh:.1f},{yy(*x):.1f} {(k + 1) * 600 / nh:.1f},{yy(*x):.1f}" for k, x in enumerate(hist))
            mz = lambda m: f"{m[5:]}/{m[:4]}"
            verl = (f'<div class="vverl"><span>Verlauf in der Wahlperiode</span>'
                    f'<svg viewBox="0 0 600 68" preserveAspectRatio="none" role="img" aria-label="Verlauf: von {hist[0][0]} von {hist[0][1]} im {MONL[int(months[0][5:]) - 1]} {months[0][:4]} auf {hist[-1][0]} von {hist[-1][1]} im {mon_name}">'
                    f'<line x1="0" y1="67" x2="600" y2="67" stroke="#BFC9CE" stroke-width="1"></line>'
                    f'<polyline points="{pts}" fill="none" stroke="#28695E" stroke-width="3" stroke-linejoin="round" vector-effect="non-scaling-stroke"></polyline></svg>'
                    f'<span class="vvl2"><span>{mz(months[0])} · {hist[0][0]} von {hist[0][1]}</span><span>{mz(MONTH)} · {hist[-1][0]} von {hist[-1][1]}</span></span></div>')
            kach = "".join(f'<div><span class="kl"><i class="{cl}"></i>{lab}</span><span class="kn">{cc[cl]}</span></div>' for cl, lab in (("ok", "erfüllt"), ("be", "beschlossen"), ("br", "gebrochen"), ("of", "offen")))
            karten = ""
            for t in tl:
                st_, cl = status(t, ST); n = t["tz_id"].rsplit("-", 1)[1]
                q_ = QURL.get(t["tz_id"])
                quelle = f'<a class="mehr" href="{e(q_[0])}" rel="noopener">Quelle: {e(q_[1] or "amtliche Fundstelle")} ↗</a>' if q_ else ""
                karten += (f'<article class="zk {cl or "of"}" id="{n.lower()}"><div class="zk1"><div class="zk2"><span class="zn">{n}</span><span class="zk3"><h3>{e(gross(t["text_de"]))}</h3>{marken(t)}</span></div>'
                           f'<span class="zs"><i></i>{e(gross(st_))}</span></div>'
                           f'<div class="zk4"><div><span class="lab">Prüfmaßstab</span><span>{e(gross(t["pruefmassstab"]))}</span></div>'
                           f'<div><span class="lab">Rechtsakt · Beleg</span><span>{e(BELEG[t["tz_id"]])}</span>{quelle}</div>{zust_hinweis(t["tz_id"], cl == "")}</div></article>')
            nxt = akt[n_it + 1] if n_it + 1 < len(akt) else None
            body = f"""<section class="khead">
<div class="kh1"><span class="lab">{e(cfg['name'])} · Vorhaben {e(iid)} · Programm {e(it['fundstelle'])}</span><h1 class="h48">{e(it['title_de'])}</h1>
<p class="lead18">Ein Kapitel des Wahlprogramms, zerlegt in {len(tl)} überprüfbare Zusage{"" if len(tl) == 1 else "n"}{" – davon " + davon if davon else ""}.</p>
<a class="mehr" href="../{cfg['pdf']}">Kapitel im {PWORT[p]} {e(PGEN[p])} nachlesen (PDF, {e(it['fundstelle'])}) →</a></div>
<article class="pcard"><div class="pc1"><span class="lab">Erfüllt in diesem Vorhaben</span><span>Stand {STD}</span></div>
<div class="pc2"><span class="pz kl">{cc['ok']} von {len(tl)}</span><span class="pv">Zusage{"" if len(tl) == 1 else "n"} erfüllt</span></div>
{stk(cc, len(tl), "h20", tl, "../")}<div class="kach">{kach}</div>{verl}</article>
</section>
<section class="abs"><div class="spalte" style="gap:6px"><h2 class="h34">Zusage für Zusage</h2><span class="sub15">Zu jeder Zusage: der vorab festgelegte Prüfmaßstab und der Rechtsakt, an dem sie gemessen wurde.</span></div>
{LEG4.replace('class="leg"', 'class="leg frei"')}
<div class="zkl">{karten}</div>
<p class="note2">Die Prüfmaßstäbe wurden vor der Recherche festgelegt. Maßgeblich ist, ab wann eine Vorschrift gilt – nicht der Beschluss. Bestandszusagen versprechen, etwas beizubehalten; sie gelten als erfüllt, solange kein gegenläufiger Rechtsakt bekannt ist. <a href="../methodik.html">So messen wir →</a></p></section>
{zitat(f"DeliverPolitics ({MONTH[:4]}): {e(cfg['name'])}, Vorhaben {e(iid)} „{e(it['title_de'])}“, {cc['ok']} von {len(tl)} Zusagen erfüllt. Stand {STD}. {DOMAIN}/{PDIR}/vorhaben/{slug}.html")}
<nav class="weiter" aria-label="Weitere Vorhaben"><a class="knopf hell" href="../{cfg['slug']}.html">← Alle Zusagen {e(PGEN[p])}</a>{f'<a class="knopf" href="{nxt["item_id"].lower()}.html">Nächstes Vorhaben: {e(nxt["title_de"])} →</a>' if nxt else ''}</nav>"""
            open(os.path.join(OUT, "vorhaben", slug + ".html"), "w", encoding="utf-8").write(
                page(f"{iid} {it['title_de']}", body, "../", "vorhaben", tab=cfg["slug"] + ".html", pfad=[(cfg["name"], cfg["slug"] + ".html"), (iid, None)]))
        # --- Parteiliste
        nz = {"ok": c["ok"], "be": c["be"], "br": c["br"], "of": c[""]}
        chips = (f'<a class="chip alle" href="#kapitel">Alle<span>{s["n"]}</span></a>'
                 + "".join((f'<a class="chip c-{cl}" href="#{ank}"><i class="{cl}"></i>{lab}<span>{nz[cl]}</span></a>' if nz[cl] else
                            f'<span class="chip leer"><i class="{cl}"></i>{lab}<span>0</span></span>') for cl, ank, lab in FILTER))
        kern = (f'<div class="pkern"><span class="pbl"><span><strong><a href="kernversprechen.html#{cfg["slug"]}">Kernversprechen</a></strong> · von der Partei selbst herausgestellt</span><span>{KS[p]["k"]} von {KS[p]["n"]} erfüllt</span></span>'
                f'{stk(KS[p]["c"], KS[p]["n"], "h10", ktl(p)) if KS[p]["n"] else ""}</div>') if KERN else ""
        ausn = ("" if not aus else (f"Das Kapitel „{e(aus[0]['title_de'])}“ enthält keine wertbare Zusage und ist deshalb nicht aufgeführt. " if len(aus) == 1 else
                                    "Die Kapitel " + ", ".join(f"„{e(i['title_de'])}“" for i in aus) + " enthalten keine wertbare Zusage und sind deshalb nicht aufgeführt. "))
        body = f"""<section class="khead">
<div class="kh1"><h1 class="h48">{e(cfg['name'])}: alle Zusagen</h1>
<p class="lead18">Das vollständige {e(cfg['prog'])}, zerlegt in {s['n']} überprüfbare Zusagen aus {len(akt)} Kapiteln.</p>{STANDNOTE_H}
<span class="plinks"><a class="mehr" href="{cfg['pdf']}">{PWORT[p]} {e(PGEN[p])} (Kopie als PDF) →</a>{f'<a href="{e(cfg["url"])}" rel="noopener">Original bei {e(cfg["url_label"])} ↗</a>' if cfg["url"] else ""}</span></div>
<article class="pcard"><div class="pc1"><span class="lab">Gesamtprogramm</span><span>{delta(p)}</span></div>
<div class="pc2"><span class="pz">{s['rund']} %</span><span class="pv">{s['k']} von {s['n']} Zusagen erfüllt<br>Stand {STD}</span></div>
{stk(c, s['n'], "h20", s["tl"])}{kern}</article>
</section>
<section class="abs" id="kapitel">
{"".join(f'<span class="anker" id="{ank}"></span>' for _, ank, _ in FILTER)}<input type="checkbox" id="alle" class="sr">
<div class="vvk"><div><h2 class="h34">Kapitel für Kapitel</h2><span class="sub15 hw-a">Kapitel aufklappen zeigt die einzelnen Zusagen. Klick auf eine Zusage öffnet Prüfmaßstab und Beleg.</span><span class="sub15 hw-f">Gefiltert: nur Kapitel mit passenden Zusagen. Klick auf eine Zusage öffnet Prüfmaßstab und Beleg.</span></div>
<label for="alle" class="knopf hell umsch"><span class="au">Alle aufklappen</span><span class="zu">Alle zuklappen</span></label></div>
<nav class="chips" aria-label="Nach Status filtern">{chips}</nav>
<div class="klist">{"".join(kaps)}{LEG4}</div>
<p class="note2">Jede Zusage zählt gleich. {ausn}<a href="methodik.html">So messen wir →</a></p></section>
{zitat(f"DeliverPolitics ({MONTH[:4]}): {e(cfg['name'])}, {e(PARL['name'])}, {PARL['wahlperiode']}. Wahlperiode – {s['k']} von {s['n']} Zusagen des Wahlprogramms erfüllt ({s['rund']} %). Stand {STD}. {DOMAIN}/{PDIR}/{cfg['slug']}.html")}
<p class="note2 ende">Alle Vorhaben, Zusagen, Prüfmaßstäbe und Quellen gibt es als CSV: <a href="daten.html">Zu den Daten →</a></p>"""
        open(os.path.join(OUT, cfg["slug"] + ".html"), "w", encoding="utf-8").write(page(f"{cfg['name']}: alle Zusagen", body, "", cfg["slug"] + ".html", pfad=[(cfg["name"], None)]))

    # ---------- Übersicht des Parlaments
    # Hinweis, warum es (noch) keinen Index Kernversprechen gibt: je Parlament eigener Grund (BW: Programme ohne Kurzfassung; RLP: Programme haben zusammenfassende Abschnitte, noch nicht ausgewertet)
    _KGRUND = {"baden-wuerttemberg-18": "Für Baden-Württemberg gibt es nur den Index Gesamtprogramm. Die Wahlprogramme enthalten keine Kurzfassung, aus der sich Kernversprechen ergeben",
               "sachsen-anhalt-9": "Für Sachsen-Anhalt gibt es nur den Index Gesamtprogramm. Das Regierungsprogramm fasst sich nicht selbst zusammen, ein eigener Wert für Kernversprechen wird deshalb nicht ausgewiesen",
               }
    PNOTE = "" if KERN else (f'<p class="note" style="margin-top:14px">'
                             f'{_KGRUND.get(PDIR, "Für " + PARL["name"] + " sind die Kernversprechen noch nicht ausgewertet; bisher gibt es nur den Index Gesamtprogramm")} (<a href="methodik.html#e36">E36</a>).</p>')
    # Programmgrundlage auf der Übersicht eines Landesparlaments: Programme mit Link und PDF-Kopie, darunter der Hinweis zu Absichtssätzen
    PGRUND = "" if HAUPT else (f'<section id="programmgrundlage" class="abs"><h2 class="h34">Programmgrundlage</h2>{STANDNOTE_H}'
                               f'<ul style="font-size:15px;color:var(--ink2);margin:0;padding-left:18px">'
                               + "".join(f"<li style='margin-bottom:6px'>{e(IDX[q]['name'])}: {proglink(IDX[q])}. {e(IDX[q]['basis'])}</li>" for q in ORD)
                               + f'</ul>{PNOTE}<div class="plain" style="margin-top:6px;max-width:76ch"><h3 class="serif" style="font-size:20px">Warum manche konkreten Vorhaben nicht zählen</h3>{w_hinweis(PDIR)}'
                               f'<p class="note" style="margin:10px 0 0">Regeln: <a href="methodik.html#teilzusage">Was als Zusage zählt</a> (E5, E29).</p></div></section>')
    def parteikarte(q):
        cfg, s, c = IDX[q], stat[q], stat[q]["c"]; offen = s["n"] - c["ok"] - c["be"] - c["br"]
        kach = "".join(f'<a href="{cfg["slug"]}.html{anker}"><span class="kl"><i class="{cl}"></i>{lab}</span><span class="kn">{n}</span></a>'
                       for cl, lab, n, anker in (("ok", "erfüllt", c["ok"], "#erfuellt"), ("be", "beschlossen", c["be"], "#beschlossen"), ("br", "gebrochen", c["br"], "#gebrochen"), ("of", "offen", offen, "#offen")))
        kern = (f'<div class="pkern"><span class="pbl"><span><strong><a href="kernversprechen.html#{cfg["slug"]}">Kernversprechen</a></strong> · von der Partei selbst herausgestellt</span><span>{KS[q]["k"]} von {KS[q]["n"]} erfüllt</span></span>'
                f'{stk(KS[q]["c"], KS[q]["n"], "h10", ktl(q)) if KS[q]["n"] else ""}</div>') if KERN else ""
        return (f'<article class="pcard"><div class="pc1"><h2>{e(cfg["name"])}</h2><span>{delta(q)}</span></div>'
                f'<div class="pc2"><span class="pz">{s["rund"]} %</span><span class="pv">{s["k"]} von {s["n"]} Zusagen erfüllt<br>Gesamtprogramm</span></div>'
                f'{stk(c, s["n"], "h20", s["tl"])}<div class="kach">{kach}</div>{kern}<a class="mehr" href="{cfg["slug"]}.html">Alle Zusagen der {e(cfg["name"] + ("n" if cfg["name"].endswith("e") else ""))} →</a></article>')
    def verlauf_neu(REIHE=REIHE, YMAX=YMAX, rund=None, anmerkung=True):
        """Liniendiagramm Gesamtprogramm vom Wahlmonat bis zum Stand. Anmerkung am Monat mit den meisten wirksam gewordenen Zusagen
        (ab 10; nur die Zahl, aus den Daten gerechnet – Entscheidung 12.11.2026)."""
        n = len(months); x0, x1, y0, y1 = 50, 990, 290, 30
        XX = lambda k: x0 + (k * (x1 - x0) / (n - 1) if n > 1 else 0)
        YY = lambda v: y0 - v * (y0 - y1) / YMAX
        gitter = "".join(f'<line x1="{x0}" y1="{YY(v):.0f}" x2="{x1}" y2="{YY(v):.0f}" stroke="{"#BFC9CE" if v == 0 else "#EEF1F2"}"></line>'
                         f'<text x="{x0 - 8}" y="{YY(v) + 4:.0f}" font-size="13" fill="#5F6A72" text-anchor="end">{v} %</text>' for v in range(0, YMAX + 1, 10 if YMAX <= 50 else 20))
        tk = [0] + [k for k, m in enumerate(months) if m[5:] in ("01", "07") and 2 <= k <= n - 3] + ([n - 1] if n > 1 else [])
        achse = "".join(f'<text x="{XX(k):.0f}" y="314" font-size="13" fill="#5F6A72" text-anchor="{"start" if k == 0 else ("end" if k == n - 1 else "middle")}">{months[k][5:]}/{months[k][:4]}</text>' for k in tk)
        jem = collections.Counter(c[0][:7] for c in ERF)
        rund = rund or {q: stat[q]["rund"] for q in ORD}
        anm = ""
        if jem and anmerkung:
            mm, anz = max(jem.items(), key=lambda x: (x[1], x[0]))
            if anz >= 10 and mm in months:
                jep = collections.Counter(pk(c[1]) for c in ERF if c[0][:7] == mm)
                x = XX(months.index(mm)); links = x > (x0 + x1) / 2
                anm = (f'<line x1="{x:.0f}" y1="{y1}" x2="{x:.0f}" y2="{y0}" stroke="#BFC9CE" stroke-dasharray="3 4"></line>'
                       f'<text x="{x + (-8 if links else 8):.0f}" y="46" font-size="13" fill="#39424A" text-anchor="{"end" if links else "start"}">{MONL[int(mm[5:]) - 1]} {mm[:4]}: {anz} Zusagen wurden wirksam ({", ".join(f"{e(IDX[q]["name"])} {jep[q]}" for q in ORD if jep[q])})</text>')
        FARBE = ["#2F5D62", "#16191C", "#875C08", "#5F6A72"]
        linien = "".join(f'<polyline points="{" ".join(f"{XX(k):.1f},{YY(v):.1f}" for k, v in enumerate(REIHE[q]))}" fill="none" stroke="{FARBE[i % 4]}" stroke-width="3.5" stroke-linejoin="round"></polyline>'
                         f'<circle cx="{x1}" cy="{YY(REIHE[q][-1]):.1f}" r="5" fill="{FARBE[i % 4]}"></circle>' for i, q in enumerate(ORD))
        ly = []
        for i, q in sorted(enumerate(ORD), key=lambda x: -REIHE[x[1]][-1]):
            y = YY(REIHE[q][-1]) - 3
            if ly and y < ly[-1][0] + 40: y = ly[-1][0] + 40
            ly.append((y, i, q))
        marken = "".join(f'<text x="{x1 + 12}" y="{y:.0f}" font-size="15" fill="{FARBE[i % 4]}" font-weight="700">{e(IDX[q]["name"])}</text>'
                         f'<text x="{x1 + 12}" y="{y + 18:.0f}" font-size="14" fill="{FARBE[i % 4]}">{rund[q]} %</text>' for y, i, q in ly)
        aria = ", ".join(f"{IDX[q]['name']} von {pct(REIHE[q][0])} auf {pct(REIHE[q][-1])} Prozent" for q in ORD)
        return (f'<svg viewBox="0 0 1100 340" role="img" aria-label="Liniendiagramm, {mlabel(months[0])} bis {mlabel(MONTH)}: {e(aria)}">{gitter}{achse}{anm}{linien}{marken}</svg>')
    # Vorhaben für Vorhaben: je Partei alle Kapitel; Balkenlänge = Zahl der Zusagen (gemessen am größten Kapitel des Parlaments)
    VZ = {}
    for q in ORD:
        zl = []
        for it in (i for i in items if i["item_id"].startswith(q + "-")):
            c = collections.Counter(status(t, ST)[1] for t in tzs if t["item_id"] == it["item_id"])
            zl.append(dict(it=it, c=c, n=sum(c.values()), aktiv=it["status"] == "aktiv"))
        for r, z in enumerate(sorted(zl, key=lambda z: (not z["aktiv"], -(z["c"]["ok"] / z["n"] if z["n"] else 0), -z["c"]["ok"], z["it"]["item_id"]))): z["rang"] = r
        VZ[q] = zl
    VMAX = max((z["n"] for q in ORD for z in VZ[q]), default=1) or 1
    def vzeile(z):
        it, c, n = z["it"], z["c"], z["n"]
        if not z["aktiv"]:
            return (f'<div class="vrow aus" style="--o:{z["rang"]}"><span>{e(it["title_de"])}</span><span class="vb"></span><span class="vz">nicht gezählt</span><span></span></div>')
        seg = "".join(f'<span class="{cl or "of"}" style="width:{100 * k / VMAX:.2f}%"></span>' for cl, k in (("ok", c["ok"]), ("be", c["be"]), ("br", c["br"]), ("", c[""])) if k)
        return (f'<a class="vrow" style="--o:{z["rang"]}" href="vorhaben/{it["item_id"].lower()}.html"><span>{e(it["title_de"])}</span><span class="vb" aria-hidden="true">{seg}</span>'
                f'<span class="vz">{c["ok"]} von {n}</span><span class="vp" aria-hidden="true">›</span></a>')
    VORHABEN = (f'<section class="abs">'
                + "".join(f'<input type="radio" name="vp" id="vp-{i}" class="sr"{" checked" if i == 0 else ""}>' for i in range(len(ORD)))
                + '<input type="radio" name="vs" id="vs-p" class="sr" checked><input type="radio" name="vs" id="vs-g" class="sr">'
                + '<div class="vvk"><div><h2 class="h34">Vorhaben für Vorhaben</h2><span class="sub15">Jede Zeile ist ein Kapitel des Wahlprogramms · Balkenlänge = Zahl der Zusagen · Klick öffnet das Vorhaben</span></div>'
                + '<div class="vvw"><div class="seg" role="group" aria-label="Partei">' + "".join(f'<label for="vp-{i}">{e(IDX[q]["name"])}</label>' for i, q in enumerate(ORD)) + '</div>'
                + '<div class="seg" role="group" aria-label="Sortierung"><label for="vs-p">Reihenfolge im Programm</label><label for="vs-g">Nach Erfüllungsgrad</label></div></div></div>'
                + '<div class="vvbox">' + "".join(f'<div class="vvl vp-{i}">{"".join(vzeile(z) for z in VZ[q])}</div>' for i, q in enumerate(ORD)) + legende(False, "of2") + '</div></section>')
    bald_liste = ("".join(tlzeile(de(t["erfuellt_ab"]) if t["erfuellt_ab"] else "offen", t["tz_id"], t["text_de"],
                                  e(cfg["name"]) + ("" if t["erfuellt_ab"] else " · Verkündung ausstehend"), "", True) for t, cfg in bald[:6]))
    DEMNAECHST = (f'<div class="spalte"><h2 class="h28">Demnächst wirksam</h2><span class="sub">Beschlossen, gilt aber noch nicht – zählt erst ab dem Stichtag</span>'
                  + (f'<div class="tl be">{bald_liste}</div>' if bald_liste else '<p class="note">Derzeit keine.</p>')
                  + (f'<span class="sub">Alle beschlossenen: {bald_mehr}</span>' if bald_mehr else "") + '</div>')
    pfad = '<a href="_aktuell.html">Start</a><span>›</span>' + ('' if BUND_E else '<a href="laender.html">Länder</a><span>›</span>') + f'<span style="color:var(--ink)">{e(PARL["name"])}</span>'
    body = f"""<section class="band kopf{LKL}"><div class="bandin">
<nav class="pfad" aria-label="Pfad">{pfad}</nav>
<div class="pkopf"><div class="pk1"><span class="ebene{LKL}">{"BUND" if BUND_E else "LAND"}</span><span class="ptit">{flagge(PDIR, "gr")}<h1>{PTITEL}</h1></span><span class="pmeta">{PMETA}</span></div>{WPZ}</div>
@@TABS@@
</div></section>
<div class="wrap grau">
<section class="pcards">{"".join(parteikarte(q) for q in ORD)}</section>
<section class="abs"><h2 class="h34">Verlauf in der Wahlperiode</h2><span class="sub15">Anteil erfüllter Zusagen, Gesamtprogramm, jeweils Monatsende</span>
<p class="wisch">← Diagramm seitlich wischen</p><div class="cbox">{verlauf_neu()}</div></section>
{VORHABEN}
<section class="abs{"" if PGRUND else " ende"}"><div class="duo">{DEMNAECHST}{zuletzt("", 2, False, "h28", f'<a class="mehr" href="aenderungen.html">Alle Updates {IM} →</a>')}</div></section>
{PGRUND}{'<div style="height:64px"></div>' if PGRUND else ''}
</div>"""
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(page(f"{PARL['name']} · {PARL['wahlperiode']}. Wahlperiode", body, "", "index.html", frei=True))
    if THEMEN_DA:
        open(os.path.join(OUT, "themen.html"), "w", encoding="utf-8").write(page(f"Themen {PARL['name']}", THEMEN_HTML, "", "themen.html", pfad=[("Themen", None)]))

    # ---------- Aktuell (Startseite): Ebenen-Karten, Neu im Monat, Band Bund, Band Länder, So entsteht die Zahl
    BF = json.load(open(os.path.join(D, "befunde.json"), encoding="utf-8")) if os.path.exists(os.path.join(D, "befunde.json")) else []
    BF = [b_ for b_ in BF if b_.get("parlament", HP["parlament_id"]) == PDIR]  # nur Spotlights dieses Parlaments
    spot = max((b for b in BF if b["stand"] <= MONTH), key=lambda b: b["id"], default=None)
    ST_TEILE = startteile("" if HAUPT else PDIR + "/", "@@H@@")
    LORD = sorted(LAENDER, key=lambda r: (r["wahltag"], r["name"]))
    EX = {x["P"]["parlament_id"]: x for x in EXTERN}
    L_AKT = [EX[r["parlament_id"]] for r in LORD if r["parlament_id"] in EX]; L_VOR = [r for r in LORD if r["parlament_id"] not in EX]
    def laenderband(hl):
        """Band „Landtage“ für Startseite (hl=2) und Länderseite (hl=1): je veröffentlichtem Land ein Artikel wie beim Bund, übrige gestrichelt."""
        def artikel(x):
            r = x["P"]; t = x["teile"]
            return (f'<article class="lart"><div class="lkopf"><div class="pk1"><span class="ptit">{flagge(r["parlament_id"], "kl")}<h{hl + 1}>{e(r["name"])}</h{hl + 1}></span>'
                    f'<span class="pmeta">{x["pmeta"]}</span></div>{x["wpz"]}</div>{t["zeilen"]}{t["legende"]}{t["duo"].replace("@@H@@", str(hl + 2))}'
                    f'<div class="lfuss"><a class="knopf land" href="{r["parlament_id"]}/index.html">Alles zu {e(r["name"])} →</a><a class="mehr" style="margin-left:20px;align-self:center" href="{r["parlament_id"]}/mosaik.html">Alle Zusagen als Mosaik →</a>'
                    + (f'<a class="mehr" style="margin-left:20px;align-self:center" href="befunde/{x["spot"]["id"]}.html">Spotlight {e(x["spot"]["monat"])} →</a>' if x.get("spot") else "")
                    + '</div></article>')
        vor = (f'<div class="vorb"><h{hl + 1} class="vtit">In Vorbereitung</h{hl + 1}><div class="vgrid">'
               + "".join(f'<div class="vk"><b>{e(r["name"])}</b><span>{r["wahlperiode"]}. WP · Wahltag {de(r["wahltag"])}</span></div>' for r in L_VOR) + '</div></div>') if L_VOR else ""
        return (f'<section id="laender" class="band land"><div class="bandin"><div class="pkopf"><div class="pk1"><span class="ebene land">LÄNDER</span>'
                f'<span class="ptit">{_icon(I_LAND, 44, 1.5)}<h{hl}>Landtage</h{hl}></span></div>'
                f'<div class="lzahl"><span>{len(L_AKT)} von {len(LORD)} Landtagen aktiv</span><span class="lseg" aria-hidden="true">{"".join("<span class=an></span>" for _ in L_AKT)}{"".join("<span></span>" for _ in L_VOR)}</span></div></div>'
                f'{"".join(artikel(x) for x in L_AKT)}{vor}</div></section>')
    n_bund = len(NEU_MONAT); n_land = sum(x["neu"] for x in EXTERN); n_neu = n_bund + n_land
    neu_satz = ("<span>Keine Zusage wurde wirksam.</span>" if not n_neu else f'<span><strong>{n_neu} Zusage{"n" if n_neu != 1 else ""}</strong> wurde{"n" if n_neu != 1 else ""} wirksam:</span>'
                f'<span class="nz"><span class="marke">BUND</span>{n_bund}</span>' + (f'<span class="nz"><span class="marke land">LAND</span>{n_land}</span>' if L_AKT else ""))
    lkarte_txt = (f'{len(L_AKT)} von {len(LORD)} aktiv' + "".join(f' · {e(x["P"]["name"])}: ' + " · ".join(f'{e(x["IDX"][q]["name"])} {x["stat"][q]["rund"]} %' for q in x["ORD"]) for x in L_AKT))
    ECARDS = (f'<section class="ecards" aria-label="Ebene wählen"><a class="ecard" href="#bund"><span class="ek">{_icon(I_BUND)}<span class="ekt">BUND</span><span class="ef">{flagge(PDIR, "kl")}</span></span>'
              f'<span class="et">{PTITEL}</span><span class="ezahlen">{"".join(f"<span><b>{stat[q]["rund"]} %</b>{e(IDX[q]["name"])}</span>" for q in ORD)}</span><span class="es">{PARL["wahlperiode"]}. Wahlperiode · Stand {STD}</span><span class="ew">Zum Bund ↓</span></a>'
              + (f'<a class="ecard land" href="#laender"><span class="ek">{_icon(I_LAND)}<span class="ekt">LÄNDER</span><span class="ef">{"".join(flagge(x["P"]["parlament_id"], "kl") for x in L_AKT)}</span></span>'
                 f'<span class="et">Landtage</span><span class="ezahlen">{"".join(f"<span><b>{x["stat"][q]["rund"]} %</b>{e(x["IDX"][q]["name"])} · {e(x["P"]["name"])}</span>" for x in L_AKT for q in x["ORD"])}</span><span class="es">{len(L_AKT)} von {len(LORD)} Landtagen aktiv</span><span class="ew">Zu den Ländern ↓</span></a>' if LORD else "") + '</section>')
    SPIEL = DTHEMA = LIEF = ""
    lief_k = [c for c in allc if c[3] == "erfüllt"][:8]
    if lief_k:
        LIEF = ('<section class="liefs" aria-labelledby="lief-h"><h2 class="h34" id="lief-h">Zuletzt geliefert</h2><p class="sl">Die jüngsten Zusagen im Bund, die jetzt gelten. Seitlich wischen.</p>'
                '<div class="lief" tabindex="0" role="region" aria-label="Zuletzt erfüllte Zusagen">'
                + "".join(f'<a class="lk" href="{tzlink(tid)}"><span class="lkd">{de(d)} · {e(IDX[pk(tid)]["name"])}</span><span class="lkt">{e(gross(x))}</span>'
                          f'<span class="lkm">Zur Zusage →</span></a>' for d, tid, x, art, b in lief_k)
                + '</div><a class="mehr" href="aenderungen.html">Alle Updates im Bund →</a></section>')
    if HAUPT and THEMEN_DA:
        ITMT = {i["item_id"]: i["title_de"] for i in items}
        zl = []
        for t in tzs:
            if t["status_zuschnitt"] != "aktiv" or not t.get("pruefmassstab") or len(t["text_de"].split()) < 5: continue  # Kurztitel ergeben keinen Satz
            lab, cl = status(t, ST)
            zl.append(dict(p=IDX[pk(t["tz_id"])]["name"], v="Die " + IDX[pk(t["tz_id"])]["name"] + " verspricht:", k=ITMT.get(t["item_id"], ""), t=gross(t["text_de"]).rstrip(".") + ".", m=t["pruefmassstab"], a=sauber(t["rechtsakt"]) if t["rechtsakt"] else "",
                           s=cl or "of", l=lab, u=f"{PDIR}/{tzlink(t['tz_id'])}"))
        json.dump(zl, open(os.path.join(OUT, "assets/zusagen-start.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        open(os.path.join(OUT, "assets/start.js"), "w", encoding="utf-8").write(START_JS.strip() + "\n")
        SPIEL = ('<section class="spiel" id="spiel" hidden aria-labelledby="spiel-h"><h2 class="h34" id="spiel-h">Frag dich selbst</h2>'
                 '<p class="sl">Eine Zusage aus dem Wahlprogramm, vier Möglichkeiten. Wie ist der Stand? Danach siehst du Prüfmaßstab und Beleg.</p>'
                 '<div class="sbox" id="sbox"><button class="sbtn" type="button" id="sstart">Spiel starten</button></div></section>')
        tm = sorted(haupt, key=lambda m: CAPNAME[m])
        DTHEMA = ('<section class="dthema" id="dthema" hidden aria-labelledby="dthema-h"><h2 class="h34" id="dthema-h">Dein Thema im Bund</h2>'
                  '<p class="sl">Thema wählen und beide Parteien nebeneinander sehen.</p><div class="tchips" role="group" aria-label="Thema">'
                  + "".join(f'<button type="button" data-t="{m}" aria-pressed="false">{e(CAPNAME[m])}</button>' for m in tm) + '</div><div class="sbox">'
                  + "".join(f'<div class="tpanel" data-t="{m}" hidden>{tzeile(m).replace(f" id=" + chr(34) + "t" + str(m) + chr(34), "")}<a class="mehr" href="themen.html#t{m}">Alle Zusagen zu „{e(CAPNAME[m])}“ →</a></div>' for m in tm)
                  + '</div></section>')
    body = f"""<div class="wrap">
<section class="hero2"><h1>Versprochen. Gehalten?</h1>
<p>Wie viel haben die Parteien von ihrem Wahlprogramm umgesetzt? DeliverPolitics prüft jede Zusage gegen geltendes Recht – Zusage für Zusage, Monat für Monat.</p>
<a href="ueber.html#warum">Warum dieser Index? →</a>{'<a href="tour.html" style="margin-left:20px">Neu hier? In fünf Schritten →</a>' if HAUPT and THEMEN_DA else ""}</section>
{ECARDS}
<section class="neu"><span class="nl">Neu im {mon_name}</span>{neu_satz}<a class="mehr" href="{f'befunde/{spot["id"]}.html' if spot else 'befunde.html'}">Zum Spotlight →</a></section>
{LIEF}
{SPIEL}
{DTHEMA}
</div>
<section id="bund" class="band"><div class="bandin">
<div class="pkopf"><div class="pk1"><span class="ebene">BUND</span><span class="ptit">{flagge(PDIR)}<h2>{PTITEL}</h2></span><span class="pmeta">{PMETA}</span></div>{WPZ}</div>
<div class="pbox">{ST_TEILE["zeilen"]}{ST_TEILE["legende"]}</div>
{ST_TEILE["duo"].replace("@@H@@", "3")}
<div class="lfuss" style="padding:0"><a class="knopf" href="index.html">Alles {ZU} →</a><a class="mehr" style="margin-left:20px;align-self:center" href="mosaik.html">Alle Zusagen als Mosaik →</a><a class="mehr" style="margin-left:20px;align-self:center" href="suche.html">Zusagen suchen →</a><a class="mehr" style="margin-left:20px;align-self:center" href="teilen.html">Zahlen zum Teilen →</a></div>
</div></section>
{'<div style="height:56px"></div>' + laenderband(2) if LORD else ''}
<div class="wrap"><section class="soz"><h2 class="h34">So entsteht die Zahl</h2><span>Dieselben Regeln in Bund und Ländern.</span>
<div class="sgrid"><div class="sk">{_icon(I_ZERLEGEN, 40)}<b>1 · Zerlegen</b><span>Das Wahlprogramm wird in überprüfbare Zusagen zerlegt.</span></div>
<div class="sk">{_icon(I_PRUEFEN, 40)}<b>2 · Prüfen</b><span>Für jede Zusage steht vorab fest, wann sie erfüllt ist. Maßgeblich ist geltendes Recht.</span></div>
<div class="sk">{_icon(I_ZAEHLEN, 40)}<b>3 · Zählen</b><span>Der Index ist der Anteil erfüllter Zusagen. Jede zählt gleich.</span></div></div>
<a class="mehr" href="methodik.html">So messen wir →</a></section></div>"""
    open(os.path.join(OUT, "_aktuell.html"), "w", encoding="utf-8").write(page("DeliverPolitics – Versprochen. Gehalten?", body, "", "_aktuell.html", frei=True, skript=bool(HAUPT and THEMEN_DA)))

    if HAUPT and THEMEN_DA:
        tm2 = sorted(haupt, key=lambda m: CAPNAME[m])
        # Feste Auswahl für die Tour: leicht verständliche Zusagen mit klarem Beleg, je Partei zwei erfüllte und eine offene (nach Text gewählt, Status kommt aus den Daten)
        TOUR_T = ["Umsatzsteuer auf Speisen in der Gastronomie 7 %.", "Aktivrente: bis 2.000 €/Monat steuerfrei.", "Einkommensgrenze für den Spitzensteuersatz deutlich erhöhen.",
                  "Bundestariftreuegesetz: Bundesaufträge nur an tarifzahlende Unternehmen.", "Deutschlandticket gemeinsam mit den Ländern auskömmlich finanzieren.", "Rentenniveau dauerhaft mindestens 48 %."]
        TOUR_U = [z["u"] for z in zl if z["t"] in TOUR_T]
        if len(TOUR_U) != len(TOUR_T): print("Hinweis: Tour-Auswahl unvollständig:", len(TOUR_U), "von", len(TOUR_T))
        tzahlen = "".join(f'<div><b>{stat[q]["rund"]} %</b><span>{e(IDX[q]["name"])}: {stat[q]["k"]} von {stat[q]["n"]} Zusagen erfüllt</span></div>' for q in ORD)
        tbody = f"""<section class="khead" style="grid-template-columns:1fr"><div class="kh1"><h1 class="h48">Neu hier? In fünf Schritten</h1>
<p class="lead" style="margin:0">Eine Zusage, die Prüfung, das Ergebnis, dein Thema. Dauert etwa zwei Minuten. Wer es eilig hat, springt direkt zu den <a href="index.html">Zahlen im Bund</a>.</p></div></section>
<div class="tour" id="tour" data-json="assets/zusagen-start.json" data-auswahl="{e(json.dumps(TOUR_U, ensure_ascii=False))}">
<div class="tprog" aria-hidden="true"></div>
<section class="ts" aria-labelledby="t1h"><div class="tk">Schritt 1 von 5 · Eine Zusage</div><h2 class="h26" id="t1h" tabindex="-1">Aus dem Wahlprogramm</h2>
<p>Wahlprogramme bestehen aus Hunderten solcher Sätze. DeliverPolitics zerlegt sie in einzelne, prüfbare Zusagen. Was meinst du: Ist diese schon umgesetzt?</p>
<div class="sbox" id="t-bsp" aria-live="polite"><noscript>Für das Beispiel wird JavaScript gebraucht. Alle Zusagen stehen auch als Listen bei den <a href="index.html">Parteien</a>.</noscript></div></section>
<section class="ts" aria-labelledby="t2h"><div class="tk">Schritt 2 von 5 · Die Prüfung</div><h2 class="h26" id="t2h" tabindex="-1">Vorab festgelegt, wann eine Zusage gilt</h2>
<div class="sbox" id="t-pruef">Zu jeder Zusage steht vorab fest, wann sie als erfüllt gilt (Prüfmaßstab), und welcher Rechtsakt das belegt.</div>
<p>Maßgeblich ist geltendes Recht. Warum eine Zusage nicht gelingt, ändert den Wert nicht: Gemessen wird Verlässlichkeit, nicht Schuld. Beide Parteien werden nach denselben Regeln geprüft.</p></section>
<section class="ts" aria-labelledby="t3h"><div class="tk">Schritt 3 von 5 · Das Ergebnis</div><h2 class="h26" id="t3h" tabindex="-1">Alle Zusagen zusammen</h2>
<div class="tzahl">{tzahlen}</div><p class="note">Anteil erfüllter Zusagen im {e(PTITEL)}, Stand {STD}. Jede Zusage zählt gleich. <a href="methodik.html">So messen wir →</a></p></section>
<section class="ts" aria-labelledby="t4h"><div class="tk">Schritt 4 von 5 · Dein Thema</div><h2 class="h26" id="t4h" tabindex="-1">Was interessiert dich?</h2>
<div class="dthema tdt"><div class="tchips" role="group" aria-label="Thema">{"".join(f'<button type="button" data-t="{m}" aria-pressed="false">{e(CAPNAME[m])}</button>' for m in tm2)}</div><div class="sbox">
{"".join(f'<div class="tpanel" data-t="{m}">' + tzeile(m).replace(" id=" + chr(34) + "t" + str(m) + chr(34), "") + f'<a class="mehr" href="themen.html#t{m}">Alle Zusagen zu „{e(CAPNAME[m])}“ →</a></div>' for m in tm2)}</div></div></section>
<section class="ts" aria-labelledby="t5h"><div class="tk">Schritt 5 von 5 · Weiter</div><h2 class="h26" id="t5h" tabindex="-1">Jetzt selbst stöbern</h2>
<div class="tlinks"><a href="index.html">Zum {e(PTITEL)} →</a><a href="mosaik.html">Alle Zusagen als Mosaik →</a><a href="methodik.html">Die Methode im Detail →</a>{'<a href="laender.html">Die Länder →</a>' if LORD else ''}</div>
<p class="note">Nächster Stand: Ende des Monats.</p></section>
<div class="tnav"></div></div>"""
        open(os.path.join(OUT, "tour.html"), "w", encoding="utf-8").write(page("Neu hier? In fünf Schritten", tbody, "", "tour.html", skript="tour.js"))
        open(os.path.join(OUT, "assets/tour.js"), "w", encoding="utf-8").write(TOUR_JS.strip() + "\n")

    if HAUPT:
        PARS = [dict(id=PDIR, ebene=("Bundestag" if BUND_E else "Landtag " + PARL["name"]), wp=PARL["wahlperiode"], IDX=IDX, ORD=ORD, stat=stat, std=STD, month=MONTH)]
        PARS += [dict(id=x["P"]["parlament_id"], ebene="Landtag " + x["P"]["name"], wp=x["P"]["wahlperiode"], IDX=x["IDX"], ORD=x["ORD"], stat=x["stat"], std=x["std"], month=x["month"]) for x in L_AKT]
        BASIS = "https://deliverpolitics.org/"
        tchips = "".join(f'<button type="button" data-p="{e(q["id"])}" aria-pressed="false">{e(q["ebene"])}</button>' for q in PARS)
        tgrup = ""
        GEN = {"Grüne": "Grünen", "Linke": "Linken"}  # Genitiv für „der …“ im Zitat
        def tkarte(q, liste, titel_html, zit, datei):
            teile = "".join(f'<div class="kteil"><h2>{e(nm)}</h2><div class="kkz">{sk["rund"]} %</div><div class="kkb" aria-hidden="true"><i style="width:{sk["k"] / sk["n"] * 100:.1f}%"></i></div><p class="kkn">{sk["k"]} von {sk["n"]} Zusagen erfüllt</p></div>' for nm, sk in liste)
            daten = json.dumps([dict(partei=nm, pct=sk["rund"], k=sk["k"], n=sk["n"]) for nm, sk in liste], ensure_ascii=False)
            url = f'{BASIS}{q["id"]}/'
            return (f'<article class="kkarte{" beide" if len(liste) > 1 else ""}" data-datei="{e(datei)}" data-ebene="{e(q["ebene"])} · {q["wp"]}. Wahlperiode" data-stand="{q["std"]}" data-parteien="{e(daten)}" data-url="{e(url)}">'
                    f'<span class="kkl">{e(q["ebene"])} · {q["wp"]}. Wahlperiode · Stand {q["std"]}</span><div class="kteile">{teile}</div>'
                    f'<p class="kkq">Quelle: DeliverPolitics. Gezählt wird der Anteil der Zusagen, die nach geltendem Recht erfüllt sind.</p><p class="kzitat">{e(zit)}</p><div class="ktools"></div></article>')
        for q in PARS:
            url = f'{BASIS}{q["id"]}/'
            fuss = f'Quelle: DeliverPolitics, {url}. Gezählt wird der Anteil der Zusagen, die nach geltendem Recht erfüllt sind, jede Zusage zählt gleich. Methode: {BASIS}so-messen-wir.html'
            lst = [(q["IDX"][k_]["name"], q["stat"][k_]) for k_ in q["ORD"]]
            slug = lambda t: re.sub("[^a-z0-9]+", "-", t.lower()).strip("-")
            kopf = f'{q["ebene"]}, {q["wp"]}. Wahlperiode'
            zit2 = f'Stand {q["std"]} ({kopf}): ' + "; ".join(f'{nm} {sk["k"]} von {sk["n"]} Zusagen erfüllt ({sk["rund"]} %)' for nm, sk in lst) + f'. {fuss}'
            karten = tkarte(q, lst, "", zit2, f'deliverpolitics-{q["id"]}-beide-{q["month"]}.png')
            for nm, sk in lst:
                zit = f'Stand {q["std"]}: {sk["k"]} von {sk["n"]} Zusagen aus dem Wahlprogramm der {GEN.get(nm, nm)} sind erfüllt ({sk["rund"]} %, {kopf}). {fuss}'
                karten += tkarte(q, [(nm, sk)], "", zit, f'deliverpolitics-{q["id"]}-{slug(nm)}-{q["month"]}.png')
            tgrup += f'<div class="tpar" data-p="{e(q["id"])}"><div class="kgrid">{karten}</div></div>'
        kbody = f"""<section class="khead" style="grid-template-columns:1fr"><div class="kh1"><h1 class="h48">Zahlen zum Teilen</h1>
<p class="lead" style="margin:0">Fertige Karten zum Weitergeben, mit beiden Parteien nebeneinander oder einzeln. Auf jeder stehen Stichtag, Quelle und Zahl der Zusagen. Den Text kannst du kopieren, die Karte als Bild speichern.</p></div></section>
<div class="tkarten" id="teilen"><div class="tchips" role="group" aria-label="Parlament">{tchips}</div>{tgrup}
<p id="t-status" class="sr" role="status" aria-live="polite"></p>
<p class="note" style="margin-top:16px">Die Zahl ist der Anteil der Zusagen, die nach geltendem Recht erfüllt sind. Sie ändert sich mit dem Monatsupdate; das Datum steht deshalb immer auf der Karte. <a href="methodik.html">So messen wir →</a></p></div>"""
        open(os.path.join(OUT, "teilen.html"), "w", encoding="utf-8").write(page("Zahlen zum Teilen", kbody, "", "teilen.html", skript="teilen.js"))
        open(os.path.join(OUT, "assets/teilen.js"), "w", encoding="utf-8").write(TEILEN_JS.strip() + "\n")

    if HAUPT:
        QU = [dict(id=q["id"], name=q["ebene"], json=f'{q["id"]}/mosaik.json') for q in PARS]
        sbody = f"""<section class="khead" style="grid-template-columns:1fr"><div class="kh1"><h1 class="h48">Zusagen suchen</h1>
<p class="lead" style="margin:0">Suche in allen Zusagen der Wahlprogramme, im Bund und in Baden-Württemberg. Du kannst nach Partei und Stand filtern.</p></div></section>
<div class="suche" id="suche" data-quellen="{e(json.dumps(QU, ensure_ascii=False))}">
<p class="mlade" role="status">Die Zusagen werden geladen …</p>
<noscript><p class="note2">Die Suche braucht JavaScript. Alle Zusagen stehen auch als Listen bei den Parteien und Themen: <a href="{PDIR}/index.html">Bund</a>.</p></noscript>
<div class="sbedien" hidden>
<form id="s-form" role="search"><label for="s-q" class="sr">Suche in allen Zusagen</label><input type="search" id="s-q" placeholder="z. B. Rente, Bürgergeld, Bundeswehr" autocomplete="off"></form>
<div class="sgrp"><span id="s-l1">Parlament</span><div class="tchips" id="s-par" role="group" aria-labelledby="s-l1"></div></div>
<div class="sgrp"><span id="s-l2">Partei</span><div class="tchips" id="s-partei" role="group" aria-labelledby="s-l2"></div></div>
<div class="sgrp"><span id="s-l3">Stand</span><div class="tchips" id="s-status" role="group" aria-labelledby="s-l3"></div></div>
<p id="s-count" role="status" aria-live="polite"></p>
<ol id="s-liste"></ol>
<p><button type="button" class="sbtn" id="s-mehr" hidden>Weitere anzeigen</button></p>
</div></div>"""
        open(os.path.join(OUT, "suche.html"), "w", encoding="utf-8").write(page("Zusagen suchen", sbody, "", "suche.html", skript="suche.js"))
        open(os.path.join(OUT, "assets/suche.js"), "w", encoding="utf-8").write(SUCHE_JS.strip() + "\n")

    # ---------- Länder (Übersicht): dasselbe Band wie auf der Startseite; Länder „in Vorbereitung“ ohne Werte
    LHINWEIS = ("„In Vorbereitung“ heißt: Die Wahlprogramme der Parteien, die die Landesregierung bilden, werden in überprüfbare Zusagen zerlegt und gegen geltendes Recht geprüft. "
                "Gemessen werden nur die Regierungsparteien, nach denselben Regeln wie im Bund (E37). Die Werte erscheinen, sobald die Regierung gebildet und die Prüfung abgeschlossen ist.")
    body = f"""{laenderband(1)}
<div class="wrap"><section class="abs ende" style="max-width:76ch"><p class="lead" style="margin:0">Was die Regierungsparteien in den Ländern versprochen haben – und was sie davon umsetzen. Aufgenommen werden die Länder, die 2026 gewählt haben.</p>
<p class="note" style="margin:0">{LHINWEIS} <a href="methodik.html#e37">Regel E37 →</a></p></section></div>"""
    open(os.path.join(OUT, "laender.html"), "w", encoding="utf-8").write(page("Länder", body, "", "laender.html", frei=True))


    # ---------- Seite Kernversprechen (beide Parteien, nach Kernwert geordnet)
    ORDK = sorted(IDX, key=lambda q: (-KS[q]["kpi"], IDX[q]["name"]))
    NICHT = list(csv.DictReader(open(os.path.join(D, "kernversprechen_nicht_gezaehlt.csv"), encoding="utf-8")))
    GRUPPEN = [("ok", "erfuellt", "Erfüllt"), ("be", "beschlossen", "Beschlossen, gilt noch nicht"), ("br", "gebrochen", "Gebrochen oder Frist verfehlt"), ("", "offen", "Offen")]
    def kvzeile(k):
        t = TZM[k["tz_id"]]; tid = k["tz_id"]
        return (f'<a class="z {k["cl"] or "of"}" href="{tzlink(tid)}"><span class="zn">{e(tid.rsplit("-", 1)[0] + " " + tid.rsplit("-", 1)[1])}</span>'
                f'<span class="zt">{e(gross(k["satz"]))} <span class="zq">({e(k["seite"])})</span>{"<span class=mks><span class=mk>BESTAND</span></span>" if t["typ_zusage"] == "Bestand" else ""}'
                f'<span class="zu2">Zusage: {e(gross(t["text_de"]))}</span></span><span class="zs"><i></i>{e(gross(k["st"]))}</span></a>')
    def kvkarte(q):
        cfg, k = IDX[q], KS[q]; c = k["c"]
        kach = "".join(f'<a href="#{cfg["slug"]}-{ank}"><span class="kl"><i class="{cl or "of"}"></i>{lab}</span><span class="kn">{c[cl]}</span></a>' if c[cl] else
                       f'<div><span class="kl"><i class="{cl or "of"}"></i>{lab}</span><span class="kn">0</span></div>'
                       for cl, ank, lab in (("ok", "erfuellt", "erfüllt"), ("be", "beschlossen", "beschlossen"), ("br", "gebrochen", "gebrochen"), ("", "offen", "offen")))
        return (f'<article class="pcard"><div class="pc1"><h2>{e(cfg["name"])}</h2><span>Gesamtprogramm: <a href="{cfg["slug"]}.html">{stat[q]["rund"]} %</a></span></div>'
                f'<div class="pc2"><span class="pz">{k["rund"]} %</span><span class="pv">{k["k"]} von {k["n"]} Kernversprechen erfüllt<br>Stand {STD}</span></div>'
                f'{stk(c, k["n"], "h20", ktl(q)) if k["n"] else ""}<div class="kach">{kach}</div><a class="mehr" href="#{cfg["slug"]}">Alle Kernversprechen {e(PGEN[q])} ↓</a></article>')
    def kvabschnitt(q):
        cfg, k = IDX[q], KS[q]
        grp = "".join(f'<h3 class="kvh" id="{cfg["slug"]}-{ank}">{ti} ({sum(1 for r in k["rows"] if r["cl"] == cl)})</h3><div class="klist">{"".join(kvzeile(r) for r in k["rows"] if r["cl"] == cl)}</div>'
                      for cl, ank, ti in GRUPPEN if any(r["cl"] == cl for r in k["rows"]))
        nicht = [x for x in NICHT if x["index_id"] == k["id"]]
        nh = "".join(f'<div class="ch" style="grid-template-columns:minmax(0,1fr) minmax(0,1fr)"><span>{e(x["satz"])}</span><span style="color:var(--mut)">{e(x["grund"].replace("Teilzusage", "Zusage"))}</span></div>' for x in nicht)
        quelle = {"DE-BT21-CDUCSU": "Kurzfassung des Programms", "DE-BT21-SPD": "Einleitung „Worauf es jetzt ankommt“ (S. 5) und „Unser Versprechen“ (S. 66)",
                  "DE-RP19-CDU": "Kurzprogramm (S. 6 bis 11)", "DE-RP19-SPD": "Einleitung (S. 5 bis 8) und Zukunftsversprechen (S. 10 bis 12)"}.get(cfg["index_id"], "zusammenfassende Abschnitte des Programms")
        return f"""<section class="abs" id="{cfg['slug']}"><div class="spalte" style="gap:6px"><h2 class="h34">{e(cfg['name'])}: {k['k']} von {k['n']} Kernversprechen erfüllt</h2>
<span class="sub15">Grundlage: {quelle} ({proglink(cfg)}). Klick auf ein Kernversprechen öffnet Prüfmaßstab und Beleg der Zusage.</span></div>
{grp}
<details class="auf"><summary><span class="pm" aria-hidden="true"></span>{len(nicht)} Sätze der Verdichtung, die nicht als Kernversprechen zählen, mit Grund</summary><div style="border-top:1px solid var(--line2)">{nh}</div></details></section>"""
    KREIHE = {q: [float(khk(KS[q]["id"], m)["actual_exact"]) for m in months] for q in IDX}
    KYMAX = max(20, 10 * int(-(-(max(max(r) for r in KREIHE.values()) + 1) // 10)))
    body = f"""<section class="khead" style="grid-template-columns:1fr"><div class="kh1"><h1 class="h48">Kernversprechen</h1>
<p class="lead18">Was jede Partei selbst als Kern ihres Programms herausgestellt hat, und was daraus geworden ist.</p></div></section>
<section class="pcards" style="padding-top:24px">{"".join(kvkarte(q) for q in ORDK)}</section>
<section class="abs"><h2 class="h34">Verlauf in der Wahlperiode</h2><span class="sub15">Anteil erfüllter Kernversprechen, jeweils Monatsende</span>
<p class="wisch">← Diagramm seitlich wischen</p><div class="cbox">{verlauf_neu(KREIHE, KYMAX, {q: KS[q]["rund"] for q in IDX}, False)}</div></section>
<section class="abs"><h2 class="h34">So werden die Kernversprechen bestimmt</h2>
<div class="zit"><ul class="regeln">
<li><b>Die Partei wählt aus.</b> Grundlage sind die Abschnitte, mit denen sie ihr Programm selbst zusammenfasst: bei der CDU/CSU die Kurzfassung, bei der SPD, die keine Kurzfassung hat, die Einleitung (S. 5) und „Unser Versprechen“ (S. 66).</li>
<li><b>Nur genannte Maßnahmen zählen.</b> Ein Satz zählt, wenn er selbst eine prüfbare Maßnahme nennt. Ziele ohne Maßnahme wie „günstige Energiepreise“ oder „stabile Rente“ zählen nicht als Kernversprechen; die zugehörigen Maßnahmen zählen im Gesamtprogramm.</li>
<li><b>Ein Satz, mehrere Versprechen.</b> Nennt ein Satz mehrere Maßnahmen, zählt jede einzeln. Deshalb gibt es mehr Kernversprechen als Sätze.</li>
<li><b>Teil des Gesamtprogramms.</b> Jedes Kernversprechen ist eine Zusage des Gesamtprogramms, mit demselben Prüfmaßstab, Beleg und Status. Hauptzahl bleibt das Gesamtprogramm.</li>
<li><b>Kleine Zahlen.</b> Bei wenigen Kernversprechen verändert schon eines den Wert deutlich.</li></ul>
<p class="note2">Regel und Begründung: <a href="methodik.html#e36">E36</a>. Liste als CSV: <a href="daten.html">Daten</a>.</p></div></section>
{"".join(kvabschnitt(q) for q in ORDK)}"""
    open(os.path.join(OUT, "kernversprechen.html"), "w", encoding="utf-8").write(page(f"Kernversprechen {PARL['name']}", body, "", "kernversprechen.html", pfad=[("Kernversprechen", None)]))

    # ---------- Mosaik: alle Zusagen als Quadrate, mit Zeitreise (Stand je Monat aus den Daten berechnet, nicht aus Schätzungen)
    MZ = [t for t in tzs if t["status_zuschnitt"] == "aktiv"]
    pcm = os.path.join(D, "themen_cap.csv")
    MCAP = {r["tz_id"]: int(r["cap_major"]) for r in csv.DictReader(open(pcm, encoding="utf-8"))} if os.path.exists(pcm) else {}
    MTHEMEN = sorted({CAPNAME[MCAP[t["tz_id"]]] for t in MZ if t["tz_id"] in MCAP and MCAP[t["tz_id"]] in CAPNAME}) if THEMEN_DA else []
    MKAP = []; MITEM = {i["item_id"]: i["title_de"] for i in items}
    mon_ende = lambda m: f"{m}-{calendar.monthrange(int(m[:4]), int(m[5:]))[1]:02d}"
    def mchar(t, m):
        if m == MONTH: cl = status(t, ST)[1]
        else:
            cl = status(t, mon_ende(m))[1]
            if cl == "be": cl = ""   # „beschlossen“ ist nur für den aktuellen Stand erfasst
        return {"ok": "e", "be": "b", "br": "g", "": "o"}[cl]
    mz = []
    for t in MZ:
        ti = MITEM.get(t["item_id"], "")
        if ti not in MKAP: MKAP.append(ti)
        th = MTHEMEN.index(CAPNAME[MCAP[t["tz_id"]]]) if t["tz_id"] in MCAP and MCAP[t["tz_id"]] in CAPNAME and MTHEMEN else -1
        mz.append(dict(p=ORD.index(pk(t["tz_id"])), t=th, c=MKAP.index(ti), x=gross(t["text_de"]), h="".join(mchar(t, m) for m in months), m=t["pruefmassstab"],
                       a=sauber(t["rechtsakt"]) if t["rechtsakt"] else "", u=tzlink(t["tz_id"])))
    os.makedirs(os.path.join(OUT, PDIR), exist_ok=True)
    json.dump(dict(monate=months, parteien=[IDX[q]["name"] for q in ORD], themen=MTHEMEN, kapitel=MKAP, z=mz),
              open(os.path.join(OUT, PDIR, "mosaik.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(OUT, "assets/mosaik.js"), "w", encoding="utf-8").write(MOSAIK_JS.strip() + "\n")
    body = f"""<section class="khead" style="grid-template-columns:1fr"><div class="kh1"><h1 class="h48">Alle Zusagen im Überblick</h1>
<p class="lead" style="margin:0">Jedes Quadrat ist eine Zusage aus den Wahlprogrammen. Antippen zeigt Prüfmaßstab und Beleg. Der Regler zeigt, wie sich die Wahlperiode seit dem Wahltag entwickelt hat.</p></div></section>
<section id="mosaik" class="mosaik" data-json="mosaik.json" aria-label="Alle Zusagen {e(PARL["name"])} als Mosaik">
<p class="mlade" role="status">Die Zusagen werden geladen …</p>
<noscript><p class="note2">Das Mosaik braucht JavaScript. Alle Zusagen stehen auch als Listen bei den Parteien: {" · ".join(f'<a href="{IDX[q]["slug"]}.html">{e(IDX[q]["name"])}</a>' for q in ORD)}.</p></noscript>
<div class="mbedien" hidden>
<div class="mzeile"><span class="mlab" id="m-partei-l">Partei</span><div class="mchips" id="m-partei" role="group" aria-labelledby="m-partei-l"></div></div>
<div class="mzeile"><span class="mlab" id="m-ordnung-l">Ordnen</span><div class="mchips" id="m-ordnung" role="group" aria-labelledby="m-ordnung-l"></div></div>
<div class="mzeit"><button type="button" class="sbtn" id="m-play" aria-pressed="false">Zeitreise abspielen</button><label class="mlab" for="m-range">Stand: <strong id="m-monat"></strong></label></div>
<input type="range" id="m-range" min="0" max="0" value="0" step="1" aria-label="Monat der Wahlperiode">
<p class="mcount" id="m-count"></p>
<p class="mhinweis" id="m-hinweis" hidden>Für frühere Monate unterscheidet die Zeitreise erfüllt, gebrochen und noch nicht erfüllt. „Beschlossen“ ist nur für den aktuellen Stand erfasst.</p>
<p class="sr" id="m-sr" role="status" aria-live="polite"></p>
<p class="mtipp">Mit der Tabulatortaste kommst du ins Mosaik, mit den Pfeiltasten zwischen den Zusagen, mit Eingabe öffnest du die Zusage.</p>
<div class="mleg"><span><i class="mq e"><b aria-hidden="true">✓</b></i>erfüllt</span><span><i class="mq b"><b aria-hidden="true">◐</b></i>beschlossen, gilt noch nicht</span><span><i class="mq g"><b aria-hidden="true">✕</b></i>gebrochen oder Frist verfehlt</span><span><i class="mq o"></i>offen</span></div>
<div id="m-feld" class="mfeld" role="group" aria-label="Zusagen"></div>
<div id="m-detail" class="mdetail" role="region" aria-label="Ausgewählte Zusage" aria-live="polite" hidden></div>
</div></section>
<p class="note2">Die Monate stammen aus den Daten: Erfüllt ab dem Tag der Geltung (Regel E4), gebrochen ab dem Tag der Änderung oder nach verfehlter Frist. Regeln: <a href="methodik.html">So messen wir</a>. Alle Zusagen als CSV: <a href="daten.html">Daten</a>.</p>"""
    open(os.path.join(OUT, "mosaik.html"), "w", encoding="utf-8").write(page(f"Mosaik {PARL['name']}", body, "", "mosaik.html", pfad=[("Mosaik", None)], skript="mosaik.js"))

    # ---------- Gesamtprogramm: Der Reiter ist entfallen (Entscheidung 15.11.2026, je Partei ein Reiter); die Adresse bleibt als kurze Seite mit Verweis.
    body = f"""<section class="khead" style="grid-template-columns:1fr"><div class="kh1"><h1 class="h48">Gesamtprogramm</h1>
<p class="lead18">Das Gesamtprogramm jeder Partei hat jetzt eine eigene Seite mit allen Kapiteln und Zusagen. Den Vergleich der Parteien und den Verlauf zeigt die <a href="index.html">Übersicht</a>.</p>
<div class="chips">{"".join(f'<a class="knopf" href="{IDX[q]["slug"]}.html">{e(IDX[q]["name"])}: {stat[q]["k"]} von {stat[q]["n"]} Zusagen erfüllt →</a>' for q in ORD)}</div></div></section>"""
    open(os.path.join(OUT, "gesamtprogramm.html"), "w", encoding="utf-8").write(page(f"Gesamtprogramm {PARL['name']}", body, "", "gesamtprogramm.html", tab="index.html", pfad=[("Gesamtprogramm", None)]))

    # ---------- Methodik (Entscheidungsprotokoll)
    import markdown
    md = open(os.path.join(BASE, "tools", "entscheidungen.md"), encoding="utf-8").read()
    md = re.sub(r"^# .*\n", "", md, count=1)
    htm = markdown.markdown(md, extensions=["tables"])
    # Übersichtstabelle: Nummern verlinken
    htm = re.sub(r"<td>(E\d+)</td>", lambda m: f'<td><a href="#{m.group(1).lower()}">{m.group(1)}</a></td>', htm)
    # Teil B: jede Entscheidung einklappbar
    kopf, _, teil_b = htm.partition("<h2>Teil B")
    if teil_b:
        teil_b = "<h2>Teil B" + teil_b
        stuecke = re.split(r"(?=<h2>E\d+)", teil_b)
        neu = [stuecke[0]]
        for st in stuecke[1:]:
            m = re.match(r"<h2>(E\d+)(.*?)</h2>(.*)", st, re.S)
            neu.append(f'<details class="dec" id="{m.group(1).lower()}"><summary><span class="id">{m.group(1)}</span>{m.group(2)}</summary><div class="decbody">{m.group(3)}</div></details>')
        htm = kopf + "".join(neu)
    PG_EXT = "".join(f"<li style='margin-bottom:6px'>{e(x['IDX'][q]['name'])} ({e(x['P']['name'])}): {proglink(x['IDX'][q])}. {e(x['IDX'][q]['basis'])}</li>" for x in EXTERN for q in x["ORD"])
    BE_EXT = "".join(f"<li>{e(x['IDX'][q]['name'])} ({e(x['P']['name'])}): {x['stat'][q]['c']['B']} von {x['stat'][q]['n']} Zusagen sind Bestandszusagen ({round(100 * x['stat'][q]['c']['B'] / x['stat'][q]['n'])} %), Startwert {pct(x['stat'][q]['start'])} % ({MONL[int(x['start'][5:]) - 1]} {x['start'][:4]})</li>" for x in EXTERN for q in x["ORD"])
    # Was als Teilzusage zählt (#teilzusage): allgemeine Sätze, dann je Land Beispiel und Zahlen
    W_LAND = "".join(f"<p style=\"font-size:15px;color:var(--ink2);margin:8px 0 0\"><b>{e(x['P']['name'])}:</b> {e(W_BEISPIEL[x['P']['parlament_id']])} {e(W_ZAHLEN[x['P']['parlament_id']])}</p>"
                     for x in EXTERN if x["P"]["parlament_id"] in W_BEISPIEL)
    TEILZUSAGE = (f'<div class="plain" id="teilzusage" style="margin-top:16px"><div class="label">Was als Zusage zählt</div>'
                  f'<p style="font-size:15px;color:var(--ink2);margin:8px 0 0">{e(W_SATZ1)}</p>{W_LAND}'
                  f'<p style="font-size:15px;color:var(--ink2);margin:8px 0 0">{e(W_SATZ3)}</p></div>')
    KORR_B = KORR.replace('<section id="korrekturen" class="plain" style="margin-top:48px;max-width:76ch"><h2 class="serif" style="font-size:24px;margin-bottom:8px">Korrekturen</h2>',
                          '<section id="korrekturen" class="blatt"><h2 class="bt">Korrekturen</h2><div style="max-width:76ch">').replace("</section>", "</div></section>", 1)
    STATUS = ('<div class="kach" style="margin-top:6px">'
              '<a href="#e14"><span class="kl"><i class="ok"></i>erfüllt</span><span style="font-size:14px;color:var(--ink2)">Die Vorschrift gilt</span></a>'
              '<a href="#e14"><span class="kl"><i class="be"></i>beschlossen</span><span style="font-size:14px;color:var(--ink2)">Beschlossen, gilt aber noch nicht</span></a>'
              '<a href="#e23"><span class="kl"><i class="br"></i>gebrochen</span><span style="font-size:14px;color:var(--ink2)">Zustand geändert oder Frist verfehlt</span></a>'
              '<a href="#e32"><span class="kl"><i class="of"></i>offen</span><span style="font-size:14px;color:var(--ink2)">Kein Beleg einer beschlossenen Maßnahme</span></a></div>')
    SMW_KOPF = seitenkopf("METHODIK", "So messen wir", f"Gleiche Regeln für Bund und Länder · Regelwerk E1–E41 · Stand {STD}",
                          [("kurz", "Kurzfassung"), ("teilzusage", "Was zählt"), ("programmgrundlage", "Programmgrundlage"), ("bestand", "Bestandszusagen"), ("regelwerk", "Regelwerk"), ("korrekturen", "Korrekturen")])
    body = f"""{SMW_KOPF}
<div class="wrap grau seite">
<section id="kurz" class="blatt"><h2 class="bt">Kurzfassung</h2><p class="lead" style="margin:0;max-width:76ch">So entstehen die Indizes: oben die Kurzfassung, darunter das vollständige Regelwerk mit Begründungen.</p>
<div class="schritte"><div><b>1 · Zerlegen</b><span>Das Wahlprogramm wird in überprüfbare Zusagen zerlegt.</span></div><div><b>2 · Prüfen</b><span>Für jede Zusage steht vorab fest, wann sie erfüllt ist. Maßgeblich ist geltendes Recht.</span></div><div><b>3 · Zählen</b><span>Der Index ist der Anteil erfüllter Zusagen. Jede zählt gleich.</span></div></div>
<p style="font-size:15px;color:var(--ink2);margin:0 0 18px;max-width:82ch">Grundlage ist das vollständige Wahlprogramm (E25). Jedes Kapitel ist ein Vorhaben und wird in einzelne Zusagen zerlegt. Im Regelwerk unten heißen sie „Teilzusagen“, weil sie Teile eines Vorhabens sind; auf der übrigen Website steht dafür kurz „Zusagen“. Gezählt werden Handlungs- und Bestandszusagen mit benanntem Instrument (E5, E20, E23); Ziele, Absichten, Beispiele und Zwischenüberschriften zählen nicht (E28–E30). Für jede Zusage gilt ein vorab festgelegter Prüfmaßstab (E22, E24). Erfüllt ist eine Zusage ab Geltung der Vorschrift (E4, E14), auch wenn EU oder Länder sie beschließen müssen (E40). Index = Anteil erfüllter Zusagen am ganzen Programm; jede Zusage zählt gleich (E3, E19, E34). Zweiter Index <b>Kernversprechen</b>: dieselben Zusagen, soweit sie in den zusammenfassenden Abschnitten der Partei mit eigenem Instrument stehen; Hauptzahl bleibt das Gesamtprogramm (E36).</p>
<div class="label">Status einer Zusage</div>{STATUS}</section>
<section id="teilzusage" class="blatt"><h2 class="bt">Was als Zusage zählt</h2><div style="max-width:82ch"><p style="font-size:15px;color:var(--ink2);margin:0">{e(W_SATZ1)}</p>{W_LAND}<p style="font-size:15px;color:var(--ink2);margin:8px 0 0">{e(W_SATZ3)}</p></div></section>
<section id="programmgrundlage" class="blatt"><h2 class="bt">Programmgrundlage</h2><div style="max-width:90ch"><ul style="font-size:15px;color:var(--ink2);margin:8px 0 0;padding-left:18px">{''.join(f"<li style='margin-bottom:6px'>{IDX[q]['name']}: {proglink(IDX[q])}. {e(IDX[q]['basis'])}</li>" for q in ORD)}{PG_EXT}</ul><p class="note" style="margin:8px 0 0">Die Kopien sichern die Nachprüfbarkeit, falls die Parteien ihre Dokumente ändern oder entfernen. Ziele, Absichten („wir wollen“), Beispiele und Zwischenüberschriften zählen nicht (E28–E30).</p></div></section>
<section id="bestand" class="blatt"><h2 class="bt">Bestandszusagen</h2><div style="max-width:90ch"><p style="font-size:15px;color:var(--ink2);margin:0">„Bestand“ ist eine Zusage, einen Zustand zu erhalten oder etwas fortzuführen („bleibt“, „wird fortgesetzt“, „kein …“). Sie zählt ab dem Wahltag als erfüllt, solange kein geltender Rechtsakt den Zustand ändert; ein Bruch ist endgültig (E23, E32, E33). Daraus ergeben sich die unterschiedlichen Startwerte im Februar 2025:</p><ul style="font-size:15px;color:var(--ink2);margin:8px 0 0;padding-left:18px">{''.join(f"<li>{IDX[q]['name']}: {stat[q]['c']['B']} von {stat[q]['n']} Zusagen sind Bestandszusagen ({round(100 * stat[q]['c']['B'] / stat[q]['n'])} %), Startwert {pct(stat[q]['start'])} %</li>" for q in ORD)}{BE_EXT}</ul></div></section>
<section id="regelwerk" class="blatt"><h2 class="bt">Regelwerk</h2><div class="prose">{htm}</div></section>
{KORR_B}
</div>"""
    open(os.path.join(OUT, "methodik.html"), "w", encoding="utf-8").write(page("So messen wir", body, "", "methodik.html", frei=True))

    # ---------- Daten
    # Parlamente „in Vorbereitung“ (nicht veröffentlicht) bleiben aus den Downloads heraus
    VERSTECKT = {r["parlament_id"] for r in PARLAMENTE if r["status"] != "aktiv"}
    v_idx = {r["index_id"] for r in INDIZES if r["parlament"] in VERSTECKT}; v_kz = tuple(r["kuerzel"] + "-" for r in INDIZES if r["parlament"] in VERSTECKT)
    def sichtbar(r):
        return not (r.get("index_id", "") in v_idx or (r.get("tz_id", "") or r.get("item_id", "")).startswith(v_kz) and v_kz)
    qs = list(csv.DictReader(open(os.path.join(D, "quellen.csv"), encoding="utf-8")))
    with open(os.path.join(OUT, "daten", "quellen.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(qs[0].keys())); w.writeheader()
        for r in qs:
            if not sichtbar(r): continue
            r = dict(r); r["bezeichnung"] = sauber(re.sub(r"\s*\((v1|v2)\)", "", r["bezeichnung"])); w.writerow(r)
    for f in ("indizes.csv", "items.csv", "kpi_history.csv", "item_history.csv", "kernversprechen.csv", "themen_cap.csv", "zustaendigkeit.csv"):
        if not os.path.exists(os.path.join(D, f)): continue
        zeilen = [r for r in csv.DictReader(open(os.path.join(D, f), encoding="utf-8-sig")) if sichtbar(r)]
        if f == "zustaendigkeit.csv" and not zeilen: continue
        with open(os.path.join(OUT, "daten", f), "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(csv.DictReader(open(os.path.join(D, f), encoding="utf-8-sig")).fieldnames), lineterminator="\n"); w.writeheader(); w.writerows(zeilen)
    # Teilzusagen: nur der geltende Zuschnitt; archivierte Zwischenstände bleiben intern
    src = list(csv.DictReader(open(os.path.join(D, "teilzusagen.csv"), encoding="utf-8")))
    with open(os.path.join(OUT, "daten", "teilzusagen.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(src[0].keys())); w.writeheader()
        for r in src:
            if r["status_zuschnitt"] == "archiviert" or not sichtbar(r): continue
            r = dict(r); r["vorgaenger"] = ""; r["rechtsakt"] = sauber(r["rechtsakt"])
            r["anmerkung"] = "; ".join(x.strip() for x in r["anmerkung"].split(";") if x.strip() and not re.match(r"(v1|v2)\b", x.strip()))
            w.writerow(r)
    dl = "".join(f'<div class="ch" style="grid-template-columns:200px minmax(0,1fr)"><a class="id" href="daten/{f}" download>{f}</a><span>{t}</span></div>' for f, t in (
        ("kpi_history.csv", "Indizes Gesamtprogramm und Kernversprechen je Partei und Monat (rekonstruiert oder festgestellt)"), ("item_history.csv", "Wert je Vorhaben und Monat"),
        ("items.csv", "Vorhaben (Kapitel) mit Fundstelle"), ("teilzusagen.csv", "Alle Zusagen (Teilzusagen der Vorhaben) mit Typ, Prüfmaßstab, Geltungsdatum und Beleg"),
        ("quellen.csv", "Belege"), ("kernversprechen.csv", "Kernversprechen: Satz der Verdichtung und zugehörige Zusage (E36)"), ("themen_cap.csv", "Thema je Zusage nach CAP-Codebuch, beide Codierungen und Entscheidungen (E38)"), ("indizes.csv", "Indizes und Programmgrundlage")))
    body = f"""{seitenkopf("DATEN", "Daten", "CSV-Dateien zum Download · Stand " + STD)}
<div class="wrap grau seite"><section class="blatt"><p class="lead" style="margin:0 0 16px;max-width:76ch">Alle Daten des Index als CSV (UTF-8, Komma, Datumsformat JJJJ-MM-TT). Festgestellte Monate werden nicht mehr verändert; Korrekturen erscheinen unter <a href="methodik.html#korrekturen">Korrekturen</a>.</p>
<div style="border-top:1px solid var(--line2)">{dl}</div></section></div>"""
    open(os.path.join(OUT, "daten.html"), "w", encoding="utf-8").write(page("Daten", body, frei=True))

    # ---------- Über, Impressum, Datenschutz
    body = f"""{seitenkopf("PROJEKT", "Projekt", "Unabhängig · werbefrei · privat finanziert · Beta", [("warum", "Warum"), ("offenlegung", "Herausgeber und Offenlegung"), ("ki", "Künstliche Intelligenz"), ("feedback", "Feedback")])}
<div class="wrap grau seite"><section id="warum" class="blatt"><h2 class="bt">Warum es diesen Index gibt</h2><div style="max-width:70ch">
<h3 class="serif" style="font-size:22px;margin:8px 0 10px">Warum Wahlversprechen zählen</h3><p class="lead" style="font-size:16.5px">Bei einer Bundestagswahl entscheiden Wählerinnen und Wähler auch zwischen Programmen. Das Wahlprogramm ist das Dokument, in dem eine Partei vor der Wahl vollständig darlegt, was sie tun will, wenn sie regiert. Ob sie es danach tut, ist eine Grundfrage demokratischer Verantwortlichkeit.</p><p class="lead" style="font-size:16.5px">Die Forschung zeichnet dabei ein besseres Bild, als viele vermuten. Eine internationale Vergleichsstudie mit über 20.000 Wahlversprechen zeigt, dass Regierungsparteien die meisten ihrer Zusagen zumindest teilweise einlösen; Parteien, die allein regieren, gelingt das deutlich häufiger als Parteien in Koalitionen. Die Bürger unterschätzen diese Bilanz erheblich: Die Große Koalition 2013–2017 hat knapp 80 % ihres Koalitionsvertrags ganz oder teilweise umgesetzt, aber nur etwa jeder Achte hat das richtig eingeschätzt. Zugleich halten 85 % der Befragten es für wichtig, dass Wahlversprechen eingehalten werden.</p><p class="lead" style="font-size:16.5px">Versprechen haben Folgen: Regierungsparteien, die mehr von ihren Zusagen einlösen, verlieren bei der nächsten Wahl seltener Stimmen. Experimente zeigen außerdem, dass gebrochene Versprechen das Urteil über eine Regierung stärker prägen als gehaltene.</p>
<h3 class="serif" style="font-size:22px;margin:28px 0 10px">Was dieser Index leisten will</h3><p class="lead" style="font-size:16.5px">Bisherige Bilanzen in Deutschland messen meist den Koalitionsvertrag. DeliverPolitics misst, was jede Partei vor der Wahl in ihrem eigenen Programm versprochen hat. Jede Zusage wird anhand des Bundesgesetzblatts und amtlicher Quellen geprüft; der Stand wird monatlich fortgeschrieben.</p><p class="lead" style="font-size:16.5px">Der Index bewertet nicht, ob ein Versprechen gute Politik war oder ob ein Bruch gerechtfertigt war, etwa durch einen Koalitionskompromiss oder eine veränderte Lage. Er macht sichtbar, was eingelöst wurde und was nicht, damit diese Debatte auf überprüfbaren Fakten stattfindet.</p><p class="lead" style="font-size:16.5px">Zur Einordnung: In einer Koalition sind niedrigere Werte zu erwarten als bei einer Alleinregierung. Und die Werte anderer Studien sind nicht direkt vergleichbar, weil diese meist den Koalitionsvertrag messen und teilweise Erfülltes mitzählen. DeliverPolitics zählt nur vollständig erfüllte Zusagen.</p><p class="lead" style="font-size:16.5px">Wer weiß, dass seine Versprechen nachgeprüft werden, hat einen Anreiz, nur zu versprechen, was er halten kann.</p>
<div class="plain" style="margin-top:28px"><div class="label">Quellen</div><ul style="font-size:13.5px;color:var(--mut);margin:8px 0 0;padding-left:18px"><li style="margin-bottom:6px">Thomson, R. u. a. (2017): The Fulfillment of Parties’ Election Pledges: A Comparative Study on the Impact of Power Sharing. American Journal of Political Science 61(3). <a href="https://ajps.org/2017/06/07/the-fulfillment-of-parties-election-pledges-a-comparative-study-on-the-impact-of-power-sharing/" rel="noopener">Link ↗</a></li><li style="margin-bottom:6px">Vehrkamp, R. / Matthieß, T. (2018): Koalitionsvertrag auf dem Prüfstand. Bertelsmann Stiftung. <a href="https://www.bertelsmann-stiftung.de/de/themen/aktuelle-meldungen/2018/februar/koalitionsvertrag-auf-dem-pruefstand-groko-hielt-zum-grossteil-ihr-wort" rel="noopener">Link ↗</a></li><li style="margin-bottom:6px">Vehrkamp, R. / Matthieß, T. (2023): Mehr Koalition wagen – Halbzeitbilanz der Ampel-Koalition. Bertelsmann Stiftung (Umfrage: Institut für Demoskopie Allensbach). <a href="https://www.uni-trier.de/fileadmin/organisation/Presse/Dokumente/Studie_Koalitionsversprechen_Halbzeitbilanz.pdf" rel="noopener">Link ↗</a></li><li style="margin-bottom:6px">Matthieß, T. (2020): Retrospective pledge voting: A comparative study of the electoral consequences of government parties’ pledge fulfilment. European Journal of Political Research 59. <a href="https://www.deutsche-digitale-bibliothek.de/item/2MGNHRA7P2YWCL4XC24PGAX7EBF7YQSM" rel="noopener">Link ↗</a></li><li style="margin-bottom:6px">Naurin, E. / Soroka, S. / Markwat, N. (2019): Asymmetric Accountability: An Experimental Investigation of Biases in Evaluations of Governments’ Election Pledges. Comparative Political Studies 52(13–14).</li></ul></div></div></section>
<section id="offenlegung" class="blatt"><h2 class="bt">Herausgeber und Offenlegung</h2><div class="steps"><div><div class="label">Herausgeber</div><p>Hajo Warmbier, unabhängig: ohne Auftrag, ohne Partei, ohne Stiftung.</p></div>
<div><div class="label">Offenlegung</div><p>Parteimitgliedschaft: keine.</p><p>Finanzierung: privat aus eigenen Mitteln; keine Spenden, Werbung oder Fördermittel.</p><p>Interessen: keine beruflichen oder finanziellen Verbindungen zu Parteien, Fraktionen, Ministerien oder Interessenverbänden. Beruf: Diplom-Kaufmann, angestellt in der Privatwirtschaft.</p></div>
<div><div class="label">Beta</div><p>Die Methodik wird mit Fachpublikum geprüft. Änderungen erscheinen datiert und begründet unter <a href="methodik.html#korrekturen">Korrekturen</a>.</p></div></div></section>
<section id="ki" class="blatt"><h2 class="bt">Einsatz künstlicher Intelligenz</h2><div style="max-width:70ch">
<p class="lead" style="font-size:15.5px">Bei der Erstellung dieser Website wurde künstliche Intelligenz eingesetzt – in allen Bereichen: Technik (Programmierung der Seite und der Berechnung), Design, Methodik (Ausarbeitung und Prüfung der Regeln) sowie Recherche (Zerlegung der Wahlprogramme, Suche und Auswertung von Belegen).</p>
<p class="lead" style="font-size:15.5px">Die Verantwortung liegt beim Betreiber: Jede Regel der Methodik wurde von ihm entschieden und ist im <a href="methodik.html">Entscheidungsprotokoll</a> festgehalten. Jede Bewertung nennt ihren Prüfmaßstab und ihre Quelle, damit sie unabhängig nachgeprüft werden kann. Fehler, auch solche der KI, korrigieren wir nach Hinweis datiert unter <a href="methodik.html#korrekturen">Korrekturen</a> – <a href="#feedback">Feedback</a> ist ausdrücklich erwünscht.</p></div>
<div class="plain" style="margin-top:24px;max-width:82ch"><div class="label">Leitplanke für Methodikänderungen</div><p style="font-size:15px;color:var(--ink2);margin:8px 0 0">Ein Vorschlag wird übernommen, wenn er die Messung genauer macht, ohne neue Ermessensspielräume oder Sonderregeln zu schaffen. Im Zweifel gilt die einfachere Regel.</p></div></section>
<section id="feedback" class="blatt"><h2 class="bt">Feedback</h2><div style="max-width:70ch">
<p class="lead" style="font-size:15.5px">Hinweise auf Fehler, fehlende Belege oder Schwächen der Methodik – bitte mit der Nummer des Vorhabens oder der Zusage (z. B. CDU-06 T3) und möglichst mit Quelle (Bundesgesetzblatt, Drucksache, amtliche Seite). Jede Rückmeldung wird gelesen; berechtigte Korrekturen erscheinen mit Datum.</p>
<p><a class="btn on" href="mailto:{KONTAKT}?subject=DeliverPolitics%20Feedback">Feedback per E-Mail senden</a></p></div></section></div>"""
    open(os.path.join(OUT, "ueber.html"), "w", encoding="utf-8").write(page("Projekt", body, "", "ueber.html", frei=True))
    ANSCHRIFT = "Hajo Warmbier<br>c/o Autorenglück #74087<br>Albert-Einstein-Str. 47<br>02977 Hoyerswerda"
    body = f"""<section class="prose" style="padding-top:40px"><h1 class="serif" style="font-size:40px;color:var(--ink)">Impressum</h1>
<p>{ANSCHRIFT}</p>
<h2>Kontakt</h2>
<p>E-Mail: <a href="mailto:{KONTAKT}">{KONTAKT}</a></p>
<h2>Redaktionell verantwortlich</h2>
<p>{ANSCHRIFT}</p></section>"""
    open(os.path.join(OUT, "impressum.html"), "w", encoding="utf-8").write(page("Impressum", body))
    body = open(os.path.join(BASE, "tools", "datenschutz.html"), encoding="utf-8").read().replace("{KONTAKT}", KONTAKT)
    open(os.path.join(OUT, "datenschutz.html"), "w", encoding="utf-8").write(page("Datenschutz", body))
    open(os.path.join(OUT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\n\nSitemap: https://{DOMAIN}/sitemap.xml\n")
    for f in ("favicon.svg", "favicon.ico", "apple-touch-icon.png"):
        shutil.copyfile(os.path.join(BASE, "tools", "icon", f), os.path.join(OUT, f))
        os.chmod(os.path.join(OUT, f), 0o644)
    # ---------- Befunde
    os.makedirs(os.path.join(OUT, "befunde"), exist_ok=True)
    bf_alle = json.load(open(os.path.join(D, "befunde.json"), encoding="utf-8")) if os.path.exists(os.path.join(D, "befunde.json")) else []
    # Spotlights je Parlament (Entscheidung 02.12.2026): Feld „parlament“ (Standard: Bund); jeder Lauf erzeugt nur die eigenen, das Archiv zeigt alle.
    pname = {r["parlament_id"]: r["name"] for r in PARLAMENTE}
    bpid = lambda b_: b_.get("parlament", HP["parlament_id"])
    bf = [b_ for b_ in bf_alle if bpid(b_) == PDIR]
    tzmap = {t["tz_id"]: t for t in tzs}
    karten = []
    for b in sorted(bf, key=lambda x: x["id"], reverse=True):
        kh_m = {q: kh[(IDX[q]["index_id"], b["stand"])] for q in IDX}
        ordb = sorted(IDX, key=lambda q: -float(kh_m[q]["actual_exact"]))
        kk_m = {q: kh[(IDX[q]["index_id"] + "-KERN", b["stand"])] for q in IDX} if KERN else {}
        izeile = (("Delivery Index: " if HAUPT else f"Delivery Index {PARL['name']}: ")
                  + " · ".join(f"{IDX[q]['name']} {kh_m[q]['actual']} %" + (f" (Kernversprechen {kk_m[q]['actual']} %)" if KERN else "") for q in ordb))
        b = dict(b, _parl=None if HAUPT else PARL["name"])
        for pt in b["punkte"]:
            pt["_kl"] = status(tzmap[pt["tz"]], ST)[1] if pt["tz"] in tzmap else "ok"
        punkte = [(pt, IDX[pk(pt["tz"])]["name"]) for pt in b["punkte"]]
        idxb = [(IDX[q]["name"], kh_m[q]["actual"], int(kh_m[q]["erfuellt"]) / int(kh_m[q]["gesamt"]), kk_m[q]["actual"] if KERN else None) for q in ordb]
        for fmt in ("quadrat", "story", "quer"):
            if befund_bild(os.path.join(OUT, "befunde", f"{b['id']}-{fmt}.png"), b, punkte, idxb, fmt):
                os.chmod(os.path.join(OUT, "befunde", f"{b['id']}-{fmt}.png"), 0o644)
        li = ""
        for pt, partei in punkte:
            t = tzmap.get(pt["tz"], {}); tid = pt["tz"]; kurz = tid.rsplit("-", 1)[0] + " " + tid.rsplit("-", 1)[1]
            li += (f'<div class="tz {pt.get("_kl") or "of"}" style="grid-template-columns:110px minmax(0,1fr) 250px"><a class="id" href="../vorhaben/{tid.rsplit("-", 1)[0].lower()}.html#{tid.rsplit("-", 1)[1].lower()}">{e(kurz)}</a>'
                   f'<span><b style="font-weight:600">{e(pt["titel"])}</b> <span style="color:var(--mut)">· {e(partei)}</span><br><span style="font-size:14px;color:var(--ink2)">{e(pt["text"])}</span>'
                   f'<br><span style="font-size:13px;color:var(--mut)">Zusage: „{e(t.get("text_de", ""))}“ · {e(BELEG.get(tid, ""))}</span>{qlink(tid)}</span>'
                   f'<span class="st">{e(status(t, ST)[0]) if t else ""}</span></div>')
        dl = " · ".join(f'<a href="{b["id"]}-{f}.png" download>{n}</a>' for f, n in (("quadrat", "Quadrat (Instagram)"), ("story", "Story (Hochformat)"), ("quer", "Querformat (LinkedIn, WhatsApp)")))
        # Texte zum Teilen (aus befunde.json, Feld beitraege); Kopieren ohne JavaScript über markierbare Textfelder
        BT = [("linkedin", "LinkedIn", "Bild Querformat oder einfach den Link teilen, das Vorschaubild erscheint automatisch", "quer"),
              ("instagram", "Instagram", "Bild Quadrat; Links sind in Beiträgen nicht klickbar", "quadrat"),
              ("story", "Instagram-Story", "Bild Hochformat", "story"),
              ("whatsapp", "WhatsApp", "Text mit Link senden, das Vorschaubild erscheint automatisch", ""),
              ("status", "WhatsApp-Status", "Bild Hochformat", "story")]
        bt = b.get("beitraege") or {}
        felder = "".join(
            f'<div class="teil"><label for="t-{k}"><b>{n}</b> <span style="color:var(--mut)">· {e(hin)}</span>'
            + (f' · <a href="{b["id"]}-{bild}.png" download>Bild</a>' if bild else "") + '</label>'
            f'<textarea id="t-{k}" readonly rows="{min(20, sum(1 + len(z) // 105 for z in bt[k].split(chr(10))) + 1)}">{e(bt[k])}</textarea></div>'
            for k, n, hin, bild in BT if bt.get(k))
        teilen = (f'<section class="plain" id="teilen" style="margin-top:24px"><h2 class="serif" style="font-size:22px">Zum Teilen</h2>'
                  f'<p class="note" style="margin:4px 0 12px">Texte für soziale Netzwerke. Ins Feld klicken, alles markieren (Strg+A bzw. ⌘+A) und kopieren.</p>{felder}</section>') if felder else ""
        body_b = f"""<nav class="pfad" style="padding-top:24px" aria-label="Pfad"><a href="../_aktuell.html">Start</a><span>›</span><a href="../befunde.html">Spotlight</a><span>›</span><span style="color:var(--ink)">{e(b['monat'])}</span></nav>
<section style="padding-top:26px;max-width:76ch"><div class="label">Spotlight · {e(PARL['name'])} · {e(b['monat'])}</div><h1 class="serif" style="font-size:40px;line-height:1.1;margin:10px 0 12px">{e(b['titel'])}</h1>
<p class="lead">{e(b['einleitung'])}</p></section>
<section style="margin-top:28px"><div style="border-top:1px solid var(--line2)">{li}</div>
<p class="note" style="margin-top:14px">{e(izeile)} (Stand {de(stichtag_str(b['stand']))}). Spotlights beschreiben, sie bewerten nicht. Auswahl nach festen Anlässen, siehe <a href="../befunde.html#regeln">Regeln</a> (E35).</p></section>
<section class="plain" style="margin-top:40px"><div class="label">Grafik zum Teilen</div><p style="margin:10px 0 0"><img src="{b['id']}-quer.png" alt="{e(b['titel'])}" style="max-width:100%;height:auto;border:1px solid var(--line)" width="1200" height="630"></p><p style="font-size:14px;margin:10px 0 0">Herunterladen: {dl}</p></section>
{teilen}"""
        open(os.path.join(OUT, "befunde", b["id"] + ".html"), "w", encoding="utf-8").write(
            page(f"Spotlight {b['monat']}: {b['titel']}", body_b, "../", "befunde.html", og=f"befunde/{b['id']}-quer.png", ogalt=f"{b['titel']} – {izeile}", pub=b.get("datum")))
    # Archiv „Alle Spotlights“: alle Parlamente, je Eintrag gekennzeichnet (Seiten der Länder erzeugt deren Lauf)
    psort = {r["parlament_id"]: int(r["sortierung"]) for r in PARLAMENTE}
    for b in sorted(bf_alle, key=lambda x: (-int(x["stand"].replace("-", "")), psort.get(bpid(x), 99), x["id"])):
        karten.append(f'<div class="lc" style="grid-template-columns:150px minmax(0,1fr)"><span style="font-size:13px;color:var(--mut)">{e(b["monat"])}<br>{e(pname.get(bpid(b), ""))}</span><span><a href="befunde/{b["id"]}.html" style="font-weight:600">{e(b["titel"])}</a><br><span style="font-size:14px;color:var(--ink2)">{e(b["einleitung"])}</span></span></div>')
    body_a = f"""{seitenkopf("SPOTLIGHT", "Spotlight", "Jeden Monat ein Ausschnitt aus dem Index – kurz, belegt und zum Teilen", [("alle", "Alle Spotlights"), ("regeln", "Regeln")])}
<div class="wrap grau seite"><section id="alle" class="blatt"><h2 class="bt">Alle Spotlights</h2><p class="lead" style="margin:0 0 16px">Bund und Länder haben jeweils eigene Spotlights.</p>
<div style="border-top:1px solid var(--line2)">{"".join(karten) or '<p class="note">Noch keine Spotlights.</p>'}</div></section>
<section id="regeln" class="blatt"><h2 class="bt">Regeln für Spotlights</h2>
<ul style="font-size:15px;color:var(--ink2);margin:8px 0 0;padding-left:18px"><li>Auswahl nach festen Anlässen: neu erfüllt, neu gebrochen oder Frist verfehlt, demnächst wirksam, auffällige Kapitelwerte, Kernversprechen erfüllt oder gebrochen, Monatsbilanz.</li>
<li>Alle gemessenen Parteien kommen über die Zeit etwa gleich oft vor, mit positiven wie negativen Spotlights. Das Archiv auf dieser Seite macht das nachprüfbar.</li>
<li>Spotlights beschreiben, sie bewerten nicht. Jedes Spotlight verweist auf die Zusagen und ihre Belege.</li>
<li>Bund und jedes Land haben eigene Spotlights; ein Spotlight zeigt nur ein Parlament. Die Ausgewogenheit gilt je Parlament.</li></ul></section></div>"""
    open(os.path.join(OUT, "befunde.html"), "w", encoding="utf-8").write(page("Spotlight", body_a, "", "befunde.html", frei=True))

    global OGALT
    eintr = [(IDX[q]["name"], stat[q]["rund"], stat[q]["k"], stat[q]["n"]) for q in ORD]
    OGALT = "Delivery Index, Stand " + STD + ": " + ", ".join(f"{a} {b} %" for a, b, _, _ in eintr)
    if og_bild(os.path.join(OUT, "og.png"), eintr, STD):
        os.chmod(os.path.join(OUT, "og.png"), 0o644)
    else:
        print("Hinweis: Vorschaubild og.png nicht erzeugt (Pillow oder Schriften fehlen) – das vorhandene auf dem Server bleibt gültig.")
    # ---------- Endgültige Adressen: Seiten aus dem flachen Erzeugungs-Layout verschieben und Links umschreiben
    def ziel(rel_):
        if rel_ == "_aktuell.html": return "index.html"
        if rel_ == "aenderungen.html": return f"{PDIR}/updates.html"
        if rel_ in PARLSEITEN or rel_.startswith("vorhaben/"): return f"{PDIR}/{rel_}"
        if rel_ == "methodik.html": return "so-messen-wir.html"
        if rel_ == "ueber.html": return "projekt.html"
        if rel_ == "befunde.html": return "spotlight.html"
        if rel_.startswith("befunde/"): return "spotlight/" + rel_[len("befunde/"):]
        return rel_
    alle = [os.path.relpath(os.path.join(dp_, f), OUT).replace(os.sep, "/") for dp_, _, fs in os.walk(OUT) for f in fs]
    LINK = re.compile(r'(href|src)="([^"#:?]*)(#[^"]*)?"')
    def umschreiben(alt, h):
        def f(m):
            url, anker = m.group(2), m.group(3) or ""
            if not url or url.startswith("@@"): return m.group(0)  # Platzhalter (kanonische Adresse) nicht umschreiben
            t = posixpath.normpath(posixpath.join(posixpath.dirname(alt), url))
            neu_ = posixpath.relpath(ziel(t), posixpath.dirname(ziel(alt)) or ".")
            return f'{m.group(1)}="{neu_}{anker}"'
        h = LINK.sub(f, h)
        return h.replace(f"https://{DOMAIN}/befunde/", f"https://{DOMAIN}/spotlight/")
    inhalte = {r: open(os.path.join(OUT, r), encoding="utf-8").read() for r in alle if r.endswith(".html")}
    for r in alle:
        if ziel(r) != r:
            os.makedirs(os.path.dirname(os.path.join(OUT, ziel(r))) or OUT, exist_ok=True)
            os.replace(os.path.join(OUT, r), os.path.join(OUT, ziel(r)))
    for r, h in inhalte.items():
        open(os.path.join(OUT, ziel(r)), "w", encoding="utf-8").write(umschreiben(r, h))
    for d_ in ("vorhaben", "befunde"):
        if os.path.isdir(os.path.join(OUT, d_)) and not os.listdir(os.path.join(OUT, d_)): os.rmdir(os.path.join(OUT, d_))
    # Beschreibung je Seite für Suchmaschinen (nur Werte aus dem Index)
    ITM = {i["item_id"].lower(): i for i in items}
    SPOTS = {b_["id"]: b_ for b_ in bf}
    gw = ", ".join(f"{IDX[q]['name']} {stat[q]['rund']} %" for q in ORD)
    def beschreibung(rel_, h):
        st_ = f"Stand {STD}"
        if rel_ == "index.html":
            land_ = "".join(f"; {x_['P']['name']} (Stand {x_['std']}): " + ", ".join(f"{x_['IDX'][q]['name']} {x_['stat'][q]['rund']} %" for q in x_["ORD"]) for x_ in EXTERN)
            return (f"Versprochen. Gehalten? Delivery Index ({st_}) – Bund: {gw}{land_} der Zusagen aus dem eigenen Wahlprogramm erfüllt – jede Zusage gegen geltendes Recht geprüft."
                    if EXTERN else f"Versprochen. Gehalten? Delivery Index ({st_}): {gw} der Zusagen aus dem eigenen Wahlprogramm erfüllt – jede Zusage gegen geltendes Recht geprüft.")
        if rel_ == f"{PDIR}/index.html":
            return f"{PARL['langname']}, {PARL['wahlperiode']}. Wahlperiode: Delivery Index {gw} ({st_}), Verlauf seit der Wahl, Themen und demnächst wirksame Zusagen."
        for q in IDX:
            if rel_ == f"{PDIR}/{IDX[q]['slug']}.html":
                s_ = stat[q]
                return f"Gesamtprogramm {IDX[q]['name']}: {s_['k']} von {s_['n']} Zusagen erfüllt ({s_['rund']} %, {st_}) – alle {s_['items']} Kapitel mit Prüfmaßstab und Beleg je Zusage."
        if rel_ == f"{PDIR}/gesamtprogramm.html":
            return f"Gesamtprogramm im Vergleich: " + ", ".join(f"{IDX[q]['name']} {stat[q]['k']} von {stat[q]['n']} Zusagen erfüllt" for q in ORD) + f" ({st_})."
        if rel_ == f"{PDIR}/kernversprechen.html":
            return "Kernversprechen – was die Parteien selbst herausgestellt haben: " + ", ".join(f"{IDX[q]['name']} {KS[q]['k']} von {KS[q]['n']} erfüllt" for q in ORDK) + f" ({st_})."
        if rel_ == f"{PDIR}/themen.html":
            return f"Themen {PARL['name']}: alle Zusagen von {' und '.join(IDX[q]['name'] for q in ORD)} nach Politikfeldern – wo viel und wo wenig umgesetzt ist ({st_})."
        if rel_ == f"{PDIR}/updates.html":
            return f"Updates: jede Statusänderung einer Wahlprogramm-Zusage von {' und '.join(IDX[q]['name'] for q in ORD)} mit Datum der Geltung und amtlichem Beleg, Monat für Monat ({st_})."
        m_ = re.match(rf"{PDIR}/vorhaben/(.+)\.html$", rel_)
        if m_ and m_.group(1) in ITM:
            it = ITM[m_.group(1)]; iid = it["item_id"]; partei = IDX[pk(iid)]["name"]
            if it["status"] != "aktiv":
                return f"{iid} {it['title_de']} ({partei}): Kapitel ohne wertbare Zusage – Begründung und Fundstelle im Programm."
            h_ = ih[(iid, MONTH)]
            return f"{iid} {it['title_de']} ({partei}): {h_['erfuellt']} von {h_['gesamt']} Zusagen erfüllt ({num(h_['value'])}, {st_}) – Prüfmaßstab und Beleg je Zusage."
        m_ = re.match(r"spotlight/(.+)\.html$", rel_)
        if m_ and m_.group(1) in SPOTS:
            return f"Spotlight {SPOTS[m_.group(1)]['monat']}: {SPOTS[m_.group(1)]['einleitung']}"
        fest = {"spotlight.html": "Alle Spotlights des Delivery Index: monatliche Ausschnitte zum Teilen, nach festen Anlässen ausgewählt, mit Belegen.",
                "so-messen-wir.html": "So messen wir: Regelwerk des Delivery Index – Zerlegung der Wahlprogramme, Prüfmaßstäbe, Zurechnung ab Wahltag, Korrekturen.",
                "projekt.html": "Warum es den Delivery Index gibt, wer ihn herausgibt, Offenlegung von Finanzierung und Interessen, Einsatz von KI und Feedback.",
                "daten.html": "Alle Daten des Delivery Index als CSV: Indizes, Vorhaben, Zusagen mit Prüfmaßstab und Beleg, Quellen, Kernversprechen, Themen.",
                "laender.html": ("Länder im Delivery Index: " + ", ".join(x["P"]["name"] for x in EXTERN) + " mit Werten, weitere Landesparlamente in Vorbereitung – gemessen werden die Regierungsparteien nach denselben Regeln wie im Bund." if EXTERN else "Länder im Delivery Index: Landesparlamente in Vorbereitung – gemessen werden die Regierungsparteien nach denselben Regeln wie im Bund."),
                "impressum.html": "Impressum von DeliverPolitics.",
                "datenschutz.html": "Datenschutzerklärung von DeliverPolitics: keine Cookies, kein Tracking, keine Inhalte von Drittanbietern."}
        if rel_ in fest: return fest[rel_]
        t_ = re.search(r"<title>(.*?)</title>", h)
        return (html.unescape(t_.group(1)) if t_ else "DeliverPolitics") + f" – Delivery Index, {st_}."
    # Frühere Adressen werden nicht weitergeleitet (Entscheidung 21.10.2026); alte Dateien auf dem Server löschen.
    for dp_, _, fs in os.walk(OUT):
        for f in fs:
            if f.endswith(".html"):
                fp = os.path.join(dp_, f); rel_ = os.path.relpath(fp, OUT).replace(os.sep, "/")
                url = f"https://{DOMAIN}/" + ("" if rel_ == "index.html" else rel_)
                h = open(fp, encoding="utf-8").read().replace("@@URL@@", url)
                h = h.replace("@@OGALT@@", e(OGALT))
                h = h.replace("@@DESC@@", e(beschreibung(rel_, h)))
                open(fp, "w", encoding="utf-8").write(h)
    if not HAUPT:
        # weiteres Parlament: nur dessen Ordner (und Programmkopien) behalten; alles Übrige erzeugt der Hauptlauf
        for name in os.listdir(OUT):
            if name not in (PDIR, "programme", "spotlight"):
                p_ = os.path.join(OUT, name)
                shutil.rmtree(p_) if os.path.isdir(p_) else os.remove(p_)
        if not KERN and os.path.exists(os.path.join(OUT, PDIR, "kernversprechen.html")): os.remove(os.path.join(OUT, PDIR, "kernversprechen.html"))
        if fehlende_pdf: print("Hinweis – Programmkopien nicht im Build enthalten:", ", ".join(fehlende_pdf))
        return dict(P=PARL, dir=OUT, IDX=dict(IDX), ORD=list(ORD), stat=stat, monat=sorted(changes.get(MONTH, [])), start=months[0],
                    teile=ST_TEILE, pmeta=PMETA, wpz=WPZ, neu=len(NEU_MONAT), spot=spot, std=STD, month=MONTH)
    for x in EXTERN:  # Ordner der weiteren Parlamente übernehmen
        shutil.copytree(x["dir"], OUT, dirs_exist_ok=True); shutil.rmtree(x["dir"])
    PRIO9 = {f"{PDIR}/index.html"} | {x["P"]["parlament_id"] + "/index.html" for x in EXTERN}
    PRIO8 = ({"spotlight.html", f"{PDIR}/kernversprechen.html", f"{PDIR}/gesamtprogramm.html"} | {f"{PDIR}/{c['slug']}.html" for c in IDX.values()}
             | {f"{x['P']['parlament_id']}/{c['slug']}.html" for x in EXTERN for c in x["IDX"].values()} | {x["P"]["parlament_id"] + "/gesamtprogramm.html" for x in EXTERN})
    # Sitemap für Suchmaschinen
    urls = []
    for dp_, _, fs in os.walk(OUT):
        for f in sorted(fs):
            if f.endswith(".html"):
                rel_ = os.path.relpath(os.path.join(dp_, f), OUT).replace(os.sep, "/")
                prio = "1.0" if rel_ == "index.html" else ("0.9" if rel_ in PRIO9 else ("0.8" if rel_ in PRIO8 else ("0.3" if rel_ in ("impressum.html", "datenschutz.html") else "0.6")))
                urls.append(f"<url><loc>https://{DOMAIN}/{'' if rel_ == 'index.html' else rel_}</loc><lastmod>{dt.date.today().isoformat()}</lastmod><priority>{prio}</priority></url>")
    open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(sorted(urls)) + "\n</urlset>\n")
    n = sum(len(fs) for _, _, fs in os.walk(OUT))
    print(f"Website erzeugt: {OUT} ({n} Dateien), Stand {STD}")
    ph = set()
    for dp_, _, fs in os.walk(OUT):
        for f in fs:
            if f.endswith(".html"): ph |= set(re.findall(r"\[[A-ZÄÖÜ][A-ZÄÖÜ \-]+\]", open(os.path.join(dp_, f), encoding="utf-8").read()))
    print("Offene Platzhalter:", ", ".join(sorted(ph)) or "keine")
    if fehlende_pdf:
        print("Hinweis – Programmkopien nicht im Build enthalten:", ", ".join(fehlende_pdf),
              "(liegen einmalig hochgeladen auf dem Server; beim Hochladen den Ordner programme/ dort nicht löschen)")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--stand", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--stichtag", default="", help="Parlament=JJJJ-MM-TT: Stichtag abweichend vom Monatsende (Monat = --stand bzw. --stand-parlament)")
    ap.add_argument("--stand-parlament", default="", help="Parlament=JJJJ-MM: Stand-Monat nur für dieses Parlament")
    ap.add_argument("--vorschau", default="", help="Kennungen von Parlamenten „in Vorbereitung“, die nur für diesen Lauf wie „aktiv“ erzeugt werden (Vorschau, nicht veröffentlichen)")
    a = ap.parse_args()
    for P in PARLAMENTE:
        if P["parlament_id"] in a.vorschau.split(","): P["status"] = "aktiv"
    STAND_P = dict(x.split("=") for x in a.stand_parlament.split(",") if x)
    STICHTAG_UEBER.update(dict(x.split("=") for x in a.stichtag.split(",") if x))
    if os.path.abspath(a.out).startswith(BASE + os.sep) or os.path.abspath(a.out) == BASE:
        ap.error("--out muss außerhalb des Repo-Ordners liegen (der Zielordner wird gelöscht).")
    # Weitere Parlamente (Status „aktiv“ in parlamente.csv) zuerst: ihre Kennzahlen braucht der Hauptlauf für die gemeinsamen Seiten.
    extern = []
    for P in PARLAMENTE:
        if P is not HP and P["status"] == "aktiv":
            setze(P); extern.append(lauf(STAND_P.get(P["parlament_id"], a.stand), a.out.rstrip("/") + "._" + P["parlament_id"], []))
    setze(HP); lauf(a.stand, a.out, extern)

if __name__ == "__main__":
    main()

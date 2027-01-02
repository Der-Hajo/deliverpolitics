#!/usr/bin/env python3
"""Erzeugt die statische Website (HTML, CSS, ein Skript, ohne Server-Code) aus den CSV-Daten.

Aufruf (im Repo-Ordner):  python3 tools/build_site.py --stand 2026-10 --out ../site-build
--stand  letzter ausgewiesener Monat (JJJJ-MM); Stichtag ist dessen Monatsletzter.
--out    Zielordner AUSSERHALB des Repos; er wird vor dem Lauf gelöscht und neu erzeugt.
Ergebnis: Ordner, dessen Inhalt in den Repo-Ordner übernommen wird (ohne tools/, CNAME, README.md, CHANGELOG.md).
Eingaben: tools/daten/ (CSV, befunde.json), tools/entscheidungen.md, tools/datenschutz.html, tools/texte/ (Projekt, Korrekturen),
tools/design/ (Stylesheet, Skript, Schrift), tools/icon/, programme/ (PDF-Kopien).

Aufbau: lauf() rechnet ein Parlament aus und schreibt dessen Ordner, gemeinsam() schreibt die Seiten für alle Parlamente.
Links stehen im Programm als "~/pfad" ab dem Hauptordner; seite() macht daraus den relativen Pfad.
"""
import datetime as dt
import argparse, calendar, collections, csv, hashlib, html, json, os, re, shutil

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(BASE, "tools", "daten")
DOMAIN = "deliverpolitics.org"         # nur für die Zitierhilfe
KONTAKT = "feedback@deliverpolitics.org"

MONL = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
# Parlamente und gemessene Parteien stehen in den Daten (parlamente.csv, indizes.csv), nicht im Code.
PARLAMENTE = sorted(csv.DictReader(open(os.path.join(D, "parlamente.csv"), encoding="utf-8")), key=lambda r: int(r["sortierung"]))
HP = PARLAMENTE[0]            # Hauptparlament (Bund): groß auf der Startseite, eigener Punkt in der Hauptnavigation
LAENDER = [r for r in PARLAMENTE if r["ebene"] == "Land"]  # Landesparlamente (auch „in Vorbereitung“)
INDIZES = list(csv.DictReader(open(os.path.join(D, "indizes.csv"), encoding="utf-8-sig")))

def setze(P):
    """Stellt das Parlament ein, dessen Seiten erzeugt werden (ein Lauf je Parlament)."""
    global PARL, PDIR, IDX, KERN, HAUPT, WAHLTAG, NAECHSTE_WAHL
    PARL = P; PDIR = P["parlament_id"]; HAUPT = P is HP
    IDX = {r["kuerzel"]: dict(index_id=r["index_id"], name=r["name"], slug=r["slug"], prog=r["prog"], url=r["url"], url_label=r["url_label"], pdf=r["pdf"], basis=r["basis"])
           for r in INDIZES if r["parlament"] == PDIR and not r["index_id"].endswith("-KERN")}
    KERN = any(r["parlament"] == PDIR and r["index_id"].endswith("-KERN") for r in INDIZES)  # gibt es den Index Kernversprechen (E36)?
    WAHLTAG = P["wahltag"]
    NAECHSTE_WAHL = P["naechste_wahl"]  # voraussichtlich; Bund: frühestens 46, spätestens 48 Monate nach Beginn der Wahlperiode (Art. 39 GG)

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
    mitte = f"<p>Ein Beispiel aus jedem Programm: {e(W_BEISPIEL[pid])} {e(W_ZAHLEN[pid])}</p>" if pid in W_BEISPIEL else ""
    return f"<p>{e(W_SATZ1)}</p>{mitte}<p>{e(W_SATZ3)}</p>"

def pk(tid):
    """Schlüssel der Partei (kuerzel in indizes.csv = Präfix der Kennungen) zu einer Vorhaben- oder Teilzusagen-ID."""
    return max((k for k in IDX if tid.startswith(k + "-")), key=len)

e = lambda s: html.escape(str(s), quote=True)
de = lambda d: f"{d[8:10]}.{d[5:7]}.{d[:4]}"
pct = lambda x: ("%.1f" % x).replace(".", ",")
def stichtag_str(m):
    y, mo = int(m[:4]), int(m[5:]); return f"{y}-{mo:02d}-{calendar.monthrange(y, mo)[1]:02d}"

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
    if fr: return "offen, Frist " + de(fr), ""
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

# ---------- Gestaltung: Bausteine, die alle Seiten gemeinsam nutzen
# Jede Zusage ist ein Kästchen; Farbe und Form zeigen den Stand (Entwurf von Hajo Warmbier am 02.01.2027 freigegeben). Farben stehen sonst nirgends, auch keine Parteifarben.
DESIGN = os.path.join(BASE, "tools", "design")
ORDN = "ebgon"   # Reihenfolge der Kästchen: erfüllt, beschlossen, gebrochen, offen, nicht erfüllbar
STAND = {"e": "erfüllt", "b": "beschlossen", "g": "gebrochen oder Frist verfehlt", "o": "offen", "n": "nicht erfüllbar"}
STAND_URL = {"e": "erfuellt", "b": "beschlossen", "g": "gebrochen", "o": "offen", "n": "nicht-erfuellbar"}
KEY = ('<ul class="key">' + "".join(f'<li><i class="{c}"></i>{t}</li>' for c, t in (
    ("e", "erfüllt"), ("b", "beschlossen, gilt noch nicht"), ("g", "gebrochen oder Frist verfehlt"), ("o", "offen"), ("n", "nicht erfüllbar, andere Ebene entscheidet"))) + "</ul>")
gross = lambda x: x[:1].upper() + x[1:]
zus = lambda n: f"{n} Zusage" + ("" if n == 1 else "n")
pz = lambda k, n: f"{k / n * 100:.0f}" if n else "0"
PGEN = lambda name: "der " + name + ("n" if name.endswith("e") else "")       # „der SPD“, „der Grünen“
mname = lambda m: f"{MONL[int(m[5:]) - 1]} {m[:4]}"
sortiert = lambda zl: sorted(zl, key=lambda z: ORDN.index(z["s"]))             # stabil: gleiche Reihenfolge wie im Skript
def zaehl(zl):
    c = collections.Counter(z["s"] for z in zl); return [(s, c[s]) for s in ORDN if c[s]]
zaehltext = lambda zl: ", ".join(f"{n} {STAND[s]}" for s, n in zaehl(zl))

def feld(zl, label, par, **filt):
    """Kästchenfeld. par und filt (p Partei, t Thema, c Kapitel, k Kernversprechen) sagen dem Skript, welche Zusagen gezeigt sind."""
    d = "".join(f' data-{k}="{e(v)}"' for k, v in dict(par=par, **filt).items())
    return f'<div class="f" role="img" aria-label="{e(label)}: {zaehltext(zl)}"{d}>' + "".join(f"<i class={z['s']}></i>" for z in sortiert(zl)) + "</div>"

def zeile(z, mit_datum=False, ort="", text=None, zusatz=""):
    """Eine Zusage als Listenzeile. Der Link führt auf die Seite der Zusage; das Skript öffnet stattdessen Prüfmaßstab und Beleg."""
    href = f'~/{z["par"]}/{z["u"]}'
    if mit_datum:
        return (f'<li><a class="li" data-z href="{href}"><span class="d">{de(z["d"]) if z.get("d") else "offen"}</span><i class="{z["s"]}"></i><b>{e(text or z["x"])}</b>'
                f'<span class="wer">{e(ort)}</span></a></li>')
    return (f'<li><a class="li" data-z href="{href}"><i class="{z["s"]}"></i><span><b>{e(text or z["x"])}</b><span class="wo">{e(ort)}</span>{zusatz}</span>'
            f'<span class="st">{e(z["l"])}</span></a></li>')

def zitat(text):
    return f'<section class="zit"><h2>So zitierst du diese Seite</h2><p>{text}</p></section>'

_V = {}
def version(f):
    """Kurzprüfsumme für die Adresse von Stylesheet und Skript, damit Browser nach einem Update nichts Veraltetes laden."""
    if f not in _V: _V[f] = hashlib.sha256(open(os.path.join(DESIGN, f), "rb").read()).hexdigest()[:8]
    return _V[f]

OGALT = ""   # wird in main() gesetzt
NAV = [("bund", "~/bund-21/index.html", "Bund"), ("laender", "~/laender.html", "Länder"), ("neu", "~/neu.html", "Neu"), ("messen", "~/so-messen-wir.html", "So messen wir"), ("suche", "~/suche.html", "Suche")]

def schreibe(out, pfad, text):
    p = os.path.join(out, pfad); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(text)

def seite(out, pfad, titel, desc, body, nav="", og="og.png", ogalt=None, pub=None, kopf=""):
    """Schreibt eine Seite. Alle Links in body beginnen mit "~/" (Hauptordner)."""
    start = pfad == "index.html"; t = titel if start else titel + " – DeliverPolitics"
    url = f"https://{DOMAIN}/" + ("" if start else pfad)
    navh = "".join(f'<a href="{h}"{" aria-current=\"page\"" if k == nav else ""}>{n}</a>' for k, h, n in NAV)
    h = f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(t)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
{kopf}<meta name="author" content="Hajo Warmbier">
<meta name="color-scheme" content="light">
<meta property="og:type" content="{"article" if pub else "website"}">{f'<meta property="article:published_time" content="{pub}"><meta property="article:author" content="Hajo Warmbier">' if pub else ""}
<meta property="og:site_name" content="DeliverPolitics">
<meta property="og:locale" content="de_DE">
<meta property="og:title" content="{e(t)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="https://{DOMAIN}/{og}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{e(ogalt or OGALT)}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="~/favicon.ico" sizes="any">
<link rel="icon" href="~/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="~/apple-touch-icon.png">
<link rel="preload" href="~/assets/archivo.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="~/assets/style.css?v={version("style.css")}">
<script>document.documentElement.className="js"</script>
</head>
<body>
<a class="skip" href="#inhalt">Zum Inhalt springen</a>
<div class="w">
<header class="top"><a class="logo" href="~/index.html"><span class="lm" aria-hidden="true"><i class="e"></i><i class="e"></i><i class="e"></i><i class="o"></i></span>DeliverPolitics</a><a class="beta" href="~/projekt.html#feedback">Beta, Feedback geben</a><nav class="main" aria-label="Hauptnavigation">{navh}</nav></header>
<main id="inhalt" tabindex="-1">
{body}
</main>
<footer><p>Unabhängig und werbefrei. Ein Privatprojekt von Hajo Warmbier, <a href="~/projekt.html#ki">erstellt mit Unterstützung von KI</a>.</p>
<p class="fl"><a href="~/projekt.html">Projekt und Offenlegung</a><a href="~/spotlight.html">Spotlights</a><a href="~/teilen.html">Zahlen zum Teilen</a><a href="~/daten.html">Daten (CSV)</a><a href="~/impressum.html">Impressum</a><a href="~/datenschutz.html">Datenschutz</a></p></footer>
</div>
<script src="~/assets/app.js?v={version("app.js")}" defer></script>
</body>
</html>
"""
    schreibe(out, pfad, h.replace('"~/', '"' + "../" * pfad.count("/")))

def umleitung(out, pfad, ziel, anker=None):
    """Alte Adresse (Design bis Januar 2027): leitet auf die neue Seite weiter. anker: Anker der alten Seite -> Ziel; „*“ hängt den Anker an."""
    up = "../" * pfad.count("/"); z = ziel.replace("~/", up); a = {k: v.replace("~/", up) for k, v in (anker or {}).items()}
    schreibe(out, pfad, f"""<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Umgezogen: {e(pfad)} – DeliverPolitics</title>
<meta name="robots" content="noindex"><link rel="canonical" href="https://{DOMAIN}/{re.sub("[?#].*", "", ziel[2:])}">
<script>var a={json.dumps(a, ensure_ascii=False)},h=location.hash.slice(1);location.replace(h&&a[h]||(h&&a["*"]?a["*"]+"#"+h:{json.dumps(z)}))</script>
<meta http-equiv="refresh" content="0; url={e(z)}"></head>
<body><h1>Diese Seite ist umgezogen</h1><p><a href="{e(z)}">Zur neuen Seite</a></p></body></html>
""")

def kurve(namen, reihen, monate, was="erfüllter Zusagen"):
    """Liniendiagramm in zwei Breiten (Desktop, Handy). Erste Partei durchgezogen, zweite gestrichelt, keine Parteifarben."""
    N = len(monate); mx = max(10, 10 * int(-(-(max(max(r) for r in reihen) + 1) // 10))); schritt = 10 if mx > 20 else 5
    kz = lambda m: f"{m[5:]}/{m[:4]}"
    def bild(W, H, r, kl):
        l, ob, un = 40, 16, 34
        X = lambda k: l + (k * (W - l - r) / (N - 1) if N > 1 else 0); Y = lambda v: H - un - v * (H - ob - un) / mx
        ly = [Y(x[-1]) + 5 for x in reihen]
        if len(ly) > 1 and abs(ly[0] - ly[1]) < 20:
            hi = 0 if ly[0] <= ly[1] else 1; mi = sum(ly[:2]) / 2; ly[hi] = mi - 10; ly[1 - hi] = mi + 10
        g = "".join(f'<line x1="{l}" x2="{W - r}" y1="{Y(v):.0f}" y2="{Y(v):.0f}" stroke="#DDE1E4"/><text x="{l - 8}" y="{Y(v) + 4:.0f}" text-anchor="end" font-size="13" fill="#57616A">{v} %</text>' for v in range(0, mx + 1, schritt))
        li = "".join(f'<polyline fill="none" stroke="#14171A" stroke-width="3"{" stroke-dasharray=\"7 4\"" if i else ""} points="{" ".join(f"{X(k):.1f},{Y(v):.1f}" for k, v in enumerate(x))}"/>'
                     f'<text x="{W - r + 10}" y="{ly[i]:.0f}" font-size="15" font-weight="700" fill="#14171A">{e(namen[i])}</text>' for i, x in enumerate(reihen))
        return (f'<svg class="chart {kl}" viewBox="0 0 {W} {H}" role="img" aria-label="Anteil {was} je Monat: {e(", ".join(f"{n} von {pct(x[0])} auf {pct(x[-1])} Prozent" for n, x in zip(namen, reihen)))}" data-l="{l}" data-r="{W - r}">{g}'
                f'<text x="{l}" y="{H - 10}" font-size="13" fill="#57616A">{kz(monate[0])}</text><text x="{W - r}" y="{H - 10}" font-size="13" fill="#57616A" text-anchor="end">{kz(monate[-1])}</text>'
                f'<line class="cur" x1="{W - r}" x2="{W - r}" y1="{ob}" y2="{H - un}" stroke="#14171A" stroke-dasharray="2 3"/>{li}</svg>')
    return bild(1056, 300, 96, "breit") + bild(380, 250, 86, "schmal") + f'<p class="small">Anteil {was} am Monatsende</p>'

# ---------- Bilder (Vorschaubild für geteilte Links, Grafiken der Spotlights), gleiche Gestaltung wie die Website
FARBE = {"ink": "#14171A", "mut": "#57616A", "line": "#DDE1E4", "e": "#17795A", "b": "#D9961A", "b2": "#F4E0B8", "g": "#C5392B", "o": "#D9DEE1", "n": "#7B858C"}
def _schrift(gr, gew=400, weite=100):
    from PIL import ImageFont
    f = ImageFont.truetype(os.path.join(DESIGN, "archivo.ttf"), round(gr)); f.set_variation_by_axes([gew, weite]); return f
def _kasten(d, x, y, g, s):
    x1, y1 = x + g - 1, y + g - 1
    if s == "n": d.rectangle([x, y, x1, y1], fill="#FFFFFF", outline=FARBE["n"], width=max(1, round(g / 9))); return
    d.rectangle([x, y, x1, y1], fill=FARBE["b2"] if s == "b" else FARBE[s])
    if s == "b": d.polygon([(x, y), (x1, y), (x, y1)], fill=FARBE["b"])
    if s == "g": d.line([(x, y1), (x1, y)], fill="#FFFFFF", width=max(1, round(g * .17)))
def _feld(d, x, y, breite, staende, g, a):
    pro = int((breite + a) // (g + a))
    for i, s in enumerate(staende): _kasten(d, x + i % pro * (g + a), y + i // pro * (g + a), g, s)
    return y + -(-len(staende) // pro) * (g + a) - a
def _logo(d, x, y, g):
    for i, s in enumerate("eeeo"): _kasten(d, x + i % 2 * round(g * .55), y + i // 2 * round(g * .55), round(g * .44), s)
    d.text((x + g * 1.35, y + g / 2), "DeliverPolitics", font=_schrift(g * 1.05, 800, 112), fill=FARBE["ink"], anchor="lm")
def _umbruch(d, text, font, breite):
    zeilen, z = [], ""
    for w in text.split():
        t = (z + " " + w).strip()
        if d.textlength(t, font=font) <= breite: z = t
        else: zeilen.append(z); z = w
    return zeilen + ([z] if z else [])

def og_bild(ziel, r):
    """Vorschaubild 1200 × 630 für geteilte Links: Werte und Kästchen des Hauptparlaments."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1200, 630), "#FFFFFF"); d = ImageDraw.Draw(im); I, M = FARBE["ink"], FARBE["mut"]
    _logo(d, 64, 52, 34)
    d.text((62, 112), "Versprochen. Gehalten?", font=_schrift(74, 800, 112), fill=I)
    d.text((64, 204), "Jedes Kästchen ist eine Zusage aus einem Wahlprogramm.", font=_schrift(28), fill=M)
    y = 262
    for p in r["parteien"]:
        d.line([(64, y), (1136, y)], fill=I, width=2)
        d.text((64, y + 16), p["name"], font=_schrift(27, 700), fill=I); d.text((62, y + 46), f'{p["rund"]} %', font=_schrift(74, 800, 80), fill=I)
        _feld(d, 300, y + 24, 836, [z["s"] for z in sortiert(p["z"])], 13, 3); y += 152
    d.text((64, 578), f'{r["titel"]}, Stand {r["std"]}', font=_schrift(24), fill=M); d.text((1136, 578), DOMAIN, font=_schrift(24, 700), fill=I, anchor="ra")
    im.save(ziel, optimize=True); os.chmod(ziel, 0o644)

def befund_bild(ziel, b, punkte, r, fmt):
    """Grafik zu einem Spotlight: 'quadrat' 1080 × 1080, 'story' 1080 × 1920, 'quer' 1200 × 630. punkte: [(Punkt, Partei, Stand)]."""
    from PIL import Image, ImageDraw
    W, H = {"quadrat": (1080, 1080), "story": (1080, 1920), "quer": (1200, 630)}[fmt]
    quer = fmt == "quer"; R = 64; I, M = FARBE["ink"], FARBE["mut"]
    im = Image.new("RGB", (W, H), "#FFFFFF"); d = ImageDraw.Draw(im)
    oben = 60 if fmt != "story" else 200; unten = H - (52 if fmt != "story" else 260)
    _logo(d, R, oben, 32)
    d.text((W - R, oben + 16), f'Spotlight, {b["monat"]}', font=_schrift(26, 600), fill=M, anchor="rm")
    # Fuß: Werte am Ende des Monats, mit Kästchen (im Querformat nur die Zahlen)
    ki = r["monate"].index(b["stand"]); zu = {p["name"]: sorted((z["h"][ki] for z in p["z"]), key=ORDN.index) for p in r["parteien"]}
    werte = sorted(((n, s.count("e"), len(s), s) for n, s in zu.items()), key=lambda x: -x[1] / x[2])
    zst = f'{r["titel"]}, Stand {de(stichtag_str(b["stand"]))}'
    d.text((R, unten), zst, font=_schrift(24), fill=M, anchor="ls"); d.text((W - R, unten), DOMAIN, font=_schrift(24, 700), fill=I, anchor="rs")
    if quer:
        y = unten - 92; d.line([(R, y), (W - R, y)], fill=I, width=2); x = R
        for n, a, g, _ in werte:
            t = f"{pz(a, g)} %"; d.text((x, y + 50), t, font=_schrift(38, 800, 80), fill=I, anchor="ls"); x += d.textlength(t, font=_schrift(38, 800, 80)) + 12
            t = f"{n}, {a} von {g} Zusagen erfüllt"; d.text((x, y + 49), t, font=_schrift(24), fill=I, anchor="ls"); x += d.textlength(t, font=_schrift(24)) + 40
        fuss = y
    else:
        g, a = (11, 3) if fmt == "quadrat" else (14, 3); breite = W - 2 * R - 230
        hoehen = [max(96, -(-len(s) // int((breite + a) // (g + a))) * (g + a)) + 34 for *_, s in werte]
        y = fuss = unten - 46 - sum(hoehen)
        for (n, kk, ges, s), h in zip(werte, hoehen):
            d.line([(R, y), (W - R, y)], fill=I if y == fuss else FARBE["line"], width=2)
            d.text((R, y + 14), n, font=_schrift(25, 700), fill=I); d.text((R - 2, y + 42), f"{pz(kk, ges)} %", font=_schrift(62, 800, 80), fill=I); _feld(d, R + 230, y + 20, breite, s, g, a); y += h
    sp = 2 if quer and len(punkte) > 1 else 1; sw = (W - 2 * R - (sp - 1) * 48) / sp
    def male(d, y, k):
        fh, ft, fx = _schrift(80 * k, 800, 108), _schrift(40 * k, 700), _schrift(32 * k)
        for z in _umbruch(d, b["titel"], fh, W - 2 * R): d.text((R - 2, y), z, font=fh, fill=I); y += round(fh.size * 1.1)
        y += round(36 * k); yz = yu = y; q = round(40 * k)
        for i, (pt, partei, s) in enumerate(punkte):
            if i % sp == 0 and i: yz = yu + round(34 * k)
            x = R + i % sp * (sw + 48); yy = yz; _kasten(d, x, yy + 3, q, s); tx = x + q + round(20 * k)
            for z in _umbruch(d, pt["titel"], ft, x + sw - tx): d.text((tx, yy), z, font=ft, fill=I); yy += round(ft.size * 1.22)
            for z in _umbruch(d, f'{partei}. {pt["text"]}', fx, x + sw - tx): d.text((tx, yy + 4), z, font=fx, fill=M); yy += round(fx.size * 1.32)
            yu = max(yu, yy)
        return yu
    # größte Schrift, mit der der Inhalt zwischen Kopf und Fuß passt
    kopf = oben + 62; platz = fuss - kopf - 24; probe = ImageDraw.Draw(Image.new("RGB", (W, H)))
    for k in [x / 100 for x in range(130 if fmt == "story" else 110, 39, -3)]:
        hoehe = male(probe, 0, k)
        if hoehe <= platz: break
    male(d, kopf + (platz - hoehe) // 2, k)
    im.save(ziel, optimize=True); os.chmod(ziel, 0o644)

STICHTAG_UEBER = {}   # Parlament -> abweichender Stichtag (JJJJ-MM-TT), z. B. für ein neu aufgenommenes Land mit Stand mitten im Monat
CAPNAME = {1: "Wirtschaftspolitik & Steuern", 2: "Bürgerrechte", 3: "Gesundheit", 4: "Landwirtschaft", 5: "Arbeit", 6: "Bildung", 7: "Umwelt & Klima", 8: "Energie",
           9: "Migration", 10: "Verkehr", 12: "Recht & Kriminalität", 13: "Soziales & Rente", 14: "Wohnen & Stadtentwicklung", 15: "Wirtschaft, Finanzmarkt & Sport",
           16: "Verteidigung", 17: "Wissenschaft & Technologie", 18: "Außenhandel", 19: "Außenpolitik & Europa", 20: "Staat & Verwaltung",
           21: "Denkmäler & öffentliche Flächen", 23: "Kultur"}
# Hinweis zum Stand für ein Land, dessen Regierung erst kurz im Amt ist (Sachsen-Anhalt: Amtsantritt 08.12.2026)
STANDNOTE = {"sachsen-anhalt-9": "Die Landesregierung ist erst seit dem 08.12.2026 im Amt, am Stichtag also drei Wochen. Fristen laufen ab diesem Tag (E21). "
                                 "Dass fast alle Zusagen ohne Beleg sind, liegt daran, dass in dieser Zeit kaum Rechtsakte entstanden sind. Das amtliche Vorschriftenverzeichnis des Landes (Stand 28.12.2026) führt seit dem 08.12.2026 "
                                 "noch keine Vorschrift der neuen Regierung; später veröffentlichte Erlasse werden nachgetragen. Jeder Eintrag „kein Beleg“ gilt für den Stand vom 29.12.2026."}
# Warum es keinen eigenen Wert für Kernversprechen gibt, je Parlament
KGRUND = {"baden-wuerttemberg-18": "Für Baden-Württemberg gibt es nur den Index Gesamtprogramm. Die Wahlprogramme enthalten keine Kurzfassung, aus der sich Kernversprechen ergeben",
          "sachsen-anhalt-9": "Für Sachsen-Anhalt gibt es nur den Index Gesamtprogramm. Das Regierungsprogramm fasst sich nicht selbst zusammen, ein eigener Wert für Kernversprechen wird deshalb nicht ausgewiesen"}
KQUELLE = {"DE-BT21-CDUCSU": "Kurzfassung des Programms", "DE-BT21-SPD": "Einleitung „Worauf es jetzt ankommt“ (S. 5) und „Unser Versprechen“ (S. 66)",
           "DE-RP19-CDU": "Kurzprogramm (S. 6 bis 11)", "DE-RP19-SPD": "Einleitung (S. 5 bis 8) und Zukunftsversprechen (S. 10 bis 12)"}

def lauf(MONTH, OUT):
    """Rechnet das eingestellte Parlament aus, schreibt dessen Ordner und gibt die Ergebnisse für die gemeinsamen Seiten zurück."""
    ST = STICHTAG_UEBER.get(PDIR) or stichtag_str(MONTH); STD = de(ST)
    rd = lambda f: list(csv.DictReader(open(os.path.join(D, f), encoding="utf-8-sig"))) if os.path.exists(os.path.join(D, f)) else []
    for cfg in IDX.values():  # Kopien der Wahlprogramme
        quelle = os.path.join(BASE, cfg["pdf"]); os.makedirs(os.path.dirname(os.path.join(OUT, cfg["pdf"])), exist_ok=True)
        if os.path.exists(quelle): shutil.copyfile(quelle, os.path.join(OUT, cfg["pdf"]))
        else: print("Hinweis – Programmkopie fehlt:", cfg["pdf"])
    items, tzs, ih, kh = load()
    ixids = {c["index_id"] for c in IDX.values()}
    items = [i for i in items if i["index_id"] in ixids]; iset = {i["item_id"] for i in items}
    tzs = [t for t in tzs if t["item_id"] in iset]
    kh = {k: v for k, v in kh.items() if k[0] in ixids or (k[0].endswith("-KERN") and k[0][:-5] in ixids)}
    months = sorted({m for (_, m) in kh if m <= MONTH})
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
    KV = [k for k in rd("kernversprechen.csv") if k["index_id"][:-5] in ixids]; KERNSET = {k["tz_id"] for k in KV}
    CAP = {r["tz_id"]: int(r["cap_major"]) for r in rd("themen_cap.csv") if r["tz_id"] in {t["tz_id"] for t in tzs}}; THEMEN_DA = bool(CAP)
    ZUST = {r["tz_id"]: r for r in rd("zustaendigkeit.csv")}
    RANG = {"bgbl": 0, "drucksache": 1, "amtlich": 2}; QURL = {}   # beste amtliche Quelle je Zusage
    for r in sorted(rd("quellen.csv"), key=lambda r: RANG.get(r["art"], 9)):
        if r["url"] and r["art"] in RANG: QURL.setdefault(r["tz_id"], (r["url"], r["fundstelle"]))
    def zust_hinweis(tid, offen):
        """„Wer entscheidet?“ (E41) nur bei Zusagen, die das Parlament nicht allein einlösen kann; ändert keinen Status."""
        z = ZUST.get(tid)
        if not z or z["zustaendigkeit"] == "Land": return ""
        eig, andere = ("Bund", "EU oder Länder") if HAUPT else ("Land", "Bund oder EU")
        kopf = f"{eig} und {andere} gemeinsam." if z["zustaendigkeit"] == "gemeinsam" else f"Allein {andere}."
        nz = ""
        if offen and z["zustaendigkeit"] == "Bund_EU":
            nz = (f' <b>Nicht erfüllbar:</b> Darüber entscheidet nach geltendem Recht allein {"die EU oder die Länder" if HAUPT else "der Bund oder die EU"}. '
                  f'Die {"Bundesregierung" if HAUPT else "Landesregierung"} kann es nicht selbst beschließen, nur {"im Rat" if HAUPT else "im Bundesrat"} darauf hinwirken. Beschließt die zuständige Ebene es doch, zählt die Zusage als erfüllt.')
        return f'<dt>Wer entscheidet?</dt><dd>{kopf} {e(z["rechtsgrundlage"])}.{nz} Der Stand wird nach dem Prüfmaßstab bestimmt; die Zuständigkeit ändert ihn nicht.</dd>'
    # Reihenfolge überall: Partei mit dem höheren Wert zuerst
    ORD = sorted(IDX, key=lambda q: -float(kh[(IDX[q]["index_id"], MONTH)]["actual_exact"]))
    ITEM = {i["item_id"]: i for i in items}
    # ---------- Alle Zusagen mit Stand, Verlauf und Beleg (Grundlage aller Seiten und der Datei zusagen.json)
    KL = {"ok": "e", "be": "b", "br": "g", "": "o"}
    def hstand(t, m):
        c = KL[status(t, ST if m == MONTH else stichtag_str(m))[1]]
        return "o" if c == "b" and m != MONTH else c   # „beschlossen“ ist nur für den aktuellen Stand erfasst
    Z = []; prev = {}
    for t in tzs:
        tid = t["tz_id"]; iid, nr = tid.rsplit("-", 1); lab, cl = status(t, ST); s = KL[cl]
        b = beleg(t, prev.get(iid, "")); prev[iid] = b.split(";")[0] if not b.startswith("Kein") else prev.get(iid, "")
        if s == "o" and ZUST.get(tid, {}).get("zustaendigkeit") == "Bund_EU": s, lab = "n", "offen, nicht erfüllbar"   # E41: zählt weiter als offen
        z = dict(id=tid, par=PDIR, p=ORD.index(pk(tid)), t=CAP.get(tid, 0), c=iid.lower(), x=gross(t["text_de"]), s=s, l=lab, h="".join(hstand(t, m) for m in months),
                 m=gross(t["pruefmassstab"]), a=b, u=f"vorhaben/{iid.lower()}.html#{nr.lower()}", tz=t)
        if tid in KERNSET: z["k"] = 1
        if t["typ_zusage"] == "Bestand":
            z["b"] = 1
            if s == "g": z["d"] = t["entfallen_ab"]
        elif s in "eb" and t["erfuellt_ab"]: z["d"] = t["erfuellt_ab"]
        elif s == "g": z["d"] = t["entfallen_ab"] or t["frist"]
        if tid in QURL: z["q"] = [QURL[tid][0], QURL[tid][1] or "Amtliche Quelle"]
        Z.append(z)
    ZM = {z["id"]: z for z in Z}
    parteien = []
    for i, q in enumerate(ORD):
        cfg = IDX[q]; zl = [z for z in Z if z["p"] == i]; k = kh[(cfg["index_id"], MONTH)]; kid = cfg["index_id"] + "-KERN"
        reihe = [float(kh[(cfg["index_id"], m)]["actual_exact"]) for m in months]
        n_e = sum(z["s"] == "e" for z in zl)
        if n_e != int(k["erfuellt"]) or any(sum(z["h"][j] == "e" for z in zl) != int(kh[(cfg["index_id"], m)]["erfuellt"]) for j, m in enumerate(months)):
            raise SystemExit(f"Abbruch – Zahl der erfüllten Zusagen weicht von kpi_history.csv ab: {PDIR}, {cfg['name']}")
        kr = [dict(x, z=ZM[x["tz_id"]]) for x in KV if x["index_id"] == kid]; kr.sort(key=lambda x: (ORDN.index(x["z"]["s"]), x["kv_id"]))
        parteien.append(dict(cfg, q=q, i=i, z=zl, k=n_e, n=len(zl), rund=k["actual"], kpi=float(k["actual_exact"]), reihe=reihe, B=sum("b" in z for z in zl),
                             akt=[x for x in items if x["item_id"].startswith(q + "-") and x["status"] == "aktiv"], aus=[x for x in items if x["item_id"].startswith(q + "-") and x["status"] != "aktiv"],
                             kern=dict(rows=kr, n=len(kr), k=sum(x["z"]["s"] == "e" for x in kr), rund=kh[(kid, MONTH)]["actual"], reihe=[float(kh[(kid, m)]["actual_exact"]) for m in months]) if KERN and kr else None))
    a_, n_ = (dt.date.fromisoformat(x) for x in (WAHLTAG, NAECHSTE_WAHL)); s_ = dt.date.fromisoformat(ST)
    vorbei = (s_.year - a_.year) * 12 + s_.month - a_.month - (1 if s_.day < a_.day else 0); gesamt = (n_.year - a_.year) * 12 + n_.month - a_.month
    R = dict(P=PARL, dir=PDIR, name=PARL["name"], titel="Bundestag" if HAUPT else PARL["name"], ebene="Bundestag" if HAUPT else "Landtag " + PARL["name"], parteien=parteien, Z=Z, ZM=ZM, monate=months, month=MONTH, st=ST, std=STD,
             zeit=(vorbei, gesamt), kh=kh, kern=KERN, themen=THEMEN_DA)
    NAVK = "bund" if HAUPT else "laender"; stand = f"Stand {STD}"; werte = ", ".join(f'{p["name"]} {p["rund"]} %' for p in parteien); namen = " und ".join(p["name"] for p in parteien)
    json.dump(dict(name=R["titel"], parteien=[[p["name"], p["slug"]] for p in parteien], themen={str(t): CAPNAME[t] for t in sorted(set(CAP.values()))}, kapitel={x["item_id"].lower(): x["title_de"] for x in items if x["status"] == "aktiv"},
                   monate=months, z=[{k: v for k, v in z.items() if k not in ("id", "par", "tz")} for z in Z]),
              open(os.path.join(OUT, PDIR, "zusagen.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

    def kopf(tab, h1=None):
        tabs = "".join(f'<a href="~/{PDIR}/{f}.html"{" aria-current=\"page\"" if f == tab else ""}>{t}</a>' for f, t in (("index", "Überblick"), ("zusagen", "Alle Zusagen"), ("verlauf", "Verlauf")))
        return (f'<h1>{R["titel"]}</h1><p class="sub">Wahl am {de(WAHLTAG)}. {vorbei} von {gesamt} Monaten der Wahlperiode sind vorbei. {stand}.</p>'
                f'<nav class="tabs" aria-label="Bereiche {e(R["titel"])}">{tabs}</nav>')
    notiz = f'<p class="hinweis"><b>Zum Stand:</b> {e(STANDNOTE[PDIR])}</p>' if PDIR in STANDNOTE else ""

    # ---------- Überblick
    def karte(p):
        i = p["i"]; d = p["reihe"][-1] - p["reihe"][0]; kr = p["kern"]
        cnt = "".join(f'<li><a href="~/{PDIR}/zusagen.html?partei={p["slug"]}&amp;stand={STAND_URL[s]}"><i class="{s}"></i>{n} {STAND[s]}</a></li>' for s, n in zaehl(p["z"]))
        orig = f', <a href="{e(p["url"])}" rel="noopener">Original bei {e(p["url_label"])}</a>' if p["url"] else ""
        return (f'<section><h2>{e(p["name"])}</h2><div class="n2"><span class="num">{p["rund"]} %</span><span class="small">{p["k"]} von {p["n"]} Zusagen erfüllt<br>{"+" if d >= 0 else "−"}{pct(abs(d))} Punkte seit der Wahl</span></div>'
                f'{feld(p["z"], p["name"], PDIR, p=i)}<ul class="cnt">{cnt}</ul><p class="facts">'
                + (f'<a href="~/{PDIR}/kernversprechen.html#{p["slug"]}">Kernversprechen</a>, von der Partei selbst herausgestellt: {kr["k"]} von {kr["n"]} erfüllt. ' if kr else "")
                + f'{p["prog"].split()[0]}: <a href="~/{p["pdf"]}">Kopie als PDF</a>{orig}.</p></section>')
    def zelle(zl, p, name, **f):
        if not zl: return f'<div class="cell" data-p="{e(p["name"])}"><span class="small">keine Zusage</span></div>'
        return (f'<div class="cell" data-p="{e(p["name"])}">{feld(zl, f"{name}, {p["name"]}", PDIR, p=p["i"], **f)}<span class="small">{sum(z["s"] == "e" for z in zl)} von {len(zl)}</span></div>')
    th = ""
    if THEMEN_DA:
        nt = collections.Counter(z["t"] for z in Z); folge = sorted((t for t in nt if t), key=lambda t: (-nt[t], CAPNAME[t]))
        zeilen = "".join(f'<div class="tr sp{len(parteien)}"><a class="tn" href="~/{PDIR}/zusagen.html?thema={t}">{e(CAPNAME[t])}</a>'
                         + "".join(zelle([z for z in p["z"] if z["t"] == t], p, CAPNAME[t], t=t) for p in parteien) + "</div>" for t in folge)
        th = (f'<section class="nach" id="themen" data-o="thema"><h2>Thema für Thema</h2><div class="tr hd sp{len(parteien)}"><span>Thema</span>{"".join(f"<span>{e(p["name"])}</span>" for p in parteien)}</div>{zeilen}'
              f'<p class="small">Themen nach dem Codebuch des Comparative Agendas Project, sortiert nach der Zahl der Zusagen. Jede Zusage wurde zweifach unabhängig zugeordnet (Übereinstimmung {CAP_UEB[PDIR]} %); Themen ändern keinen Wert (<a href="~/so-messen-wir.html#e38">E38</a>). Bei unter 5 Zusagen sagt der Anteil wenig.</p></section>')
    def kapitel(p):
        r = "".join(f'<div class="tr eins"><a class="tn" href="~/{PDIR}/vorhaben/{it["item_id"].lower()}.html">{e(it["title_de"])}</a>{zelle([z for z in p["z"] if z["c"] == it["item_id"].lower()], p, it["title_de"], c=it["item_id"].lower())}</div>' for it in p["akt"])
        a = p["aus"]
        ausn = "" if not a else ("Das Kapitel " if len(a) == 1 else "Die Kapitel ") + ", ".join(f'„{e(x["title_de"])}“' for x in a) + (" enthält keine wertbare Zusage und ist" if len(a) == 1 else " enthalten keine wertbare Zusage und sind") + " deshalb nicht aufgeführt."
        return f'<div class="tr hd">{e(p["name"])}</div>{r}' + (f'<p class="small">{ausn}</p>' if ausn else "")
    kap = f'<section class="nach" id="kapitel" data-o="kapitel"><h2>Kapitel für Kapitel</h2>{"".join(kapitel(p) for p in parteien)}</section>'
    grund = (f'<section class="text" id="programmgrundlage"><h2>Worauf die Zahlen beruhen</h2><ul>' + "".join(f'<li><b>{e(p["name"])}:</b> {proglink(p, "~/")}. {e(p["basis"])}</li>' for p in parteien) + "</ul>"
             + ("" if KERN else f'<p>{KGRUND.get(PDIR, "Für " + e(R["name"]) + " sind die Kernversprechen noch nicht ausgewertet; bisher gibt es nur den Index Gesamtprogramm")} (<a href="~/so-messen-wir.html#e36">E36</a>).</p>')
             + f'<details><summary>Warum manche konkreten Vorhaben nicht zählen</summary>{w_hinweis(PDIR)}<p>Regeln: <a href="~/so-messen-wir.html#teilzusage">Was als Zusage zählt</a> (E5, E29).</p></details></section>')
    seite(OUT, f"{PDIR}/index.html", f'{R["titel"]}, {PARL["wahlperiode"]}. Wahlperiode', f'{PARL["langname"]}, {PARL["wahlperiode"]}. Wahlperiode: {werte} der Zusagen aus dem eigenen Wahlprogramm erfüllt ({stand}), nach Themen und Kapiteln, jede mit Beleg.',
          f'{kopf("index")}{notiz}<div class="two z{len(parteien)}">{"".join(karte(p) for p in parteien)}</div><div id="tafel" data-par="{PDIR}"{" data-kern" if KERN else ""}>{th}{kap}</div>{grund}'
          + zitat(f'DeliverPolitics ({MONTH[:4]}): {e(R["ebene"])}, {PARL["wahlperiode"]}. Wahlperiode. ' + "; ".join(f'{e(p["name"])} {p["k"]} von {p["n"]} Zusagen des Wahlprogramms erfüllt ({p["rund"]} %)' for p in parteien) + f'. {stand}. {DOMAIN}/{PDIR}/'), NAVK)

    # ---------- Alle Zusagen (vollständige Liste; das Skript ergänzt Suche und Filter)
    TIT = {i_["item_id"].lower(): i_["title_de"] for i_ in items}
    ort = lambda z, mit=False: f'{parteien[z["p"]]["name"]}, {TIT[z["c"]]}' + (", Kernversprechen" if z.get("k") else "")
    seite(OUT, f"{PDIR}/zusagen.html", f'Alle Zusagen, {R["titel"]}', f'Alle {len(Z)} Zusagen von {namen} ({R["ebene"]}) mit Stand, Prüfmaßstab und Beleg, filterbar nach Thema, Kapitel und Stand ({stand}).',
          f'{kopf("zusagen")}<div id="liste" data-par="{PDIR}"><p class="lade" role="status">Die Zusagen werden geladen.</p><div class="stat">'
          + "".join(f'<h2 class="hits">{e(p["name"])}, {zus(p["n"])}</h2><ul class="list">{"".join(zeile(z, ort=ort(z)) for z in p["z"])}</ul>' for p in parteien) + "</div></div>", NAVK)

    # ---------- Verlauf
    bald = sorted((z for z in Z if z["s"] == "b"), key=lambda z: (z.get("d") or "9", z["id"]))
    R["neu"] = neu = sorted((z for z in Z if z.get("d") and z["s"] in "eg"), key=lambda z: (z["d"], z["id"]), reverse=True)
    vf = "".join(f'<section><h2>{e(p["name"])}</h2><div class="n2"><span class="num">{p["rund"]} %</span><span class="small">{p["k"]} von {p["n"]} Zusagen erfüllt</span></div>{feld(p["z"], p["name"], PDIR, p=p["i"], v=1)}</section>' for p in parteien)
    seite(OUT, f"{PDIR}/verlauf.html", f'Verlauf, {R["titel"]}', f'Wie sich der Anteil erfüllter Zusagen von {namen} ({R["ebene"]}) seit der Wahl verändert hat, was demnächst wirksam wird und was sich zuletzt geändert hat ({stand}).',
          f'{kopf("verlauf")}{notiz}<div id="verlauf" data-par="{PDIR}"><div class="time" hidden><button type="button" class="btn">Abspielen</button><input type="range" min="0" max="{len(months) - 1}" value="{len(months) - 1}" aria-label="Monat"><output>{mname(MONTH)}</output></div>'
          f'<div class="two z{len(parteien)}">{vf}</div>{kurve([p["name"] for p in parteien], [p["reihe"] for p in parteien], months)}</div>'
          f'<div class="duo"><section><div class="sec"><h2>Demnächst wirksam</h2></div>' + (f'<ul class="news">{"".join(zeile(z, True, parteien[z["p"]]["name"]) for z in bald)}</ul>' if bald else '<p class="empty">Derzeit ist keine Zusage beschlossen, die noch nicht gilt.</p>')
          + f'</section><section><div class="sec"><h2>Zuletzt geändert</h2></div>' + (f'<ul class="news">{"".join(zeile(z, True, parteien[z["p"]]["name"]) for z in neu[:8])}</ul><a class="more" href="~/neu.html?parlament={PDIR}">Alle Änderungen</a>' if neu else '<p class="empty">Seit der Wahl hat sich noch nichts geändert.</p>') + "</section></div>", NAVK)

    # ---------- Kernversprechen (E36)
    if KERN:
        NICHT = rd("kernversprechen_nicht_gezaehlt.csv"); KP = sorted(parteien, key=lambda p: (-p["kern"]["k"] / p["kern"]["n"], p["name"]))
        def kteil(p):
            kr = p["kern"]; zl = [x["z"] for x in kr["rows"]]; nicht = [x for x in NICHT if x["index_id"] == p["index_id"] + "-KERN"]; gesehen = set(); li = ""
            for x in kr["rows"]:
                s = x["z"]["s"]; a = f'<span id="{p["slug"]}-{STAND_URL[s]}"></span>' if s not in gesehen else ""; gesehen.add(s)
                li += zeile(x["z"], ort=f'Im Programm: {x["seite"]}' + (", Bestand" if x["z"].get("b") else ""), text=gross(x["satz"]), zusatz=("" if x["z"]["x"].rstrip(".").lower() == x["satz"].rstrip(".").lower() else f'<span class="wo">Zusage: {e(x["z"]["x"])}</span>') + a)
            return (f'<section class="kern" id="{p["slug"]}"><div class="sec"><h2>{e(p["name"])}</h2><span class="small">{stand}</span></div><div class="row"><div class="r"><div class="num">{kr["rund"]} %</div><span>{kr["k"]} von {kr["n"]} erfüllt</span></div>'
                    f'{feld(zl, "Kernversprechen " + p["name"], PDIR, p=p["i"], k=1)}</div><p class="small">Grundlage: {KQUELLE.get(p["index_id"], "zusammenfassende Abschnitte des Programms")}, {proglink(p, "~/")}. Im ganzen Programm sind {p["rund"]} % erfüllt.</p><ul class="list">{li}</ul>'
                    f'<details><summary>{len(nicht)} Sätze, die nicht als Kernversprechen zählen, mit Grund</summary><dl class="paar">{"".join(f"<dt>{e(x["satz"])}</dt><dd>{e(x["grund"].replace("Teilzusage", "Zusage"))}</dd>" for x in nicht)}</dl></details></section>')
        seite(OUT, f"{PDIR}/kernversprechen.html", f'Kernversprechen, {R["titel"]}', "Kernversprechen, von den Parteien selbst herausgestellt: " + ", ".join(f'{p["name"]} {p["kern"]["k"]} von {p["kern"]["n"]} erfüllt' for p in KP) + f" ({stand}).",
              f'<nav class="crumb" aria-label="Pfad"><a href="~/{PDIR}/index.html">{R["titel"]}</a></nav><h1>Kernversprechen</h1><p class="sub">Was jede Partei selbst als Kern ihres Programms herausgestellt hat und was daraus geworden ist.</p>{KEY}{"".join(kteil(p) for p in KP)}'
              f'<section class="text"><div class="sec"><h2>Verlauf</h2></div>{kurve([p["name"] for p in KP], [p["kern"]["reihe"] for p in KP], months, "erfüllter Kernversprechen")}</section>'
              f"""<section class="text"><div class="sec"><h2>So werden die Kernversprechen bestimmt</h2></div><ul>
<li><b>Die Partei wählt aus.</b> Grundlage sind die Abschnitte, mit denen sie ihr Programm selbst zusammenfasst: {"; ".join(f'bei der {e(p["name"])} {KQUELLE.get(p["index_id"], "zusammenfassende Abschnitte")}' for p in KP)}.</li>
<li><b>Nur genannte Maßnahmen zählen.</b> Ein Satz zählt, wenn er selbst eine prüfbare Maßnahme nennt. Ziele ohne Maßnahme wie „günstige Energiepreise“ oder „stabile Rente“ zählen nicht als Kernversprechen; die zugehörigen Maßnahmen zählen im Gesamtprogramm.</li>
<li><b>Ein Satz, mehrere Versprechen.</b> Nennt ein Satz mehrere Maßnahmen, zählt jede einzeln. Deshalb gibt es mehr Kernversprechen als Sätze.</li>
<li><b>Teil des Gesamtprogramms.</b> Jedes Kernversprechen ist eine Zusage des Gesamtprogramms, mit demselben Prüfmaßstab, Beleg und Stand. Hauptzahl bleibt das Gesamtprogramm.</li>
<li><b>Kleine Zahlen.</b> Bei wenigen Kernversprechen verändert schon eines den Wert deutlich.</li></ul>
<p>Regel und Begründung: <a href="~/so-messen-wir.html#e36">E36</a>. Liste als CSV: <a href="~/daten.html">Daten</a>.</p></section>""", NAVK)

    # ---------- Seiten der Vorhaben: ein Kapitel, alle Zusagen mit Prüfmaßstab und Beleg
    for p in parteien:
        for n_it, it in enumerate(p["akt"]):
            iid = it["item_id"]; slug = iid.lower(); zl = [z for z in p["z"] if z["c"] == slug]; ok = sum(z["s"] == "e" for z in zl); h0 = ih[(iid, months[0])]; h1 = ih[(iid, MONTH)]
            if int(h1["erfuellt"]) != ok or int(h1["gesamt"]) != len(zl): raise SystemExit(f"Abbruch – {iid}: Werte weichen von item_history.csv ab")
            ber = ""
            for z in zl:
                nr = z["id"].rsplit("-", 1)[1]; merk = [x for x, an in (("Kernversprechen", z.get("k")), ("Bestand", z.get("b"))) if an]
                bel = e(z["a"])
                if "q" in z:  # amtliche Quelle: im Belegtext verlinken, wenn die Fundstelle dort steht, sonst darunter
                    lk = f'<a href="{e(z["q"][0])}" rel="noopener">{e(z["q"][1])}</a>'; f_ = re.search(re.escape(e(z["q"][1])) + r"(?!\w)", bel)
                    bel = bel[:f_.start()] + lk + bel[f_.end():] if f_ else f"{bel}<br>{lk}"
                ber += (f'<article class="zus" id="{nr.lower()}"><i class="{z["s"]}"></i><div><h2>{e(z["x"])}</h2><p class="small">{e(gross(z["l"]))}. {iid} {nr}{", " + ", ".join(merk) if merk else ""}</p>'
                        f'<dl><dt>Wann gilt sie als erfüllt?</dt><dd>{e(z["m"])}</dd><dt>Beleg</dt><dd>{bel}</dd>{zust_hinweis(z["id"], z["s"] in "on")}</dl></div></article>')
            vor = p["akt"][n_it - 1] if n_it else None; nxt = p["akt"][n_it + 1] if n_it + 1 < len(p["akt"]) else None
            seite(OUT, f"{PDIR}/vorhaben/{slug}.html", f'{iid} {it["title_de"]}', f'{iid} {it["title_de"]} ({p["name"]}): {ok} von {len(zl)} Zusagen erfüllt ({stand}), mit Prüfmaßstab und Beleg je Zusage.',
                  f'<nav class="crumb" aria-label="Pfad"><a href="~/{PDIR}/index.html">{R["titel"]}</a><a href="~/{PDIR}/zusagen.html?partei={p["slug"]}">{e(p["name"])}, alle Zusagen</a></nav><h1 class="lang">{e(it["title_de"])}</h1>'
                  f'<p class="sub">{ok} von {zus(len(zl))} aus diesem Kapitel {"ist" if ok == 1 else "sind"} erfüllt{"" if (int(h0["erfuellt"]), int(h0["gesamt"])) == (ok, len(zl)) else f", zu Beginn der Wahlperiode waren es {h0["erfuellt"]}"}. {stand}.</p>'
                  f'<div class="gross">{feld(zl, it["title_de"], PDIR, c=slug)}</div><p class="small">Vorhaben {iid}. <a href="~/{p["pdf"]}">Kapitel im {p["prog"].split()[0]} nachlesen</a> (PDF, {e(it["fundstelle"])})</p>{ber}'
                  f'<p class="small ende">Der Prüfmaßstab stand fest, bevor wir nach Belegen gesucht haben. Es zählt der Tag, ab dem eine Vorschrift gilt, nicht der Beschluss. Mit „Bestand“ sagt eine Partei zu, etwas beizubehalten; das zählt als erfüllt, bis es gebrochen wird. <a href="~/so-messen-wir.html">So messen wir</a></p>'
                  + zitat(f'DeliverPolitics ({MONTH[:4]}): {e(p["name"])}, Vorhaben {iid} „{e(it["title_de"])}“, {ok} von {len(zl)} Zusagen erfüllt. {stand}. {DOMAIN}/{PDIR}/vorhaben/{slug}.html')
                  + '<nav class="weiter" aria-label="Weitere Kapitel">' + (f'<a class="btn" href="~/{PDIR}/vorhaben/{vor["item_id"].lower()}.html">Voriges Kapitel: {e(vor["title_de"])}</a>' if vor else "<span></span>")
                  + (f'<a class="btn" href="~/{PDIR}/vorhaben/{nxt["item_id"].lower()}.html">Nächstes Kapitel: {e(nxt["title_de"])}</a>' if nxt else "") + "</nav>", NAVK)

    # ---------- Spotlights dieses Parlaments (Entscheidung 02.12.2026: nie gemischt)
    BF = [b for b in json.load(open(os.path.join(D, "befunde.json"), encoding="utf-8")) if b.get("parlament", HP["parlament_id"]) == PDIR]
    R["bf"] = BF; R["spot"] = max((b for b in BF if b["stand"] <= MONTH), key=lambda b: b["id"], default=None)
    for b in BF:
        os.makedirs(os.path.join(OUT, "spotlight"), exist_ok=True)
        punkte = [(pt, parteien[ZM[pt["tz"]]["p"]]["name"], ZM[pt["tz"]]["s"]) for pt in b["punkte"]]
        for fmt in ("quadrat", "story", "quer"): befund_bild(os.path.join(OUT, "spotlight", f'{b["id"]}-{fmt}.png'), b, punkte, R, fmt)
        w = []
        for p in sorted(parteien, key=lambda p: -float(kh[(p["index_id"], b["stand"])]["actual_exact"])):
            w.append(f'{p["name"]} {kh[(p["index_id"], b["stand"])]["actual"]} %' + (f' (Kernversprechen {kh[(p["index_id"] + "-KERN", b["stand"])]["actual"]} %)' if KERN else ""))
        izeile = f'Erfüllte Zusagen am {de(stichtag_str(b["stand"]))}: ' + ", ".join(w)
        ber = "".join(f'<article class="zus"><i class="{s}"></i><div><h2>{e(pt["titel"])}</h2><p class="small">{e(partei)}. {e(gross(ZM[pt["tz"]]["l"]))}</p><p>{e(pt["text"])}</p>'
                      f'<p><a data-z href="~/{PDIR}/{ZM[pt["tz"]]["u"]}">Zusage, Prüfmaßstab und Beleg</a></p></div></article>' for pt, partei, s in punkte)
        BT = [("linkedin", "LinkedIn", "Das Vorschaubild erscheint automatisch, oder Querformat anhängen", "quer"), ("instagram", "Instagram", "Mit dem quadratischen Bild; Links sind in Beiträgen nicht klickbar", "quadrat"),
              ("story", "Instagram-Story", "Mit dem Hochformat", "story"), ("whatsapp", "WhatsApp", "Das Vorschaubild erscheint automatisch", ""), ("status", "WhatsApp-Status", "Mit dem Hochformat", "story")]
        bt = b.get("beitraege") or {}
        for k, x in bt.items():  # Hajo, 02.01.2027: keine Symbole, keine Gedankenstriche; Prozentwerte müssen zur Monatsreihe passen
            if re.search("[\u2013\u2014\u2190-\u21ff\u2300-\u2bff\ufe0f\U0001f000-\U0001faff]", x): raise SystemExit(f'Spotlight {b["id"]}, {k}: Der Text enthält ein Symbol oder einen Gedankenstrich.')
            falsch = {int(n) for n in re.findall(r"(\d+)\s%", x)} - {int(kh[(p["index_id"], b["stand"])]["actual"]) for p in parteien}
            if falsch: raise SystemExit(f'Spotlight {b["id"]}, {k}: {falsch} % passt nicht zur Monatsreihe.')
        texte = "".join(f'<div class="teil"><label for="t-{k}"><b>{n}</b> {e(hin)}</label><textarea id="t-{k}" readonly rows="{min(20, sum(1 + len(x) // 95 for x in bt[k].split(chr(10))) + 1)}">{e(bt[k])}</textarea>'
                        + (f'<a class="small" href="~/spotlight/{b["id"]}-{bild}.png" download>Bild herunterladen</a>' if bild else "") + "</div>" for k, n, hin, bild in BT if bt.get(k))
        seite(OUT, f'spotlight/{b["id"]}.html', f'Spotlight {b["monat"]}: {b["titel"]}', f'Spotlight {b["monat"]}: {b["einleitung"]}',
              f'<nav class="crumb" aria-label="Pfad"><a href="~/spotlight.html">Spotlights</a><a href="~/{PDIR}/index.html">{R["titel"]}</a></nav><h1 class="lang">{e(b["titel"])}</h1><p class="sub">{e(b["einleitung"])}</p>{ber}'
              f'<p class="small ende">{e(izeile)}. Spotlights beschreiben, sie bewerten nicht. Ausgewählt wird nach <a href="~/spotlight.html#regeln">festen Regeln</a>.</p>'
              f'<section class="text" id="teilen"><div class="sec"><h2>Zum Teilen</h2></div><p><img src="~/spotlight/{b["id"]}-quer.png" alt="{e(b["titel"])}" width="1200" height="630" loading="lazy"></p>'
              f'<p class="fl">' + "".join(f'<a href="~/spotlight/{b["id"]}-{f}.png" download>{n}</a>' for f, n in (("quadrat", "Quadrat"), ("story", "Hochformat"), ("quer", "Querformat"))) + f"</p>{texte}</section>",
              "neu", f'spotlight/{b["id"]}-quer.png', f'{b["titel"]}. {izeile}', b.get("datum"))

    # ---------- Adressen der früheren Gestaltung (bis Januar 2027) weiterleiten
    Zs = f"~/{PDIR}/zusagen.html"
    for p in parteien:
        umleitung(OUT, f'{PDIR}/{p["slug"]}.html', f'{Zs}?partei={p["slug"]}', {**{u: f'{Zs}?partei={p["slug"]}&stand={u}' for u in STAND_URL.values()}, **{it["item_id"].lower(): f'~/{PDIR}/vorhaben/{it["item_id"].lower()}.html' for it in p["akt"]}})
    for f in ("gesamtprogramm", "mosaik"): umleitung(OUT, f"{PDIR}/{f}.html", f"~/{PDIR}/index.html")
    umleitung(OUT, f"{PDIR}/updates.html", f"~/neu.html?parlament={PDIR}", {"*": f"~/neu.html?parlament={PDIR}"})
    if THEMEN_DA: umleitung(OUT, f"{PDIR}/themen.html", f"~/{PDIR}/index.html#themen", {f"t{t}": f"{Zs}?thema={t}" for t in set(CAP.values())})
    return R

def gemeinsam(OUT, RS):
    """Seiten für alle Parlamente. RS: Ergebnisse von lauf(), Hauptparlament (Bund) zuerst."""
    H, LR = RS[0], RS[1:]; STD, MONTH = H["std"], H["month"]; stand = f"Stand {STD}"
    VOR = [r["name"] for r in LAENDER if r["status"] != "aktiv"]
    PREP = f'<p class="prep small">{" und ".join(VOR)} {"sind" if len(VOR) > 1 else "ist"} in Vorbereitung.</p>' if VOR else ""
    zeit = lambda r: f'{r["zeit"][0]} von {r["zeit"][1]} Monaten vorbei, Stand {r["std"]}'
    def tafel(r):
        return '<div class="pg">' + "".join(f'<div class="row"><div class="p">{e(p["name"])}</div><div class="r"><div class="num">{p["rund"]} %</div><span>{p["k"]} von {p["n"]}</span></div>{feld(p["z"], f"{p["name"]}, {r["titel"]}", r["dir"], p=p["i"])}</div>' for p in r["parteien"]) + "</div>"
    def land(r, h): return f'<div class="land"><h{h}><a href="~/{r["dir"]}/index.html">{e(r["name"])}</a></h{h}><span class="small">{zeit(r)}</span></div>{tafel(r)}'
    wer = {r["dir"]: [p["name"] for p in r["parteien"]] for r in RS}; ptitel = {r["dir"]: r["titel"] for r in RS}
    ort = lambda z: f'{wer[z["par"]][z["p"]]}, {ptitel[z["par"]]}'
    ALLE = sorted((z for r in RS for z in r["neu"]), key=lambda z: (z["d"], z["id"]), reverse=True)
    NEU = [z for z in ALLE if z["s"] == "e" and z["d"][:7] == MONTH]; spot = H["spot"]
    kurz = lambda r: ", ".join(f'{p["name"]} {p["rund"]} %' for p in r["parteien"])

    # ---------- Startseite
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": "DeliverPolitics", "alternateName": ["Deliver Politics", "DeliverPolitics Delivery Index", "Delivery Index"], "url": f"https://{DOMAIN}/", "inLanguage": "de"}]
    for r in RS:  # je Parlament ein Datensatz (schema.org) für Suchmaschinen
        P = r["P"]; nm = " und ".join(p["name"] for p in r["parteien"]); hp = r is H
        ld.append({"@context": "https://schema.org", "@type": "Dataset", "name": f'Delivery Index{"" if hp else " " + P["name"]} – Umsetzung der Wahlprogramme von {nm} ({P["wahlperiode"]}. Wahlperiode)',
                   "description": f'Monatlicher Index, wie viele Zusagen aus den Wahlprogrammen von {nm} ({r["ebene"]}) umgesetzt sind – jede Zusage mit Prüfmaßstab und amtlichem Beleg. ' + ", ".join(f'{p["name"]} {pct(p["kpi"])} %' for p in r["parteien"]) + f' (Stand {r["std"]}).',
                   "url": f"https://{DOMAIN}/" + ("" if hp else r["dir"] + "/"), "inLanguage": "de", "creator": {"@type": "Person", "name": "Hajo Warmbier"}, "temporalCoverage": f'{P["wahltag"]}/{r["st"]}',
                   "spatialCoverage": "Deutschland" if hp else P["name"], "isAccessibleForFree": True, "keywords": ["Wahlversprechen", "Wahlprogramm", r["ebene"]] + [p["name"] for p in r["parteien"]] + ["Umsetzung", "Delivery Index"],
                   "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"https://{DOMAIN}/daten/{f}"} for f in ("teilzusagen.csv", "kpi_history.csv", "kernversprechen.csv")]})
    jsonld = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>\n' for x in ld)
    nsatz = f'{zus(len(NEU))} {"wurde" if len(NEU) == 1 else "wurden"} wirksam' if NEU else "Keine Zusage wurde wirksam"
    seite(OUT, "index.html", "DeliverPolitics – Versprochen. Gehalten?", f'Versprochen. Gehalten? So viele Zusagen aus dem eigenen Wahlprogramm sind erfüllt ({stand}). Bund: {kurz(H)}' + "".join(f'; {r["name"]}: {kurz(r)}' for r in LR) + ". Jede Zusage mit Beleg.",
          f"""<h1>Versprochen.<br>Gehalten?</h1><p class="sub">Jedes Kästchen ist eine Zusage aus einem Wahlprogramm. Ist es grün, ist sie erfüllt. Tipp eines an und sieh dir den Beleg an.</p>{KEY}
<div class="sec"><h2><a href="~/{H["dir"]}/index.html">Bund</a></h2><span class="small">{zeit(H)}</span></div>{tafel(H)}
<div class="sec"><h2><a href="~/laender.html">Länder</a></h2><span class="small">Gemessen werden die Parteien der Regierung</span></div>{"".join(land(r, 3) for r in LR)}{PREP}
<section class="play" id="spiel" data-par="{H["dir"]}" aria-label="Schätz mal" aria-live="polite" hidden></section>
<div class="sec"><h2>Neu im {MONL[int(MONTH[5:]) - 1]}</h2><span class="small">{nsatz}</span></div>{f'<ul class="news">{"".join(zeile(z, True, ort(z)) for z in NEU)}</ul>' if NEU else ""}
<p class="fl mehr">{f'<a href="~/spotlight/{spot["id"]}.html">Spotlight {e(spot["monat"])} lesen</a>' if spot else ""}<a href="~/neu.html">Alle Änderungen</a></p>
<section class="how"><h2>So entsteht die Zahl</h2><p>Wir zerlegen jedes Wahlprogramm in einzelne, überprüfbare Zusagen. Für jede steht vorher fest, wann sie erfüllt ist. Gezählt wird, was geltendes Recht ist, und jede Zusage zählt gleich viel. <a href="~/so-messen-wir.html">Alle Regeln</a>, <a href="~/tour.html">Einführung in fünf Schritten</a></p></section>""", "", kopf=jsonld)

    # ---------- Länder
    seite(OUT, "laender.html", "Länder", "Länder im Delivery Index: " + "; ".join(f'{r["name"]}: {kurz(r)}' for r in LR) + ". Gemessen werden die Regierungsparteien nach denselben Regeln wie im Bund.",
          f"""<h1>Länder</h1><p class="sub">Was die Regierungsparteien in den Ländern versprochen haben und was davon gilt. Aufgenommen sind Länder, die 2026 gewählt haben.</p>{KEY}<div class="luft"></div>{"".join(land(r, 2) for r in LR)}{PREP}
<p class="small text">„In Vorbereitung“ heißt: Wir zerlegen die Wahlprogramme der Parteien, die die Landesregierung bilden, in überprüfbare Zusagen und prüfen sie gegen geltendes Recht. Gemessen werden nur die Regierungsparteien, nach denselben Regeln wie im Bund (<a href="~/so-messen-wir.html#e37">E37</a>). Die Werte erscheinen, sobald die Regierung gebildet und die Prüfung abgeschlossen ist.</p>""", "laender")

    # ---------- Neu: alle Änderungen nach Monat
    mon = {}
    for z in ALLE: mon.setdefault(z["d"][:7], []).append(z)
    chips = "".join(f'<button type="button" class="chip" data-par="{r["dir"]}" aria-pressed="false">{e(r["titel"])}</button>' for r in RS)
    seite(OUT, "neu.html", "Neu", f"Jede Zusage, die erfüllt oder gebrochen wurde oder deren Frist verstrichen ist, mit Datum und Beleg, Monat für Monat ({stand}).",
          f"""<h1>Neu</h1><p class="sub">Jede Zusage, die erfüllt oder gebrochen wurde oder deren Frist verstrichen ist, mit Datum. Neueste zuerst.</p>
<div id="neu"><div class="fil" role="group" aria-label="Parlament" hidden><button type="button" class="chip" data-par="" aria-pressed="true">Bund und Länder</button>{chips}</div>"""
          + "".join(f'<section class="monat" id="m{m}"><div class="sec"><h2>{mname(m)}</h2><span class="small">{zus(len(zl))}</span></div><ul class="news">{"".join(zeile(z, True, ort(z)) for z in zl)}</ul></section>' for m, zl in mon.items())
          + '<p class="empty" data-leer hidden>Hier hat sich seit der Wahl noch nichts geändert.</p><button type="button" class="btn frueher" hidden>Frühere Monate zeigen</button></div>'
          '<p class="small ende">Korrekturen und Änderungen der Regeln stehen unter <a href="~/so-messen-wir.html#korrekturen">So messen wir</a>.</p>', "neu")

    # ---------- Suche
    seite(OUT, "suche.html", "Suche", f"Suche in allen {sum(len(r["Z"]) for r in RS)} Zusagen der Wahlprogramme aus Bund und Ländern, mit Filter nach Parlament, Partei und Stand.",
          f"""<h1>Suche</h1><p class="sub">Durchsuche alle Zusagen aus Bund und Ländern.</p><div id="liste" data-par="{" ".join(r["dir"] for r in RS)}"><p class="lade" role="status">Die Zusagen werden geladen.</p>
<div class="stat"><p class="empty">Die Suche braucht JavaScript. Alle Zusagen stehen auch als Listen bereit:</p><ul class="fl">{"".join(f'<li><a href="~/{r["dir"]}/zusagen.html">{e(r["titel"])}</a></li>' for r in RS)}</ul></div></div>""", "suche")

    # ---------- Einführung in fünf Schritten (leicht verständliche Zusagen, Stand und Beleg kommen aus den Daten)
    TOUR_T = ["Umsatzsteuer auf Speisen in der Gastronomie 7 %", "Aktivrente: bis 2.000 €/Monat steuerfrei", "Einkommensgrenze für den Spitzensteuersatz deutlich erhöhen",
              "Bundestariftreuegesetz: Bundesaufträge nur an tarifzahlende Unternehmen", "Deutschlandticket gemeinsam mit den Ländern auskömmlich finanzieren", "Rentenniveau dauerhaft mindestens 48 %"]
    TZ = [z for z in H["Z"] if z["x"].rstrip(".") in TOUR_T]
    if len(TZ) != len(TOUR_T): print("Hinweis: Auswahl für die Einführung unvollständig:", len(TZ), "von", len(TOUR_T))
    bsp = (TZ or H["Z"])[0]
    th = collections.Counter(z["t"] for z in H["Z"])
    thl = "".join(f'<li><a href="~/{H["dir"]}/zusagen.html?thema={t}">{e(CAPNAME[t])}</a> {sum(z["s"] == "e" for z in H["Z"] if z["t"] == t)} von {n} erfüllt</li>' for t, n in sorted(th.items(), key=lambda x: -x[1]) if t and n >= 10)
    auswahl = [dict(x=z["x"], p=wer[H["dir"]][z["p"]], s=z["s"], l=z["l"], m=z["m"], a=z["a"]) for z in TZ]
    seite(OUT, "tour.html", "Einführung in fünf Schritten", "In fünf Schritten verstehen, wie DeliverPolitics misst: eine Zusage, die Prüfung, das Ergebnis, dein Thema.",
          f"""<h1>In fünf Schritten</h1><p class="sub">Eine Zusage, die Prüfung, das Ergebnis, dein Thema. Dauert etwa zwei Minuten.</p>
<div id="tour" data-z="{e(json.dumps(auswahl, ensure_ascii=False))}">
<section><h2 tabindex="-1">1. Eine Zusage</h2><p>Wahlprogramme bestehen aus Hunderten Sätzen. Wir zerlegen sie in einzelne, prüfbare Zusagen. Diese hier stammt von {"der <span data-f=p>" + e(wer[H["dir"]][bsp["p"]]) + "</span>"}. Was meinst du, gilt sie schon?</p><p class="pq" data-f="x">{e(bsp["x"])}</p><div class="bt" data-raten hidden><button type="button" class="btn" data-a="1">Schon erfüllt</button><button type="button" class="btn" data-a="0">Noch nicht erfüllt</button></div><p class="antwort" role="status"></p></section>
<section><h2 tabindex="-1">2. Die Prüfung</h2><p>Bevor wir nach Belegen suchen, legen wir fest, wann eine Zusage erfüllt ist.</p><p class="pq" data-f="x">{e(bsp["x"])}</p><dl><dt>Wann gilt sie als erfüllt?</dt><dd data-f="m">{e(bsp["m"])}</dd><dt>Beleg</dt><dd data-f="a">{e(bsp["a"])}</dd><dt>Stand</dt><dd data-f="l">{e(gross(bsp["l"]))}</dd></dl><p>Es zählt geltendes Recht. Warum eine Zusage nicht gelingt, ändert den Wert nicht: Gemessen wird Verlässlichkeit, nicht Schuld. Alle Parteien werden nach denselben Regeln geprüft.</p></section>
<section><h2 tabindex="-1">3. Das Ergebnis</h2><p>Für jede Zusage ein Kästchen. Der Anteil der grünen ist die Zahl. Tipp eines an und du siehst Prüfmaßstab und Beleg.</p>{tafel(H)}{KEY}<p class="small">{H["titel"]}, {stand}</p></section>
<section><h2 tabindex="-1">4. Dein Thema</h2><p>Was interessiert dich? Hier siehst du, was im Bund zu einem Thema zugesagt wurde und was davon gilt.</p><ul class="themen">{thl}</ul></section>
<section><h2 tabindex="-1">5. Selbst stöbern</h2><ul class="wege"><li><a href="~/{H["dir"]}/index.html">Alles zum Bund</a></li><li><a href="~/laender.html">Die Länder</a></li><li><a href="~/suche.html">Zusagen suchen</a></li><li><a href="~/so-messen-wir.html">Alle Regeln</a></li></ul><p class="small">Der nächste Stand kommt am Monatsende.</p></section>
<nav class="schritt" aria-label="Schritte" hidden><button type="button" class="btn" data-s="-1">Zurück</button><span role="status"></span><button type="button" class="btn" data-s="1">Weiter</button></nav></div>""", "")

    # ---------- Zahlen zum Teilen
    GEN = {"Grüne": "Grünen", "Linke": "Linken"}; kl = lambda t: re.sub("[^a-z0-9]+", "-", t.lower()).strip("-"); karten = ""
    for r in RS:
        kopf_ = f'{r["ebene"]}, {r["P"]["wahlperiode"]}. Wahlperiode'; url = f'https://{DOMAIN}/{r["dir"]}/'
        fuss = f"Quelle: DeliverPolitics, {url}. Gezählt wird der Anteil der Zusagen, die nach geltendem Recht erfüllt sind, jede Zusage zählt gleich. Methode: https://{DOMAIN}/so-messen-wir.html"
        PP = r["parteien"]; wahl = ([("Zusammen", PP)] if len(PP) > 1 else []) + [(p["name"], [p]) for p in PP]; opt = []
        for n, ps in wahl:
            txt = (f'Stand {r["std"]} ({kopf_}): ' + "; ".join(f'{p["name"]} {p["k"]} von {p["n"]} Zusagen erfüllt ({p["rund"]} %)' for p in ps) + f". {fuss}" if len(ps) > 1 else
                   f'Stand {r["std"]}: {ps[0]["k"]} von {ps[0]["n"]} Zusagen aus dem Wahlprogramm der {GEN.get(ps[0]["name"], ps[0]["name"])} sind erfüllt ({ps[0]["rund"]} %, {kopf_}). {fuss}')
            opt.append(dict(n=n, t=txt, f=f'deliverpolitics-{r["dir"]}-{"beide" if len(ps) > 1 else kl(n)}-{r["month"]}.png', p=[p["i"] for p in ps]))
        daten = dict(kopf=f'{kopf_}, Stand {r["std"]}', url=f'{DOMAIN}/{r["dir"]}/', wahl=opt, p=[dict(n=p["name"], r=p["rund"], k=p["k"], g=p["n"], s="".join(z["s"] for z in sortiert(p["z"]))) for p in PP])
        karten += (f'<section class="karte" data-d="{e(json.dumps(daten, ensure_ascii=False))}"><div class="sec"><h2>{e(r["titel"])}</h2><span class="small">Stand {r["std"]}</span></div><div class="fil" role="group" aria-label="Auswahl {e(r["titel"])}" hidden></div>'
                   f'<div class="bild">{tafel(r)}</div><p class="ztext">{e(opt[0]["t"])}</p><div class="bt" hidden><button type="button" class="btn" data-text>Text kopieren</button><button type="button" class="btn" data-bild>Als Bild speichern</button></div><p class="small" role="status"></p></section>')
    seite(OUT, "teilen.html", "Zahlen zum Teilen", f"Fertige Zahlen zum Weitergeben, als Text oder Bild, mit Stichtag, Quelle und Zahl der Zusagen ({stand}).",
          f'<h1>Zahlen zum Teilen</h1><p class="sub">Kopiere den Text oder speichere die Zahlen als Bild. Stichtag, Quelle und Zahl der Zusagen stehen immer dabei.</p><div id="teilen">{karten}</div><p class="small ende">Die Zahl ändert sich mit jedem Monatsupdate, deshalb steht das Datum immer dabei. <a href="~/so-messen-wir.html">So messen wir</a></p>', "")

    # ---------- So messen wir
    import markdown
    md = open(os.path.join(BASE, "tools", "entscheidungen.md"), encoding="utf-8").read(); md = re.sub(r"^# .*\n", "", md, count=1)
    htm = markdown.markdown(md, extensions=["tables"])
    htm = re.sub(r"<td>(E\d+)</td>", lambda m: f'<td><a href="#{m.group(1).lower()}">{m.group(1)}</a></td>', htm)  # Übersichtstabelle: Nummern verlinken
    vorn, _, teil_b = htm.partition("<h2>Teil B")
    if teil_b:  # Teil B: jede Entscheidung einklappbar
        st = re.split(r"(?=<h2>E\d+)", "<h2>Teil B" + teil_b); neu = [st[0]]
        for x in st[1:]:
            m = re.match(r"<h2>(E\d+)(.*?)</h2>(.*)", x, re.S)
            neu.append(f'<details class="dec" id="{m.group(1).lower()}"><summary>{m.group(1)}{m.group(2)}</summary>{m.group(3)}</details>')
        htm = vorn + "".join(neu)
    htm = re.sub(r"(</?h)([2-5])", lambda m: m.group(1) + str(int(m.group(2)) + 1), htm).replace("<table>", '<div class="tab"><table>').replace("</table>", "</table></div>")
    wl = "".join(f'<p><b>{e(r["name"])}:</b> {e(W_BEISPIEL[r["dir"]])} {e(W_ZAHLEN[r["dir"]])}</p>' for r in LR if r["dir"] in W_BEISPIEL)
    PA = [(p, r) for r in RS for p in r["parteien"]]; pn = lambda p, r: e(p["name"]) + ("" if r is H else f' ({e(r["name"])})')
    korr = open(os.path.join(BASE, "tools", "texte", "korrekturen.html"), encoding="utf-8").read()
    teile = [("kurz", "Kurzfassung"), ("teilzusage", "Was als Zusage zählt"), ("programmgrundlage", "Programmgrundlage"), ("bestand", "Bestandszusagen"), ("regelwerk", "Regelwerk"), ("korrekturen", "Korrekturen")]
    seite(OUT, "so-messen-wir.html", "So messen wir", "So messen wir: Regelwerk des Delivery Index – Zerlegung der Wahlprogramme, Prüfmaßstäbe, Zurechnung ab Wahltag, Korrekturen.",
          f"""<h1>So messen wir</h1><p class="sub">Gleiche Regeln für Bund und Länder. Oben die Kurzfassung, darunter das vollständige Regelwerk E1 bis E41 mit Begründungen.</p>
<nav class="inhalt" aria-label="Abschnitte">{"".join(f'<a href="#{a}">{t}</a>' for a, t in teile)}</nav>
<section class="text" id="kurz"><div class="sec"><h2>Kurzfassung</h2></div>
<ol class="drei"><li><b>Zerlegen.</b> Das Wahlprogramm wird in überprüfbare Zusagen zerlegt.</li><li><b>Prüfen.</b> Für jede Zusage steht vorab fest, wann sie erfüllt ist. Maßgeblich ist geltendes Recht.</li><li><b>Zählen.</b> Der Index ist der Anteil erfüllter Zusagen. Jede zählt gleich.</li></ol>
<dl class="paar stand"><dt><i class="e"></i>erfüllt</dt><dd>Die Vorschrift gilt (<a href="#e14">E14</a>).</dd><dt><i class="b"></i>beschlossen</dt><dd>Beschlossen, gilt aber noch nicht (<a href="#e14">E14</a>).</dd><dt><i class="g"></i>gebrochen oder Frist verfehlt</dt><dd>Der zugesagte Zustand wurde geändert, oder die Partei hat ihre eigene Frist verfehlt (<a href="#e21">E21</a>, <a href="#e23">E23</a>).</dd><dt><i class="o"></i>offen</dt><dd>Kein Beleg einer beschlossenen Maßnahme (<a href="#e32">E32</a>).</dd><dt><i class="n"></i>nicht erfüllbar</dt><dd>Offen, und nach geltendem Recht entscheidet allein eine andere Ebene. Zählt bei den offenen mit (<a href="#e41">E41</a>).</dd></dl>
<p>Grundlage ist das vollständige Wahlprogramm (E25). Jedes Kapitel ist ein Vorhaben und wird in einzelne Zusagen zerlegt. Im Regelwerk unten heißen sie „Teilzusagen“, weil sie Teile eines Vorhabens sind; auf der übrigen Website steht dafür kurz „Zusagen“. Gezählt werden Handlungs- und Bestandszusagen mit benanntem Instrument (E5, E20, E23); Ziele, Absichten, Beispiele und Zwischenüberschriften zählen nicht (E28–E30). Für jede Zusage gilt ein vorab festgelegter Prüfmaßstab (E22, E24). Erfüllt ist eine Zusage ab Geltung der Vorschrift (E4, E14), auch wenn EU oder Länder sie beschließen müssen (E40). Index = Anteil erfüllter Zusagen am ganzen Programm; jede Zusage zählt gleich (E3, E19, E34). Zweiter Index <b>Kernversprechen</b>: dieselben Zusagen, soweit sie in den zusammenfassenden Abschnitten der Partei mit eigenem Instrument stehen; Hauptzahl bleibt das Gesamtprogramm (E36).</p></section>
<section class="text" id="teilzusage"><div class="sec"><h2>Was als Zusage zählt</h2></div><p>{e(W_SATZ1)}</p>{wl}<p>{e(W_SATZ3)}</p></section>
<section class="text" id="programmgrundlage"><div class="sec"><h2>Programmgrundlage</h2></div><ul>{"".join(f'<li><b>{pn(p, r)}:</b> {proglink(p, "~/")}. {e(p["basis"])}</li>' for p, r in PA)}</ul><p>Die Kopien sichern die Nachprüfbarkeit, falls die Parteien ihre Dokumente ändern oder entfernen. Ziele, Absichten („wir wollen“), Beispiele und Zwischenüberschriften zählen nicht (E28–E30).</p></section>
<section class="text" id="bestand"><div class="sec"><h2>Bestandszusagen</h2></div><p>„Bestand“ ist eine Zusage, einen Zustand zu erhalten oder etwas fortzuführen („bleibt“, „wird fortgesetzt“, „kein …“). Sie zählt ab dem Wahltag als erfüllt, solange kein geltender Rechtsakt den Zustand ändert; ein Bruch ist endgültig (E23, E32, E33). Daraus ergeben sich die unterschiedlichen Startwerte:</p><ul>{"".join(f'<li><b>{pn(p, r)}:</b> {p["B"]} von {p["n"]} Zusagen sind Bestandszusagen ({round(100 * p["B"] / p["n"])} %), Startwert {pct(p["reihe"][0])} % ({mname(r["monate"][0])})</li>' for p, r in PA)}</ul></section>
<section class="text" id="regelwerk"><div class="sec"><h2>Regelwerk</h2></div>{htm}</section>
<section class="text" id="korrekturen"><div class="sec"><h2>Korrekturen</h2></div><p>Die Werte bis September 2026 sind rückwirkend berechnet, ab Oktober 2026 werden sie monatlich festgestellt. Korrekturen und Änderungen der Methodik erscheinen hier mit Datum und Begründung.</p><ul class="korr">{korr}</ul></section>""", "messen")

    # ---------- Daten
    os.makedirs(os.path.join(OUT, "daten"), exist_ok=True)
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
    dl = "".join(f'<dt><a href="~/daten/{f}" download>{f}</a></dt><dd>{t}</dd>' for f, t in (
        ("kpi_history.csv", "Indizes Gesamtprogramm und Kernversprechen je Partei und Monat (rekonstruiert oder festgestellt)"), ("item_history.csv", "Wert je Vorhaben und Monat"),
        ("items.csv", "Vorhaben (Kapitel) mit Fundstelle"), ("teilzusagen.csv", "Alle Zusagen (Teilzusagen der Vorhaben) mit Typ, Prüfmaßstab, Geltungsdatum und Beleg"),
        ("quellen.csv", "Belege"), ("kernversprechen.csv", "Kernversprechen: Satz der Verdichtung und zugehörige Zusage (E36)"), ("themen_cap.csv", "Thema je Zusage nach CAP-Codebuch, beide Codierungen und Entscheidungen (E38)"),
        ("zustaendigkeit.csv", "Wer über eine Zusage entscheidet, mit Rechtsgrundlage (E41)"), ("indizes.csv", "Indizes und Programmgrundlage")))
    seite(OUT, "daten.html", "Daten", "Alle Daten des Delivery Index als CSV: Indizes, Vorhaben, Zusagen mit Prüfmaßstab und Beleg, Quellen, Kernversprechen, Themen.",
          f'<h1>Daten</h1><p class="sub">Alle Daten als CSV zum Herunterladen, {stand}.</p><section class="text"><div class="sec"><h2>Dateien</h2></div><dl class="paar">{dl}</dl><p>Zeichensatz UTF-8, Trennzeichen Komma, Datum JJJJ-MM-TT. Festgestellte Monate werden nicht mehr verändert; Korrekturen stehen unter <a href="~/so-messen-wir.html#korrekturen">So messen wir</a>.</p></section>')

    # ---------- Projekt, Impressum, Datenschutz
    text = lambda f: open(os.path.join(BASE, "tools", f), encoding="utf-8").read().replace("{KONTAKT}", KONTAKT)
    pro = re.sub(r'<section id="(\w+)">\s*(<h2>.*?</h2>)', r'<section class="text" id="\1"><div class="sec">\2</div>', text("texte/projekt.html"))
    seite(OUT, "projekt.html", "Projekt", "Warum es den Delivery Index gibt, wer ihn herausgibt, Offenlegung von Finanzierung und Interessen, Einsatz von KI und Feedback.",
          f'<h1>Projekt</h1><p class="sub">Unabhängig, werbefrei, privat finanziert. Derzeit in der Beta-Phase.</p><nav class="inhalt" aria-label="Abschnitte"><a href="#warum">Warum</a><a href="#offenlegung">Herausgeber und Offenlegung</a><a href="#ki">Künstliche Intelligenz</a><a href="#feedback">Feedback</a></nav>{pro}')
    ANSCHRIFT = "Hajo Warmbier<br>c/o Autorenglück #74087<br>Albert-Einstein-Str. 47<br>02977 Hoyerswerda"
    seite(OUT, "impressum.html", "Impressum", "Impressum von DeliverPolitics.",
          f'<h1>Impressum</h1><section class="text"><p>{ANSCHRIFT}</p><h2>Kontakt</h2><p>E-Mail: <a href="mailto:{KONTAKT}">{KONTAKT}</a></p><h2>Redaktionell verantwortlich</h2><p>{ANSCHRIFT}</p></section>')
    seite(OUT, "datenschutz.html", "Datenschutz", "Datenschutzerklärung von DeliverPolitics: keine Cookies, kein Tracking, keine Inhalte von Drittanbietern.", text("datenschutz.html"))

    # ---------- Archiv der Spotlights
    bl = sorted(((b, r) for r in RS for b in r["bf"]), key=lambda x: (-int(x[0]["stand"].replace("-", "")), RS.index(x[1]), x[0]["id"]))
    seite(OUT, "spotlight.html", "Spotlights", "Alle Spotlights des Delivery Index: monatliche Ausschnitte zum Teilen, nach festen Anlässen ausgewählt, mit Belegen.",
          '<h1>Spotlights</h1><p class="sub">Jeden Monat ein Ausschnitt aus dem Index, kurz, belegt und zum Teilen. Bund und Länder haben eigene Spotlights.</p><section class="arch" id="alle">'
          + "".join(f'<article><p class="small">{e(b["monat"])}<br>{e(r["titel"])}</p><div><h2><a href="~/spotlight/{b["id"]}.html">{e(b["titel"])}</a></h2><p>{e(b["einleitung"])}</p></div></article>' for b, r in bl)
          + """</section><section class="text" id="regeln"><div class="sec"><h2>Regeln für Spotlights</h2></div><ul><li>Auswahl nach festen Anlässen: neu erfüllt, neu gebrochen oder Frist verfehlt, demnächst wirksam, auffällige Kapitelwerte, Kernversprechen erfüllt oder gebrochen, Monatsbilanz.</li>
<li>Alle gemessenen Parteien kommen über die Zeit etwa gleich oft vor, mit positiven wie negativen Spotlights. Das Archiv auf dieser Seite macht das nachprüfbar.</li>
<li>Spotlights beschreiben, sie bewerten nicht. Jedes Spotlight verweist auf die Zusagen und ihre Belege.</li>
<li>Bund und jedes Land haben eigene Spotlights; ein Spotlight zeigt nur ein Parlament. Die Ausgewogenheit gilt je Parlament (<a href="~/so-messen-wir.html#e35">E35</a>).</li></ul></section>""", "neu")

    # ---------- Dateien, Vorschaubild, Sitemap
    os.makedirs(os.path.join(OUT, "assets"), exist_ok=True)
    for f in ("style.css", "app.js", "archivo.woff2", "archivo-OFL.txt"): shutil.copyfile(os.path.join(DESIGN, f), os.path.join(OUT, "assets", f))
    for f in ("favicon.svg", "favicon.ico", "apple-touch-icon.png"): shutil.copyfile(os.path.join(BASE, "tools", "icon", f), os.path.join(OUT, f)); os.chmod(os.path.join(OUT, f), 0o644)
    og_bild(os.path.join(OUT, "og.png"), H)
    open(os.path.join(OUT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\n\nSitemap: https://{DOMAIN}/sitemap.xml\n")
    urls = []; ph = set(); n = 0
    for dp, _, fs in os.walk(OUT):
        for f in sorted(fs):
            n += 1
            if not f.endswith(".html"): continue
            rel = os.path.relpath(os.path.join(dp, f), OUT).replace(os.sep, "/"); h = open(os.path.join(dp, f), encoding="utf-8").read()
            ph |= set(re.findall(r"\[[A-ZÄÖÜ][A-ZÄÖÜ \-]+\]", h)) | set(re.findall(r'"~/[^"]*', h))
            if 'content="noindex"' in h: continue
            prio = "1.0" if rel == "index.html" else "0.9" if rel in [r["dir"] + "/index.html" for r in RS] else "0.3" if rel in ("impressum.html", "datenschutz.html") else "0.8" if re.search(r"/(zusagen|kernversprechen|verlauf)\.html$|^(laender|neu|spotlight)\.html$", rel) else "0.6"
            urls.append(f'<url><loc>https://{DOMAIN}/{"" if rel == "index.html" else rel}</loc><lastmod>{dt.date.today().isoformat()}</lastmod><priority>{prio}</priority></url>')
    schreibe(OUT, "sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(sorted(urls)) + "\n</urlset>\n")
    print(f"Website erzeugt: {OUT} ({n} Dateien), {stand}"); print("Offene Platzhalter:", ", ".join(sorted(ph)) or "keine")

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
    global OGALT
    if os.path.exists(a.out): shutil.rmtree(a.out)
    RS = []
    for P in PARLAMENTE:   # Hauptparlament zuerst, dann die Länder mit Status „aktiv“
        if P["status"] != "aktiv": continue
        setze(P); os.makedirs(os.path.join(a.out, PDIR, "vorhaben"), exist_ok=True)
        if P is HP:  # Alternativtext des gemeinsamen Vorschaubilds
            kh = load()[3]; m = STAND_P.get(PDIR, a.stand); k = sorted(((c["name"], kh[(c["index_id"], m)]) for c in IDX.values()), key=lambda x: -float(x[1]["actual_exact"]))
            OGALT = f'{P["langname"]}, Stand {de(STICHTAG_UEBER.get(PDIR) or stichtag_str(m))}: ' + ", ".join(f'{n} {x["actual"]} % der Zusagen erfüllt' for n, x in k)
        RS.append(lauf(STAND_P.get(PDIR, a.stand), a.out))
    setze(HP); gemeinsam(a.out, RS)

if __name__ == "__main__":
    main()

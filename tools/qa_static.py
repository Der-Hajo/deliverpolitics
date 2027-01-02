# DeliverPolitics – statische Prüfung der erzeugten Website: python3 tools/qa_static.py <site-ordner>
# Prüft: Kästchenfelder (Zahl und Stand wie in zusagen.json), Filter in Links, tote interne Links, fehlende Anker, doppelte IDs, Überschriftenfolge, lang, alt, Seitentitel, Dateigrößen, externe Domains.
import json, os, re, sys
from urllib.parse import parse_qs
from collections import Counter, defaultdict
from bs4 import BeautifulSoup
OUT = sys.argv[1]
pages = {}
for dp, _, fs in os.walk(OUT):
    for f in fs:
        if f.endswith(".html"):
            rel = os.path.relpath(os.path.join(dp, f), OUT).replace(os.sep, "/")
            pages[rel] = BeautifulSoup(open(os.path.join(dp, f), encoding="utf-8").read(), "html.parser")
ids = {r: {t["id"] for t in s.find_all(id=True)} for r, s in pages.items()}
daten = {d: json.load(open(os.path.join(OUT, d, "zusagen.json"), encoding="utf-8")) for d in os.listdir(OUT) if os.path.exists(os.path.join(OUT, d, "zusagen.json"))}
felder = 0
probleme = defaultdict(list); extern = Counter(); titles = Counter(); nlinks=0
for r, s in pages.items():
    if s.html.get("lang") != "de": probleme[r].append("lang fehlt")
    titles[s.title.string if s.title else ""] += 1
    if s.find("meta", attrs={"name": "description"}) is None and not s.find("meta", attrs={"http-equiv": "refresh"}): probleme[r].append("Beschreibung fehlt")
    h1 = s.find_all("h1")
    if len(h1) != 1: probleme[r].append(f"{len(h1)} h1")
    lv = [int(h.name[1]) for h in s.find_all(re.compile("^h[1-6]$"))]
    for a, b in zip(lv, lv[1:]):
        if b > a + 1: probleme[r].append(f"Überschriftensprung h{a}→h{b}"); break
    c = Counter(t["id"] for t in s.find_all(id=True))
    for k, v in c.items():
        if v > 1: probleme[r].append(f"doppelte id {k}")
    for img in s.find_all("img"):
        if not img.get("alt"): probleme[r].append("img ohne alt")
    for a in s.find_all("a"):
        h = a.get("href", "")
        if not a.get_text(strip=True) and not a.get("aria-label"): probleme[r].append(f"Link ohne Text: {h}")
        if h.startswith(("http://", "https://")):
            extern[re.sub(r"^https?://([^/]+).*", r"\1", h)] += 1; continue
        if h.startswith("mailto:") or not h: continue
        nlinks+=1
        pfad, _, anker = h.partition("#"); pfad, _, frage = pfad.partition("?")
        ziel = os.path.normpath(os.path.join(os.path.dirname(r), pfad)).replace(os.sep, "/") if pfad else r
        if not os.path.exists(os.path.join(OUT, ziel)):
            probleme[r].append(f"toter Link {h}")
        elif anker and ziel in ids and anker not in ids[ziel]:
            probleme[r].append(f"Anker fehlt {h}")
        if frage:  # Filter in der Adresse: Partei, Thema, Kapitel und Stand müssen Zusagen treffen
            q = {k: v[0] for k, v in parse_qs(frage).items()}; par = q.get("parlament") or os.path.dirname(ziel); d = daten.get(par)
            if not d: probleme[r].append(f"Filter unbekannt {h}"); continue
            sk = {"erfuellt": "e", "beschlossen": "b", "gebrochen": "g", "offen": "o", "nicht-erfuellbar": "n"}
            if not any((not q.get("partei") or d["parteien"][z["p"]][1] == q["partei"]) and (not q.get("thema") or str(z["t"]) == q["thema"]) and (not q.get("kapitel") or z["c"] == q["kapitel"]) and (not q.get("stand") or z["s"] == sk.get(q["stand"])) for z in d["z"]):
                probleme[r].append(f"Filter ohne Treffer {h}")
    # Kästchenfelder: gleiche Zahl, gleicher Stand und gleiche Reihenfolge wie in den Daten, sonst öffnet ein Kästchen die falsche Zusage
    for f in s.select("div.f"):
        g = lambda k: f.get("data-" + k)
        soll = sorted((z["s"] for z in daten[g("par")]["z"] if (g("p") is None or z["p"] == int(g("p"))) and (g("t") is None or z["t"] == int(g("t"))) and (g("c") is None or z["c"] == g("c")) and (g("k") is None or z.get("k"))), key="ebgon".index)
        if [i["class"][0] for i in f.find_all("i")] != soll: probleme[r].append("Feld weicht von den Daten ab")
        felder += 1
    for d in s.find_all("details"):
        if not d.find("summary"): probleme[r].append("details ohne summary")
print("Seiten:", len(pages), "interne Links/Anker:", nlinks)
print("Kästchenfelder:", felder)
dup = [t for t, n in titles.items() if n > 1]
print("Doppelte Titel:", dup or "keine")
n = sum(len(v) for v in probleme.values())
print("Probleme:", n)
agg = Counter(re.sub(r"[0-9]+|[^ ]+\.html\S*", "#", p) for v in probleme.values() for p in v)
for k, v in agg.most_common(): print(f"  {v}× {k}")
for r, v in sorted(probleme.items())[:15]: print(" ", r, v[:4])
print("Externe Domains:", len(extern))
sz = sorted(((os.path.getsize(os.path.join(dp, f)), os.path.relpath(os.path.join(dp, f), OUT)) for dp, _, fs in os.walk(OUT) for f in fs), reverse=True)
print("Größte Dateien:", [(p, f"{b//1024} KB") for b, p in sz[:6]])

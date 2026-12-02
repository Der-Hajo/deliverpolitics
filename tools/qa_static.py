# DeliverPolitics – statische Prüfung der erzeugten Website: python3 tools/qa_static.py <site-ordner>
# Prüft: Mouseover an allen Statusbalken (Nr. 34), tote interne Links, fehlende Anker, doppelte IDs, Überschriftenfolge, lang, alt, Seitentitel, Dateigrößen, externe Domains.
import os, re, sys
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
mo_fehler = []; mo_ok = [0]
probleme = defaultdict(list); extern = Counter(); titles = Counter(); nlinks=0
for r, s in pages.items():
    if s.html.get("lang") != "de": probleme[r].append("lang fehlt")
    titles[s.title.string if s.title else ""] += 1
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
        pfad, _, anker = h.partition("#")
        ziel = os.path.normpath(os.path.join(os.path.dirname(r), pfad)).replace(os.sep, "/") if pfad else r
        if not os.path.exists(os.path.join(OUT, ziel)):
            probleme[r].append(f"toter Link {h}")
        elif anker and ziel in ids and anker not in ids[ziel]:
            probleme[r].append(f"Anker fehlt {h}")
    # Mouseover (Nr. 34): jeder Statusbalken muss je Abschnitt eine Liste mit Links zu den Zusagen haben
    for bar in s.select("span.stk, span.gbar"):
        segs = bar.select(".gseg")
        if segs and not bar.select("[tabindex]"): continue  # leerer Balken („keine Zusage“), nichts aufzulisten
        if not segs or any(not g.select(".gpop a") for g in segs):
            probleme[r].append("Balken ohne Mouseover"); mo_fehler.append(r)
        else: mo_ok[0] += 1
    for d in s.find_all("details"):
        if not d.find("summary"): probleme[r].append("details ohne summary")
print("Seiten:", len(pages), "interne Links/Anker:", nlinks)
print("Balken mit Mouseover:", mo_ok[0], "· ohne:", len(mo_fehler), ("FEHLER " + ", ".join(sorted(set(mo_fehler))[:5])) if mo_fehler else "")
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

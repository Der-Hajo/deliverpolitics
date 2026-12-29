#!/usr/bin/env python3
"""DeliverPolitics – Build-Skript der Monatsreihe, Datenmodell v3 (E3, E14, E21, E23, E34, E36).

Berechnet je Index die Werte der Vorhaben (Items) je Monat und den KPI und schreibt
item_history.csv und kpi_history.csv in tools/daten/. Prüft dabei die Daten.

Aufruf (aus dem Repo-Ordner):
  python3 tools/data_build.py --bis 2026-11                 # Reihe bis einschließlich Monat neu berechnen
  python3 tools/data_build.py --bis 2026-11 --feststellen   # letzten Monat als festgestellt einfrieren

Regeln:
- Stichtag = Monatsletzter (E14). Reihe beginnt im Monat des Wahltags.
- Teilzusage erfüllt am Stichtag, wenn erfuellt_ab <= Stichtag und (entfallen_ab leer oder > Stichtag).
- Frist (E21): liegt erfuellt_ab nach frist, ist die Teilzusage dauerhaft nicht erfüllt.
- Bestandszusagen (E23): erfuellt_ab = Beginn der Reihe; ein Bruch (entfallen_ab) ist dauerhaft.
- Vorhabenwert = Anteil erfüllter Teilzusagen des Kapitels (E3); dient der Darstellung.
- KPI = erfüllte Teilzusagen / alle aktiven Teilzusagen eines Index × 100 (E34).
- Festgestellte Monate werden nie überschrieben (E14); Korrekturen nur als eigene Zeile.
- Dateien werden mit Windows-Zeilenenden geschrieben (wie im Repo).
"""
import argparse, calendar, csv, datetime as dt, os

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "daten")
TYPEN_AKTIV = {"Handlung", "Bestand"}


def read(name):
    with open(os.path.join(HERE, name), newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def d(s):
    return dt.date.fromisoformat(s) if s else None


def months(start, until):
    y, m = start
    while (y, m) <= until:
        yield y, m
        m += 1
        if m == 13:
            y, m = y + 1, 1


def stichtag(y, m):
    return dt.date(y, m, calendar.monthrange(y, m)[1])


def gilt(tz, tag):
    a, e, f = d(tz["erfuellt_ab"]), d(tz["entfallen_ab"]), d(tz["frist"])
    if a is not None and f is not None and a > f:
        return False  # Frist verfehlt (E21)
    return a is not None and a <= tag and (e is None or e > tag)


def anteil(k, n):
    return k / n if n else 0.0


def pruefen(indizes, items, tzs, quellen):
    fehler, warn = [], []
    idx = {i["index_id"] for i in indizes}
    KUERZEL = {i["index_id"]: i["kuerzel"] for i in indizes if i["kuerzel"]}  # Kürzel = Präfix der Zusage-Kennungen; Kernindex gehört zum Gesamtindex (index_id ohne „-KERN“)
    iids = {}
    for i in items:
        if i["item_id"] in iids:
            fehler.append(f"{i['item_id']}: doppelte Item-ID")
        iids[i["item_id"]] = i
        if i["index_id"] not in idx:
            fehler.append(f"{i['item_id']}: Index {i['index_id']} unbekannt")
        if i["status"] not in ("aktiv", "ausgeschlossen"):
            fehler.append(f"{i['item_id']}: Status '{i['status']}' unbekannt")
        if not i["title_en"]:
            warn.append(f"{i['item_id']}: title_en leer")
    seen = set()
    for t in tzs:
        if t["tz_id"] in seen:
            fehler.append(f"{t['tz_id']}: doppelte ID")
        seen.add(t["tz_id"])
        st = t["status_zuschnitt"]
        if st not in ("aktiv", "ausgeschlossen", "archiviert"):
            fehler.append(f"{t['tz_id']}: status_zuschnitt '{st}' unbekannt")
            continue
        if st == "archiviert":
            if t["item_id"]:
                fehler.append(f"{t['tz_id']}: archivierte Teilzusage darf keinem Vorhaben zugeordnet sein")
            continue
        it = iids.get(t["item_id"])
        if it is None:
            fehler.append(f"{t['tz_id']}: Vorhaben {t['item_id']} unbekannt")
            continue
        if st == "aktiv":
            if t["typ_zusage"] not in TYPEN_AKTIV:
                fehler.append(f"{t['tz_id']}: aktiv, aber Typ '{t['typ_zusage']}' (E5, E23)")
            if it["status"] != "aktiv":
                fehler.append(f"{t['tz_id']}: aktive Teilzusage in ausgeschlossenem Vorhaben")
            if not t["pruefmassstab"]:
                warn.append(f"{t['tz_id']}: Prüfmaßstab leer")
            if not t["text_en"]:
                warn.append(f"{t['tz_id']}: text_en leer")
        a, e = d(t["erfuellt_ab"]), d(t["entfallen_ab"])
        if e and not a:
            fehler.append(f"{t['tz_id']}: entfallen_ab ohne erfuellt_ab")
        if a and e and e <= a:
            fehler.append(f"{t['tz_id']}: entfallen_ab nicht nach erfuellt_ab")
    for i in items:
        n = sum(1 for t in tzs if t["item_id"] == i["item_id"] and t["status_zuschnitt"] == "aktiv")
        if i["status"] == "aktiv" and n == 0:
            fehler.append(f"{i['item_id']}: aktives Vorhaben ohne aktive Teilzusage")
    belegt = {}
    for q in quellen:
        belegt.setdefault(q["tz_id"], []).append(q["art"])
    for t in tzs:
        if t["status_zuschnitt"] == "aktiv" and t["erfuellt_ab"] and t["typ_zusage"] == "Handlung":
            arten = belegt.get(t["tz_id"], [])
            if not arten:
                warn.append(f"{t['tz_id']}: erfüllt ohne Quelle")
            elif set(arten) <= {"sekundaer"}:
                warn.append(f"{t['tz_id']}: nur Sekundärquelle")
    # Kernversprechen (E36): jede Zeile verweist auf eine aktive Teilzusage des passenden Gesamtprogramms
    aktiv = {t["tz_id"]: t for t in tzs if t["status_zuschnitt"] == "aktiv"}
    gesehen = set()
    for k in read("kernversprechen.csv"):
        if k["index_id"] not in idx:
            fehler.append(f"{k['kv_id']}: Index {k['index_id']} unbekannt")
        if k["tz_id"] not in aktiv:
            fehler.append(f"{k['kv_id']}: Teilzusage {k['tz_id']} nicht aktiv")
        elif not k["tz_id"].startswith(KUERZEL.get(k["index_id"][:-5], "?") + "-"):
            fehler.append(f"{k['kv_id']}: Teilzusage {k['tz_id']} gehört nicht zu {k['index_id']}")
        if k["tz_id"] in gesehen:
            fehler.append(f"{k['kv_id']}: Teilzusage {k['tz_id']} doppelt")
        gesehen.add(k["tz_id"])
    return fehler, warn


def lade(name):
    p = os.path.join(HERE, name)
    if not os.path.exists(p):
        return []
    with open(p, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bis", required=True, help="letzter Monat JJJJ-MM")
    ap.add_argument("--feststellen", action="store_true", help="letzten Monat als festgestellt einfrieren")
    ap.add_argument("--still", action="store_true", help="Warnungen nur zählen")
    a = ap.parse_args()
    bis = tuple(int(x) for x in a.bis.split("-"))
    if a.feststellen and stichtag(*bis) >= dt.date.today():
        raise SystemExit("Stichtag liegt nicht in der Vergangenheit – Feststellung nicht möglich.")

    indizes, items, tzs, quellen = read("indizes.csv"), read("items.csv"), read("teilzusagen.csv"), read("quellen.csv")
    fehler, warn = pruefen(indizes, items, tzs, quellen)
    if a.still:
        print(f"{len(warn)} Warnungen")
    else:
        for w in warn:
            print("WARNUNG", w)
    if fehler:
        for f in fehler:
            print("FEHLER ", f)
        raise SystemExit(1)

    ih_alt, kh_alt = lade("item_history.csv"), lade("kpi_history.csv")
    fest = {(r["index_id"], r["month"]) for r in kh_alt if r["status"] == "festgestellt"}
    ih = [r for r in ih_alt if (r["index_id"], r["month"]) in fest or r["status"] == "korrektur"]
    kh = [r for r in kh_alt if (r["index_id"], r["month"]) in fest or r["status"] == "korrektur"]

    kern = read("kernversprechen.csv")
    tzmap = {t["tz_id"]: t for t in tzs if t["status_zuschnitt"] == "aktiv"}
    for ix in indizes:
        wt = d(ix["wahltag"])
        if ix["index_id"].endswith("-KERN"):
            ids = [k["tz_id"] for k in kern if k["index_id"] == ix["index_id"]]
            for y, m in months((wt.year, wt.month), bis):
                mon = f"{y}-{m:02d}"
                if (ix["index_id"], mon) in fest:
                    continue
                status = "festgestellt" if (a.feststellen and (y, m) == bis) else "rekonstruiert"
                k = sum(gilt(tzmap[i], stichtag(y, m)) for i in ids)
                exakt = 100 * k / len(ids)
                kh.append({"index_id": ix["index_id"], "month": mon, "items": 0, "erfuellt": k, "gesamt": len(ids),
                           "actual_exact": f"{exakt:.1f}", "actual": round(exakt), "status": status, "korrektur_grund": ""})
            continue
        akt_items = [i for i in items if i["index_id"] == ix["index_id"] and i["status"] == "aktiv"]
        for y, m in months((wt.year, wt.month), bis):
            mon = f"{y}-{m:02d}"
            if (ix["index_id"], mon) in fest:
                continue
            status = "festgestellt" if (a.feststellen and (y, m) == bis) else "rekonstruiert"
            tag = stichtag(y, m)
            werte, ksum, nsum = [], 0, 0
            for it in akt_items:
                akt = [t for t in tzs if t["item_id"] == it["item_id"] and t["status_zuschnitt"] == "aktiv"]
                k = sum(gilt(t, tag) for t in akt)
                v = anteil(k, len(akt))
                werte.append(v); ksum += k; nsum += len(akt)
                ih.append({"index_id": ix["index_id"], "month": mon, "item_id": it["item_id"], "value": f"{v:.4f}",
                           "erfuellt": k, "gesamt": len(akt), "status": status, "korrektur_grund": ""})
            exakt = 100 * ksum / nsum
            kh.append({"index_id": ix["index_id"], "month": mon, "items": len(werte), "erfuellt": ksum, "gesamt": nsum,
                       "actual_exact": f"{exakt:.1f}", "actual": round(exakt), "status": status, "korrektur_grund": ""})

    # Reihenfolge der Indizes wie in der bisherigen Datei (neue Indizes alphabetisch dahinter)
    reihe = list(dict.fromkeys(r["index_id"] for r in kh_alt))
    pos = lambda i: (reihe.index(i), "") if i in reihe else (len(reihe), i)
    ih.sort(key=lambda r: (pos(r["index_id"]), r["month"], r["item_id"]))
    kh.sort(key=lambda r: (pos(r["index_id"]), r["month"]))
    for name, rows in (("item_history.csv", ih), ("kpi_history.csv", kh)):
        with open(os.path.join(HERE, name), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\r\n")
            w.writeheader()
            w.writerows(rows)
    for r in kh:
        print(r["index_id"], r["month"], r["actual_exact"], r["status"])


if __name__ == "__main__":
    main()

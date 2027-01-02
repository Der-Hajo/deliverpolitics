# DeliverPolitics

**Versprochen. Gehalten?** DeliverPolitics misst, wie viel Parteien von ihrem Wahlprogramm umgesetzt haben. Jede Zusage wird gegen geltendes Recht geprüft, Zusage für Zusage, Monat für Monat.

Website: https://deliverpolitics.org (Beta, Methodik in Erprobung)

## Was ist DeliverPolitics?

Ein Privatprojekt von Hajo Warmbier. Die Seite ist eine neutrale Plattform: Sie misst, ob Zusagen aus Wahlprogrammen umgesetzt wurden. Sie bewertet nicht, ob die Politik gut oder schlecht ist oder ob ein Bruch gerechtfertigt war.

- **Gemessen wird** pro Partei der Anteil erfüllter Teilzusagen am ganzen Wahlprogramm (Gesamtprogramm) sowie, als zweiter Index, der Anteil bei den von der Partei selbst herausgestellten Kernversprechen.
- **Aktuell erfasst:** SPD und CDU/CSU, Bund, 21. Wahlperiode; Grüne und CDU, Baden-Württemberg, 18. Wahlperiode; SPD und CDU, Rheinland-Pfalz, 19. Wahlperiode; AfD, Sachsen-Anhalt, 9. Wahlperiode.
- **Belege:** Jede Zusage wird mit Gesetzblatt und amtlichen Quellen belegt.
- **Stand:** monatliches Update zum Monatsende.
- **Methodik:** öffentlich unter [So messen wir](https://deliverpolitics.org/so-messen-wir.html).
- **Daten:** als CSV unter [Daten](https://deliverpolitics.org/daten.html) zum Download.

## Beta und Feedback

Die Seite ist eine Beta-Version. Ziel ist Rückmeldung von Wissenschaft, Politologie, Studierenden und Journalisten, um die Methodik zu verbessern, ohne sie zu verkomplizieren.

Feedback: per E-Mail an feedback@deliverpolitics.org (siehe Abschnitt „Feedback“ auf der [Projektseite](https://deliverpolitics.org/projekt.html#feedback)).

## Was liegt in diesem Repository?

Dieses Repository enthält die **fertig erzeugte, öffentliche Website** (statisches HTML, CSS und Daten, kein Server-Code, keine Cookies, keine Tracker). Sie wird über GitHub Pages ausgeliefert.

| Ordner/Datei | Inhalt |
|---|---|
| `index.html` und weitere `*.html` | Seiten der Website |
| `bund-21/` | Index Bund, 21. Wahlperiode (Überblick, alle Zusagen, Verlauf, Kernversprechen, Vorhaben) |
| `baden-wuerttemberg-18/` | Index Baden-Württemberg, 18. Wahlperiode (Überblick, alle Zusagen, Verlauf, Vorhaben) |
| `sachsen-anhalt-9/` | Index Sachsen-Anhalt, 9. Wahlperiode (Überblick, alle Zusagen, Verlauf, Vorhaben); nur die AfD wird gemessen |
| `rheinland-pfalz-19/` | Index Rheinland-Pfalz, 19. Wahlperiode (Überblick, alle Zusagen, Verlauf, Kernversprechen, Vorhaben) |
| `spotlight/` | Monatliche Schlaglichter |
| `daten/` | Datendownloads (CSV) |
| `programme/` | Kopien der Wahlprogramme als PDF (zur Nachprüfbarkeit); Länder unter `programme/laender/` |
| `assets/` | Gestaltung (`style.css`), Skript (`app.js`), Schrift Archivo mit Lizenz, Bilder |
| `tools/` | Programm, das die Seiten erzeugt (`build_site.py`), mit allen Eingabedaten (`tools/daten/`) dem Regelwerk (`entscheidungen.md`), der Gestaltung (`tools/design/`) und festen Texten (`tools/texte/`, darunter die Liste der Korrekturen) |
| `CNAME` | Eintrag für die Domain deliverpolitics.org |
| [`CHANGELOG.md`](CHANGELOG.md) | Änderungen an der Website mit Datum |

Das Programm, das die Seiten erzeugt, und seine Eingabedaten liegen seit November 2026 unter `tools/`. Arbeitsdokumente (Entwürfe, Recherchenotizen) liegen nicht in diesem Repository.

## Wie wird die Website erzeugt?

Mit Python 3 und den Paketen `markdown` und `Pillow` (für die Vorschau- und Spotlight-Bilder), im Repo-Ordner:

```
python3 tools/build_site.py --stand 2026-12 --stand-parlament sachsen-anhalt-9=2026-12 --stichtag sachsen-anhalt-9=2026-12-29 --out ../site-build
```

`--stand` ist der letzte ausgewiesene Monat; `--stand-parlament` und `--stichtag` setzen ihn für ein einzelnes Parlament. Das Programm bricht ab, wenn die gezählten Zusagen von der Monatsreihe abweichen. Der Zielordner muss außerhalb des Repos liegen; er wird vor jedem Lauf gelöscht. Danach wird sein Inhalt in den Repo-Ordner übernommen (ohne `tools/`, `CNAME`, `README.md`, `CHANGELOG.md`). Welche Parlamente erzeugt werden, steht in `tools/daten/parlamente.csv` (Status „aktiv“).

Weitere Programme in `tools/` (seit Dezember 2026):

| Aufruf | Zweck |
|---|---|
| `python3 tools/data_build.py --bis 2026-11` | Monatsreihe berechnen (`kpi_history.csv`, `item_history.csv`) und Daten prüfen; mit `--feststellen` wird der letzte Monat eingefroren |
| `python3 tools/qa_static.py ../site-build` | Erzeugte Seiten prüfen: Links, Anker, IDs, Überschriften, Titel (braucht `beautifulsoup4`) |
| `node tools/qa_dyn.js ../site-build` | Erzeugte Seiten im Browser prüfen: Handy-Breite, Konsolenfehler, Kontrast, Tastaturfokus, Anfragen an fremde Server (braucht Node.js und Playwright) |
| `python3 tools/make_icons.py` | Website-Symbole in `tools/icon/` neu zeichnen, nur nötig, wenn sich das Zeichen ändert |

Aufbau der Seiten: Ein Kästchen ist eine Zusage, die Farbe zeigt nur den Stand. Gestaltung und Bedienung liegen an einer Stelle (`tools/design/style.css`, `tools/design/app.js`) und gelten für alle Seiten; geändert wird dort, nicht in `assets/`. Neue Korrekturen kommen oben in `tools/texte/korrekturen.html`. Die Spotlights samt Texten zum Teilen stehen in `tools/daten/befunde.json`. Die Texte sind in ganzen Sätzen geschrieben, ohne Emojis und Gedankenstriche, mit höchstens zwei Hashtags; das Programm bricht ab, wenn ein Symbol vorkommt oder ein Prozentwert nicht zur Monatsreihe passt. Frühere Adressen (`spd.html`, `gesamtprogramm.html`, `mosaik.html`, `updates.html`, `themen.html` usw.) leiten auf die neuen Seiten weiter.

## Wie werden Änderungen veröffentlicht?

- Der Zweig `main` ist die Live-Version. Alles, was dort landet, erscheint automatisch auf deliverpolitics.org.
- Jede Änderung entsteht in einem eigenen Zweig und wird über einen Pull Request geprüft. Erst nach Freigabe wird sie in `main` übernommen.
- Jede veröffentlichte Änderung steht im [Changelog](CHANGELOG.md).

## Kontakt und Verantwortlicher

Siehe [Impressum](https://deliverpolitics.org/impressum.html).

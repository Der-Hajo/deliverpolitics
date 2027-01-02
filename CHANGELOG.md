# Changelog

Hier steht jede Änderung an der veröffentlichten Website mit Datum und einem Satz. Neueste Einträge zuerst. Inhaltliche und methodische Änderungen stehen zusätzlich im Abschnitt „Korrekturen“ der Seite „So messen wir“ bzw. im monatlichen Update.

## 2027-01-02 (3)

- Spotlights: Die Texte zum Teilen (LinkedIn, Instagram, WhatsApp) sind für alle Monate neu geschrieben, in ganzen Sätzen und ohne Emojis.
- Berichtigt: In den Texten zum Teilen für September und Oktober 2026 standen noch die Prozentwerte vor den Korrekturen (September SPD 35 statt 36 %, CDU/CSU 28 statt 30 %; Oktober CDU/CSU 28 statt 30 %). Seiten und Bilder zeigten bereits die richtigen Werte. Status und Daten ändern sich nicht.

## 2027-01-02 (2)

- Neues Design für die ganze Website: Ein Kästchen ist eine Zusage, anklickbar bis zu Prüfmaßstab und Beleg. Farbe steht nur noch für den Stand und wird durch eine Form ergänzt (halb = beschlossen, Schrägstrich = gebrochen, leerer Rahmen = nicht erfüllbar). Flaggen und die Farben für Bund und Länder entfallen. Status, Werte, Prüfmaßstäbe, Belege und Datendownloads ändern sich nicht.
- Aufbau: kürzere Startseite; je Parlament „Überblick“, „Alle Zusagen“ (Filter nach Partei, Stand, Thema, Kapitel) und „Verlauf“; neue Seite „Neu“ mit allen Änderungen aller Parlamente, darin auch verfehlte Fristen und Brüche, die in den bisherigen Update-Listen fehlten.
- Frühere Adressen der Parteilisten, Gesamtprogramm-, Mosaik-, Themen- und Update-Seiten leiten auf die neuen Seiten weiter (weicht von der Entscheidung vom 21.10.2026 ab, keine Weiterleitungen anzulegen). `mosaik.json` je Parlament entfällt, an seine Stelle tritt `zusagen.json`.
- Spotlight-Grafiken, Vorschaubild und Symbole im neuen Design neu erzeugt, Zahlen unverändert. Schrift „Archivo“ (SIL Open Font License) wird von der eigenen Domain geladen, nicht von fremden Servern.
- E41: zwei Formulierungen zur Darstellung angepasst („in der Übersicht“ statt „im Balken“), Regel unverändert. Ein falscher Link in der Korrekturliste zu den Kernversprechen Rheinland-Pfalz berichtigt.

## 2027-01-02 (1)

- Sachsen-Anhalt, VI.7 (Stellen bei der Polizei): Der Prüfmaßstab nennt jetzt ausdrücklich den Frauenvorrang bei gleichwertiger Qualifikation (§§ 4 und 5 Frauenfördergesetz) als Quote; die Zusage ist damit eine Handlungszusage. Status und Werte ändern sich nicht.

## 2027-01-01 (2)

- Spotlight Dezember 2026 ergänzt („Drei Zusagen im Dezember wirksam“: aktive Cyberabwehr, Rettungsdienste, Freileitungen statt Erdkabel, alle CDU/CSU) mit Grafiken und Texten zum Teilen; die Startseite verlinkt darauf statt auf das Novemberspotlight. Keine Änderung an Daten oder Methodik.

## 2027-01-01 (1)

- Dezember-Update, Stichtag 31.12.2026, für Bund, Baden-Württemberg und Rheinland-Pfalz; Sachsen-Anhalt bleibt auf dem Stand 29.12.2026. Bund: CDU/CSU 105 von 335 (31,3 %, vorher 102), SPD unverändert 66 von 174 (37,9 %). Neu erfüllt im Dezember: aktive Cyberabwehr (CDU-09-T20, ab 03.12.), Rettungsdienste/Notfallreform (CDU-19-T11, ab 18.12.), Freileitungen statt Erdkabel bei neuen Gleichstromvorhaben (CDU-03-T2, ab 22.12.). Baden-Württemberg (Grüne 31/218, CDU 29/255) und Rheinland-Pfalz (SPD 68/337, CDU 20/266) unverändert.
- Beschlossen, Geltung später (zählt ab dem jeweiligen Datum): Frühstart-Rente und Stromsteuer 1 €/MWh 2027 (01.01.2027), Gewalthilfeausführungsgesetz BW (01.01.2027), Herstellerabgabe auf Zuckergetränke (01.01.2028).
- Nicht geändert, weil noch ohne Beleg: Mittelzusagen (E30) in Bund (58) und BW (39) bis zum Vorliegen des beschlossenen Haushalts 2027; EU-Rechtsakte (E40).

## 2026-12-29 (3)

- Neu: Sachsen-Anhalt, 9. Wahlperiode (AfD, die einzige Regierungspartei), mit Gesamtprogramm, Mosaik und Updates; 255 Zusagen in 17 Vorhaben, Stand 29.12.2026: 10 erfüllt (3,9 %), 1 Frist verfehlt, 244 offen, davon 2 nicht erfüllbar (Rückführungsverträge, getrennte Pflegeausbildung). Die Regierung ist erst seit dem 08.12.2026 im Amt. Die übrigen Parlamente stehen weiter auf dem Stand 30.11.2026. Für die Kernversprechen gibt es keinen eigenen Wert, weil das Regierungsprogramm sich nicht selbst zusammenfasst.
- Technik: Der Generator kann für ein Parlament einen eigenen Stand und Stichtag setzen (`--stand-parlament`, `--stichtag`).

## 2026-12-29 (2)

- Messkriterien geprüft und die Entscheidungen vom 29.12.2026 umgesetzt. Regeln: Bestandszusagen gelten bis zum belegten Bruch als erfüllt (E23), „Fortsetzen“ ohne Steigerung ist Bestand, Fristen beginnen mit dem Amtsantritt der Regierung (E21), Rechtsakte zwischen Wahltag und Amtsantritt zählen nur bei Beteiligung der Partei (E4), ein verbindlicher Satz an anderer Stelle des Programms genügt (E5), Kernversprechen gibt es überall, wo das Programm zusammenfasst (E36), Vorhaben in Sachsen-Anhalt sind die 17 Kapitel (E25). Die Regeltexte nennen nicht mehr nur den Bund; die Kopfzeile nennt E1–E41.
- Daten: Vier Zusagen in Baden-Württemberg ausgeschlossen (Grüne 1.1 T6, 4.2 T12, 4.3 T15, CDU 23 T2), eine Zusage der CDU Rheinland-Pfalz ergänzt (08c T4), sechs Zusagen als Bestand erfüllt (BW-GRU-1.1-T21, BW-CDU-14-T3, BW-CDU-22-T1, RP-SPD-02.11-T7, RP-SPD-06.01-T1, CDU-15-T26), CDU-12-T7 erst ab 20.05.2025. Oktober und November 2026 als Korrektur festgehalten. Stand 30.11.2026: CDU/CSU 102 von 335 (30,4 %), SPD 66 von 174 (37,9 %); Grüne BW 31 von 218 (14,2 %), CDU BW 29 von 255 (11,4 %); SPD Rheinland-Pfalz 68 von 337 (20,2 %), CDU Rheinland-Pfalz 20 von 266 (7,5 %).
- Rheinland-Pfalz: Kernversprechen ausgewertet (CDU 3 von 71, SPD 4 von 31), neue Seite „Kernversprechen“ und Berichtigung des falschen Satzes zur Kurzfassung; 3 Abschnitte der CDU und 12 der SPD ohne wertbare Zusage ausgewiesen. Einträge in „Korrekturen“ von „So messen wir“ (auch E41 und die Aufnahme von Rheinland-Pfalz nachgetragen).
- Technik: `tools/data_build.py` prüft Kernversprechen jetzt über das Kürzel des Index statt über eine feste Liste.

## 2026-12-29 (1)

- Berichtigung auf der Seite Rheinland-Pfalz: Dort stand, die Wahlprogramme enthielten keine Kurzfassung, aus der sich Kernversprechen ergeben. Das trifft nicht zu (CDU: Kurzprogramm, SPD: zusammenfassende Abschnitte). Der Hinweis lautet jetzt, dass die Kernversprechen noch nicht ausgewertet sind. Eintrag in der Korrekturliste von „So messen wir“. Werte, Status und Daten ändern sich nicht; Baden-Württemberg bleibt unverändert.

## 2026-12-26 (1)

- Regel E41 „Zuständigkeit je Zusage“ gilt jetzt auch für Bundestag und Landtag Baden-Württemberg. Bund: 67 von 509 Zusagen liegen gemeinsam bei Bund und EU oder Ländern, BW: 24 von 477 gemeinsam mit Bund oder EU. Sie bleiben „offen“ und tragen an der Zusage den Hinweis „Wer entscheidet?“ mit Rechtsgrundlage. Neu im Balken: der Abschnitt „Nicht erfüllbar“ (schraffiert) für offene Zusagen, über die nach geltendem Recht allein die andere Ebene entscheidet. Das sind 3 im Bundestag (CDU/CSU 1, SPD 2) und 1 in Baden-Württemberg (Grüne). Die Legende nennt den Abschnitt nur dort, wo es solche Fälle gibt. Status und Prozentwerte ändern sich nicht. Die Datei `zustaendigkeit.csv` enthält jetzt alle drei Parlamente.

## 2026-12-25 (7)

- Neue Seite „Zusagen suchen“ (suche.html): Volltextsuche über alle Zusagen von Bundestag und Landtag Baden-Württemberg (Text, Kapitel, Thema, Prüfmaßstab und Beleg), mit Filtern nach Parlament, Partei und Stand. Umlaute werden gleich behandelt („Bürgergeld“, „Buergergeld“). Jedes Ergebnis zeigt den Stand, auf Wunsch Prüfmaßstab und Beleg, und verlinkt zur Zusage. Verlinkt vom Bund-Block der Startseite. Dort brechen die Links auf dem Handy jetzt um, statt über den Rand zu laufen. Keine Änderung an Daten oder Methodik, nichts wird im Browser gespeichert.

## 2026-12-25 (6)

- Neue Seite „Zahlen zum Teilen“ (teilen.html): je Partei eine Karte für Bundestag und Landtag Baden-Württemberg mit Anteil erfüllter Zusagen, Zahl der Zusagen, Stichtag und Quelle. Der Zitat-Text lässt sich kopieren, die Karte als Bild (PNG) speichern. Beide Parteien sind gleich dargestellt. Verlinkt vom Bund-Block der Startseite. Keine Änderung an Daten oder Methodik, nichts wird im Browser gespeichert.

## 2026-12-25 (6)

- Neu: Rheinland-Pfalz, 19. Wahlperiode (SPD und CDU), mit Gesamtprogramm, Themen, Mosaik und Updates; 602 Zusagen in 135 Vorhaben, Stand 30.11.2026 (SPD 66 von 337, CDU 20 von 265 Zusagen erfüllt). Die Recherche reicht bis 25.12.2026; alle Ereignisse, die zu den erfüllten Zusagen führten, liegen vor dem 30.11.2026. Die Zusagen kommen aus den Wahlprogrammen von SPD (Regierungsprogramm) und CDU, die Prüfmaßstäbe wurden vor der Recherche festgelegt. „Kein Beleg“ zählt wie „nicht erfüllt“; die Negativbefunde beruhen auf Presse, Landtagsdrucksachen und Gesetzblatt und sind kein Beweis.
- Neu im Regelwerk: E41 „Zuständigkeit je Zusage“. Bei Zusagen, die das Land nur gemeinsam mit Bund oder EU einlösen kann (34 von 602), steht an der Zusage der Hinweis „Wer entscheidet?“ mit der Rechtsgrundlage. Status und Prozentwerte ändern sich dadurch nicht. In Rheinland-Pfalz gibt es keine Zusage, die allein Bund oder EU betrifft, deshalb zeigt der Balken keinen Abschnitt „Nicht erfüllbar“.
- Startseite, Länder, Suche und „Zahlen zum Teilen“ nennen Rheinland-Pfalz. Die CSV-Downloads enthalten die Daten und neu die Datei `zustaendigkeit.csv`. Für Bund und Baden-Württemberg ändern sich weder Daten noch Methodik.

## 2026-12-25 (5)

- Neue Seite „Neu hier? In fünf Schritten“ (tour.html) für Erstbesucher: eine zufällige Zusage zum Raten (erfüllt oder offen, beide Parteien gleich wahrscheinlich), dann Prüfmaßstab und Beleg, das Ergebnis beider Parteien, die Wahl eines Themas und Wege zum Weiterstöbern. Bedienbar mit Tastatur und Screenreader; ohne JavaScript stehen alle Schritte untereinander. Verlinkt von der Startseite. Auf dem Handy brauchen die Reiter im Bund nur noch zwei statt drei Zeilen. Keine Änderung an Daten oder Methodik, nichts wird im Browser gespeichert.

## 2026-12-25 (4)

- Neue Seite „Mosaik“ (Bund und Baden-Württemberg): Jede Zusage ist ein antippbares Quadrat, eingefärbt nach Status (erfüllt, beschlossen, gebrochen oder Frist verfehlt, offen). Filter nach Partei, Sortierung nach Status oder Thema, Reiter „Zeitreise“ mit Regler und Abspielen seit dem Wahltag. Antippen zeigt Prüfmaßstab und Beleg. Bedienbar per Tastatur (Pfeiltasten) und Screenreader; der Status steht zusätzlich als Zeichen im Quadrat, nicht nur als Farbe. Frühere Monate unterscheiden nur erfüllt, gebrochen und noch nicht erfüllt, „beschlossen“ gibt es nur für den aktuellen Stand (auf der Seite vermerkt). Die Erfüllt-Zahlen je Monat stimmen mit dem Verlauf in den Daten überein. Keine Änderung an Daten oder Methodik, nichts wird im Browser gespeichert.

## 2026-12-25 (3)

- Startseite, Richtung „Magazin“, zweiter Schritt: Die Karten „Bundestag“ und „Landtage“ zeigen die Werte groß (SPD 38 %, CDU/CSU 30 %; Grüne 14 %, CDU 11 % in Baden-Württemberg). Neu ist „Zuletzt geliefert“ zum seitlichen Wischen mit den acht jüngsten erfüllten Zusagen im Bund, jede mit Link zur Zusage. „Frag dich selbst“ und „Dein Thema im Bund“ stehen jetzt vor dem Bund-Block, damit sie auf dem Handy nicht ganz unten liegen. Im Spiel steht die Zusage als ganzer Satz („Die CDU/CSU verspricht: …“) mit großem Anfangsbuchstaben. Nach der Antwort sind der eigene Tipp („Dein Tipp · richtig/falsch“) und die richtige Antwort („Richtig“) beschriftet, nicht nur durch Farbe markiert; Zusagen mit weniger als fünf Wörtern (Kurztitel) kommen im Spiel nicht vor. Zahlen und Methodik unverändert.

## 2026-12-25 (2)

- Startseite, Richtung „Magazin“, erster Schritt: Neu ist das Spiel „Frag dich selbst“ (zehn Runden: Eine Zusage aus den Bundesprogrammen, vier Statusmöglichkeiten, danach Prüfmaßstab, Beleg und Link zur Zusage) und der Abschnitt „Dein Thema im Bund“ (Thema wählen, SPD und CDU/CSU nebeneinander). Beides braucht ein kleines Skript (`assets/start.js`, eigener Server, keine Cookies, nichts wird gespeichert); ohne Skript fehlen die beiden Abschnitte, der Rest der Seite ist unverändert. Die Zusagen für das Spiel liegen in `assets/zusagen-start.json` und werden erst beim Klick auf „Spiel starten“ geladen. Zahlen und Methodik unverändert.

## 2026-12-25

- Handy: Hauptmenü bleibt einzeilig, die Reiter eines Parlaments stehen gleichmäßig in einem Raster, das Diagramm im Kernversprechen-Verlauf startet am rechten Rand (neuester Stand) und trägt den Hinweis „Diagramm seitlich wischen“. Lange Wörter werden mit Silbentrennung umgebrochen.
- Auf den Vorhaben-Seiten heißt der graue Status jetzt „Offen“ statt „Nicht erfüllt“, wie in Legende und Statuskacheln. Gebrochen und „Frist verfehlt“ bleiben getrennt; Zahlen und Daten unverändert.

## 2026-12-02 (2)

- Korrektur: Die Balken auf Startseite, Länderseite, Übersichten, Partei-, Kernversprechen- und Vorhabenseiten zeigen wieder beim Überfahren, Antippen oder per Tab die Liste der Zusagen je Status (seit dem neuen Erscheinungsbild vom November fehlte das). Die Zeilen der Parteien auf der Startseite bleiben als Ganzes anklickbar.

## 2026-12-02

- Monatsupdate November 2026 (Stand 30.11.2026), festgestellt: SPD 37,9 % (66 von 174 Zusagen, vorher 37,4 %), CDU/CSU 30,1 % (101 von 335, vorher 29,9 %), Kernversprechen CDU/CSU 35,1 %, SPD 0 %; Baden-Württemberg: Grüne 13,6 % (30 von 221), CDU 10,5 % (27 von 256), beide unverändert.
- Neu erfüllt: SPD-14 T6 und CDU-10 T7 (wirksam ab 01.11.2026). Neu „beschlossen, Verkündung ausstehend“: Frühstart-Rente (CDU-07 T13), Notfallreform (CDU-19 T11), Cybersicherheitsgesetz (CDU-09 T20), jeweils Bundesrat 20.11.2026. Baden-Württemberg: neue Mietpreisbremse (BW-GRU-4.2 T1) beschlossen, gilt ab 01.01.2027. Weitere Rechtsakt-Angaben aktualisiert (u. a. DIdG, Netzentgelt-Zuschuss, Omnibus IV und V).
- Spotlights getrennt je Parlament (neue Regel E35 Nr. 6): Spotlight November für den Bund („Zwei Zusagen im November wirksam“) und erstmals für Baden-Württemberg („Ab 1. Januar: neue Mietpreisbremse“). Das Archiv zeigt alle Spotlights mit Parlament; die Länderkarte auf der Startseite verlinkt das Spotlight des Landes.
- Bei beschlossenen, noch nicht verkündeten Zusagen steht jetzt der Verfahrensschritt mit Datum (neue Spalte `verfahrensstand` in `teilzusagen.csv`).
- Neues Erscheinungsbild: Der Bund erscheint in Nachtblau, hell mit Rahmen, statt Schwarz. „So messen wir“, „Projekt“, „Daten“ und das Spotlight-Archiv haben ein Kopfband mit Reitern zu den Abschnitten und weiße Karten; „So messen wir“ beginnt mit einer Kurzfassung in drei Schritten und den vier Status. Texte unverändert.
- Suchmaschinen: Beschreibung der Startseite und strukturierte Daten nennen auch Baden-Württemberg.
- Handy: Lange Statusangaben brechen um, statt die Seite zu verbreitern.
- Weitere Programme in `tools/`: `data_build.py` (Monatsreihen), `qa_static.py` und `qa_dyn.js` (Prüfung), `make_icons.py` (Symbole).

## 2026-11-15

- Neues Erscheinungsbild, Etappe 2: Jede Partei hat eine eigene Seite „alle Zusagen“ mit zugeklappten Kapiteln (Balken und „x von y“), Filter nach Status (erfüllt, beschlossen, gebrochen oder Frist verfehlt, offen), „Alle aufklappen“ und Link zum Vorhaben je Kapitel.
- Vorhaben-Seiten: je Zusage eine Karte, Prüfmaßstab und Rechtsakt/Beleg sind sofort sichtbar; Kopf mit „x von y“, Balken, vier Statuskacheln und Verlauf; Zitierhilfe; Link zum nächsten Vorhaben.
- Alle Seiten eines Parlaments haben dasselbe Kopfband (Flagge, Name, Stand) mit Pfad ab „Start“ und den Reitern Übersicht · je Partei · Kernversprechen · Themen · Updates. Der Reiter „Gesamtprogramm“ entfällt; `gesamtprogramm.html` bleibt als kurze Seite mit Verweis.
- Kernversprechen, Themen und Updates im neuen Erscheinungsbild; Verlauf der Kernversprechen als Liniendiagramm; Balken der Kernversprechen zeigen jetzt auch beschlossene und gebrochene Zusagen.
- Auf der Website heißt es durchgehend „Zusagen“ statt „Teilzusagen“ (einmal erklärt auf „So messen wir“; das Regelwerk dort bleibt unverändert). Die Überzeile „Delivery Index“ entfällt. Zusagen beginnen in Listen mit Großbuchstaben.
- Startseite und Länderseite: Link „Alle Updates“ je Parlament.
- Balken auf der Startseite und den Übersichten: Der rote Teil (gebrochen oder Frist verfehlt) steht wieder am rechten Rand, erfüllt und beschlossen links.

## 2026-11-13

- Neues Erscheinungsbild, Etappe 1: Startseite (Bund und Länder getrennt, „Neu im Monat“, die zehn größten Themen je Parlament, zuletzt geänderte Zusagen), Länderseite und die Übersichten von Bund und Baden-Württemberg (Karten je Partei, Verlauf als Liniendiagramm, „Vorhaben für Vorhaben“, „Demnächst wirksam“).
- Die Themen stehen je Parlament auf einer eigenen Seite (`themen.html`, Reiter „Themen“); Kopfzeile, Reiter und Fußzeile sind auf allen Seiten angepasst.
- Das Programm bricht jetzt ab, wenn in den Daten die Spalte `bewertung` und der berechnete Status einer Zusage voneinander abweichen.
- Korrektur: Die Zusage CDU-09 T17 („keine Entlassung von Beamten und Soldaten durch Verwaltungsakt ohne richterlichen Beschluss“) war als erfüllte Bestandszusage gezählt, obwohl sie als nicht erfüllt bewertet ist. CDU/CSU im Oktober 2026: 29,9 % statt 30,1 % (100 statt 101 von 335 Zusagen), gerundet weiter 30 %. Die Werte ab Februar 2025 sind um diese eine Zusage berichtigt; die bisherigen Oktoberwerte bleiben in den Daten erhalten.

## 2026-11-12

- Neu: Baden-Württemberg, 18. Wahlperiode – Index für Grüne (13,6 %, 30 von 221 Zusagen) und CDU (10,5 %, 27 von 256), Stand 31.10.2026; Übersicht mit Themen, Programmgrundlage und Hinweis zu Absichtssätzen, 45 Vorhabenseiten, Updates.
- Kopien der beiden Wahlprogramme unter `programme/laender/bw-18/`.
- „So messen wir“: neuer Abschnitt „Was als Teilzusage zählt“; Programmgrundlage und Bestandszusagen auch für Baden-Württemberg.
- Startseite und Länderseite zeigen die Werte für Baden-Württemberg; Daten-Downloads enthalten Bund und Baden-Württemberg.
- Das Programm, das die Seiten erzeugt, liegt jetzt mit seinen Eingabedaten im Repository (`tools/`).

## 2026-11-11

- Korrektur: Die Zitierhilfe auf den Seiten der Parteien und der Vorhaben nannte eine Adresse ohne den Ordner `bund-21/`; der Link führte ins Leere.
- Korrektur: Sechs Seiten des Bundes (Übersicht, Gesamtprogramm, Kernversprechen, Updates, beide Parteien) nannten Suchmaschinen eine fehlerhafte kanonische Adresse.

## 2026-11-08

- Methodik: Zusagen zählen jetzt unabhängig davon, ob EU, Bund oder Länder sie beschließen müssen; erfüllt, wenn der Rechtsakt gilt (neue Regel E40, angepasst E27, E32, E33, E39). Dadurch 17 zusätzliche Teilzusagen (CDU/CSU 11, SPD 6), Werte rückwirkend ab Februar 2025 neu berechnet.
- Korrektur Oktober 2026: CDU/CSU 30,1 % statt 28,4 %, SPD 37,4 % statt 36,9 % (Gesamtprogramm); Kernversprechen unverändert. Der festgestellte Wert bleibt in den Daten erhalten, die Korrektur steht als eigene Zeile daneben.
- Alle Balkengrafiken haben einheitlich ein Mouseover (Antippen bzw. Tastaturfokus) mit der Liste der Zusagen je Status.
- Vorschau für geteilte Links: eigene Beschreibung je Seite, Spotlight-Seiten mit Datum und Autor.
- Thema „Unternehmen & Finanzmarkt“ heißt jetzt „Wirtschaft, Finanzmarkt & Sport“ (CAP-Hauptthema 15, Domestic Commerce, umfasst auch Sport).

## 2026-11-01

- Korrektur: Datenschutzerklärung wieder in der GitHub-Fassung (mit dem Monatsupdate war versehentlich die frühere Strato-Fassung veröffentlicht worden); Browser-Icons wieder in der ursprünglichen Fassung.
- Monatsupdate Oktober 2026 (festgestellt, Stand 31.10.2026): SPD 36,9 %, CDU/CSU 28,4 % (Gesamtprogramm); Kernversprechen CDU/CSU 35,1 %, SPD 0 %. Neu erfüllt u. a. Bundespolizeigesetz und Sportfördergesetz.
- Spotlight Oktober 2026 „Vier Versprechen im Oktober eingelöst“ ergänzt.
- Jede Seite hat eine eigene Beschreibung für Suchmaschinen.
- Spotlight-Grafiken zeigen bis zu vier Punkte sowie Gesamtprogramm und Kernversprechen.

## 2026-10-25

- Domain `deliverpolitics.org` auf GitHub Pages umgestellt; die Website wird jetzt von GitHub ausgeliefert (zuvor Strato).
- Datenschutzerklärung angepasst: Hosting bei GitHub (USA) statt bei Strato, inklusive Hinweis zur Datenübermittlung.
- `CNAME`-Datei für die Domain `deliverpolitics.org` hinzugefügt.
- README und Changelog eingeführt.
- Erste Version der Website (Stand 30.09.2026) in dieses Repository übernommen.

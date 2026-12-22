# 01 Fachliche Spezifikation

Stand: 21.12.2026 · Status: Entwurf zur Umsetzung · Sprache: Deutsch

## 1 Zweck

Betreiber einer PV-Anlage mit Batteriespeicher in Deutschland wollen entscheiden:

1. Lohnt §14a EnWG **Modul 3** (zeitvariable Netzentgelte, nur zusammen mit Modul 1)?
2. Lohnt ein **dynamischer Stromtarif** (Börsenpreis, Day-Ahead)?
3. Lohnt die **Kombination** aus beidem?
3a. Lohnt ein **Tarif mit günstigem Zeitfenster** (z. B. Octopus Go), allein und zusammen mit Modul 3?
4. Lohnt eine **Speichererweiterung** (zusätzliche nutzbare Kapazität zu frei wählbaren Kosten) – jeweils unter 1–3?

Die Integration beantwortet das **aus den eigenen gemessenen Daten** des Nutzers (Langzeitstatistik von
Netzbezug und Einspeisung) und zeigt die Antwort dauerhaft im Dashboard. Alle Tarif- und Anlagenwerte sind
**Eingaben des Nutzers** und im Dashboard editierbar; die Integration enthält keine verbindlichen Tarifdaten
eines bestimmten Netzbetreibers. Zusätzlich liefert sie das **Netzentgelt Modul 3 als zeitlichen Verlauf**
(ein Sensor, Attribute), z. B. als Eingang für Energiemanagementsysteme.

## 2 Nutzer und Kontext

Ein Privathaushalt mit Home Assistant (inkl. Energie-Dashboard bzw. Langzeitstatistiken) und
- einer **PV-Anlage** (Einspeisung ins Netz, ggf. mit Einspeisevergütung),
- mindestens einem **Batteriespeicher** mit einer **nutzbaren Speicherkapazität** (§3),
- einem **Netzbezugs- und einem Einspeisezähler**, deren Energiewerte als Langzeitstatistik vorliegen,
- optional einem Sensor mit dem **Börsenpreis** (Day-Ahead, netto) für die Szenarien mit dynamischem Tarif,
- optional einem **Hausverbrauchs-** und einem **PV-Erzeugungszähler** (Energie, Langzeitstatistik). Sie sind nötig,
  wenn die vorhandenen Speicher bereits im Bezugs-/Einspeiseprofil stecken (§6a); sonst werden sie nicht gebraucht.

Weitere Verbraucher (E-Auto, Wärmepumpe usw.) sind nicht gesondert modelliert; sie gehen über das
gemessene Verbrauchsprofil ein. Ein intelligentes Messsystem (iMSys) ist Voraussetzung für Modul 3 in der
Praxis, wird aber von der Integration nicht geprüft.

Die Standardwerte der Eingaben (§8) und die Zeitfenster (§7) sind **Beispielwerte** und müssen vom Nutzer
anhand des Preisblatts des eigenen Netzbetreibers und des eigenen Tarifs angepasst werden.

## 3 Begriffe

| Begriff | Bedeutung |
|---|---|
| Modul 1 | Pauschale Netzentgeltreduzierung für steuerbare Verbrauchseinrichtungen (§14a), € pro Jahr |
| Modul 3 | Zeitvariable Netzentgelte in drei Stufen, nur zusammen mit Modul 1, braucht iMSys |
| NT / ST / HT | Niedertarif / Standardstufe / Hochtarif (Arbeitspreis des Netzentgelts, ct/kWh) |
| Tarifzeit | Eintrag der Liste in §7: Stufe (HT oder NT), Start- und Enddatum, Start- und Endstunde. Alle Zeiten ohne Eintrag sind Standardstufe |
| Dynamischer Tarif | Energiepreis = Börsenpreis (Day-Ahead) + Aufschlag; Netzentgelt, Umlagen, Steuern kommen dazu |
| Börsenpreis (Spot) | Netto, €/kWh, ein Sensor des Nutzers mit Langzeitstatistik (stündlich gemittelt) |
| Nutzbare Speicherkapazität | Kapazität des Speichers in kWh, die tatsächlich nutzbar ist, also ohne Reserven und Herstellergrenzen (z. B. 15 kWh Brutto × 0,9) |
| Passiv | Nur der Tarif ändert sich; das Verbrauchsprofil bleibt wie im Basiszeitraum |
| Optimiert | Zusätzlich fährt der Speicher mit seiner nutzbaren Kapazität täglich preisoptimal |
| Messprofil-Modus | Standard: Bezug und Einspeisung am Netzzähler sind das Profil, auf dem die Speicher optimiert werden (der vorhandene Speicher steckt darin schon, wird aber „oben drauf“ gerechnet) |
| Hauslast-Modus | Mit Hausverbrauchs- und PV-Zähler: Das Profil wird **ohne jeden Speicher** rekonstruiert, die vorhandenen Speicher werden darauf simuliert (§6a) |
| Hausverbrauch | Energie, die das Haus tatsächlich verbraucht, **ohne** Speicherladung und -entladung und ohne Speicherverluste (kWh-Zähler) |
| PV-Erzeugung | Gesamte Erzeugung aller PV-Wechselrichter (kWh-Zähler) |
| Profil ohne Speicher | Stundenprofil `last − pv` je Stunde; positiv = Bezug `imp0`, negativ = Einspeisung `exp0` |

## 4 Szenarien

Alle Ergebnisse sind **Ersparnis in € pro Jahr gegenüber dem heutigen Festpreis** (positiv = spart).

| Nr | Szenario | Strompreis je kWh Netzbezug |
|---|---|---|
| S0 | Heute (Referenz) | `fixed` |
| S1 | Modul 1 allein | `fixed`, plus Pauschale `rebate` |
| S2 | Modul 3 (inkl. Modul 1) | `e_fix + netz(Datum, Stunde) + umlagen`, plus `rebate`, minus `m3_base_delta` |
| S3 | Dynamischer Tarif | `(spot + markup)·(1+MwSt) + st + umlagen`, minus `dyn_base` |
| S4 | Kombination | `(spot + markup)·(1+MwSt) + netz(Datum, Stunde) + umlagen`, plus `rebate`, minus `dyn_base`, minus `m3_base_delta` |
| S5 | Zeitfenster-Tarif (z. B. Octopus Go) **ohne** Modul 3 | `go(Stunde)`, Netzentgelt bleibt die Standardstufe (im Preis enthalten); keine Pauschale |
| S6 | Zeitfenster-Tarif **mit** Modul 3 | `go(Stunde) − st + netz(Datum, Stunde)`, plus `rebate`, minus `m3_base_delta` |

mit `e_fix = fixed − st − umlagen` (Energieanteil des heutigen Festpreises, brutto).

**Zeitfenster-Tarif (S5, S6).** `go(h)` = `go_low` in den Stunden des ganzjährig geltenden Fensters
`[go_from, go_to)` (über Mitternacht, wenn `go_from > go_to`; bei `go_from = go_to` gibt es kein Fenster), sonst
`go_high`. Beide Preise sind **Arbeitspreise brutto inklusive Netzentgelt (Standardstufe), Umlagen und Steuern**,
wie `fixed`. In S6 wird der Unterschied zum Standardnetzentgelt bewertet: `− st + netz(Datum, Stunde)`, wie Modul 3 bei
`fixed` (S2). Ein Grundpreisunterschied des Tarifs wird **nicht** berücksichtigt (0 €/Jahr, bewusste Vereinfachung);
S5 hat keine Modul-1-Pauschale, S6 dieselbe Pauschale und denselben Zusatz-Grundpreis wie S2.

Jedes der Szenarien S2–S6 wird in **drei Varianten** gerechnet:

- **passiv**: gleiches Profil, nur Tarifänderung.
- **mit Speicher**: plus tägliche Optimierung mit der nutzbaren Speicherkapazität `flex_kwh`.
- **mit Erweiterung**: Optimierung mit `flex_kwh + extra_kwh`.

Abgeleitet: **Mehrwert der Erweiterung** = (mit Erweiterung) − (mit Speicher) und
**Amortisation** = `invest / Mehrwert` in Jahren (nur wenn Mehrwert > 1 €/Jahr, sonst „lohnt nicht“).

Im **Hauslast-Modus** (§6a) bleibt **passiv** unverändert; **mit Speicher** und **mit Erweiterung** bedeuten dort
„alle Speicher werden preisoptimal gefahren“ im Vergleich zum heutigen Betrieb, und der Mehrwert der Erweiterung
ist der Grenznutzen auf dem Profil ohne Speicher.

## 5 Preismodell (Einheiten und Formeln)

- Intern €/kWh; Eingaben des Nutzers in **ct/kWh** (Netzentgelt, Arbeitspreis, Umlagen, Aufschlag,
  Verschleiß) bzw. €/Jahr; Umrechnung zentral.
- `netz(d, h)` = `nt`, `st` oder `ht` je nach Stufe der Tarifzeit (§7) für Datum `d` und Stunde `h`; ohne Tarifzeit `st`.
- `umlagen` = Konzessionsabgabe + KWKG + §19-Umlage + Offshore + Stromsteuer, **brutto**, ein Wert.
- Mehrwertsteuer nur auf `(spot + markup)`; Netzentgelt, Umlagen, `fixed` sind bereits brutto.
- Negative Börsenpreise werden an den Kunden durchgereicht (Energieanteil kann negativ werden;
  Netzentgelt und Umlagen bleiben positiv).
- Einspeisevergütung `feedin` (€/kWh) gilt nur bei Börsenpreis ≥ 0; bei negativem Börsenpreis 0
  (Annahme: Anlage ab 25.02.2025, Solarspitzengesetz).
- Jahreswerte: Summe über die **letzten 12 vollen Monate**, auf 365 Tage skaliert, wenn weniger
  vollständige Tage vorliegen.

## 6 Speicheroptimierung (fachliche Regeln)

Je **Kette aufeinanderfolgender Tage** (Punkt 5) und je Szenario mit bekannten Preisen (Day-Ahead) und dem
**tatsächlichen** Bezugs-/Einspeiseprofil als Rest nach dem vorhandenen System:

1. Der Speicher startet jede **Kette** leer. Der Füllstand am Ende eines Tages ist der Anfangsstand des nächsten
   (**Tagesübergang**): Was um 23:55 im Speicher ist, steht um 00:05 zur Verfügung, und Laden im Niedertarif
   vor Mitternacht (z. B. 23–5 Uhr) nutzt dem Folgetag. Der Endstand der **Kette** wird nicht bewertet.
2. **Laden** darf aus Überschuss (zuerst, Opportunitätskosten = Einspeisevergütung der Stunde) und
   aus dem Netz (Kosten = Bezugspreis der Stunde). **Entladen** ersetzt zuerst Netzbezug; Rest geht
   ins Netz (Vergütung der Stunde).
3. Wirkungsgrad `eta_rt` (Laden × Entladen), je Richtung `√eta_rt`.
4. Lade- und Entladeleistung je Stunde ≤ `power_kw` (vorhandener Speicher) bzw. `power_kw + extra_power_kw`
   (mit Erweiterung), jeweils in kW = kWh je Stunde; Füllstandsraster 1 kWh; Verschleißkosten je kWh Durchsatz.
4a. **Netzanschluss:** Zusätzlich begrenzt die Leistung des Netzanschlusses den Speicher. In jeder Stunde
   darf der Bezug (gemessener Bezug des Haushalts **plus** Laden des Speichers aus dem Netz) höchstens
   `grid_import_kw · 1 h` betragen, die Einspeisung (gemessene Einspeisung **plus** Entladen ins Netz,
   abzüglich dessen, was der Speicher aus Überschuss aufnimmt) höchstens `grid_export_kw · 1 h`.
   Der Wert 0 bedeutet „unbegrenzt“ (dann verhält sich die Rechnung wie ohne diese Regel). Die Begrenzung
   gilt auf Stundenbasis (Mittelwert je Stunde); kurze Spitzen innerhalb der Stunde werden nicht abgebildet.
   Hintergrund: Ein großer Speicher mit hoher Leistung kann sonst Netzbezug oder Einspeisung verschieben,
   die der Anschluss (Hauptsicherung, Netzbetreiber-Vorgabe, Einspeisebegrenzung) gar nicht zulässt.
5. Eine **Kette** besteht aus Kalendertagen mit vollständigen Daten (§5), die ohne Lücke aufeinanderfolgen. Fehlt ein
   Tag oder wird er verworfen (unvollständige Preise, §6a Datenlücken), beginnt danach eine neue Kette mit leerem
   Speicher. Es werden keine Tage übersprungen (auch ein Tag ohne Netzbezug kann Überschuss einspeichern oder halten).
6. Das Ergebnis je Kette ist das **exakte Optimum** (Dynamische Programmierung über alle Stunden der Kette, der
   Füllstand wird über Mitternacht mitgeführt); das Verfahren muss gegen eine Vollenumeration für kleine Fälle
   identisch sein (AK-4, AK-27).

Bewusste Vereinfachungen (müssen im Dashboard sichtbar benannt sein): Die Preise und das Profil der **ganzen Kette**
sind im Voraus bekannt (Vorwissen auch über mehrere Tage, nicht nur Day-Ahead; bei ≤ ~45 kWh Speicher gering, aber
leicht optimistisch); keine Prognosefehler; im Messprofil-Modus ist der vorhandene Speicherbetrieb im Basisprofil enthalten (der
Speicher wird mit seiner nutzbaren Kapazität „oben drauf“ gerechnet, was den Nutzen eines schon
gut gefahrenen Speichers und der Erweiterung **unterschätzt**; mit Hauslast- und PV-Zähler entfällt das, §6a);
keine iMSys-/Steuerboxkosten.

## 6a Hauslast-Modus (Profil ohne Speicher)

**Problem.** Bezug und Einspeisung am Netzzähler sind das Ergebnis aus Hausverbrauch, PV und dem **tatsächlichen**
Betrieb der vorhandenen Speicher. Rechnet man auf diesem Rest einen Speicher noch einmal „oben drauf“, hat die
Erweiterung kaum noch etwas zu tun, weil der vorhandene Speicher den teuren Bezug schon weggenommen hat. Der
Mehrwert der Erweiterung und der Nutzen des Speichers werden dadurch **zu klein** ausgewiesen.

**Verfahren.** Sind in der Einrichtung **Hausverbrauchs- und PV-Zähler** angegeben, wird je Stunde das Profil ohne
Speicher gebildet und darauf optimiert:

1. `n(h) = last(h) − pv(h)` (kWh in der Stunde), `imp0 = max(0, n)`, `exp0 = max(0, −n)`.
2. Die Regeln aus §6 (Laden aus Überschuss zuerst, Entladen ersetzt Bezug, Wirkungsgrad, Leistung,
   Netzanschluss, Tages-DP) gelten unverändert auf `imp0`/`exp0`. `flex_kwh`, `power_kw` und die Netzanschlusswerte
   beschreiben dann die **Gesamtheit aller vorhandenen Speicher** (z. B. zwei Speicher: Summe der nutzbaren
   Kapazitäten und Leistungen).
3. Der gemessene Bezug `imp_m` und die gemessene Einspeisung `exp_m` am Netzzähler bleiben die Referenz für **heute**
   (S0) und für **passiv**. Je Szenario `s` mit Bezugspreis `cb` und Vergütung `fi` ist
   `G_real(s) = Σ imp_m·cb − Σ exp_m·fi` (heutiger Betrieb im Tarif `s`) und
   `K0(s) = Σ imp0·cb − Σ exp0·fi` (ohne Speicher). Dann gilt, mit `opt(V)` = Optimierungsergebnis der Variante `V`
   (≤ 0 = Gewinn):
   - `speicher(s) = passiv(s) + G_real(s) − K0(s) − opt(flex)`
   - `erweiterung(s) = passiv(s) + G_real(s) − K0(s) − opt(flex + extra)`
   - `mehrwert(s) = opt(flex) − opt(flex + extra)` (≥ 0)
4. **Im Messprofil-Modus ist `imp0 = imp_m`, `exp0 = exp_m`, also `G_real − K0 = 0`:** alle Ergebnisse sind
   dann identisch zu denen vor dieser Funktion (Golden-Test, AK-5).
5. **Datenlücken.** Fehlt für eine Stunde ein Verbrauchs- oder PV-Wert (oder ist er `NaN`/unendlich), wird der
   **ganze Tag verworfen** (nicht mit 0 aufgefüllt, sonst entstünden Scheineinspeisung oder Scheinbezug).
   **Negative** Stundenwerte (Zählerreset, zeitversetzt aktualisierte Quellzähler eines Template-Summensensors)
   werden wie bei Bezug und Einspeisung auf **0** gesetzt; der Tag bleibt erhalten. Das übrige Verfahren (mindestens 200 vollständige Tage, Skalierung auf
   365 Tage, §5) gilt unverändert.

**Aussage der Ergebnisse im Hauslast-Modus.** „Mit Speicher“ ist der Wert, wenn **alle** vorhandenen Speicher
perfekt (Vorwissen der Preise, §6) nach dem Szenario-Tarif gefahren würden, verglichen mit dem heutigen Betrieb.
Er ist deshalb eine **Obergrenze**; ein schon gut gefahrener Speicher zeigt einen kleinen Zuwachs, ein auf
Eigenverbrauch gefahrener einen großen. Der Mehrwert der Erweiterung ist ihr Grenznutzen auf dem Profil ohne
Speicher und damit nicht mehr durch den heutigen Speicherbetrieb verfälscht.

**Weitere Vereinfachungen in diesem Modus:** Stundenmittel (Saldierung von Verbrauch und PV innerhalb der Stunde, keine
Spitzen); Verluste des PV-Wechselrichters stecken im Hausverbrauch, wenn dieser aus Bilanzzählern gebildet wird;
Abregelung der PV (z. B. EEG-Begrenzung) ist nicht abgebildet; der Hausverbrauch enthält keine Speicherverluste
(Standby, Wandlung).

## 7 Tarifzeiten Netzentgelt

Der Nutzer pflegt eine **Liste von Tarifzeiten**, getrennt nach Hochtarif (HT) und Niedertarif (NT). Alle
Zeiten, die in keiner Tarifzeit liegen, gelten als **Standardstufe** (ST). Ein Eintrag besteht aus:

| Feld | Bedeutung |
|---|---|
| Stufe | Hochtarif oder Niedertarif |
| Startdatum, Enddatum | konkrete Kalendertage inkl. Jahr, beide **einschließlich** (z. B. 01.01.2026 – 31.03.2026) |
| Startstunde | 0–23, volle Stunde, ab der die Tarifzeit täglich gilt |
| Endstunde | 1–24, volle Stunde, bis zu der sie gilt (**ausschließlich**; 17 bis 19 = 17:00–19:00 Uhr) |

- **Über Mitternacht:** Ist die Endstunde kleiner als die Startstunde (z. B. 23 bis 5), gilt die Tarifzeit
  an jedem Tag des Datumsbereichs von der Startstunde bis Mitternacht und von Mitternacht bis zur Endstunde.
  Start- und Endstunde dürfen nicht gleich sein; 0 bis 24 bedeutet ganztägig.
- **Mehrere Tarifzeiten pro Tag sind erlaubt:** Datumsbereiche dürfen sich überschneiden, so lassen sich für
  denselben Tag mehrere HT- und NT-Zeiten festlegen (z. B. NT 23–5 Uhr, HT 11–13 Uhr und HT 17–19 Uhr, alle
  ganzjährig). **Nicht erlaubt** ist nur, dass an einem Tag dieselbe Stunde in zwei Einträgen liegt (egal ob
  HT oder NT). Nur dann wird der Eintrag mit einer verständlichen Meldung, die den Konflikt nennt, am
  betroffenen Feld abgelehnt und nicht gespeichert. Gleiche Stunden an verschiedenen Tagen (disjunkte
  Datumsbereiche) und angrenzende Stunden (z. B. 11–13 und 13–15) sind kein Konflikt.
- **Eingabe:** im Optionsdialog der Integration als Liste: Eintrag hinzufügen, bearbeiten, löschen. Der
  Dialog zeigt die aktuelle Liste **mit dem jeweiligen Netzentgelt** (z. B. „NT 01.01.2026–31.12.2026,
  23:00–05:00: 4,41 ct/kWh“) und den Preis der Standardstufe für alle übrigen Zeiten. Intern wird bei Bedarf eine vollständige Zeittabelle (Datum × Stunde →
  Stufe) aufgebaut; der Nutzer sieht sie nie.
- **Standard:** beim ersten Einrichten steht eine Beispielliste für das laufende Kalenderjahr
  (01.01.–31.12.): NT 23–5 Uhr, HT 11–13 Uhr, HT 17–19 Uhr – **Annahme**, vom Nutzer anzupassen.
- Die Preise `nt`, `st`, `ht` gelten ganzjährig (siehe offene Frage F-2).
- Datum und Stunde richten sich nach der **lokalen** Zeit (Europe/Berlin), Zeitumstellung korrekt
  (23/25-Stunden-Tage).
- **Netzentgelt-Sensor** (heute/morgen): wendet die Tarifzeiten mit **exaktem Datum** an. Liegt ein Tag in
  keiner Tarifzeit (z. B. weil das Jahr nicht gepflegt ist), gilt dort die Standardstufe.
- **Auswertung (Rückblick auf die letzten 12 Monate):** Die Tarifzeiten werden **nur nach Tag und Monat**
  angewendet. Jeder Tag der Statistik wird dazu auf das Jahr der Berechnung abgebildet (29.02. auf 28.02.,
  wenn das Jahr kein Schaltjahr ist) und dort nachgeschlagen. So gilt der aktuelle Tarif für den ganzen
  Zeitraum, ohne dass Vorjahre gepflegt werden müssen.
- Der Sensor liefert: aktuellen Preis, aktuelle Stufe, Quartal, die Preise, die Tarifzeiten und einen
  Verlauf für heute und morgen (stündlich) im selben Format wie die EPEX-Sensoren (`price_per_kwh`),
  damit Diagramme und Energiemanagementsysteme ihn wie einen Preissensor nutzen können.
- **Übernahme aus Version 1.0.0:** Die früheren Quartals-Zeitfenster (24 Zeichen je Quartal) werden beim
  ersten Laden verlustfrei in Tarifzeiten mit den Daten des Quartals im aktuellen Jahr umgewandelt.

## 8 Eingaben (im Dashboard editierbar)

| Schlüssel | Name | Einheit | Standard | Status |
|---|---|---|---|---|
| fixed | Arbeitspreis heute (brutto) | ct/kWh | 34,10 | Beispiel; eigenen Tarif eintragen |
| st | Netzentgelt Standardstufe | ct/kWh | 11,06 | Beispiel (Preisblatt des Netzbetreibers 2026); **Annahme**: gleich heutigem Netzentgelt |
| nt | Netzentgelt Niedertarif | ct/kWh | 4,41 | Beispiel (Preisblatt des Netzbetreibers 2026, brutto) |
| ht | Netzentgelt Hochtarif | ct/kWh | 16,07 | Beispiel (Preisblatt des Netzbetreibers 2026, brutto) |
| levies | Umlagen und Steuern | ct/kWh | 8,8 | **Schätzung** (KA 2,84 + KWKG/§19/Offshore ≈ 3,5 + Stromsteuer 2,44, brutto) |
| vat | Mehrwertsteuer | % | 19 | verifiziert |
| markup | Aufschlag dynamischer Tarif | ct/kWh netto | 2,0 | **Annahme** |
| dyn_base | Mehr-Grundgebühr dynamisch | €/Jahr | 40 | **Annahme** |
| rebate | Modul-1-Pauschale | €/Jahr | 162,91 | Beispiel (Preisblatt des Netzbetreibers 2026, brutto) |
| m3_base_delta | Zusatz-Grundpreis Modul 3 | €/Jahr | 0 | **unbekannt** |
| feedin | Einspeisevergütung | ct/kWh | 6,29 | Beispiel; tatsächlichen anzulegenden Wert bzw. Vergütung eintragen |
| eta_rt | Wirkungsgrad Speicher | % | 88 | Annahme |
| flex_kwh | Nutzbare Speicherkapazität (vorhanden) | kWh | 13,5 | Beispiel: 15 kWh × 0,9 nutzbar |
| extra_kwh | Nutzbare Kapazität der Speichererweiterung | kWh | 14,4 | Beispiel: 16 kWh × 0,9 nutzbar |
| power_kw | Lade-/Entladeleistung des vorhandenen Speichers | kW | 6,75 | Beispiel (13,5 kWh × 0,5) |
| extra_power_kw | Zusätzliche Lade-/Entladeleistung durch die Erweiterung | kW | 7,2 | Beispiel; 0, wenn die Erweiterung am selben Wechselrichter hängt |
| grid_import_kw | Netzanschluss: maximale Bezugsleistung | kW | 0 (unbegrenzt) | Nutzerangabe (Hauptsicherung, Anschlussvertrag) |
| grid_export_kw | Netzanschluss: maximale Einspeiseleistung | kW | 0 (unbegrenzt) | Nutzerangabe (Netzbetreiber, ggf. Einspeisebegrenzung) |
| go_low | Zeitfenster-Tarif: Preis im günstigen Fenster (brutto) | ct/kWh | 20,0 | **Platzhalter**; Wert des eigenen Tarifs eintragen |
| go_high | Zeitfenster-Tarif: Preis außerhalb des Fensters (brutto) | ct/kWh | 34,1 | **Platzhalter** (gleich `fixed`); eintragen |
| go_from | Zeitfenster-Tarif: Fenster ab Stunde | Stunde (0–23) | 0 | **Platzhalter**, ganzjährig |
| go_to | Zeitfenster-Tarif: Fenster bis Stunde (ausschließlich) | Stunde (0–24) | 5 | **Platzhalter**, ganzjährig |
| wear | Verschleiß | ct/kWh | 0 | Annahme |
| invest | Kosten Erweiterung | € | 1500 | Beispiel; eigene Kosten eintragen |
| tarifzeiten | Liste der HT-/NT-Tarifzeiten | Liste (Optionsdialog) | siehe §7 | Annahme |

Die Standardwerte stammen aus der Referenzanlage des Autors (Netzbetreiber SachsenNetze, Dresden, Stand 2026)
und sind **Beispielwerte**. Wer einen anderen Netzbetreiber oder Tarif hat, trägt seine eigenen Werte ein.

**Hilfe zu jedem Eingabefeld:** Wer unsicher ist, bekommt dort, wo er das Feld pflegt, eine Detailhilfe
mit drei Angaben: (1) **wozu** das Feld dient bzw. wie es in die Rechnung eingeht, (2) **was** einzutragen
ist (Einheit, brutto/netto, Beispiel), (3) **woher** der Wert kommt (z. B. Preisblatt des Netzbetreibers,
Stromrechnung, Datenblatt des Speichers, Vertrag). Der Laie soll dafür nie in einer Doku oder README nachschlagen
müssen; der geübte Nutzer soll nicht gestört werden und keinen Platz verlieren:

- Der Optionsdialog zeigt die Themen direkt als **eigene Menüeinträge**: **Netzentgelt**, **Strompreis und
  Tarife**, **Speicher**, **Netzanschluss** (dazu die Einträge für die Tarifzeiten). Die Quellsensoren sind dem
  passenden Thema zugeordnet: der Börsenpreis-Sensor gehört zu „Strompreis und Tarife“, Bezugs- und
  Einspeisezähler gehören zu „Netzanschluss“; einen eigenen Eintrag „Quellsensoren“ gibt es nicht mehr.
- Jedes Thema öffnet ein Formular mit seinen Feldern; ganz oben steht ein **eingeklappter Hilfeblock** („Hilfe zu
  den Feldern“) mit Wozu/Was/Woher je Feld dieses Themas (auch für die Sensoren); die Felder bleiben kompakt.
- Im Hilfeblock steht der Schalter **„Hilfe beim nächsten Öffnen aufgeklappt anzeigen“** (in allen Themen derselbe,
  eine gemeinsame Einstellung je Instanz, Standard: aus). Ist er an, öffnen alle Themen den Hilfeblock aufgeklappt.
  Die Einstellung wird mit „OK“ übernommen, übersteht Neustarts, ist keine Entität und löst keine Neuberechnung aus.
- Die Tarifzeiten (§7) und die Sensoren haben zusätzlich eine kurze Beschreibung direkt am Feld.
- Die Zahlen-Entitäten bleiben für schnelles Ändern im Dashboard bestehen (für geübte Nutzer); beide Wege
  ändern dieselben Werte. Home Assistant bietet an Entitäten keine Feldhilfe und in Formularen keine
  aufklappbaren Hilfe-Symbole je Feld; deshalb der eingeklappte Block.
- Die Hilfetexte sind Deutsch und Englisch verfügbar.

Datenquellen (konfigurierbar im Einrichtungsdialog): Bezugszähler, Einspeisezähler, Börsenpreis-Sensor sowie
**optional** Hausverbrauchszähler und PV-Erzeugungszähler (Hauslast-Modus, §6a; nur zusammen). Die beiden optionalen
Sensoren gehören zum Thema „Netzanschluss“ und sind im Einrichtungsdialog nicht vorbelegt. Alle Energiesensoren
dürfen in Wh, kWh oder MWh geführt werden; die Rechnung normiert auf kWh.

Wer keinen Hausverbrauchssensor hat, kann ihn aus Bilanzzählern bilden (Netzbezug − Einspeisung + PV +
Speicherentladung − Speicherladung, je Speicher); ein Beispiel (Template-Sensor) steht in `examples/{de,en}/`.

## 9 Ausgaben

1. **Sensor „Netzentgelt Modul 3“**: Zustand = aktueller Preis (ct/kWh brutto); Attribute `stufe`,
   `quartal`, `preise`, `zeitplan` (Liste der Tarifzeiten), `data` (Verlauf heute+morgen).
2. **Sensor „Wirtschaftlichkeit“**: Zustand = Status (`nicht_berechnet`, `rechnet`, `fertig`, `fehler`);
   Attribute `berechnet_am`, `basis`, `szenarien`, `annahmen`, `fehler`. `basis` nennt zusätzlich den `modus`
   (`messprofil` oder `hauslast`) und im Hauslast-Modus `verbrauch_kwh` und `pv_kwh` (Jahreswerte, hochgerechnet).
3. **Zahlen-Entitäten** für alle Zahleneingaben (§8) und der **Optionsdialog** für die Tarifzeiten (§7), **Button** „Neu berechnen“.
4. Ein mitgeliefertes **Dashboard-Beispiel** (YAML im Repo) mit: Tabelle der Szenarien, Balkendiagramm,
   Eingabekarte, Preisverlauf des Netzentgelts.

## 9a Mehrere Instanzen

Die Integration lässt sich **mehrfach einrichten**, z. B. um verschiedene Basisdaten (andere Zähler oder
Zeiträume) gegenüberzustellen oder unterschiedliche Standorte und Annahmen durchzuspielen.

- Jede Instanz hat einen **eigenen Namen** (im Einrichtungsdialog vergeben, Pflichtfeld, eindeutig), eigene
  Quellsensoren, Eingaben (§8), Tarifzeiten (§7), Ergebnisse und ein eigenes Gerät. Name der Instanz =
  Gerätename; er steckt in den Entitätsnamen und -IDs, sodass sich die Instanzen im Dashboard unterscheiden lassen.
- Instanzen sind **vollständig unabhängig**: Änderungen, Neuberechnungen oder das Löschen einer Instanz
  beeinflussen eine andere nie.
- Berechnungen aller Instanzen laufen **nacheinander, nie gleichzeitig**: Eine Instanz, die ihren Lauf
  startet, während eine andere rechnet, wartet, bis sie dran ist (Status `rechnet`). Das schützt den
  Event-Loop und kleine Geräte (Single-Flight über alle Instanzen).
- Eine bestehende Einrichtung (Version 1.x) bleibt als erste Instanz mit ihrem bisherigen Namen und
  allen Entitäten unverändert.

## 10 Nicht-Ziele

Keine Steuerung von Geräten (das übernimmt ein Energiemanagementsystem); keine Prognose zukünftiger Preise; keine Berechnung
von iMSys-/Steuerboxkosten; keine Abrechnung; keine Cloud-Zugriffe; keine Mehrsprachigkeit über
Deutsch/Englisch hinaus; kein Kopieren oder Vergleichen von Instanzen in der Oberfläche (siehe §9a).

## 11 Akzeptanzkriterien

- **AK-1** Nach Einrichtung existieren alle Entitäten aus §9 unter einem Gerät, das den Namen der Instanz
  trägt (Standard „Netzentgelt-Rechner“).
- **AK-2** Zahleneingaben sind im Dashboard änderbar, werden validiert (Bereiche),
  überstehen einen HA-Neustart und lösen **keine** automatische Neuberechnung aus, aktualisieren aber
  den Netzentgelt-Sensor sofort.
- **AK-3** Der Netzentgelt-Sensor liefert zu jeder Viertelstunde den richtigen Preis gemäß Tarifzeiten (Datum,
  Stunde) und Zeitumstellung; `data` enthält 24 (heute) + 24 (morgen) Stundenwerte, an Zeitumstellungstagen 23/25.
- **AK-4** Die Optimierung (Tages-DP) stimmt in 100 % von ≥ 1000 zufälligen kleinen Fällen mit der
  Vollenumeration überein (Property-Test).
- **AK-5** Für ein festes synthetisches Jahr entsprechen alle Szenario-Ergebnisse den Golden-Werten
  (Toleranz ±0,01 €).
- **AK-6** „Neu berechnen“ startet genau einen Lauf; währenddessen weitere Auslöser werden ignoriert;
  Status wechselt `rechnet` → `fertig`/`fehler`.
- **AK-7** Eine Berechnung (12 Monate Stundendaten) blockiert den Event-Loop nie länger als 50 ms am
  Stück und beendet auf einem Raspberry Pi 5 in < 30 s (E2E-Messung auf Referenzgerät, im CI relativ
  zum Prototyp).
- **AK-8** Fehlende Statistik, fehlende Preise oder < 200 vollständige Tage → Status `fehler` mit
  verständlicher Meldung, keine Ausnahme im Log außer einer INFO/WARNING-Zeile.
- **AK-9** Automatische Neuberechnung am 1. jedes Monats um 03:30 Uhr und – falls noch keine
  Ergebnisse vorliegen – 5 Minuten nach HA-Start.
- **AK-10** Ergebnisse überstehen HA-Neustart (persistiert), Zustand bleibt `fertig`.
- **AK-11** Konfigurierbare Quellsensoren; Auswahl nicht vorhandener Entitäten wird abgelehnt. Die Quellsensoren sind
  im Einrichtungsdialog **nicht vorbelegt** (keine anlagenspezifischen Standardwerte).
- **AK-13** Tarifzeiten lassen sich im Optionsdialog hinzufügen, bearbeiten und löschen. Die Änderung wirkt
  sofort auf den Netzentgelt-Sensor, löst **keine** Neuberechnung aus und übersteht einen HA-Neustart.
- **AK-14** Ungültige Tarifzeiten (Enddatum vor Startdatum, Start- gleich Endstunde, Stunden außerhalb des
  Bereichs, gleiche Stunde am selben Tag wie in einem anderen Eintrag) werden mit lokalisierter Meldung am betroffenen Feld
  abgelehnt; nichts wird gespeichert, die Integration bleibt stabil.
- **AK-15** Tarifzeiten über Mitternacht (z. B. 23–5 Uhr) und ganztägige (0–24 Uhr) werden korrekt angewendet;
  alle Zeiten ohne Tarifzeit sind Standardstufe.
- **AK-16** Die Auswertung wendet Tarifzeiten nach Tag/Monat auf das Jahr der Berechnung an (29.02. → 28.02.
  in Nichtschaltjahren); die Ergebnisse mit den früheren Quartals-Zeitfenstern bleiben dabei identisch
  (Golden-Test).
- **AK-17** Gespeicherte Quartals-Zeitfenster aus Version 1.0.0 werden verlustfrei in Tarifzeiten
  umgewandelt; veraltete Zeitfenster-Entitäten werden entfernt.
- **AK-18** Zu jedem Eingabefeld gibt es eine Detailhilfe mit Zweck, einzutragendem Wert und Bezugsquelle in Deutsch
  und Englisch: je Thema (Netzentgelt, Strompreis und Tarife, Speicher, Netzanschluss) in einem eingeklappten
  Hilfeblock für alle Felder dieses Themas inkl. der zugeordneten Sensoren, an Tarifzeiten und Sensoren zusätzlich als
  Feldbeschreibung. Ändert ein Thema einen Sensor, wird die Instanz neu geladen; reine Zahlenänderungen nicht. Der Dialog speichert die Werte wie die Zahlen-Entitäten (kein Neurechnen,
  der Netzentgelt-Sensor aktualisiert sofort); Test: kein Zahlenfeld ohne Hilfetext in beiden Sprachen.
- **AK-19** Mit `grid_import_kw = grid_export_kw = 0` sind alle Ergebnisse identisch zu denen ohne
  Netzanschlussbegrenzung (Golden-Test); mit Begrenzung hält jeder optimierte Tag in jeder Stunde Bezug und
  Einspeisung innerhalb der Grenzen, und die Ersparnis ist nie größer als ohne Begrenzung. Die Tages-DP
  stimmt weiterhin mit der Vollenumeration überein (AK-4, auch mit Begrenzung).
- **AK-20** Es lassen sich mehrere Instanzen einrichten (Name Pflicht und eindeutig, lokalisierte Meldung am
  Feld). Jede hat eigene Entitäten, Eingaben, Tarifzeiten und Ergebnisse; Änderungen, Berechnung oder Löschen
  einer Instanz lassen die andere unverändert (inkl. Neustart).
- **AK-21** Berechnungen verschiedener Instanzen laufen nie gleichzeitig; eine wartende Instanz hat Status
  `rechnet` und rechnet danach genau einmal (AK-6 gilt je Instanz weiter).
- **AK-22** Statt der C-Rate werden **Lade-/Entladeleistungen in kW** eingegeben (vorhanden und zusätzlich durch die
  Erweiterung). Gespeicherte Werte aus Version ≤ 1.1 werden umgerechnet (`power_kw = c_rate × flex_kwh`,
  `extra_power_kw = c_rate × extra_kwh`), sodass die Ergebnisse identisch bleiben; die alte Entität „C-Rate“ verschwindet.
- **AK-23** Der Schalter „Hilfe beim nächsten Öffnen aufgeklappt anzeigen“ wirkt in allen Themen gleich: eingeschaltet
  und mit „OK“ bestätigt, öffnet jedes Thema den Hilfeblock aufgeklappt, ausgeschaltet eingeklappt; die Einstellung
  übersteht einen Neustart und ist keine Entität.
- **AK-24** Hausverbrauchs- und PV-Zähler sind **optional** und nur **zusammen** angebbar (Einrichtung und Thema
  „Netzanschluss“, nicht vorbelegt). Nur einer von beiden → lokalisierte Meldung am Feld; nicht vorhandene Entität
  → Meldung wie AK-11; Änderung lädt die Instanz neu. Ohne beide ist das Verhalten **identisch** zu vorher (Golden-
  Test AK-5, Modus `messprofil`). Beide Sensoren haben Detailhilfe (AK-18) in Deutsch und Englisch.
- **AK-25** Rechenkern im Hauslast-Modus (§6a): (a) entspricht `last − pv` dem gemessenen Netzprofil (kein Speicher
  vorhanden), sind alle Ergebnisse **identisch** zum Messprofil-Modus; (b) Golden-Test auf einem synthetischen Jahr
  mit simuliertem Bestandsspeicher (Toleranz ±0,01 €); (c) `erweiterung ≥ speicher` und `mehrwert ≥ 0`; (d) die
  Tages-DP stimmt weiter mit der Vollenumeration überein (AK-4) auf `imp0`/`exp0`.
- **AK-26** Datenlücken im Hauslast-Modus: Ein Tag mit fehlendem oder nicht endlichem Stundenwert bei Verbrauch
  oder PV wird verworfen, nicht mit 0 aufgefüllt. Ein **negativer** Stundenwert wird auf 0 gesetzt, der Tag bleibt. Bleiben weniger als 200 Tage, ist der Status `fehler` mit einer Meldung,
  die Verbrauchs-/PV-Sensor und die Anzahl brauchbarer Tage nennt (Log: eine WARNING-Zeile, AK-8). `basis` enthält
  `modus`, `verbrauch_kwh`, `pv_kwh`.
- **AK-27** Tagesübergang (§6, 1 und 5): (a) Eine Kette aus **einem** Tag ergibt exakt das bisherige Tagesergebnis
  (Start leer, Ende frei); (b) in einem Beispiel mit NT 23–5 Uhr liefert das Laden vor Mitternacht dem Folgetag
  Nutzen, und die Ersparnis ist **nicht kleiner** als bei Neustart je Tag mit leerem Speicher; (c) ein fehlender oder
  verworfener Tag trennt zwei Ketten (der Speicher startet danach leer); (d) die Ketten-DP stimmt in ≥ 1000 zufälligen
  kleinen Fällen mit zwei bis drei Tagen mit der Vollenumeration überein (auch mit Netzanschlussbegrenzung); (e) die
  Rechenzeit (AK-7) bleibt im selben Rahmen. Die Golden-Werte (AK-5) werden dafür **bewusst** neu erzeugt und im PR
  begründet.
- **AK-28** Zeitfenster-Tarif (§4 S5/S6): (a) Der Bezugspreis ist `go_low` in den Stunden des Fensters (auch über
  Mitternacht, z. B. 22 bis 6) und sonst `go_high`; `go_from = go_to` ergibt überall `go_high`. (b) S6 ist
  `go(h) − st + netz(h)` (Netzentgelt-Stufe der Tarifzeit), S5 ist `go(h)`. (c) Mit `go_low = go_high = fixed` ist S5
  **passiv** 0 €; S6 passiv entspricht S2 (Modul 3 gegenüber `fixed`). (d) Beide Szenarien laufen durch dieselbe
  Speicheroptimierung (AK-4, AK-27) und liefern `passiv`, `speicher`, `erweiterung`, `mehrwert`, `amortisation_jahre`;
  die Schlüssel in den Attributen heißen `go` und `go_modul3`. (e) Die vier Eingaben sind Zahlenentitäten und im Thema
  „Strompreis und Tarife“ mit Detailhilfe (AK-18) in Deutsch und Englisch.
- **AK-12** Deutsche Oberfläche; alle Texte übersetzbar (`translations/de.json`, `en.json`).

## 12 Offene Fragen (vor/bei Umsetzung klären)

- **F-1** Gelten die HT/NT-Fenster beim eigenen Netzbetreiber ganzjährig gleich? (Standard: ja.)
- **F-2** Variieren auch die Preise je Quartal? Wenn ja: Preise je Quartal als zusätzliche Eingaben
  (Datenmodell ist vorbereitet, siehe Tech-Spec §3.3).
- **F-3** Entspricht die Standardstufe von Modul 3 dem heutigen Arbeitspreis des Netzentgelts?
- **F-4** Höhe der Modul-1-Pauschale netto/brutto und ob sie mit Modul 3 unverändert bleibt.
- **F-5** Gesamthöhe von Umlagen und Steuern 2026 (genaue Werte einsetzen).
- **F-6** Ist `feedin` = 6,29 ct der tatsächliche anzulegende Wert? (Teileinspeisung, 23,8 kWp.)
- **F-7** Soll die Auswertung später auch den **Ist-Betrieb** (Modul 3 aktiv) gegen die Prognose
  vergleichen? (Dann zusätzliche Kennzahlen.)
- **F-9** Soll später auch eine Begrenzung nach §14a (z. B. Dimmung steuerbarer Verbrauchseinrichtungen auf
  4,2 kW) modelliert werden? Heute: nein, nur Netzanschlussleistung (§6 4a).
- **F-10** Mindestanzahl Tage im Hauslast-Modus: Ein neu angelegter Hausverbrauchssensor hat zunächst wenig
  Historie (der Autor: seit 01.08.2026 sauber). Vorschlag: bei 200 bleiben und nach Statistik-Rückfüllung rechnen;
  Alternative: konfigurierbare Mindesttage mit Warnung „saisonal verzerrt“. **Entscheidung offen.**
- **F-11** Soll der Wert „mit Speicher“ im Hauslast-Modus zusätzlich als „heutiger Betrieb vs. Optimum“ (Differenz
  zum tatsächlichen Betrieb) beschriftet werden, um die Obergrenze deutlich zu machen? Vorschlag: ja, im
  Dashboard-Beispiel und in der README.

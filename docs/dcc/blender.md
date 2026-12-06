# rendertaxi.ai für Blender 4.5 LTS, 5.1, 5.2 LTS und 5.3

Die Extension übergibt die **aktuelle Ansicht** oder das **gerenderte Bild**
an rendertaxi.ai — auf Wunsch zusammen mit dem **Modell** und der Kamera —,
ordnet es einem Projekt und einem Blickpunkt zu — neu oder als ausdrückliches
Update — und öffnet genau diesen Blickpunkt im Browser. Generierung und
Ergebnisbearbeitung bleiben in der Webanwendung.

## Installation

Voraussetzung: Blender 4.5 LTS, 5.1, 5.2 LTS oder 5.3 (macOS, Windows, Linux) — ab
Extension 0.5.0; ältere Fassungen der Extension brauchen 5.2. Die Zip
`rendertaxi-blender4.5-<Version>-<Release>.zip` (etwa
`rendertaxi-blender4.5-0.9.0-2026.10.18.zip`; die Zahl nach „blender" ist die
Mindestversion) von der
[Release-Seite](https://github.com/pipedreams-zz/rendertaxi-plugins/releases/latest)
laden (in der Webanwendung unter **Verbundene Geräte › Plugins herunterladen**).
**Nicht entpacken** — die Zip ist die Extension.

1. Blender öffnen, **Edit › Preferences › Get Extensions** (Menünamen wie in
   Blenders englischer Oberfläche).
2. Oben rechts im Menü (Pfeil nach unten) **Install from Disk…** wählen und
   die Zip auswählen.
3. Die Extension **rendertaxi.ai** erscheint unter **Add-ons** und ist
   eingeschaltet.
4. **Edit › Preferences › System › Network › Allow Online Access** muss an
   sein; ohne diese Freigabe verbindet sich die Extension nicht.

Alternativ die Zip auf ein Blender-Fenster ziehen.

**Aktualisieren:** eine neuere Zip genauso installieren. **Entfernen:** siehe
[Entfernen](#entfernen) — „Uninstall" steht unter **Get Extensions**, nicht
unter **Add-ons**.

## Verbinden

1. In der 3D-Ansicht mit **N** die Seitenleiste öffnen, Reiter
   **rendertaxi.ai**.
2. Unter **Verbindung** steht die Serveradresse (Vorgabe
   `https://app.rendertaxi.ai`, änderbar unter **Edit › Preferences › Add-ons ›
   rendertaxi.ai** —
   nur ändern, wenn euer Büro eine andere Adresse nennt).
3. **Verbinden** zeigt einen Code und öffnet den Browser. Dort mit dem
   rendertaxi.ai-Konto anmelden und das Gerät bestätigen. Das Panel zeigt
   danach „Angemeldet als …".

Die Extension hat **kein Passwortfeld**. Sie erhält nur ein widerrufbares Token
und legt es in ihrem Nutzerordner ab, nur für dich lesbar — nie in der
`.blend`-Datei. Angemeldete Geräte stehen in der Webanwendung unter
**Verbundene Geräte** (`/geraete`) und lassen sich dort abmelden. Ein
Gerätename (dieselben Einstellungen) hilft, Blender dort wiederzuerkennen.

## Bild, Modell oder beides übernehmen

Das Panel hat fünf aufklappbare Bereiche — **Verbindung**, **Projekt**,
**Blickpunkt**, **Bild**, **Modell** — und darunter fest **Übernehmen**. Bild
und Modell sind zwei Wege: jeder hat seinen Schalter im Kopf seines Bereichs,
und sie laufen einzeln oder zusammen. **Übernehmen** sagt, was gesendet wird.

1. Unter **Projekt** das Projekt wählen — oder mit **Neues Projekt …** eines
   anlegen (mit den Rechten deiner Rolle im Büro); es ist danach gewählt.
   **Aktualisieren** zeigt umbenannte Projekte mit ihrem neuen Namen.
2. Unter **Blickpunkt** entweder **Neuer Blickpunkt** mit Namen oder
   **Bestehenden aktualisieren** und den Blickpunkt wählen. Ein Update legt
   keinen zweiten Blickpunkt an und ändert nur, was du sendest: ein Update nur
   mit Modell lässt das Bild des Blickpunkts stehen, eines nur mit Bild das
   Modell. Bleibt der Name leer, gilt der Name der Kamera (er steht grau im
   Feld); ohne Kamera ist ein Name Pflicht.
3. Unter **Bild** (Schalter an) die Aufnahmeart wählen:
   - **Viewport** — die aktuelle 3D-Ansicht, so wie sie zu sehen ist.
     **Overlays ausblenden** (Vorgabe) lässt Gitter, Gizmos und Auswahlumrisse
     weg.
   - **Beauty** — rendert aus der aktiven Kamera mit der eingestellten Engine.
     Die Szene braucht eine Kamera.

   Die Größe kommt aus **Output Properties › Format** (Auflösung × Prozent); das Panel
   nennt sie als „Ausschnitt". Beim Aktualisieren lässt sich stattdessen die
   Größe des Blickpunkt-Rahmens wählen.
4. Unter **Modell** (Schalter an) geht das Modell mit — siehe unten. **Nur
   Modell** (Bild aus, Modell an) rendert nicht: es gehen das Modell und die
   Kamera; der Rahmen bekommt das Seitenverhältnis der Kamera.
5. **Übernehmen** — der Knopf heißt „Bild übernehmen", „Modell übernehmen"
   oder „Bild und Modell übernehmen". Der Fortschritt steht darunter;
   **Abbrechen** hält eine laufende Übertragung an. Eine unterbrochene
   Übernahme wird mit **Übernahme fortsetzen** zu Ende geführt oder mit
   **Angefangene Übernahme verwerfen** verworfen.
6. **Blickpunkt im Browser öffnen** springt zum Ergebnis.

### Pässe (Beauty)

Bei **Beauty** zeigt das Panel die Pässe, die Blender liefern kann: Tiefe,
Normalen, Albedo, Objekt-ID, Material-ID. Die Extension schaltet keinen Pass
selbst ein; ist einer nicht wählbar, steht darunter, was einzustellen ist
(etwa „View Layer › Passes › Data › Object Index (Cycles) einschalten").

Gewählte Pässe gehen als **PNG** mit — je Pass eine Datei, von Blender im
selben Rendering geschrieben wie das Bild. **Bittiefe der Datenpässe**:
**8 Bit (Standard)** oder **16 Bit**; die Wahl steht im Panel über den Pässen
und wird gemerkt (auch unter **Edit › Preferences › Add-ons ›
rendertaxi.ai**). 16 Bit ist genauer und doppelt so groß.

- **Tiefe** wird zwischen **Clip Start** und **Clip End** der Kamera
  gespeichert (Object Data Properties der Kamera): nah = dunkel, fern = hell,
  ohne Treffer weiß. Ein enger Clipbereich um das Modell ergibt eine feinere
  Tiefe. Tiefe geht nur mit **Unit System** „Metric" oder „Imperial" und
  **Unit Scale 1** mit.
- **Normalen** im Weltraum, **Albedo** linear, **Objekt-ID** und
  **Material-ID** als Pass-Index. Mit 8 Bit passen Indizes bis 255; ist einer
  größer, sagt das Panel es, und der Pass geht nicht mit — dann 16 Bit wählen.
- Die Extension ändert dafür nichts dauerhaft an der Szene: Compositing und
  Ausgabeeinstellungen sind nach der Aufnahme wie vorher. Blender meldet beim
  Schreiben jeder Pass-Datei selbst eine Zeile „Saved: …" in der
  Systemkonsole.

## Modell senden

Der Schalter im Kopf von **Modell** (Standard aus) sendet die sichtbaren
Objekte als eine GLB-Datei (glTF 2.0) und die Kamera der Aufnahme — mit einem
Bild oder allein. In der Webanwendung erscheint das Modell als Asset am Blickpunkt; auf
einen Rahmen gezogen, zeigt **Modell im Rahmen** es aus genau dieser Kamera.

- **Was exportiert wird:** alle in der 3D-Ansicht sichtbaren Objekte der
  aktuellen Szene, Modifier angewendet, ohne Animation und Lichter. Die
  sichtbaren **Kameras** der Szene gehen mit ihren Namen mit (seit 0.4.0) —
  im Blickpunkt lassen sie sich unter „Kameras im Modell" übernehmen, seit
  0.5.0 jede mit ihrer Brennweite, ihrem Sensor und ihrem **Shift** (die Liste
  nennt den Shift). Eine Panoramakamera geht nicht mit.
  **Materialien und Texturen** nur, wenn angehakt — die Datei wird dann
  größer.
- **Vor dem Senden** nennt das Panel die Zahl der Dreiecke und sichtbaren
  Objekte (**Modell neu zählen** zählt nach Änderungen neu) und die größte
  Modelldatei, die der Server annimmt. Liegt das Modell darüber, wird nichts
  gesendet.
- **Kamera:** mit Bild bei **Beauty** die aktive Kamera, bei **Viewport** die
  3D-Ansicht (perspektivisch oder parallel; in der Kameraansicht die Kamera).
  Nur mit Modell wählst du unter **Kamera** zwischen 3D-Ansicht und
  Szenenkamera; ohne Kamera geht das Modell nicht allein.
  Brennweite, Sensor und **Shift** gehen mit, wenn der Server
  Capture-Manifest 1.4 kennt; gegen einen älteren Server geht eine Kamera mit
  Shift nicht mit. Eine Panoramakamera oder ein Pixel Aspect ungleich 1:1
  lässt sich im Vertrag nicht beschreiben: das Modell geht dann ohne Kamera
  mit, und das Panel sagt es vorher.
- **Einheiten:** das Modell geht nur mit **Scene › Units › Unit System**
  „Metric" oder „Imperial" und **Unit Scale 1**. Blenders Exporter schreiben
  eine Einheit als einen Meter, unabhängig von Unit Scale; mit einem anderen
  Wert wäre der Maßstab nicht eindeutig. Das Panel nennt den Grund, statt zu
  raten.
- Ohne **Modell** bleibt alles wie bisher: nur das Bild.

Der Server muss den Modellweg kennen; tut er es nicht, sagt das Panel es, und
übernommen wird nur ohne Modell. Ein Modell **allein** nimmt der Server ab
Capture-Manifest 1.6 an; ein älterer Server bekommt stattdessen Bild und
Modell, und das Panel sagt es vorher.

## Exporte aus rendertaxi laden (ab 0.9.0)

Was in rendertaxi exportiert wurde (**Blickpunkt › Allgemein › Exportieren…** oder Rechtsklick im
Strukturbaum), lässt sich zurück in Blender holen — Modelle mit ihrer Lage und die Kameras des
Blickpunkts.

1. Unter **Projekt** das Projekt wählen.
2. Im Bereich **Modell** unter **Exporte aus rendertaxi** auf **Exporte laden** klicken. Die Liste
   zeigt je Export Name, Zeitpunkt, wie viele Modelle und Kameras er trägt und seinen Bezug.
3. **Importieren** legt eine eigene Sammlung „rendertaxi <Export> <Datum>" an. Darin hängt alles an
   einem Wurzelobjekt gleichen Namens: je Modell ein eigenes Objekt (nichts wird verschmolzen) und
   die Kameras mit Brennweite, Sensor und **Shift**, wie sie in rendertaxi gespeichert sind.

- **Lage:** Ein Export mit Bezug „Nullpunkt des Rahmens" liegt am Ursprung. Ein georeferenzierter
  Export behält seine kleinen Koordinaten; das Wurzelobjekt trägt den Versatz (Ost, Nord, Höhe) und
  die Drehung um den Nordwinkel, und der Bezug steht als Text in seinen Eigenschaften
  (**Object Properties › Custom Properties › rendertaxi_origin**). Blender speichert die Lage eines
  Objekts mit etwa sieben Stellen: bei Landeskoordinaten ist sie auf rund einen halben Meter genau —
  der genaue Wert ist der Text.
- **Bildformat:** Die Kameras gelten für das Seitenverhältnis des Rahmens (Eigenschaft
  `rendertaxi_frame_aspect` am Kameraobjekt). Die Auflösung der Szene ändert der Import nicht.
- **Noch einmal importieren:** Steht derselbe Export schon in der Szene, heißt der Knopf
  **Ersetzen** und fragt vorher; die Sammlung wird ersetzt, nicht verdoppelt.
- Was nicht geht, sagt das Panel unten: keine Verbindung, ein Export ohne Datei, eine Datei, die
  Blender nicht importieren konnte.

## Rahmengröße

Die Einstellung **Rahmengröße** gehört zum Ziel, nicht zur Aufnahme:

- **Canvas-Vorgabe (Standard):** der Blickpunkt behält die Größe der
  Webanwendung; übernommen wird nur das Seitenverhältnis der Aufnahme.
- **Render-Einstellung übernehmen:** der Rahmen bekommt die Maße der
  Aufnahme. Ist die lange Kante kürzer als die der Canvas-Vorgabe, bleibt
  diese. Die Canvas-Vorgabe (Seitenverhältnis und lange Kante) stellt der
  Betreiber der Webanwendung ein; das Plugin nennt sie mit Zahl, sobald der
  Server sie mitteilt.

Beim Aktualisieren eines bestehenden Blickpunkts ändert sich dessen Rahmen nur,
wenn **Rahmen an Aufnahme anpassen** angehakt ist; sonst bleibt er, wie er ist.
Weicht der Rahmen vom Seitenverhältnis der Aufnahme ab, sagt das Panel das,
statt es still aufzulösen.

## Abmelden

**Abmelden** im Panel widerruft das Token beim Server **und** löscht es auf
diesem Rechner. Ist der Server gerade nicht erreichbar, wird das Token trotzdem
gelöscht, und das Panel nennt den Weg über **Verbundene Geräte** in der
Webanwendung.

## Entfernen

1. **Vorher:** **Edit › Preferences › Add-ons › rendertaxi.ai** aufklappen und
   **Abmelden und lokale Daten entfernen** wählen. Das widerruft die Anmeldung
   beim Server und löscht Anmeldung, angefangene Übernahmen und ihre Dateien auf
   diesem Rechner. Ohne Online-Zugriff wird nur lokal gelöscht; das Gerät dann
   in der Webanwendung unter **Verbundene Geräte** abmelden.
2. **Deinstallieren:** **Edit › Preferences › Get Extensions**, oben den Filter
   auf **Installed** stellen, beim Eintrag **rendertaxi.ai** das Menü (Pfeil
   nach unten) › **Uninstall**. Unter **Add-ons** bietet Blender „Uninstall"
   nur alten Add-ons an, nicht Extensions — deshalb fehlt der Knopf dort.

Beim Deinstallieren löscht Blender selbst den Ordner der Extension samt
Anmeldung und angefangenen Übernahmen und vergisst ihre Einstellungen
(Serveradresse, Gerätename, Bittiefe). Die Anmeldung beim Server widerruft
Blender **nicht** — dafür ist Schritt 1 da.

## Hinweise

- Anmeldung, Einstellungen und angefangene Übernahmen liegen im Nutzerordner
  der Extension (unter Blenders Konfigurationsordner,
  `extensions/.user/user_default/rendertaxi/`). Die `.blend`-Datei trägt nur
  eine zufällige Kennung der Szene, über die die Extension den zuletzt
  gewählten Blickpunkt vorschlägt.
- Ist die `.blend` gespeichert, geht ihr **Name** (ohne Ordner) mit; die
  Plattform nennt das Modell danach `blender-<Datei>` und zeigt die Datei in
  der Herkunft. Eine ungespeicherte Szene sendet keinen Dateinamen.
- Meldungen erscheinen in der Systemkonsole (**Window › Toggle System
  Console** unter Windows, das Terminal unter macOS/Linux). „Ausführliches Protokoll" in den
  Einstellungen schreibt bei Fehlern zusätzlich die Codestellen im Add-on —
  nie Pfade, Projekt- oder Dateinamen. Der glTF-Exporter von Blender nennt
  beim Export die Namen der Objekte selbst in der Konsole.
- Das Rendern für **Beauty** und der Export des Modells blockieren Blender
  für ihre Dauer, wie ein gewöhnliches Rendering oder ein Export.
- Die Extension ist eine Vorschau: automatisch geprüft, die Bedienung am Mac
  mit echtem Display steht aus. Rückmeldungen bitte als Issue in diesem
  Repository.

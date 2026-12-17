# 🎙️ Jarvis Stimme

**Du sprichst oder tippst. Jarvis antwortet im Chat und liest auf Wunsch vor. Alles läuft auf deinem eigenen Computer.**

Andere Programme warten, bis die KI ihre ganze Antwort fertig geschrieben hat, und lesen sie erst dann vor. Das fühlt sich langsam an.
Mit eingeschaltetem Ton fängt Jarvis schon an zu sprechen, während die KI noch weiterdenkt. Ziel: **die erste Silbe in unter einer Sekunde**, nachdem du aufgehört hast zu reden.

---

## ⚡ Starten (ein Befehl)

Öffne das Programm **Terminal** und füge das ein:

```sh
bash <(curl -fsSL https://raw.githubusercontent.com/Paulito12209/jarvis-on-nod/main/scripts/jarvis-stimme.sh)
```

Oder, wenn du das Repo schon hast, im Repo-Ordner:

```sh
./scripts/jarvis-stimme.sh
```

Das Skript macht alles allein: Es prüft Ollama, installiert die Programme (nur beim ersten Mal, in `~/.jarvis-stimme`), sucht die deutsche Stimme „Thorsten“ (und lädt sie sonst herunter) und startet.

## Dein erstes Gespräch

1. **Namen wählen.** Drücke die Pfeiltasten ↑ und ↓ und bestätige mit Enter. Eine Zahl wählt sofort. Wenn du unsicher bist, lass „Jarvis“ stehen.
2. **Zuhören einstellen.** Wähle „Mit Jarvis ansprechen“, wenn der Assistent auf seinen Namen warten soll. Das Mikrofon hört in beiden Sprachmodi zu.
3. **Starten.** Wähle „Sprechen und tippen“ oder „Nur tippen“. Im Tippmodus bleibt das Mikrofon aus und die Spracherkennung wird nicht geladen. In beiden Fällen startet das interaktive Terminal **ohne Ton**. Du kannst jede Antwort lesen.
4. **Ton und Mikrofon steuern.** Mit **Ctrl+O** auf dem Mac oder **F6** unter Windows schaltest du die Stimme ein und aus. **Ctrl+P** auf dem Mac oder **F2** unter Windows pausiert das Zuhören und setzt es wieder fort. Die Tasten wirken nur in Jarvis.
5. **Ausprobieren.** Sag „Jarvis, was kann ich mit Reis und Tomaten kochen?“ oder tippe die Frage und drücke Enter. Über **Menü & Hilfe → Beispielfrage** kannst du bei leerem Eingabefeld eine Frage einsetzen und vor dem Senden ändern.

Beim ersten Start mit Mikrofon lädt Jarvis die Spracherkennung Whisper (ca. 1,5 GB). Erlaube dem Terminal den Zugriff auf das Mikrofon, wenn macOS danach fragt. Bei aktivierter Websuche können Suchanfragen ins Internet gehen.

Klicke unten auf einen Knopf oder wechsle mit **Tab** zwischen den Knöpfen und bestätige mit **Enter**. In manchen Terminals funktionieren nur die Tasten.

| Was möchtest du tun? | Taste | Was passiert? |
|---|---|---|
| Frage senden | Enter im Eingabefeld | Eine laufende Antwort wird abgebrochen. |
| Hilfe anzeigen | Esc | Du bekommst Beispiele und Tipps für Bilder und Sprache. |
| Mikro pausieren oder wieder nutzen | ⌃P (Mac) oder F2 | Jarvis ignoriert Sprache während der Pause. Das Mikrofon bleibt geöffnet. |
| Stimme stummschalten oder wieder einschalten | ⌃O (Mac) oder F6 | Mikrofon und Textantwort bleiben aktiv. Mit `--mit-ton` startet die Sitzung mit Sprachausgabe. |
| Antwort stoppen | F3 | Deine angefangene Frage bleibt erhalten. |
| Sprachausgabe wählen | F5 · Mehr | Mit ↑ / ↓ den Lautsprecher wählen und mit Enter speichern. Esc bricht ab. |
| Beenden | F4 | Bestätige mit F4 oder gehe mit Esc zurück. |
| Ältere Antworten lesen | Bild ↑ / ↓ | Ende springt zurück zur neuesten Nachricht. |

**Bluetooth** – Verbinde den Lautsprecher vor dem Start. Unter **Mehr** siehst du die aktive Ausgabe. Ein Wechsel gilt sofort für Jarvis und bleibt beim nächsten Start erhalten. Fehlt das Gerät beim Start, nutzt Jarvis den Systemstandard. Wähle „Systemstandard“, um die feste Auswahl zu löschen. Fehlt ein neu verbundenes Gerät in der Liste, starte Jarvis neu.

Beim ersten interaktiven Start wählst du macOS oder Windows. Mit `--einrichten` kannst du diese Wahl ändern. Unter Windows gelten die F-Tasten aus der Tabelle. Unter macOS steht **⌃** für **Control**. Jarvis bietet **⌃B** für eine Beispielfrage im Hilfemenü, **⌃P** für das Mikrofon, **⌃K** für Stopp, **⌃X** zum Beenden und **⌃G** für Mehr. Die F-Tasten funktionieren zusätzlich, je nach Mac mit **fn**. Mit **Strg + C** beendest du sofort. Der sichtbare Verlauf umfasst die letzten 32.000 Zeichen und verschwindet beim Schließen.

Beim nächsten Start ohne Zusatzoptionen kannst du **Name und Zuhören ändern** wählen. Mit `--tippen` startest du direkt im Tippmodus. Mit `--einfach` nutzt du die klassische Ausgabe ohne Klickmenü.

---

## 🧩 So funktioniert es

```
 🎤 Du redest
   │
   ▼
 👂 Silero VAD merkt: „Jetzt ist Pause, du bist fertig“    (0,6 s Stille)
   │
   ▼
 📝 Whisper (MLX, auf der Grafikeinheit) schreibt mit        (~0,2–0,4 s)
   │
   ▼
 🧠 Ollama-Modell denkt und schickt Wort für Wort            (Denken ist AUS = schneller)
   │   ┌───────────────────────────────────────────────┐
   │   │ Sobald der erste Satzteil fertig ist, geht er  │
   │   │ sofort zur Stimme. Der Rest kommt hinterher.   │
   │   └───────────────────────────────────────────────┘
   ▼
 🔊 Piper „Thorsten“ spricht Satz für Satz                    (~20× schneller als Echtzeit)
   │
   ✋ Du kannst jederzeit dazwischenreden – dann hört Jarvis sofort auf.
```

Nach jeder Antwort siehst du, wie schnell es war, zum Beispiel:

```
⚡ 0,72 s bis zur ersten Silbe  (Hören 0,25 · Denken 0,38 · Stimme 0,09)  + 0,60 s Pause-Erkennung
```

So siehst du genau, welcher Teil am meisten Zeit braucht.

---

## 🪟 Mit Fenster (neu in 0.3)

<p align="center"><img src="docs/fenster.png" alt="Jarvis-Fenster: leuchtende Kugel, Gespräch als Sprechblasen, Eingabefeld mit Mikro-, Bild- und Stopp-Knopf" width="360"></p>

```sh
./scripts/jarvis-stimme.sh --gui
```

Oder im Finder einfach **`scripts/Jarvis-Fenster.command` doppelklicken**.

Es öffnet sich ein Fenster mit:
- einer **leuchtenden Kugel**: blau = bereit, grün = hört zu (bewegt sich mit deiner Stimme), lila = denkt, türkis = spricht,
- dem **Gespräch als Sprechblasen**, live Wort für Wort,
- einem **Eingabefeld** zum Tippen (Enter = senden),
- 🎙️ **Mikro an/aus** (Taste M), ⏹ **Stopp** (Esc),
- 📎 **Bilder**: reinziehen, mit ⌘V einfügen oder über die Büroklammer auswählen.

Das Fenster läuft in deinem Browser, aber nur auf deinem Computer (`http://127.0.0.1:8765`). Mikrofon und Lautsprecher bleiben bei Python, darum ist es genauso schnell wie im Terminal. Andere Webseiten dürfen nicht mit Jarvis reden.

---

## 📊 Statuszeile im Terminal

Oben im Terminal steht immer eine Zeile, die sich live aktualisiert:

```
 Jarvis  ·  Mikro an  ·  Denkt nach  ·  Gesprächsspeicher 21%  ·  0,9 s
```

**Gesprächsspeicher** (in der klassischen Ansicht „Kontext“) zeigt, wie viel vom „Notizblock“ des Modells schon belegt ist. Wenn der Balken voll wird, vergisst Jarvis den Anfang des Gesprächs. Mehr Platz gibt es mit `--kontext 16384`, das ist aber etwas langsamer. Ausschalten mit `--ohne-statuszeile`.

Tippen und Sprechen laufen in **dieselbe Warteschlange**: Was zuletzt kommt, gewinnt, und Jarvis hört mit dem Alten sofort auf.

---

## ✨ Neu in Version 0.2: natürlicher, schlauer, aufmerksamer

### 👋 Ein eigener Name
Beim ersten Start wählst du den Namen mit den **Pfeiltasten ↑/↓ und Enter**, ganz ohne Tippen:

```
  Wie soll dein Assistent heißen?  (↑/↓ und Enter)
  ❯ Jarvis   der Klassiker aus Iron Man
    Friday   Tony Starks Assistentin nach Jarvis
    Ultron   etwas düsterer
    HAL      aus 2001: Odyssee im Weltraum
    ✏️  Eigenen Namen eingeben
```

Die Wahl wird gemerkt. Im Namensmodus reagiert er nur, wenn du seinen Namen sagst, zum Beispiel „Jarvis, wie wird das Wetter?“.
Nach einer Antwort bleibt das Gespräch **30 Sekunden offen**: Dann musst du den Namen nicht jedes Mal wiederholen.
Einfach nur „Jarvis?“ sagen, und er antwortet sofort „Ja?“, ganz ohne Nachdenken.

- „Jarvis, sei mal still“ oder „Jarvis, ich telefoniere“ → Ruhe, bis du ihn wieder beim Namen rufst.
- Name ändern: `./scripts/jarvis-stimme.sh --einrichten`
- Auf alles reagieren (wie früher): `--zuhoeren immer`

**Echoschutz** – Jarvis vergleicht das Mikrofon automatisch mit den letzten 0,8 Sekunden seiner eigenen Ausgabe. Bei wiederholter starker Übereinstimmung blendet er die entsprechenden Tonstücke aus. Du kannst weiterhin dazwischenreden. Stark verzerrte Echos oder Stimmen anderer Apps können trotzdem unterbrechen. Der Vergleich läuft lokal im Arbeitsspeicher.

**Kontextmodus** – In der Einrichtung oder mit `--zuhoeren kontext` kannst du typische direkte Fragen ohne Namen stellen. Jarvis prüft lokal den erkannten deutschen Text und seine letzte Antwort. Für kurze Rückfragen gilt das Gesprächsfenster, für offene Fragen und passende Stichwörter bleiben zusätzlich 90 Sekunden. Bei erkennbarer Fremdansprache schließt sich das Fenster. Eine ausdrückliche Ruhepause endet mit dem Namen. Das sind Sprachregeln ohne Sprechererkennung. Ähnliche Fragen an andere Menschen können ebenfalls eine Antwort auslösen. Bei verpassten Fragen hilft die direkte Anrede.

### 🚦 Der Entscheider: „Ist das für mich?“
Ein **kleines, blitzschnelles Modell** (bei dir `qwen3.5:2b`) hört mit und entscheidet in Bruchteilen einer Sekunde, ob du gerade mit Jarvis redest.
Wenn du einem Freund eine WhatsApp diktierst („Schreib Tom, ich komme später“), telefonierst oder mit jemandem im Raum sprichst, bleibt Jarvis still.
Damit es nicht langsamer wird, fängt das große Modell **gleichzeitig** schon an zu denken. Gesprochen wird erst, wenn der Entscheider „ja“ sagt.

### 💬 Brückensätze und Einatmen
Wie ein Mensch sagt Jarvis kurz **„Mhm.“**, **„Gute Frage.“**, **„Okay, mach ich.“** oder **„Oh, das klingt nicht schön.“**, wenn die echte Antwort noch nicht fertig ist. Es gibt **über 100 Sätze**, passend zur Situation (Frage, Bitte, Erzählung, Gefühl, Meinung, Suche). Sie werden beim Start einmal vorbereitet und kommen dann **ohne jede Wartezeit**.
Ist das Modell schnell genug, lässt Jarvis die Brücke weg. Manchmal atmet er vorher auch leise ein.
Ausschalten: `--ohne-bruecken` oder `--ohne-atmen`.

### 🔎 Websuche
Jarvis kann jetzt **im Internet suchen**, z. B. nach Spielständen, Nachrichten, Wetter oder Preisen. Das ist kostenlos und braucht keinen Schlüssel (DuckDuckGo).
Nur die Suchwörter gehen ins Internet, deine Stimme und das Modell bleiben lokal. Während er sucht, sagt er „Moment, ich schau kurz nach.“
Wer eine eigene Suchmaschine betreibt: `JARVIS_SEARXNG=http://localhost:8080`. Ausschalten: `--ohne-websuche`.

### 🖼️ Bilder ansehen
Zieh ein Bild ins Terminal-Fenster (oder tippe den Pfad) und drück Enter, gern mit einer Frage dazu:

```
/Users/du/Bilder/IMG_0943.HEIC Was ist auf dem Foto?
```

iPhone-Fotos (**HEIC**) werden automatisch umgewandelt. Jarvis nimmt dafür ein Modell, das sehen kann (z. B. `gemma4:12b`), auch wenn du sonst ein anderes nutzt. Ist keins da, sagt er das ehrlich.

### ⌨️ Tippen und Sprechen gleichzeitig
Du kannst jederzeit **tippen + Enter** drücken, auch während das Mikro an ist. Getipptes ist immer für Jarvis gemeint, ein Name ist dafür nicht nötig.

### 🧠 Vorausdenken
Wenn ihr kurz still seid, denkt Jarvis im Hintergrund über euer Thema nach und macht sich Notizen. Die nächste Antwort wird dadurch besser.
Bleibt es länger still (40 Sekunden), bietet er manchmal von sich aus etwas an: „Übrigens, soll ich dir ein schnelles Rezept raussuchen?“ Sobald du redest, hört er sofort auf.
Ausschalten: `--nicht-proaktiv`.

---

## 🛠️ Die Tricks für Tempo

| Trick | Warum es schneller ist |
|---|---|
| **Streaming** | Die KI schickt jedes Wort sofort, nicht erst die ganze Antwort. |
| **Erster Satzteil zuerst** | Schon beim ersten Komma (ab 4 Wörtern) fängt die Stimme an. |
| **Gleichzeitig arbeiten** | Während Satz 1 gesprochen wird, schreibt die KI Satz 2 und die Stimme baut ihn schon. |
| **„Denken“ aus** | Qwen-Modelle denken sonst erst lange still nach. Fürs Reden schalten wir das ab. |
| **Modell bleibt geladen** | Ollama hält das Modell 60 Minuten im Speicher. Kein Neuladen. |
| **Aufwärmen beim Start** | Whisper, Stimme und Modell laufen einmal vorab, damit die erste Frage schnell ist. |
| **Kurzer Notizblock** | 8.000 Tokens Kontext statt 64.000 – reicht fürs Gespräch und ist schneller. |
| **Cache-freundlich** | Der Systemprompt bleibt den ganzen Tag gleich (Uhrzeit und Notizen stehen in der neuesten Nachricht). So muss Ollama das Gespräch nicht jedes Mal neu lesen. |
| **Kurze Antworten** | Jarvis ist angewiesen, wie im Gespräch zu reden: 1–3 Sätze, keine Listen. |
| **Whisper-Unsinn filtern** | Bei Stille erfindet Whisper gern „Untertitel von …“. Das wird ignoriert. |

---

## 🧠 Welches Modell?

Jarvis Stimme sucht sich **automatisch** das schnellste gute Modell aus, das du in Ollama hast. Reihenfolge:

1. `qwen3.6:35b` – „MoE“-Modell: groß und klug, rechnet aber nur mit einem kleinen Teil. **Sehr schnell.** ⭐
2. `gemma4:12b` – klein, schnell, gutes Deutsch.
3. `qwen3.6:27b` / `qwen3.5:27b` – klüger, aber langsamer beim Reden.

Selbst wählen:

```sh
./scripts/jarvis-stimme.sh --modell gemma4:12b
```

Mit `--test` misst Jarvis alles einmal durch und zeigt dir die Zeiten. Probier ruhig mehrere Modelle aus!

---

## 🎛️ Einstellungen

| Option | Was sie macht |
|---|---|
| `--test` | Alles einmal durchmessen (Stimme, Hören, Denken) |
| `--modell NAME` | Bestimmtes Ollama-Modell nehmen |
| `--pause 0.4` | Schneller merken, dass du fertig bist (Standard 0,6 s). Zu klein = Jarvis fällt dir ins Wort. |
| `--mit-ton` / `--stumm` | Vorlesen ein- oder ausschalten. Das interaktive Terminal startet stumm, der klassische Modus und das Browserfenster mit Ton. |
| `--tempo 1.15` | Stimme spricht schneller (Standard 1,05) |
| `--ohne-unterbrechen` | Kein Dazwischenreden. **Nimm das, wenn Jarvis sich über die Lautsprecher selbst unterbricht.** |
| `--empfindlichkeit 0.9` | Dazwischenreden muss deutlicher sein (Standard 0,85) |
| `--einfach` | Klassische Ausgabe ohne Klickmenü |
| `--tippen` | Tippen ohne Mikrofon |
| `--geraete` | Mikrofone und Lautsprecher anzeigen |
| `--mikro 2` / `--lautsprecher 3` | Bestimmtes Gerät nehmen |
| `--stimme PFAD` | Andere Piper-Stimme (`.onnx`-Datei) |
| `--gui` | Mit Fenster starten |
| `--ohne-statuszeile` | Keine Statuszeile oben |
| `--port 8800` / `--kein-browser` | Anderer Port / Fenster nicht automatisch öffnen |
| `--einrichten` | Name und Zuhör-Art neu festlegen |
| `--zuhoeren immer` | Auf alles reagieren, nicht nur auf den Namen |
| `--fenster 60` | So lange (Sekunden) nach einer Antwort ohne Namen weiterreden |
| `--entscheider qwen3.5:2b` | Welches kleine Modell entscheidet („aus“ = keins) |
| `--bildmodell gemma4:12b` | Welches Modell Bilder ansieht |
| `--ohne-bruecken` / `--ohne-atmen` | Keine Brückensätze / kein Einatmen |
| `--ohne-websuche` | Keine Websuche |
| `--nicht-proaktiv` | Kein Vorausdenken, keine „Übrigens …“-Vorschläge |

> 🎧 **Tipp:** Mit Kopfhörern klappt das Dazwischenreden am besten. Über Lautsprecher hört das Mikrofon Jarvis' eigene Stimme. Dafür ist die Empfindlichkeit beim Reden extra hoch eingestellt.

---

## 🆘 Hilfe

| Problem | Lösung |
|---|---|
| „Ollama ist nicht erreichbar“ | Ollama-App starten (Lama-Symbol oben in der Menüleiste). |
| Jarvis hört nichts | Systemeinstellungen → Datenschutz → **Mikrofon** → Terminal erlauben. Mit `--geraete` prüfen, welches Mikro aktiv ist. |
| Jarvis unterbricht sich selbst | `--ohne-unterbrechen` oder Kopfhörer benutzen. |
| Jarvis fällt mir ins Wort | `--pause 0.9` |
| Erste Antwort ist langsam | Normal beim allerersten Mal (Modelle werden geladen). Danach geht es schnell. |
| Antworten sind zu lang/zu kurz | Einfach sagen: „Antworte bitte ausführlicher.“ |
| Jarvis reagiert nicht | Sag seinen Namen am Anfang: „Jarvis, …“. Oder starte mit `--zuhoeren immer`. |
| Jarvis antwortet, obwohl ich jemand anderen meine | `--fenster 10` (kürzeres Gesprächsfenster) |
| „Websuche hat nicht geklappt“ | Internet prüfen. DuckDuckGo blockt manchmal kurz, dann einfach nochmal fragen. |

---

## 🧑‍💻 Für Profis

```
stimme/
├── jarvis_stimme/
│   ├── __main__.py   ← Start, Optionen, --test
│   ├── app.py        ← Gesprächs-Schleife: Turn-Logik, Barge-in, Zeitmessung
│   ├── text.py       ← Satz-Zerleger für den Token-Strom, Markdown/Emoji-Filter
│   ├── llm.py        ← Ollama /api/chat Streaming + Tool-Calls (nur Standardbibliothek), Modellwahl
│   ├── bruecken.py   ← 100+ Brückensätze, Situation erkennen, Einatmen
│   ├── zuhoeren.py   ← Name, Gesprächsfenster, Ruhemodus, Entscheider-Modell (JSON-Schema)
│   ├── werkzeuge.py  ← Websuche (ddgs / SearXNG)
│   ├── bilder.py     ← Bildpfade finden, HEIC umwandeln (sips), Bild-Modell wählen
│   ├── vorausdenken.py ← Hintergrund-Notizen und „Übrigens …“
│   ├── gui.py / gui.html ← Fenster: lokaler Server (SSE), Upload, Mikro-Schalter
│   ├── terminal.py   ← Pfeiltasten-Menü (Namenswahl), Statuszeile oben
│   ├── stt.py        ← mlx-whisper (Apple Silicon) oder faster-whisper
│   ├── tts.py        ← Piper, Stimmen-Suche
│   ├── vad.py        ← Silero VAD (pysilero-vad, ohne PyTorch) + Turn-Erkennung
│   └── audio.py      ← Mikrofon und lückenlose Wiedergabe (sounddevice)
└── tests/            ← pytest (ohne Mikrofon und ohne Ollama lauffähig)
```

Tests laufen:

```sh
cd stimme && uv run --with pytest --with-editable . pytest -q
```

Gesucht wird die Stimme in `~/.jarvis-stimme/stimmen`, `~/.openjarvis/voices/piper` und `~/.local/share/piper`.

**Nächste Ideen:** „Smart Turn“ (erkennt am Satzklang, ob du fertig bist, statt nur Stille), eigene Stimme klonen (Chatterbox / F5-TTS), mehr Werkzeuge (Timer, Kalender, Dateien).

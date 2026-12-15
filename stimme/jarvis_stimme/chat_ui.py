"""Interactive terminal. Only the UI thread touches prompt_toolkit widgets."""

from __future__ import annotations

import asyncio
from queue import Empty, SimpleQueue

from prompt_toolkit import Application
from prompt_toolkit.document import Document
from prompt_toolkit.filters import Condition
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import HSplit, Layout, Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.mouse_events import MouseButton, MouseEventType
from prompt_toolkit.styles import Style
from prompt_toolkit.widgets import TextArea

STYLE = Style.from_dict({
    "header": "bg:#123146 #ffffff bold",
    "hint": "#69cfc5",
    "input": "bg:#20384a #ffffff",
    "button": "bg:#23465b #ffffff",
    "primary": "bg:#69dfc8 #102738 bold",
    "exit": "bg:#623348 #ffffff",
    "help": "#efc978",
})

STATES = {"bereit": "Bereit", "hoert": "Hört zu", "denkt": "Denkt nach", "spricht": "Spricht"}
MAX_TEXT = 32_000


class ChatUI:
    def __init__(self, conv, typing=False, status=True):
        self.conv = conv
        self.typing = typing
        self.events = SimpleQueue()
        self.state = "Bereit"
        self.context = ""
        self.speed = ""
        self.menu = False
        self.confirm = False
        self.follow = True
        self.selected = None
        self.chat = TextArea(read_only=True, focusable=False, scrollbar=True)
        self.chat.document = Document(
            f"Willkommen! Ich bin {conv.s.name}.\n"
            "Frag mich zum Beispiel: „Was kann ich mit Reis und Tomaten kochen?“\n"
            + ("Websuche ist an. Suchanfragen können ins Internet gehen." if conv.s.tools
               else "Websuche ist aus.") + "\n\n"
        )
        self.entry = TextArea(multiline=False, prompt=" Du › ", style="class:input")
        self.entry.buffer.on_text_changed += self.clear_selection
        self.keys = KeyBindings()
        self.bind()
        rows = []
        if status:
            rows.append(Window(FormattedTextControl(self.header), height=1, style="class:header"))
        rows.extend([
            Window(FormattedTextControl(self.hint), wrap_lines=True, dont_extend_height=True,
                   style="class:hint"),
            self.chat,
            Window(FormattedTextControl(self.instructions), wrap_lines=True, dont_extend_height=True,
                   style="class:help"),
            self.entry,
            Window(FormattedTextControl(self.buttons), wrap_lines=True, dont_extend_height=True),
        ])
        self.app = Application(layout=Layout(HSplit(rows), focused_element=self.entry),
                               full_screen=True, mouse_support=True, style=STYLE,
                               key_bindings=self.keys, min_redraw_interval=1 / 30,
                               before_render=lambda _: self.drain())
        self.app.ttimeoutlen = 0.1
        conv.out = self.write
        conv.on_event = self.on_event

    def on_event(self, event):
        if event["typ"] in ("status", "zeit", "kontext"):
            self.events.put(event)
            self.app.invalidate()

    def write(self, text, end="\n"):
        self.events.put(text + end)
        self.app.invalidate()

    def header(self):
        mic = "Nur Tippen" if self.typing else ("Mikro an" if self.conv.listening else "Mikro pausiert")
        return "  ·  ".join(filter(None, [f" {self.conv.s.name}", mic, self.state,
                                          self.context, self.speed, self.conv.s.model]))

    def hint(self):
        if not self.follow:
            return " Verlauf lesen · Ende springt zur neuesten Nachricht."
        if self.typing or not self.conv.listening:
            return " Tippe eine Frage und drücke Enter. Die Antwort hörst du auch."
        prefix = self.conv.s.name + ", " if self.conv.s.listen_mode == "name" else ""
        return f" Sag „{prefix}erzähl mir einen Witz“ oder tippe deine Frage."

    def instructions(self):
        if self.confirm:
            return " Gespräch beenden? Der Verlauf im Terminal geht verloren."
        if self.menu:
            s = self.conv.s
            lines = [" Hilfe  ·  Esc bringt dich zurück zu deiner Frage.",
                     " Bild besprechen? Ziehe die Datei ins Eingabefeld und ergänze deine Frage.",
                     " Bild ↑ / ↓ blättert im Verlauf. Ende zeigt die letzte Antwort.",
                     " Stopp bricht die Antwort ab. Deine Eingabe bleibt erhalten."]
            if not self.typing:
                lines.append(" Bei „Mikro pausieren“ wird Sprache ignoriert. Du kannst weiter tippen.")
                if s.listen_mode == "name":
                    lines.append(f" Sag zuerst „{s.name}“. Nach einer Antwort hast du {s.window:g} Sekunden für Rückfragen.")
            lines.append(" Websuche ist " + ("aktiv. Suchanfragen können ins Internet gehen." if s.tools else "aus."))
            if not self.entry.text:
                lines.append(" F1 fügt eine Frage ein. Du kannst sie vor dem Senden ändern.")
            return "\n".join(lines)
        if self.selected:
            return " Tab wechselt die Auswahl   ·   Enter bestätigt   ·   Esc zurück"
        return " Enter sendet   ·   Tab wählt einen Knopf   ·   Esc öffnet das Menü"

    def actions(self):
        if self.confirm:
            return [("escape", "Zurück", self.back), ("f4", "Ja, beenden", self.conv.finished.set)]
        if self.menu:
            items = [("escape", "Zurück", self.back)]
            if not self.entry.text:
                items.append(("f1", "Beispielfrage", self.example))
            return items + [("f3", "Stopp", self.stop), ("f4", "Beenden", self.quit)]
        items = [("enter", "Senden", self.send), ("escape", "Menü & Hilfe", self.help)]
        if not self.typing:
            items.append(("f2", "Mikro pausieren" if self.conv.listening else "Mikro an", self.toggle))
        return items + [("f3", "Stopp", self.stop), ("f4", "Beenden", self.quit)]

    def clear_selection(self, *_):
        self.selected = None

    def buttons(self):
        def click(action):
            def handle(event):
                if event.event_type == MouseEventType.MOUSE_UP and event.button == MouseButton.LEFT:
                    self.clear_selection()
                    action()
                    self.app.invalidate()
            return handle

        fragments = []
        for key, label, action in self.actions():
            shortcut = "Esc" if key == "escape" else key.upper()
            style = {"enter": "primary", "f4": "exit"}.get(key, "button")
            if key == self.selected:
                style += " reverse underline"
            fragments.extend([(f"class:{style}", f" {shortcut} {label} ", click(action)), ("", " ")])
        return fragments

    def bind(self):
        @self.keys.add("c-c", eager=True)
        def cancel(event):
            self.conv.finished.set()

        @self.keys.add("tab", eager=True)
        @self.keys.add("s-tab", eager=True)
        def cycle(event):
            shortcuts = [key for key, _, _ in self.actions()]
            step = 1 if event.key_sequence[-1].key == "c-i" else -1
            if self.selected in shortcuts:
                self.selected = shortcuts[(shortcuts.index(self.selected) + step) % len(shortcuts)]
            else:
                self.selected = shortcuts[0 if step == 1 else -1]

        @self.keys.add("escape", eager=True)
        @self.keys.add("enter", eager=True)
        @self.keys.add("f1")
        @self.keys.add("f2")
        @self.keys.add("f3")
        @self.keys.add("f4")
        def select(event):
            key = event.key_sequence[-1].key
            if key == "escape" and self.selected:
                self.clear_selection()
                return
            if key == "c-m":
                key = self.selected or "enter"
            self.clear_selection()
            for shortcut, _, action in self.actions():
                if key == shortcut:
                    action()
                    break

        @self.keys.add("pageup")
        @self.keys.add("pagedown")
        @self.keys.add("end", filter=Condition(lambda: not self.follow))
        def scroll(event):
            key = event.key_sequence[-1].key
            buf = self.chat.buffer
            if key == "end":
                buf.cursor_position = len(buf.text)
            else:
                move = buf.cursor_up if key == "pageup" else buf.cursor_down
                move(count=max(1, self.app.output.get_size().rows - 8))
            self.follow = buf.document.is_cursor_at_the_end or buf.document.on_last_line

    def back(self):
        self.menu = self.confirm = False

    def help(self):
        self.menu = True

    def quit(self):
        self.confirm = True

    def example(self):
        if not self.entry.text:
            self.entry.document = Document("Warum ist der Himmel blau? Erkläre es einfach.")
        self.back()

    def send(self):
        text = self.entry.text.strip()
        if text:
            self.entry.text = ""
            self.follow = True
            self.conv.handle_text(text)
        else:
            self.help()

    def stop(self):
        self.conv.interrupt()
        self.on_event({"typ": "status", "status": "bereit"})
        self.back()
        self.write("\nAntwort gestoppt. Du kannst eine neue Frage stellen.")

    def toggle(self):
        self.conv.listening = not self.conv.listening
        if not self.conv.listening:
            self.conv.detector.reset()
            self.drain()
            if self.state == "Hört zu":
                self.state = "Bereit"

    def drain(self):
        """Combine all output since the last frame into one document update."""
        pieces = []
        while True:
            try:
                ev = self.events.get_nowait()
            except Empty:
                break
            if isinstance(ev, str):
                pieces.append(ev)
            elif ev["typ"] == "status":
                self.state = STATES.get(ev["status"], "Bereit")
            elif ev["typ"] == "kontext" and ev["limit"]:
                self.context = f"Gesprächsspeicher {ev['benutzt'] / ev['limit']:.0%}"
            elif ev["typ"] == "zeit":
                self.speed = f"{ev['sekunden']} s".replace(".", ",")
        if pieces:
            text = self.chat.text + "".join(pieces)
            cut = max(0, len(text) - MAX_TEXT)
            pos = len(text) if self.follow else self.chat.document.cursor_position
            self.chat.document = Document(text[cut:], max(0, pos - cut))

    async def watch_exit(self):
        # A spoken goodbye can also end the session from a worker thread.
        while not self.conv.finished.is_set():
            await asyncio.sleep(0.1)
        if not self.app.is_done:
            self.app.exit()

    def run(self):
        self.app.run(pre_run=lambda: self.app.create_background_task(self.watch_exit()))

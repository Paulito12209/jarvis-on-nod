"""Terminal helpers: an arrow-key menu and a fixed status line at the top."""

from __future__ import annotations

import os
import select
import shutil
import signal
import sys
import threading

NAMES = [
    ("Jarvis", "der Klassiker aus Iron Man"),
    ("Friday", "Tony Starks Assistentin nach Jarvis"),
    ("Ultron", "etwas düsterer"),
    ("HAL", "aus 2001: Odyssee im Weltraum"),
]
OWN_NAME = "✏️  Eigenen Namen eingeben"


def _read_key(fd: int) -> str:
    ch = os.read(fd, 1)
    if ch == b"\x1b":
        seq = b""
        while len(seq) < 2:
            if not select.select([fd], [], [], 0.1)[0]:
                raise KeyboardInterrupt
            part = os.read(fd, 1)
            if not part:
                raise EOFError
            seq += part
        return {b"[A": "up", b"[B": "down", b"OA": "up", b"OB": "down"}.get(seq, "esc")
    if ch in (b"\r", b"\n"):
        return "enter"
    if ch in (b"", b"\x03", b"\x04"):
        raise KeyboardInterrupt
    if ch in (b"k", b"w"):
        return "up"
    if ch in (b"j", b"s"):
        return "down"
    if ch.isdigit():
        return ch.decode()
    return ""


def choose(title: str, options: list[str], default: int = 0, out=sys.stdout) -> int:
    """Let the user pick with ↑/↓ and Enter (or a number). Falls back to typing a number."""
    cols, rows = shutil.get_terminal_size((80, 24))
    # Cursor jumps only work when each choice fits on one line.
    if (os.name == "nt" or not (sys.stdin.isatty() and out.isatty())
            or rows <= len(options) or any(len(label) + 9 > cols for label in options)):
        print(f"  {title}", file=out)
        for i, label in enumerate(options, 1):
            print(f"  {i}) {label}", file=out)
        while True:
            ans = input(f"  Zahl eingeben und Enter drücken [{default + 1}] ").strip()
            if not ans:
                return default
            if ans in {str(n) for n in range(1, len(options) + 1)}:
                return int(ans) - 1
            print(f"  Bitte wähle eine Zahl von 1 bis {len(options)}.", file=out)

    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    idx = default

    def row(i):
        mark = "\x1b[36;1m❯" if i == idx else " "
        return f"\r\x1b[2K {mark} [{i+1}] {options[i]}\x1b[0m"

    try:
        tty.setcbreak(fd)
        out.write(f"  {title}\n  ↑ ↓ wählen · Enter bestätigen · Zahl direkt wählen · Esc abbrechen\n"
                  "\x1b[?25l" + "".join(row(i) + "\n" for i in range(len(options))))
        out.flush()
        while True:
            key = _read_key(fd)
            prev = idx
            if key == "up":
                idx = (idx - 1) % len(options)
            elif key == "down":
                idx = (idx + 1) % len(options)
            elif key.isdigit() and 1 <= int(key) <= len(options):
                idx = int(key) - 1
            elif key == "enter":
                break
            else:
                continue
            if idx != prev:
                out.write("".join(f"\x1b7\x1b[{len(options)-i}A{row(i)}\x1b8" for i in (prev, idx)))
                out.flush()
            if key.isdigit():
                break
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        out.write("\x1b[?25h")
        out.flush()
    return idx


def choose_name(current: str | None = None) -> str:
    labels = [f"{n:<8} \x1b[2m{d}\x1b[0m" if sys.stdout.isatty() else f"{n} – {d}" for n, d in NAMES] + [OWN_NAME]
    names = [n for n, _ in NAMES]
    default = names.index(current) if current in names else (len(names) if current else 0)
    i = choose("Wie soll dein Assistent heißen?", labels, default)
    if i < len(names):
        return names[i]
    own = input(f"  Name eingeben{f' [{current}]' if current else ''}: ").strip()
    return own or current or "Jarvis"


def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


class StatusLine:
    """Keeps one line at the very top of the terminal; normal output scrolls below it.

    Uses a scroll region (DECSTBM), which works in macOS Terminal, iTerm2 and most Linux terminals.
    """

    def __init__(self, out=sys.stdout):
        self.out = out
        self.enabled = out.isatty() and os.environ.get("TERM", "") not in ("", "dumb")
        self.fields: dict[str, str] = {}
        self.order = ["name", "modell", "kontext", "mikro", "zeit", "zustand"]
        self.lock = threading.RLock()
        self._cols = 80
        self._previous = None
        self._rows = 0

    def start(self) -> None:
        if not self.enabled:
            return
        self._setup()
        try:
            self._previous = signal.signal(signal.SIGWINCH, lambda *_: self._setup())
        except (ValueError, AttributeError):
            pass  # not in main thread / not available

    def _setup(self) -> None:
        with self.lock:
            cols, rows = shutil.get_terminal_size((80, 24))
            self._cols = cols
            self._rows = rows
            # Reserve line 1, let lines 2..rows scroll; then go to the bottom.
            self.out.write(f"\x1b[2;{rows}r\x1b[{rows};1H")
            self.out.flush()
        self.render()

    def set(self, **fields: str | None) -> None:
        with self.lock:
            changed = False
            for key, value in fields.items():
                if self.fields.get(key) == value:
                    continue
                changed = True
                if value is None:
                    self.fields.pop(key, None)
                else:
                    self.fields[key] = value
            if changed:
                self.render()

    def text(self) -> str:
        parts = [self.fields[k] for k in self.order if self.fields.get(k)]
        return "  ·  ".join(parts)

    def render(self) -> None:
        if not self.enabled:
            return
        with self.lock:
            cols = self._cols
            line = (" " + self.text())[: max(10, cols - 1)]
            # save cursor, jump to line 1, inverted bar, restore cursor
            self.out.write(f"\x1b7\x1b[1;1H\x1b[2K\x1b[7m{line.ljust(cols - 1)}\x1b[0m\x1b8")
            self.out.flush()

    def stop(self) -> None:
        if not self.enabled:
            return
        with self.lock:
            self.out.write("\x1b7\x1b[1;1H\x1b[2K\x1b8\x1b[r")
            self.out.flush()
        self.enabled = False
        if self._previous is not None:
            signal.signal(signal.SIGWINCH, self._previous)


def context_text(used: int, limit: int) -> str:
    pct = 100 * used / limit if limit else 0
    bar_len = 10
    filled = min(bar_len, round(pct / 100 * bar_len))
    bar = "█" * filled + "░" * (bar_len - filled)
    return f"Kontext {bar} {fmt_int(used)} / {fmt_int(limit)} Tokens ({pct:.0f} %)"

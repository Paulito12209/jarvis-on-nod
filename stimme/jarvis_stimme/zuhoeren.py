"""Who is being talked to? Name detection, conversation window, quiet mode and a small
"decision model" (router) that tells: is this sentence meant for me or for someone else?
"""

from __future__ import annotations

import difflib
import json
import re
import time
from dataclasses import dataclass

# Ways Whisper may write a name it did not hear clearly.
_KNOWN_ALIASES = {
    "jarvis": ["jarvis", "javis", "jarwis", "jarvi", "dschawis", "tschawis", "dschärwis", "jervis",
               "charvis", "jarvys", "jarviss", "jahrvis", "jarviz"],
}

_QUIET = re.compile(
    r"\b(sei (mal )?(still|ruhig|leise)|ruhe( bitte)?|pause|psst|halt (mal )?die klappe|"
    r"nicht (zu|dazwischen)hören|hör (mal )?(kurz )?weg|ich (?:telefoniere?|diktiere?)(?=\s*(?:gerade|jetzt)?\s*[.!…,;]|\s*$)|"
    r"bin (gleich|kurz) (beschäftigt|weg))\b",
    re.I,
)
_DIRECT = re.compile(
    r"\bich (?:sprech[e]?|red[e]?) (?:(?:jetzt|gerade|wieder|direkt|doch) +){0,3}mit dir\b", re.I
)
_REPORT = re.compile(
    r"^(?:läuft jetzt|wurde (?:gerade |jetzt )?(?:gestartet|neu gestartet)|"
    r"hat (?:gesagt|geantwortet)|ist (?:jetzt )?(?:gestartet|bereit|aktiv))\b", re.I
)
_WAKE_ONLY = re.compile(r"^\W*(hey|hallo|hi|ok|okay|na)?\W*$", re.I)


def _norm(word: str) -> str:
    return re.sub(r"[^\wäöüß]", "", word.lower())


def name_variants(name: str) -> list[str]:
    n = _norm(name)
    return sorted(set([n] + _KNOWN_ALIASES.get(n, [])))


def mentions_name(text: str, name: str) -> bool:
    """True if the text contains the name (or something that sounds very close)."""
    variants = name_variants(name)
    for w in text.split():
        w = _norm(w)
        if len(w) < 3:
            continue
        if w in variants:
            return True
        if any(difflib.SequenceMatcher(None, w, v).ratio() >= 0.8 for v in variants):
            return True
    return False


def remove_name(text: str, name: str) -> str:
    variants = name_variants(name)
    words = [w for w in text.split() if _norm(w) not in variants]
    return " ".join(words).strip(" ,.!?")


@dataclass
class Decision:
    answer: str  # "ja", "nein", "fragen" (ask router), "still" (enter quiet mode)
    reason: str = ""


# Keep the address check local and bounded, before generation or tool calls.
_ADDRESS = re.compile(r"^(?:(?:hey|hallo|hi)\s+)?([a-zäöüß-]+)\s*,\s+", re.I)
_DISCOURSE = set("ja nein okay ok also klar stimmt genau bitte danke gut super und aber dann ach hey hallo hi na doch richtig gerne warte moment".split())
_SIDE = re.compile(r"\b(?:ich (?:telefoniere|rede gerade mit|spreche gerade mit)|am telefon|"
                   r"kannst du (?:mir )?(?:mal )?(?:das glas|den salzstreuer|die tür)|"
                   r"(?:mama|papa|schatz|leute|kinder)\b|ruf mich (?:gleich |später )?zurück|komm mal her|geh mal ran)\b", re.I)
_REQUEST = re.compile(r"^(?:(?:okay|also|bitte|hey|und)[, ]+)*(?:"
                      r"(?:kannst|könntest|würdest) du (?:mir )?(?:bitte )?"
                      r"(?:erklären|sagen|helfen|suchen|nachsehen|zusammenfassen|das|nochmal)|"
                      r"wie (?:spät|viel|viele|wird|ist|funktioniert)|was (?:ist|bedeutet|weißt|kannst)|"
                      r"wie geht das|wie kann ich|was kann ich|was kostet|wo (?:ist|finde ich)|wer (?:ist|war)|wann (?:ist|war)|warum|welche[rsnm]?|"
                      r"erklär[e]?|erzähl[e]?|sag mir|such[e]?|recherchiere|übersetze|berechne|"
                      r"fass[e]?|zeig[e]? mir|lies mir|nenn[e]? mir)\b", re.I)
_FOLLOW = re.compile(r"^(?:und|wieso|wie bitte|warum|nochmal|noch mal|weiter|genauer|"
                     r"mach das|das bitte|bitte (?:noch|weiter|kürzer)|was meinst du|"
                     r"du solltest|wie meinst du|kürzer|langsamer|ausführlicher)\b", re.I)
_ACK = re.compile(r"^(?:ja|nein|gerne|klar|okay|ok|genau|bitte|doch|passt|lieber nicht)\b", re.I)


def contextual(text, recent, pending, history):
    phrase = text.strip().lower()
    address = _ADDRESS.match(phrase)
    if (address and address[1] not in _DISCOURSE) or _SIDE.search(phrase):
        return Decision("nein", "anderes Gespräch")
    if _REQUEST.match(phrase):
        return Decision("ja", "direkte Frage oder Bitte")
    last = history[-1] if history else {}
    reply = last.get("content", "")[-500:].strip() if last.get("role") == "assistant" else ""
    if pending and reply.endswith("?") and (
        _ACK.match(phrase) or _FOLLOW.match(phrase) or
        (len(phrase.split()) <= 4 and not re.search(r"\b(ich|du|er|sie|wir|ihr)\b", phrase))
    ):
        return Decision("ja", "Antwort auf offene Frage")
    if recent and reply and _FOLLOW.match(phrase):
        return Decision("ja", "Rückfrage")
    if pending and reply and not _ACK.match(phrase):
        words = set(re.findall(r"[a-zäöüß]{5,}", phrase))
        words.difference_update("bitte schon nicht heute jetzt gerade immer haben einem einen einer meine deine etwas kannst könnte".split())
        if words.intersection(re.findall(r"[a-zäöüß]{5,}", reply.lower())):
            return Decision("ja", "gleiches Thema")
    return Decision("nein", "kein eindeutiger Gesprächsbezug")


class Attention:
    """Decides quickly – without any model – whether to answer.

    modes:
      "kontext" – local checks for requests, open questions and topic continuity
      "immer" – answer everything (old behaviour)
      "name"  – only when the name was said; afterwards a conversation window stays open
                in which a small model decides if a sentence is for me.
    """

    def __init__(self, name: str, mode: str = "name", window: float = 30.0):
        self.name = name
        self.mode = mode
        self.window = window
        self.window_until = 0.0
        self.quiet = False

    def open_window(self, now: float | None = None) -> None:
        self.window_until = (now or time.monotonic()) + self.window

    def in_window(self, now: float | None = None) -> bool:
        return (now or time.monotonic()) < self.window_until

    def decide(self, text: str, now: float | None = None, *, history=()) -> Decision:
        now = now or time.monotonic()
        named = mentions_name(text, self.name)
        # A status report can include quoted wake words and even commands.
        if named and self.mode == "kontext":
            first, _, rest = text.strip().partition(" ")
            if (_norm(first) in name_variants(self.name) and not first.endswith(",")
                    and _REPORT.match(rest.lstrip()) and not text.rstrip().endswith("?")):
                return Decision("nein", "Bericht über mich, keine direkte Ansprache")
        if named and _QUIET.search(text):
            self.quiet = True
            self.window_until = 0.0
            return Decision("still", "soll still sein")
        if self.mode == "kontext" and _DIRECT.search(text) and (named or not self.quiet):
            self.quiet = False
            return Decision("ja", "direkte Ansprache")
        if self.mode == "immer":
            if _QUIET.search(text) and len(text.split()) <= 6:
                self.quiet = True
                return Decision("still", "soll still sein")
            if self.quiet and not named:
                return Decision("nein", "Ruhemodus")
            self.quiet = False
            return Decision("ja", "immer")
        if named:
            self.quiet = False
            return Decision("ja", "Name gehört")
        if self.quiet:
            return Decision("nein", "Ruhemodus – sag meinen Namen")
        if self.mode == "kontext":
            pending = self.window_until > 0 and now < self.window_until + 90
            decision = contextual(text, self.in_window(now), pending, history)
            if decision.reason == "anderes Gespräch":
                self.window_until = 0.0
            return decision
        if self.in_window(now):
            return Decision("fragen", "im Gespräch")
        return Decision("nein", "nicht angesprochen")


ROUTER_PROMPT = """Du bist der Türsteher eines Sprachassistenten namens {name}. Ein Mikrofon hört alles im Raum.
Entscheide NUR, ob der letzte Satz an {name} gerichtet ist.

Antworte "ja", wenn der Satz eine Frage, Bitte oder Antwort an {name} ist und zum laufenden Gespräch passt.
Antworte "nein", wenn die Person
- mit jemand anderem redet oder telefoniert,
- eine Nachricht diktiert (z. B. WhatsApp: "schreib Tom, ich komme später" ohne {name} – das ist eine Nachricht an Tom),
- etwas vorliest, laut nachdenkt, flucht oder Selbstgespräche führt,
- wenn es nach Fernseher, Radio oder Hintergrund klingt.
Im Zweifel bei einer direkten Frage im laufenden Gespräch: "ja"."""

ROUTER_SCHEMA = {
    "type": "object",
    "properties": {"an_mich": {"type": "string", "enum": ["ja", "nein"]}},
    "required": ["an_mich"],
}


class Router:
    """Small, fast local model (e.g. qwen3.5:2b) that decides: for me or not?"""

    def __init__(self, llm, model: str, name: str):
        self.llm, self.model, self.name = llm, model, name

    def is_for_me(self, text: str, history: list[dict]) -> bool:
        recent = history[-4:]
        convo = "\n".join(
            f"{'Person' if m['role'] == 'user' else self.name}: {m['content'][:200]}" for m in recent
        ) or "(noch nichts)"
        messages = [
            {"role": "system", "content": ROUTER_PROMPT.format(name=self.name)},
            {"role": "user", "content": f"Bisheriges Gespräch:\n{convo}\n\nLetzter Satz: \"{text}\"\n\nIst der letzte Satz an {self.name} gerichtet?"},
        ]
        raw = self.llm.complete(self.model, messages, format=ROUTER_SCHEMA, max_tokens=20)
        try:
            return json.loads(raw).get("an_mich", "ja") != "nein"
        except (ValueError, AttributeError):
            return "nein" not in raw.lower()

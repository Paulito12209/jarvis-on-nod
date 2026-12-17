import asyncio
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from prompt_toolkit.application import create_app_session
from prompt_toolkit.data_structures import Point
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.mouse_events import MouseButton, MouseEvent, MouseEventType
from prompt_toolkit.output import DummyOutput

from jarvis_stimme.app import Settings
from jarvis_stimme.chat_ui import ChatUI, MAX_TEXT


@pytest.fixture
def session():
    with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):
        conv = SimpleNamespace(s=Settings("demo", listen_mode="name"), finished=Event(),
                               listening=True, detector=Mock(), interrupt=Mock(), handle_text=Mock())
        yield conv, pipe


def click(ui, title):
    for fragment in ui.buttons():
        if title in fragment[1]:
            fragment[2](MouseEvent(Point(0, 0), MouseEventType.MOUSE_UP, MouseButton.LEFT, frozenset()))
            return
    pytest.fail(f"Button fehlt: {title}")


def test_mouse_menu_and_draft(session):
    conv, _ = session
    ui = ChatUI(conv)
    click(ui, "Menü")
    assert "30 Sekunden" in ui.instructions()
    click(ui, "Beispielfrage")
    example = ui.entry.text
    assert example and not conv.handle_text.called
    click(ui, "Mikro pausieren")
    assert not conv.listening and "pausiert" in ui.header()
    conv.detector.reset.assert_called_once()
    click(ui, "Mikro an")
    assert conv.listening
    click(ui, "Stopp")
    conv.interrupt.assert_called_once()
    assert ui.entry.text == example
    click(ui, "Senden")
    conv.handle_text.assert_called_once_with(example)
    assert not ui.entry.text
    click(ui, "Beenden")
    assert not conv.finished.is_set()
    click(ui, "Zurück")
    assert not ui.confirm
    click(ui, "Beenden")
    click(ui, "Ja, beenden")
    assert conv.finished.is_set()


def test_keyboard_in_application(session):
    conv, pipe = session
    ui = ChatUI(conv, typing=True)
    assert "Mikro" not in str(ui.buttons())
    assert "Nur Tippen" in ui.header()

    async def drive():
        pipe.send_text("Grüße!\r\x1bOQ\x1bOR\x1bOS\x1bOS")
        await asyncio.wait_for(ui.app.run_async(
            pre_run=lambda: ui.app.create_background_task(ui.watch_exit())), timeout=3)

    asyncio.run(drive())
    conv.handle_text.assert_called_once_with("Grüße!")
    conv.interrupt.assert_called_once()
    assert conv.finished.is_set()


def test_stream_coalesces_and_preserves_input(session):
    conv, _ = session
    ui = ChatUI(conv)
    ui.entry.text = "Entwurf"
    before = ui.chat.text
    updates = Mock()
    ui.chat.buffer.on_text_changed += updates
    for _ in range(500):
        conv.out("ö", end="")
    conv.on_event({"typ": "status", "status": "denkt"})
    conv.on_event({"typ": "kontext", "benutzt": 50, "limit": 200})
    ui.drain()
    updates.assert_called_once()
    assert ui.chat.text == before + "ö" * 500
    assert "Denkt nach" in ui.header() and "25%" in ui.header()
    conv.out("a" * MAX_TEXT)
    ui.drain()
    assert len(ui.chat.text) == MAX_TEXT
    assert ui.entry.text == "Entwurf"


@pytest.mark.parametrize("argv, muted", [([], True), (["--tippen", "--mit-ton"], False),
                                        (["--tippen", "--stumm"], True)])
def test_start_menu_typing_skips_microphone_and_whisper(monkeypatch, session, argv, muted):
    from pathlib import Path
    from jarvis_stimme import __main__ as cli
    from jarvis_stimme import audio, bilder, bruecken, stt, terminal, tts, vad, vorausdenken

    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True)
    monkeypatch.setenv("TERM", "xterm")
    monkeypatch.setattr(cli, "load_config", lambda: {"name": "Friday", "tastatur": "macOS"})
    monkeypatch.setattr(terminal, "choose", lambda *args: 1)
    monkeypatch.setattr(cli.OllamaChat, "list_models", lambda self: ["demo"])
    monkeypatch.setattr(cli.OllamaChat, "warmup", Mock())
    monkeypatch.setattr(tts, "find_voice", lambda _: Path("demo.onnx"))
    monkeypatch.setattr(tts, "PiperTTS", Mock())
    monkeypatch.setattr(audio, "Player", Mock())
    monkeypatch.setattr(bilder, "pick_vision_model", Mock(return_value=None))
    monkeypatch.setattr(bruecken, "FillerBank", Mock())
    monkeypatch.setattr(vorausdenken, "Thinker", Mock())
    forbidden = Mock(side_effect=AssertionError("Tippmodus hat Spracherkennung geladen"))
    monkeypatch.setattr(stt, "make_stt", forbidden)
    monkeypatch.setattr(vad, "make_vad", forbidden)
    monkeypatch.setattr(audio, "Microphone", forbidden)
    seen = []
    monkeypatch.setattr(ChatUI, "run", lambda ui: seen.append(ui.header()))
    assert cli.main(argv) == 0
    audio.Player.return_value.set_muted.assert_called_once_with(muted)
    assert "Friday" in seen[0] and "Nur Tippen" in seen[0]
    forbidden.assert_not_called()


def test_tab_and_enter_open_menu_without_sending(session):
    conv, pipe = session
    ui = ChatUI(conv)
    pipe.send_text("Entwurf\t\t\r\x03")
    ui.run()
    assert ui.menu and ui.entry.text == "Entwurf"
    conv.handle_text.assert_not_called()


@pytest.mark.parametrize("mac,keys", [(True, "\x07"), (False, "\x1b[15~")])
def test_output_shortcuts(session, mac, keys):
    conv, pipe = session
    conv.player = Mock(system_default=True, output_name="Intern")
    conv.player.outputs.return_value = [(3, "Bluetooth")]
    save = Mock()
    ui = ChatUI(conv, save_output=save, mac=mac)
    assert ("⌃G" if mac else "F5") in str(ui.buttons())
    pipe.send_text("Entwurf" + keys + "\x1b[B\r\x03")
    ui.run()
    conv.player.switch_output.assert_called_once_with(3)
    save.assert_called_once_with("Bluetooth")
    assert ui.entry.text == "Entwurf"


def test_failed_switch(session):
    conv, _ = session
    conv.player = Mock(system_default=False, device=1, output_name="Intern")
    conv.player.outputs.return_value = [(1, "Intern")]
    conv.player.switch_output.side_effect = OSError("offline")
    save = Mock()
    ui = ChatUI(conv, save_output=save)
    click(ui, "Mehr")
    click(ui, "Vorheriges")
    click(ui, "Übernehmen")
    assert "offline" in ui.instructions()
    save.assert_not_called()
    click(ui, "Zurück")
    assert not ui.outputs


def test_output_fallback():
    from jarvis_stimme.__main__ import open_player
    player = Mock()
    player.outputs.return_value = [(2, "Intern")]
    open_player(player, 22050, None, "Bluetooth")
    player.assert_called_once_with(22050, device=None)


def test_echo_hint_without_chat_spam(session):
    conv, _ = session
    ui = ChatUI(conv)
    original = ui.chat.text
    conv.on_event({"typ": "echo"})
    ui.drain()
    assert "Eigenes Echo" in ui.hint() and ui.chat.text == original
    ui.echo_until = 0
    assert "Eigenes Echo" not in ui.hint()


def test_mute_only_output(session):
    conv, pipe = session
    conv.player = SimpleNamespace(muted=False)
    conv.player.set_muted = lambda value: setattr(conv.player, "muted", value)
    ui = ChatUI(conv, mac=True)
    pipe.send_text("Entwurf\x0f\x03")
    ui.run()
    assert ui.muted and "Stimme aus" in ui.header() and conv.listening
    assert ui.entry.text == "Entwurf"
    conv.interrupt.assert_not_called()
    click(ui, "Ton an")
    assert not ui.muted


@pytest.mark.parametrize("mac,voice,mic", [(True, "Ctrl+O", "Ctrl+P"), (False, "F6", "F2")])
def test_audio_onboarding(session, mac, voice, mic):
    conv, _ = session
    conv.player = SimpleNamespace(muted=True)
    ui = ChatUI(conv, mac=mac)
    assert voice in ui.chat.text and mic in ui.chat.text and "im Chat" in ui.chat.text
    ui.help()
    assert voice in ui.instructions() and mic in ui.instructions()
    typing = ChatUI(conv, typing=True, mac=mac)
    assert voice in typing.chat.text and mic not in typing.chat.text
    assert "Mikrofon ist aus" in typing.chat.text

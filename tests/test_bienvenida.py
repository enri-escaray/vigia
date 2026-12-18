"""Bienvenida: voz grabada y música al entrar alguien con el local abierto."""

import time
import wave
from pathlib import Path

import pytest

from helpers import box_at, ctx, make_track, move
from vigia.alerts.manager import AlertManager
from vigia.alerts.model import Alert
from vigia.alerts.notifiers import NotifierHub, WelcomeNotifier, build_notifiers
from vigia.alerts.store import AlertStore
from vigia.config import ConfigError, load_config
from vigia.hub import EventBroadcaster
from vigia.rules import RuleEngine
from vigia.rules.base import RuleHit
from vigia.types import Severity

ROOT = Path(__file__).resolve().parent.parent
URL = "https://www.youtube.com/watch?v=abc"


def silent_wav(path: Path) -> Path:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x00\x00" * 800)
    return path


def alert(rule_id="abierto.bienvenida", severity=Severity.BAJA) -> Alert:
    return Alert(ts=0.0, camera_id="entrada", camera_name="Entrada", mode="abierto", rule_id=rule_id,
                 rule_type="cruce_linea", title="Bienvenida", message="", severity=severity)  # fmt: skip


@pytest.fixture
def browser(tmp_path):
    exe = tmp_path / "brave.exe"
    exe.write_bytes(b"")
    return str(exe)


class FakeProcess:
    def __init__(self):
        self.running = True

    def poll(self):
        return None if self.running else 0


def make_welcome(tmp_path, browser, monkeypatch, **options):
    events, procs = [], []
    monkeypatch.setattr(WelcomeNotifier, "play", staticmethod(lambda path: events.append(("voz", path.name))))
    monkeypatch.setattr(WelcomeNotifier, "MUSIC_DELAY", 0.05)  # la voz (en otro hilo) arranca antes

    def fake_popen(args, **kwargs):
        events.append(("musica", args))
        procs.append(FakeProcess())
        return procs[-1]

    monkeypatch.setattr("vigia.alerts.notifiers.subprocess.Popen", fake_popen)
    opts = {"audio": str(silent_wav(tmp_path / "hola.wav")), "url": URL, "navegador": browser,
            "perfil_navegador": str(tmp_path / "perfil"), **options}  # fmt: skip
    return WelcomeNotifier(opts), events, procs


def test_only_the_welcome_rule_is_accepted_whatever_its_severity(tmp_path, browser, monkeypatch):
    welcome, _, _ = make_welcome(tmp_path, browser, monkeypatch)
    assert welcome.accepts(alert(severity=Severity.BAJA))
    assert not welcome.accepts(alert(rule_id="abierto.intrusion", severity=Severity.CRITICA))
    other, _, _ = make_welcome(tmp_path, browser, monkeypatch, reglas=["saludo"])
    assert other.accepts(alert(rule_id="abierto.saludo")) and not other.accepts(alert())


def test_voice_then_music_while_it_speaks_and_no_second_window(tmp_path, browser, monkeypatch):
    welcome, events, procs = make_welcome(tmp_path, browser, monkeypatch, voz_cada_seg=20)
    clock = iter([100.0, 105.0, 130.0])
    monkeypatch.setattr("vigia.alerts.notifiers.time.monotonic", lambda: next(clock))
    monkeypatch.setattr(WelcomeNotifier, "music_open", lambda self: self._music is not None and self._music.poll() is None)

    welcome.send(alert(), None)
    # La voz arranca primero; el navegador se abre mientras habla.
    assert [e[0] for e in events] == ["voz", "musica"]
    args = events[1][1]
    assert args[0] == browser and args[-1] == URL
    assert f"--user-data-dir={tmp_path / 'perfil'}" in args and "--autoplay-policy=no-user-gesture-required" in args

    welcome.send(alert(), None)  # 5 s después: ni voz (entraron juntos) ni otra ventana de música
    assert len(events) == 2

    procs[0].running = False  # cerraron la ventana de música
    welcome.send(alert(), None)  # 30 s después: voz otra vez y la música se vuelve a abrir
    assert [e[0] for e in events] == ["voz", "musica", "voz", "musica"]


def test_voice_only_or_music_only(tmp_path, browser, monkeypatch):
    welcome, events, _ = make_welcome(tmp_path, browser, monkeypatch, url="")
    welcome.send(alert(), None)
    assert [e[0] for e in events] == ["voz"]
    welcome, events, _ = make_welcome(tmp_path, browser, monkeypatch, audio="")
    monkeypatch.setattr(WelcomeNotifier, "music_open", lambda self: False)
    welcome.send(alert(), None)
    assert [e[0] for e in events] == ["musica"]


def test_bad_options_are_reported(tmp_path, browser):
    with pytest.raises(ConfigError, match="no existe"):
        WelcomeNotifier({"audio": str(tmp_path / "falta.wav")})
    with pytest.raises(ConfigError, match=r"\.wav"):
        WelcomeNotifier({"audio": "voz.mp3"})
    with pytest.raises(ConfigError, match="audio.*url"):
        WelcomeNotifier({})
    with pytest.raises(ConfigError, match="navegador"):
        WelcomeNotifier({"url": URL, "navegador": str(tmp_path / "no-existe.exe")})
    with pytest.raises(ConfigError, match="desconocida"):
        WelcomeNotifier({"url": URL, "navegador": browser, "volumen": 3})


def test_not_pending_rule_is_stored_acknowledged(tmp_path):
    store = AlertStore(tmp_path / "vigia.db")
    hub = NotifierHub([])
    manager = AlertManager(store, tmp_path, hub, EventBroadcaster())
    hit = RuleHit(rule_id="abierto.bienvenida", rule_type="cruce_linea", title="Bienvenida", message="entró",
                  severity=Severity.BAJA, key="puerta:1", cooldown=10, pending=False)  # fmt: skip
    saved = manager.process(hit, "entrada", "Entrada", "abierto", None, 1_760_000_000.0)
    hub.close()
    assert saved.acknowledged and saved.acknowledged_at == 1_760_000_000.0
    assert store.summary(since=0)["pendientes"] == 0


def shop_config(monkeypatch):
    for key, value in {"CAM_USUARIO": "u", "CAM_CLAVE": "c", "CAM_ENTRADA_IP": "10.0.0.1", "CAM_SALON_IP": "10.0.0.2"}.items():
        monkeypatch.setenv(key, value)
    return load_config(ROOT / "config.comercio.yaml")


def test_shop_config_welcomes_people_coming_in_through_the_door(monkeypatch):
    cfg = shop_config(monkeypatch)
    rules = {r.name: r for r in cfg.modes.definitions["abierto"].rules}
    rule = rules["bienvenida"]
    assert rule.type == "cruce_linea" and rule.params["direccion"] == "entrada" and rule.pending is False
    assert not any(r.name == "bienvenida" for r in cfg.modes.definitions["cerrado"].rules)
    welcome = cfg.notifications.channels["bienvenida"]
    assert Path(welcome["audio"]).is_file()
    assert Path(welcome["perfil_navegador"]).is_relative_to(cfg.data_dir)
    # Las demás notificaciones no se enteran de cada cliente.
    assert all(opts["severidad_minima"] > Severity.BAJA for name, opts in cfg.notifications.channels.items() if name != "bienvenida")

    # Recorridos reales grabados por la cámara del local (punto de apoyo, en
    # milésimas de la imagen). Al entrar se da la bienvenida una vez; al salir, el
    # recuadro queda cortado por el borde y vuelve un poco sobre la línea: eso no
    # es una entrada.
    cam = cfg.camera("entrada")
    lines = {ln.name: ln for ln in cam.lines}
    entering = [(916, 850), (909, 846), (927, 820), (889, 861), (879, 907), (841, 918), (833, 916),
                (823, 907), (791, 884), (774, 857), (716, 834), (690, 823), (659, 687), (617, 633)]  # fmt: skip
    leaving = [(574, 467), (655, 572), (690, 776), (742, 808), (769, 913), (794, 934), (801, 922),
               (852, 824), (867, 836), (839, 907), (900, 798), (906, 816)]  # fmt: skip

    def walk(tid, path):
        engine = RuleEngine("abierto", cfg.modes.definitions["abierto"].rules, "entrada", {}, lines)
        person = make_track(tid, box_at(*path[0]))
        names = []
        for t, (x, y) in enumerate(path, start=1):
            move(person, box_at(x, y), t / 8)
            names += [h.rule_id for h in engine.evaluate(ctx(t / 8, [person])) if h.rule_type == "cruce_linea"]
        return names

    assert walk(1, entering) == ["abierto.bienvenida"]
    assert walk(2, leaving) == []

    # Si entra rápido, la regla la ve recién confirmada, ya adentro.
    engine = RuleEngine("abierto", cfg.modes.definitions["abierto"].rules, "entrada", {}, lines)
    person = make_track(3, box_at(*entering[0]))
    for t, (x, y) in enumerate(entering[1:], start=1):
        move(person, box_at(x, y), t / 8)
    assert [h.rule_id for h in engine.evaluate(ctx(2.0, [person])) if h.rule_type == "cruce_linea"] == ["abierto.bienvenida"]


def test_validar_accepts_the_welcome_channel_when_brave_is_installed(monkeypatch, browser):
    cfg = shop_config(monkeypatch)
    cfg.notifications.channels["bienvenida"]["navegador"] = browser
    names = [n.name for n in build_notifiers(cfg.notifications)]
    assert "bienvenida" in names


def test_music_profile_is_left_clean_after_a_power_cut(tmp_path):
    """Tras un corte de luz el navegador restauraría la música vieja junto a la nueva."""
    import json

    default = tmp_path / "perfil" / "Default"
    (default / "Sessions").mkdir(parents=True)
    (default / "Sessions" / "Session_1").write_bytes(b"x")
    (default / "Preferences").write_text(json.dumps({"profile": {"exit_type": "Crashed"}, "otra": 1}), encoding="utf-8")
    WelcomeNotifier.clean_profile(tmp_path / "perfil")
    prefs = json.loads((default / "Preferences").read_text(encoding="utf-8"))
    assert prefs["profile"]["exit_type"] == "Normal" and prefs["session"]["restore_on_startup"] == 5
    assert prefs["otra"] == 1 and not (default / "Sessions").exists()
    WelcomeNotifier.clean_profile(tmp_path / "nuevo")  # perfil todavía sin crear: no falla


def test_music_volume_opens_the_browser_with_local_control(tmp_path, browser, monkeypatch):
    welcome, events, procs = make_welcome(tmp_path, browser, monkeypatch, voz_cada_seg=20, volumen_musica=30)
    held = []
    monkeypatch.setattr(WelcomeNotifier, "free_port", staticmethod(lambda: 9555))
    monkeypatch.setattr(WelcomeNotifier, "hold_volume", classmethod(lambda cls, port, volume: held.append((port, volume))))
    welcome.send(alert(), None)
    args = events[1][1]
    assert "--remote-debugging-port=9555" in args and args[-1] == URL
    deadline = time.monotonic() + 2
    while not held and time.monotonic() < deadline:
        time.sleep(0.01)
    assert held == [(9555, 30)]


def test_without_music_volume_there_is_no_local_control(tmp_path, browser, monkeypatch):
    welcome, events, _ = make_welcome(tmp_path, browser, monkeypatch)
    welcome.send(alert(), None)
    assert not any(a.startswith("--remote-debugging-port") for a in events[-1][1])


@pytest.mark.parametrize("volume", [-1, 101, "fuerte"])
def test_music_volume_must_be_0_to_100(tmp_path, browser, monkeypatch, volume):
    with pytest.raises(ConfigError, match="volumen_musica"):
        make_welcome(tmp_path, browser, monkeypatch, volumen_musica=volume)

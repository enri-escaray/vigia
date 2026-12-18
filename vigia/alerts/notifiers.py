"""Canales de notificación: sonido local, webhook (Slack/Discord/n8n...), Telegram,
correo y bienvenida (voz grabada y música al entrar alguien)."""

from __future__ import annotations

import html
import json
import logging
import math
import os
import queue
import shutil
import smtplib
import subprocess
import sys
import threading
import time
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import requests

from vigia.alerts.model import Alert
from vigia.config import ConfigError, NotificationsConfig
from vigia.types import Severity

log = logging.getLogger(__name__)

_SEVERITY_ICONS = {Severity.BAJA: "🔵", Severity.MEDIA: "🟡", Severity.ALTA: "🟠", Severity.CRITICA: "🔴"}


class Notifier:
    name = "base"
    OPTIONS: set[str] = set()

    def __init__(self, options: dict[str, Any]) -> None:
        unknown = set(options) - self.OPTIONS - {"activo", "severidad_minima"}
        if unknown:
            raise ConfigError(
                f"notificaciones.{self.name}: opción(es) desconocida(s): {', '.join(sorted(unknown))}. "
                f"Válidas: {', '.join(sorted(self.OPTIONS | {'activo', 'severidad_minima'}))}"
            )
        self.min_severity: Severity = options.get("severidad_minima", Severity.MEDIA)

    def accepts(self, alert: Alert) -> bool:
        return alert.severity >= self.min_severity

    def send(self, alert: Alert, snapshot: Path | None) -> None:
        raise NotImplementedError


class SoundNotifier(Notifier):
    """Pitidos en el equipo donde corre Vigía (patrón según la severidad)."""

    name = "sonido"
    PATTERNS = {
        Severity.BAJA: [(880, 150)],
        Severity.MEDIA: [(880, 250), (0, 120), (880, 250)],
        Severity.ALTA: [(1200, 300), (0, 100)] * 3,
        Severity.CRITICA: [(1500, 250), (900, 250)] * 4,
    }

    def send(self, alert: Alert, snapshot: Path | None) -> None:
        pattern = self.PATTERNS[alert.severity]
        if sys.platform == "win32":
            import winsound

            for freq, ms in pattern:
                if freq:
                    winsound.Beep(freq, ms)
                else:
                    time.sleep(ms / 1000)
        else:
            sys.stdout.write("\a" * sum(1 for f, _ in pattern if f))
            sys.stdout.flush()


class WebhookNotifier(Notifier):
    """POST con JSON. Incluye 'text' y 'content' para funcionar directo con Slack y Discord."""

    name = "webhook"
    OPTIONS = {"url", "cabeceras", "url_panel"}

    def __init__(self, options: dict[str, Any]) -> None:
        super().__init__(options)
        self.url = str(options.get("url") or "").strip()
        if not self.url:
            raise ConfigError("notificaciones.webhook: falta 'url'")
        self.headers = {str(k): str(v) for k, v in (options.get("cabeceras") or {}).items()}
        self.panel_url = str(options.get("url_panel") or "").rstrip("/")

    def send(self, alert: Alert, snapshot: Path | None) -> None:
        payload = alert.to_dict()
        text = alert.text()
        payload["text"] = text
        payload["content"] = text
        if self.panel_url:
            for key in ("captura", "clip"):
                if payload.get(key):
                    payload[key] = self.panel_url + payload[key]
        try:
            response = requests.post(self.url, json=payload, headers=self.headers, timeout=10)
        except requests.RequestException as exc:
            raise RuntimeError(f"error de conexión ({type(exc).__name__})") from None
        if not response.ok:
            raise RuntimeError(f"el webhook respondió {response.status_code}: {response.text[:200]}")


class TelegramNotifier(Notifier):
    name = "telegram"
    OPTIONS = {"token", "chat_id", "enviar_foto"}

    def __init__(self, options: dict[str, Any]) -> None:
        super().__init__(options)
        self.token = str(options.get("token") or "").strip()
        self.chat_id = str(options.get("chat_id") or "").strip()
        if not self.token or not self.chat_id:
            raise ConfigError("notificaciones.telegram: faltan 'token' y/o 'chat_id'")
        self.send_photo = bool(options.get("enviar_foto", True))

    def send(self, alert: Alert, snapshot: Path | None) -> None:
        text = (
            f"{_SEVERITY_ICONS[alert.severity]} <b>{html.escape(alert.title)}</b>\n"
            f"📷 {html.escape(alert.camera_name)} · {alert.when:%d/%m/%Y %H:%M:%S}\n"
            f"{html.escape(alert.message)}\n"
            f"Modalidad: {html.escape(alert.mode)} · Severidad: {alert.severity.display}"
        )
        base = f"https://api.telegram.org/bot{self.token}"
        try:
            if self.send_photo and snapshot is not None and snapshot.is_file():
                with snapshot.open("rb") as fh:
                    response = requests.post(
                        f"{base}/sendPhoto",
                        data={"chat_id": self.chat_id, "caption": text[:1024], "parse_mode": "HTML"},
                        files={"photo": (snapshot.name, fh, "image/jpeg")},
                        timeout=20,
                    )
            else:
                response = requests.post(
                    f"{base}/sendMessage",
                    data={"chat_id": self.chat_id, "text": text, "parse_mode": "HTML"},
                    timeout=15,
                )
        except requests.RequestException as exc:
            # No se incluye la URL en el error: contiene el token del bot.
            raise RuntimeError(f"error de conexión con Telegram ({type(exc).__name__})") from None
        if not response.ok:
            raise RuntimeError(f"Telegram respondió {response.status_code}: {response.text[:200]}")


class EmailNotifier(Notifier):
    name = "correo"
    OPTIONS = {"servidor", "puerto", "usuario", "clave", "remitente", "destinatarios", "tls"}

    def __init__(self, options: dict[str, Any]) -> None:
        super().__init__(options)
        self.host = str(options.get("servidor") or "").strip()
        self.port = int(options.get("puerto") or 587)
        self.user = str(options.get("usuario") or "")
        self.password = str(options.get("clave") or "")
        self.sender = str(options.get("remitente") or self.user)
        recipients = options.get("destinatarios") or []
        if isinstance(recipients, str):
            recipients = [r.strip() for r in recipients.split(",")]
        self.recipients = [str(r) for r in recipients if str(r).strip()]
        self.tls = bool(options.get("tls", True))
        if not self.host or not self.sender or not self.recipients:
            raise ConfigError("notificaciones.correo: defina 'servidor', 'remitente' (o 'usuario') y 'destinatarios'")

    def send(self, alert: Alert, snapshot: Path | None) -> None:
        msg = EmailMessage()
        msg["Subject"] = f"[Vigía] {alert.severity.display.upper()}: {alert.title} — {alert.camera_name}"
        msg["From"] = self.sender
        msg["To"] = ", ".join(self.recipients)
        msg.set_content(
            f"{alert.title}\n\n{alert.message}\n\n"
            f"Cámara: {alert.camera_name}\nFecha: {alert.when:%d/%m/%Y %H:%M:%S}\n"
            f"Modalidad: {alert.mode}\nSeveridad: {alert.severity.display}\nRegla: {alert.rule_id}\n"
        )
        if snapshot is not None and snapshot.is_file():
            msg.add_attachment(snapshot.read_bytes(), maintype="image", subtype="jpeg", filename=snapshot.name)
        if self.port == 465:
            smtp: smtplib.SMTP = smtplib.SMTP_SSL(self.host, self.port, timeout=20)
        else:
            smtp = smtplib.SMTP(self.host, self.port, timeout=20)
        with smtp:
            if self.tls and self.port != 465:
                smtp.starttls()
            if self.user:
                smtp.login(self.user, self.password)
            smtp.send_message(msg)


class WelcomeNotifier(Notifier):
    """Bienvenida a quien entra: reproduce una voz ya grabada y abre una música en
    el navegador. Todo ocurre en este equipo; no consulta ningún servicio.

    Solo atiende las alertas de las reglas nombradas en 'reglas' (por defecto, la
    regla llamada «bienvenida»), sin importar su severidad.

    La música se abre en una ventana aparte del navegador, con su propio perfil.
    Mientras esa ventana siga abierta no se vuelve a abrir: si alguien la cierra,
    la próxima persona que entre la abre de nuevo.

    'volumen_musica' (0-100) fija el volumen del reproductor de YouTube de esa
    ventana, sin tocar el de Windows (la voz sigue sonando al volumen del equipo).
    Para eso el navegador se abre con control local (solo desde este equipo).
    """

    name = "bienvenida"
    OPTIONS = {"reglas", "audio", "voz_cada_seg", "url", "navegador", "perfil_navegador", "volumen_musica"}
    MUSIC_DELAY = 1.0  # segundos entre que empieza la voz y se abre el navegador
    BROWSERS = (
        r"%ProgramFiles%\BraveSoftware\Brave-Browser\Application\brave.exe",
        r"%ProgramFiles(x86)%\BraveSoftware\Brave-Browser\Application\brave.exe",
        r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe",
        "/usr/bin/brave-browser",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    )

    def __init__(self, options: dict[str, Any]) -> None:
        super().__init__(options)
        rules = options.get("reglas") or ["bienvenida"]
        if isinstance(rules, str):
            rules = [r.strip() for r in rules.split(",")]
        self.rules = {str(r) for r in rules if str(r).strip()}
        audio = str(options.get("audio") or "").strip()
        self.audio = Path(audio) if audio else None
        if self.audio is not None:
            if self.audio.suffix.lower() != ".wav":
                raise ConfigError(f"notificaciones.bienvenida.audio: debe ser un archivo .wav ({self.audio.name})")
            if not self.audio.is_file():
                raise ConfigError(f"notificaciones.bienvenida.audio: no existe el archivo {self.audio}")
        self.voice_every = float(options.get("voz_cada_seg", 20))
        self.url = str(options.get("url") or "").strip()
        if self.audio is None and not self.url:
            raise ConfigError("notificaciones.bienvenida: defina 'audio' (voz de bienvenida) y/o 'url' (música)")
        self.browser: str | None = None
        if self.url:
            self.browser = self.find_browser(str(options.get("navegador") or ""))
            if self.browser is None:
                raise ConfigError(
                    "notificaciones.bienvenida: no se encontró el navegador. "
                    "Indique la ruta completa del programa en 'navegador'"
                )
        self.profile = str(options.get("perfil_navegador") or "").strip()
        volume = options.get("volumen_musica")
        self.music_volume: int | None = None
        if volume not in (None, ""):
            try:
                self.music_volume = int(volume)
            except (TypeError, ValueError):
                self.music_volume = -1
            if not 0 <= self.music_volume <= 100:
                raise ConfigError(f"notificaciones.bienvenida.volumen_musica: debe ser un número de 0 a 100 ({volume})")
        self._last_voice = -math.inf
        self._music: subprocess.Popen | None = None

    @classmethod
    def find_browser(cls, wanted: str) -> str | None:
        if wanted and wanted.strip().lower() not in ("brave", "brave-browser"):
            path = Path(os.path.expandvars(wanted))
            if path.is_file():
                return str(path)
            return shutil.which(wanted)
        for candidate in cls.BROWSERS:  # "brave" o vacío: las ubicaciones habituales
            path = Path(os.path.expandvars(candidate))
            if "%" not in str(path) and path.is_file():
                return str(path)
        return shutil.which("brave") or shutil.which("brave-browser")

    def accepts(self, alert: Alert) -> bool:
        return alert.rule_id.rsplit(".", 1)[-1] in self.rules

    def send(self, alert: Alert, snapshot: Path | None) -> None:
        now = time.monotonic()
        voice = None
        if self.audio is not None and now - self._last_voice >= self.voice_every:
            self._last_voice = now
            voice = threading.Thread(target=self.play, args=(self.audio,), daemon=True)
            voice.start()
        if self.url and not self.music_open():
            # El navegador tarda un par de segundos en cargar la página: se abre
            # mientras habla la voz, así la música arranca cuando termina de
            # hablar y no varios segundos después (ni encima del «bienvenido»).
            if voice is not None:
                time.sleep(self.MUSIC_DELAY)
            self.open_music()
        if voice is not None:
            voice.join()

    @staticmethod
    def play(path: Path) -> None:
        if sys.platform == "win32":
            import winsound

            winsound.PlaySound(str(path), winsound.SND_FILENAME)
            return
        player = shutil.which("afplay") or shutil.which("paplay") or shutil.which("aplay")
        if player is None:
            raise RuntimeError("no hay un reproductor de audio (afplay, paplay o aplay)")
        subprocess.run([player, str(path)], check=False, timeout=60)

    def music_open(self) -> bool:
        if self._music is not None and self._music.poll() is None:
            return True
        if not self.profile:
            return False
        # Si Vigía se reinició con la ventana de música todavía abierta, se la
        # reconoce por su perfil propio para no abrir una segunda.
        try:
            import psutil
        except ImportError:
            return False
        marker = f"--user-data-dir={self.profile}".lower()
        for proc in psutil.process_iter(["cmdline"]):
            try:
                if any(str(arg).lower() == marker for arg in proc.info["cmdline"] or []):
                    return True
            except (psutil.Error, TypeError):
                continue
        return False

    @staticmethod
    def clean_profile(profile: Path) -> None:
        """Deja el perfil de la ventana de música como recién cerrado bien.

        Tras un corte de luz (o si se la cerró a la fuerza) el navegador
        restauraría las pestañas viejas junto a la nueva, con varias músicas a la
        vez, y mostraría el aviso de «se cerró de forma inesperada»."""
        prefs = profile / "Default" / "Preferences"
        try:
            data = json.loads(prefs.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
        if isinstance(data, dict):
            data.setdefault("profile", {}).update(exit_type="Normal", exited_cleanly=True)
            data.setdefault("session", {})["restore_on_startup"] = 5  # abrir solo lo pedido
            try:
                prefs.write_text(json.dumps(data), encoding="utf-8")
            except OSError:
                log.warning("Bienvenida: no se pudo actualizar %s", prefs)
        shutil.rmtree(profile / "Default" / "Sessions", ignore_errors=True)

    def open_music(self) -> None:
        args = [str(self.browser), "--new-window", "--no-first-run", "--no-default-browser-check",
                "--autoplay-policy=no-user-gesture-required"]  # fmt: skip
        if self.profile:
            Path(self.profile).mkdir(parents=True, exist_ok=True)
            self.clean_profile(Path(self.profile))
            args.append(f"--user-data-dir={self.profile}")
        port = self.free_port() if self.music_volume is not None else None
        if port:
            args.append(f"--remote-debugging-port={port}")  # solo escucha en 127.0.0.1
        args.append(self.url)
        quiet = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if sys.platform == "win32":
            # Fuera del "job" de Vigía: la música sigue sonando aunque Vigía se
            # detenga o se reinicie. (DETACHED_PROCESS no: con él la página de
            # YouTube quedaba en blanco.)
            flags = subprocess.CREATE_NEW_PROCESS_GROUP
            try:
                self._music = subprocess.Popen(args, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **quiet)
            except OSError:  # el entorno no permite salir de su "job": sin esa opción
                self._music = subprocess.Popen(args, creationflags=flags, **quiet)
        else:
            self._music = subprocess.Popen(args, start_new_session=True, **quiet)
        log.info("Bienvenida: música abierta en %s", Path(str(self.browser)).stem)
        if port:
            threading.Thread(target=self.hold_volume, args=(port, self.music_volume), daemon=True).start()

    @staticmethod
    def free_port() -> int | None:
        import socket

        try:
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                return int(sock.getsockname()[1])
        except OSError:
            return None

    # Fija el volumen del reproductor de YouTube (y de cualquier video de la
    # página) durante los primeros segundos: el reproductor arranca con su
    # volumen guardado y hay que corregirlo apenas aparece.
    VOLUME_JS = """(() => {
      if (window.__vigiaVolumen) return true;  // ya instalado en esta página
      window.__vigiaVolumen = true;
      const V = %d, until = Date.now() + 15000;
      const apply = () => {
        const p = document.getElementById('movie_player');
        if (p && p.setVolume) { if (p.getVolume() !== V) p.setVolume(V); }
        else document.querySelectorAll('video').forEach(v => { v.volume = V / 100; });
      };
      apply();
      document.addEventListener('play', apply, true);
      const timer = setInterval(() => { apply(); if (Date.now() > until) clearInterval(timer); }, 150);
      return true;
    })()"""

    @classmethod
    def hold_volume(cls, port: int, volume: int, seconds: float = 20.0) -> None:
        """Se conecta al navegador recién abierto (protocolo de depuración local)
        y fija el volumen de la música, en la página actual y en las siguientes."""
        try:
            from websockets.sync.client import connect
        except ImportError:
            log.warning("Bienvenida: falta el paquete 'websockets'; la música sonará con su volumen propio")
            return
        import urllib.request

        script = cls.VOLUME_JS % volume
        deadline = time.monotonic() + seconds
        ws_url = None
        while ws_url is None and time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=1) as resp:
                    pages = json.load(resp)
                ws_url = next((p["webSocketDebuggerUrl"] for p in pages if p.get("type") == "page"), None)
            except (OSError, ValueError, KeyError):
                pass
            if ws_url is None:
                time.sleep(0.1)
        if ws_url is None:
            log.warning("Bienvenida: no se pudo fijar el volumen de la música (el navegador no respondió)")
            return
        try:
            with connect(ws_url, max_size=None, open_timeout=3) as ws:
                ids = iter(range(1, 10_000))
                ws.send(json.dumps({"id": next(ids), "method": "Page.addScriptToEvaluateOnNewDocument", "params": {"source": script}}))
                while time.monotonic() < deadline:  # por si la página cargó antes del script
                    ws.send(json.dumps({"id": next(ids), "method": "Runtime.evaluate", "params": {"expression": script}}))
                    end = time.monotonic() + 1.0
                    while time.monotonic() < end:
                        try:
                            ws.recv(timeout=max(0.05, end - time.monotonic()))
                        except TimeoutError:
                            break
            log.info("Bienvenida: volumen de la música en %d", volume)
        except Exception as exc:  # noqa: BLE001 - la música sigue sonando igual
            log.warning("Bienvenida: no se pudo fijar el volumen de la música (%s)", exc)


NOTIFIER_TYPES: dict[str, type[Notifier]] = {
    cls.name: cls for cls in (SoundNotifier, WebhookNotifier, TelegramNotifier, EmailNotifier, WelcomeNotifier)
}


def build_notifiers(cfg: NotificationsConfig) -> list[Notifier]:
    return [NOTIFIER_TYPES[name](opts) for name, opts in cfg.channels.items() if opts.get("activo")]


def send_all(notifiers: list[Notifier], alert: Alert, snapshot: Path | None) -> dict[str, str]:
    """Envío sincrónico por todos los canales (para probar la configuración)."""
    results: dict[str, str] = {}
    for notifier in notifiers:
        try:
            notifier.send(alert, snapshot)
            results[notifier.name] = "ok"
        except Exception as exc:  # noqa: BLE001
            results[notifier.name] = f"error: {exc}"
    return results


class NotifierHub:
    """Envía las alertas por todos los canales, cada uno en su propio hilo para
    que un canal lento (correo, red caída) no retrase a los demás."""

    def __init__(self, notifiers: list[Notifier]) -> None:
        self.notifiers = notifiers
        self._workers: list[tuple[Notifier, queue.Queue, threading.Thread]] = []
        for notifier in notifiers:
            q: queue.Queue = queue.Queue(maxsize=100)
            th = threading.Thread(target=self._run, args=(notifier, q), name=f"notif-{notifier.name}", daemon=True)
            th.start()
            self._workers.append((notifier, q, th))

    def dispatch(self, alert: Alert, snapshot: Path | None) -> None:
        for notifier, q, _ in self._workers:
            if not notifier.accepts(alert):
                continue
            try:
                q.put_nowait((alert, snapshot))
            except queue.Full:
                log.warning("Cola de %s llena: se descarta la notificación de la alerta %s", notifier.name, alert.id)

    def close(self) -> None:
        for _, q, _ in self._workers:
            try:
                q.put_nowait(None)
            except queue.Full:
                pass
        for _, _, th in self._workers:
            th.join(timeout=5)

    @staticmethod
    def _run(notifier: Notifier, q: queue.Queue) -> None:
        while True:
            item = q.get()
            if item is None:
                return
            alert, snapshot = item
            try:
                notifier.send(alert, snapshot)
            except Exception as exc:  # noqa: BLE001
                log.error("No se pudo notificar la alerta %s por %s: %s", alert.id, notifier.name, exc)

"""Órdenes de AlexAi y conexión con Home Assistant."""

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class AssistantError(Exception):
    """Error que se puede mostrar en la interfaz."""


TV_ACTIONS = {
    "turn_on": ("turn_on", {}, "Envié la orden de encender la tele."),
    "turn_off": ("turn_off", {}, "Envié la orden de apagar la tele."),
    "volume_up": ("volume_up", {}, "Envié la orden de subir el volumen."),
    "volume_down": ("volume_down", {}, "Envié la orden de bajar el volumen."),
    "mute": ("volume_mute", {"is_volume_muted": True}, "Envié la orden de silenciar la tele."),
    "unmute": ("volume_mute", {"is_volume_muted": False}, "Envié la orden de activar el sonido."),
}

TIMER_NUMBERS = {
    "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4,
    "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9,
    "diez": 10, "quince": 15, "veinte": 20, "veinticinco": 25,
    "treinta": 30, "cuarenta": 40, "cuarenta y cinco": 45, "cincuenta": 50,
    "sesenta": 60,
}

TV = r"(?:la |el |mi )?(?:televisor|television|tele|tv|jvc)"
COMMAND_PATTERNS = {
    "turn_on": rf"(?:enciende|prende|encender|prender) {TV}",
    "turn_off": rf"(?:apaga|apagar) {TV}",
    "volume_up": rf"(?:sube|subir|aumenta|aumentar) (?:el )?volumen(?: (?:de )?{TV})?",
    "volume_down": rf"(?:baja|bajar|reduce|reducir) (?:el )?volumen(?: (?:de )?{TV})?",
    "mute": rf"(?:silencia|silenciar) {TV}",
    "unmute": rf"(?:activa|activar) (?:el )?sonido(?: (?:de )?{TV})?",
    "time": r"(?:(?:dime |dime tu |me dices |me puedes decir |puedes decirme )?que hora es|dime la hora|la hora)",
    "cancel_timer": r"(?:cancela|cancelar) (?:el )?(?:temporizador|apagado)(?: de la tele)?",
    "help": r"(?:ayuda|que puedes hacer|comandos)",
}


@dataclass(frozen=True)
class Command:
    action: str
    minutes: int = 0


def understand(utterance: str) -> Command | None:
    normalized = unicodedata.normalize("NFKD", utterance.lower())
    plain = "".join(char for char in normalized if not unicodedata.combining(char))
    plain = " ".join(re.findall(r"[a-z0-9]+", plain))
    plain = re.sub(r"^(?:hola )?(?:alex ?ai|princess)\s+", "", plain)
    plain = re.sub(r" por favor$", "", plain)

    timer = re.fullmatch(rf"(?:apaga|apagar) {TV} en (.+) (minutos?|horas?)", plain)
    if timer:
        amount, unit = timer.groups()
        minutes = int(amount) if re.fullmatch(r"[0-9]{1,3}", amount) else TIMER_NUMBERS.get(amount, 0)
        if unit.startswith("hora"):
            minutes *= 60
        if not 1 <= minutes <= 180:
            raise AssistantError("Usa entre 1 y 180 minutos. Por ejemplo, apaga la tele en 30 minutos.")
        return Command("schedule_off", minutes)

    for action, pattern in COMMAND_PATTERNS.items():
        if re.fullmatch(pattern, plain):
            return Command(action)
    return None


def time_reply(now: datetime | None = None) -> str:
    now = now or datetime.now()
    return f"Son las {now:%H:%M}." if now.hour != 1 else f"Es la {now:%H:%M}."


def validate_connection(base_url: str, entity: str) -> str:
    try:
        url = urlsplit(base_url)
        valid = (
            url.scheme in ("http", "https") and url.hostname
            and not (url.username or url.password or url.query or url.fragment)
            and url.path in ("", "/")
        )
        _ = url.port
    except ValueError:
        valid = False
    if not valid:
        raise AssistantError("Escribe la dirección de Home Assistant, como http://192.168.1.10:8123.")
    if entity and not re.fullmatch(r"media_player\.[a-z0-9_]+", entity):
        raise AssistantError("Escribe el identificador del televisor, como media_player.tele_sala.")
    return base_url.rstrip("/")


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HomeAssistant:
    def __init__(self, base_url: str, token: str, entity: str, scripts: dict[str, str] | None = None):
        if not base_url or not token:
            raise AssistantError("Abre Configurar televisor e introduce la dirección y el token de Home Assistant.")
        self.base_url = validate_connection(base_url, entity)
        self.token = token
        self.entity = entity
        self.scripts = scripts or {}
        self.opener = build_opener(NoRedirects())

    def _request(self, path: str, payload: dict | None = None) -> None:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(
            self.base_url + path,
            data=body,
            headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"},
        )
        try:
            with self.opener.open(request, timeout=6) as response:
                response.read()
        except HTTPError as error:
            if error.code in (401, 403):
                raise AssistantError("Home Assistant rechazó el token o el usuario no tiene permiso.") from None
            if error.code == 404:
                raise AssistantError("Home Assistant no encontró el televisor o la acción solicitada.") from None
            if 300 <= error.code < 400:
                raise AssistantError("Usa la dirección final de Home Assistant, con su protocolo y puerto.") from None
            raise AssistantError(f"Home Assistant rechazó la acción (HTTP {error.code}).") from None
        except (URLError, TimeoutError, OSError):
            raise AssistantError("No se pudo conectar a Home Assistant. Revisa la dirección y la red.") from None

    def check(self) -> None:
        self._request("/api/states/" + self.entity if self.entity else "/api/")

    def perform(self, action: str) -> str:
        service, parameters, message = TV_ACTIONS[action]
        script = self.scripts.get(action)
        if script:
            if not isinstance(script, str) or not re.fullmatch(r"script\.[a-z0-9_]+", script):
                raise AssistantError("El identificador del script debe empezar con script.")
            self._request("/api/services/script/turn_on", {"entity_id": script})
        elif self.entity:
            self._request("/api/services/media_player/" + service, {"entity_id": self.entity, **parameters})
        else:
            raise AssistantError("Configura un televisor o asigna esta orden a un script de Home Assistant.")
        return message

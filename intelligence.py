"""Conversación y voz opcionales con la API de OpenAI."""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from assistant import AssistantError, NoRedirects


class OrbitX:
    def __init__(self, key: str):
        self.key = key
        self.opener = build_opener(NoRedirects())

    def answer(self, text: str) -> str:
        request = Request(
            "https://api.orbitxspace.com/ai",
            data=json.dumps({
                "prompt": text,
                "system": (
                    "Eres AlexAi, un asistente de voz. Responde en español claro y breve, "
                    "sin formato Markdown. Las órdenes para controlar la TV se procesan localmente. "
                    "Nunca afirmes haber ejecutado acciones en un dispositivo."
                ),
            }).encode("utf-8"),
            headers={"apikey": self.key, "Content-Type": "application/json", "Accept": "application/json"},
        )
        try:
            with self.opener.open(request, timeout=20) as response:
                payload = json.load(response)
        except HTTPError as error:
            if error.code == 404:
                raise AssistantError("El chat de OrbitX no está disponible (HTTP 404).") from None
            if error.code in (401, 403):
                raise AssistantError("OrbitX rechazó la clave. Revísala en Ajustes.") from None
            if error.code in (402, 429):
                raise AssistantError("OrbitX alcanzó un límite. Revisa tus solis y vuelve a intentar.") from None
            raise AssistantError(f"OrbitX devolvió un error (HTTP {error.code}).") from None
        except (URLError, TimeoutError, OSError):
            raise AssistantError("No pude conectar con OrbitX. Revisa Internet.") from None
        except ValueError:
            raise AssistantError("OrbitX devolvió una respuesta que no pude leer.") from None

        if not isinstance(payload, dict) or payload.get("status") is not True:
            raise AssistantError("OrbitX rechazó la consulta. Revisa la clave y el saldo de solis.")
        result = payload.get("result")
        if isinstance(result, dict):
            result = result.get("result")
        if not isinstance(result, str) or not result.strip():
            raise AssistantError("OrbitX devolvió una respuesta vacía.")
        return result.strip()


class Intelligence:
    def __init__(self, key: str):
        self.key = key
        self.history: list[dict[str, str]] = []
        self.opener = build_opener(NoRedirects())

    def _request(self, path: str, payload: dict) -> bytes:
        if not self.key:
            raise AssistantError("Abre Configurar IA y añade tu clave de OpenAI.")
        request = Request(
            f"https://api.openai.com/v1/{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        try:
            with self.opener.open(request, timeout=15) as response:
                return response.read()
        except HTTPError as error:
            if error.code in (401, 403):
                raise AssistantError("OpenAI rechazó la clave. Revísala en Configurar IA.") from None
            if error.code == 429:
                raise AssistantError("OpenAI alcanzó un límite. Revisa el saldo o vuelve a intentar en un momento.") from None
            raise AssistantError(f"OpenAI no pudo completar la solicitud (HTTP {error.code}).") from None
        except (URLError, TimeoutError, OSError):
            raise AssistantError("No pude conectar con OpenAI. Revisa Internet.") from None

    def answer(self, text: str) -> str:
        turn = {"role": "user", "content": text}
        response = json.loads(self._request("responses", {
            "model": "gpt-4.1-mini",
            "store": False,
            "instructions": (
                "Eres AlexAi, un asistente de voz. Responde en español claro, en una o dos frases. "
                "Responde sin formato Markdown. Nunca afirmes haber controlado dispositivos. "
                "Si te piden operar uno, indica que las órdenes de televisión las maneja AlexAi por separado."
            ),
            "input": [*self.history, turn],
            "max_output_tokens": 250,
        }))
        parts = []
        for item in response.get("output", []):
            if item.get("type") != "message" or item.get("role") != "assistant":
                continue
            for part in item.get("content", []):
                if part.get("type") == "output_text":
                    parts.append(part.get("text", ""))
                elif part.get("type") == "refusal":
                    parts.append(part.get("refusal", ""))
        reply = " ".join(parts).strip()
        if not reply:
            raise AssistantError("La IA no devolvió una respuesta. Prueba con otra pregunta.")
        self.history = [*self.history, turn, {"role": "assistant", "content": reply}][-12:]
        return reply

    def speech(self, text: str) -> bytes:
        return self._request("audio/speech", {
            "model": "gpt-4o-mini-tts",
            "voice": "marin",
            "input": text,
            "instructions": "Habla en español latinoamericano, con una voz cálida, natural y un ritmo tranquilo.",
            "response_format": "wav",
        })

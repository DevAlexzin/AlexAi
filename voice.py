"""Reconocimiento local de voz en español y respuesta de voz de Windows."""

import json
import queue
import re
import time
from array import array
from math import sqrt
from pathlib import Path
from threading import Event

from assistant import AssistantError


MODEL_NAME = "vosk-model-small-es-0.42"
MODEL_DIRECTORY = Path(__file__).resolve().parent / "modelos" / MODEL_NAME


def wake_command(text: str) -> str | None:
    """Devuelve la orden después de la frase de activación, si está presente."""
    match = re.match(r"hola[,\s]+[aá]le(?:x|ks)\b[\s,.!?:]*", text.strip(), re.IGNORECASE)
    if match:
        return match.string[match.end():]
    return None


class Voice:
    def __init__(self):
        self.model = None
        self.speaker = None

    def wait_for_command(self, stop: Event, on_wake, on_level, *, direct: bool = False) -> str | None:
        if not (MODEL_DIRECTORY / "am" / "final.mdl").is_file():
            raise AssistantError("Ejecuta Instalar.cmd para descargar el modelo de voz en español.")
        try:
            import sounddevice
            import vosk
        except ImportError:
            raise AssistantError("Ejecuta Instalar.cmd para instalar el reconocimiento de voz.") from None

        if self.model is None:
            vosk.SetLogLevel(-1)
            self.model = vosk.Model(str(MODEL_DIRECTORY))
        if stop.is_set():
            return None

        audio: queue.Queue[bytes] = queue.Queue(maxsize=24)

        def capture(indata, _frames, _timing, _status):
            try:
                audio.put_nowait(bytes(indata))
            except queue.Full:
                pass

        try:
            sample_rate = int(sounddevice.query_devices(kind="input")["default_samplerate"])
            recognizer = vosk.KaldiRecognizer(self.model, sample_rate)
            deadline = None
            with sounddevice.RawInputStream(
                samplerate=sample_rate, channels=1, dtype="int16",
                blocksize=2048, callback=capture,
            ):
                while not stop.is_set():
                    if deadline is not None and time.monotonic() >= deadline:
                        return json.loads(recognizer.FinalResult()).get("text", "").strip()
                    try:
                        chunk = audio.get(timeout=.1)
                    except queue.Empty:
                        on_level(0.0)
                        continue
                    samples = array("h", chunk)[::4]
                    if samples:
                        rms = sqrt(sum(sample * sample for sample in samples) / len(samples))
                        on_level(min(1.0, rms / 3600))
                    if not recognizer.AcceptWaveform(chunk):
                        continue
                    text = json.loads(recognizer.Result()).get("text", "").strip()
                    if deadline is not None:
                        if text:
                            return text
                        continue
                    command = wake_command(text)
                    if command is not None:
                        on_wake()
                        if command:
                            return command
                        deadline = time.monotonic() + 7
                    elif direct and text:
                        return text
            return None
        except (sounddevice.PortAudioError, OSError, ValueError):
            raise AssistantError("No pude abrir el micrófono. Revisa el micrófono y sus permisos en Windows.") from None

    def speak(self, text: str) -> None:
        import pyttsx3

        if self.speaker is None:
            self.speaker = pyttsx3.init()
            for voice in self.speaker.getProperty("voices"):
                description = f"{voice.id} {voice.name} {voice.languages}".lower()
                if any(marker in description for marker in ("es-es", "es-mx", "spanish", "español", "es_")):
                    self.speaker.setProperty("voice", voice.id)
                    break
        self.speaker.say(text)
        self.speaker.runAndWait()

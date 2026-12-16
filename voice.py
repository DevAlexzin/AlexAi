"""Reconocimiento local de voz en español y respuesta de voz de Windows."""

import json
import queue
import time
from pathlib import Path

from assistant import AssistantError


MODEL_NAME = "vosk-model-small-es-0.42"
MODEL_DIRECTORY = Path(__file__).resolve().parent / "modelos" / MODEL_NAME


class Voice:
    def __init__(self):
        self.model = None
        self.speaker = None

    def listen(self) -> str:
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

        audio: queue.Queue[bytes] = queue.Queue(maxsize=32)

        def capture(indata, _frames, _timing, _status):
            try:
                audio.put_nowait(bytes(indata))
            except queue.Full:
                pass

        try:
            sample_rate = int(sounddevice.query_devices(kind="input")["default_samplerate"])
            recognizer = vosk.KaldiRecognizer(self.model, sample_rate)
            with sounddevice.RawInputStream(
                samplerate=sample_rate, channels=1, dtype="int16",
                blocksize=4000, callback=capture,
            ):
                deadline = time.monotonic() + 7
                while (remaining := deadline - time.monotonic()) > 0:
                    try:
                        chunk = audio.get(timeout=remaining)
                    except queue.Empty:
                        break
                    if recognizer.AcceptWaveform(chunk):
                        text = json.loads(recognizer.Result()).get("text", "").strip()
                        if text:
                            return text
                return json.loads(recognizer.FinalResult()).get("text", "").strip()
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

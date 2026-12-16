"""Descarga y prepara el modelo de Vosk en español."""

from hashlib import file_digest
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

from voice import MODEL_DIRECTORY, MODEL_NAME


MODEL_URL = f"https://alphacephei.com/vosk/models/{MODEL_NAME}.zip"
MODEL_SHA256 = "09b239888f633ef2f0b4e09736e3d9936acfd810bc65d53fad45261762c6511f"


def install_model() -> None:
    if (MODEL_DIRECTORY / "am" / "final.mdl").is_file():
        print("Modelo de voz en español listo.")
        return

    MODEL_DIRECTORY.parent.mkdir(parents=True, exist_ok=True)
    print("Descargando el modelo de voz en español (38 MB)…", flush=True)
    with TemporaryDirectory(prefix="alexai-", dir=MODEL_DIRECTORY.parent) as temporary:
        staging = Path(temporary)
        archive = staging / "model.zip"
        with urlopen(MODEL_URL, timeout=30) as response, archive.open("wb") as destination:
            copyfileobj(response, destination)
        with archive.open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != MODEL_SHA256:
                raise RuntimeError("La descarga del modelo está incompleta. Ejecuta Instalar.cmd de nuevo.")
        with ZipFile(archive) as model:
            model.extractall(staging)
        (staging / MODEL_NAME).rename(MODEL_DIRECTORY)
    print("Modelo de voz en español listo.")


if __name__ == "__main__":
    install_model()

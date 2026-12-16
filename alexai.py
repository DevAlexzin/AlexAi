"""Ventana de AlexAi para Windows."""

import json
import os
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tkinter import messagebox, ttk

from assistant import AssistantError, HomeAssistant, time_reply, understand, validate_connection
from voice import Voice


CONFIG_FILE = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".config") / "AlexAi" / "config.json"
CREDENTIAL_SERVICE = "AlexAi Home Assistant"
HELP = "Prueba «¿Qué hora es?», «enciende la tele» o «baja el volumen»."
BACKGROUND = "#101827"
SURFACE = "#1a273a"
TEXT = "#f1f5ff"
MUTED = "#b6c6df"
ACCENT = "#9be3d3"


class AlexAi:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.voice = Voice()
        self.busy = False
        self.timer_id = None
        self.settings = {}
        self.token = os.environ.get("ALEXAI_HA_TOKEN", "").strip()
        self.config_warning = ""

        root.title("AlexAi · Asistente de voz")
        root.geometry("560x405")
        root.minsize(425, 390)
        root.configure(background=BACKGROUND)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.setup_styles()
        self.read_settings()

        container = ttk.Frame(root, padding=(24, 22))
        container.pack(fill="both", expand=True)
        header = ttk.Frame(container)
        header.pack(fill="x")
        ttk.Label(header, text="AlexAi", style="Title.TLabel").pack(side="left")
        ttk.Button(header, text="Configurar televisor", command=self.configure_tv).pack(side="right")

        card = ttk.Frame(container, padding=16, style="Card.TFrame")
        card.pack(fill="x", pady=(18, 12))
        self.status = tk.StringVar(value=self.config_warning or HELP)
        response = ttk.Label(card, textvariable=self.status, style="Card.TLabel", wraplength=465)
        response.pack(fill="x")
        card.bind("<Configure>", lambda event: response.configure(wraplength=max(100, event.width - 32)))
        self.heard = tk.StringVar()
        ttk.Label(card, textvariable=self.heard, style="Muted.Card.TLabel", wraplength=400).pack(
            anchor="w", pady=(8, 0),
        )

        self.listen_button = ttk.Button(container, text="Hablar", style="Accent.TButton", command=self.listen)
        self.listen_button.pack(fill="x", ipady=5)
        text_row = ttk.Frame(container)
        text_row.pack(fill="x", pady=(10, 0))
        self.command_entry = ttk.Entry(text_row)
        self.command_entry.pack(side="left", expand=True, fill="x", ipady=4)
        self.command_entry.bind("<Return>", lambda _event: self.submit())
        self.send_button = ttk.Button(text_row, text="Enviar orden", command=self.submit)
        self.send_button.pack(side="right", padx=(8, 0))

        self.speak_enabled = tk.BooleanVar(value=True)
        ttk.Checkbutton(container, text="Responder en voz alta", variable=self.speak_enabled).pack(
            anchor="w", pady=(11, 0),
        )
        self.timer_status = tk.StringVar()
        ttk.Label(container, textvariable=self.timer_status, style="Muted.TLabel").pack(anchor="w", pady=(9, 0))

    def setup_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background=BACKGROUND)
        style.configure("Card.TFrame", background=SURFACE)
        style.configure("TLabel", background=BACKGROUND, foreground=TEXT, font=("Segoe UI", 11))
        style.configure("Card.TLabel", background=SURFACE, foreground=TEXT, font=("Segoe UI", 12))
        style.configure("Muted.Card.TLabel", background=SURFACE, foreground=MUTED, font=("Segoe UI", 10))
        style.configure("Muted.TLabel", foreground=MUTED, font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 25, "bold"))
        style.configure("TButton", background=SURFACE, foreground=TEXT, padding=(10, 7), borderwidth=0)
        style.map("TButton", background=[("active", "#2c405a")], foreground=[("disabled", MUTED)])
        style.configure("Accent.TButton", background=ACCENT, foreground=BACKGROUND, font=("Segoe UI", 12, "bold"))
        style.map("Accent.TButton", background=[("active", "#c5f4e9"), ("disabled", SURFACE)])
        style.configure("TEntry", fieldbackground=SURFACE, foreground=TEXT, insertcolor=TEXT, padding=6)
        style.configure("TCheckbutton", background=BACKGROUND, foreground=MUTED)
        style.map("TCheckbutton", background=[("active", BACKGROUND)], foreground=[("active", TEXT)])

    def read_settings(self):
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self.settings = data
        except FileNotFoundError:
            return
        except (ValueError, OSError):
            self.config_warning = "La configuración local no se pudo leer. Puedes volver a guardarla."
            return
        if not self.token and self.settings.get("url"):
            try:
                import keyring

                self.token = keyring.get_password(CREDENTIAL_SERVICE, self.settings["url"]) or ""
            except Exception:
                self.config_warning = "Abre Configurar televisor para volver a ingresar el token."

    def configure_tv(self):
        dialog = tk.Toplevel(self.root, background=BACKGROUND)
        dialog.title("Configurar televisor")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        form = ttk.Frame(dialog, padding=20)
        form.pack(fill="both", expand=True)

        def field(label, value, secret=False):
            ttk.Label(form, text=label).pack(anchor="w", pady=(8, 2))
            entry = ttk.Entry(form, width=42, show="*" if secret else "")
            entry.insert(0, value)
            entry.pack(fill="x")
            return entry

        url = field("Dirección de Home Assistant", self.settings.get("url", ""))
        entity = field("ID del televisor · media_player.tele_sala", self.settings.get("entity", ""))
        token = field("Token de Home Assistant", self.token, secret=True)
        remember = tk.BooleanVar(value=True)
        ttk.Checkbutton(form, text="Guardar el token en Windows", variable=remember).pack(anchor="w", pady=(9, 0))
        result = tk.StringVar()
        ttk.Label(form, textvariable=result, wraplength=345, style="Muted.TLabel").pack(anchor="w", pady=(8, 0))
        buttons = ttk.Frame(form)
        buttons.pack(fill="x", pady=(8, 0))

        def save_settings():
            secret = token.get().strip()
            try:
                client = HomeAssistant(url.get().strip(), secret, entity.get().strip(), self.settings.get("scripts"))
            except AssistantError as error:
                result.set(str(error))
                return

            def on_connected(_):
                if not dialog.winfo_exists():
                    return
                settings = {**self.settings, "url": client.base_url, "entity": client.entity}
                try:
                    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
                    temporary = CONFIG_FILE.with_suffix(".tmp")
                    temporary.write_text(json.dumps(settings, indent=2), encoding="utf-8")
                    temporary.replace(CONFIG_FILE)
                except OSError:
                    result.set("No pude guardar la configuración local.")
                    return

                self.settings = settings
                self.token = secret
                self.cancel_timer()
                try:
                    import keyring

                    if remember.get():
                        keyring.set_password(CREDENTIAL_SERVICE, client.base_url, secret)
                    elif keyring.get_password(CREDENTIAL_SERVICE, client.base_url) is not None:
                        keyring.delete_password(CREDENTIAL_SERVICE, client.base_url)
                except Exception:
                    self.status.set("Conectado. Revisa el acceso al almacén de credenciales de Windows para la próxima sesión.")
                else:
                    self.status.set("Home Assistant conectado. Prueba «sube el volumen».")
                dialog.destroy()

            def finished():
                if dialog.winfo_exists():
                    save.configure(state="normal")

            if self.busy:
                result.set("Espera a que termine la orden actual.")
                return
            result.set("Comprobando la conexión…")
            save.configure(state="disabled")
            self.run_task(client.check, on_connected, result.set, finished)

        save = ttk.Button(buttons, text="Probar y guardar", command=save_settings, style="Accent.TButton")
        save.pack(side="left")
        ttk.Button(buttons, text="Cerrar", command=dialog.destroy).pack(side="right")
        url.focus_set()
        dialog.grab_set()

    def run_task(self, task, on_success, on_error=None, on_finished=None):
        self.busy = True
        self.listen_button.configure(state="disabled")
        self.send_button.configure(state="disabled")
        future = self.worker.submit(task)

        def poll():
            if not future.done():
                self.root.after(60, poll)
                return
            self.busy = False
            self.listen_button.configure(state="normal")
            self.send_button.configure(state="normal")
            if on_finished:
                on_finished()
            try:
                value = future.result()
            except AssistantError as error:
                (on_error or self.respond)(str(error))
            except Exception:
                (on_error or self.respond)("La operación falló. Revisa la instalación y vuelve a intentarlo.")
            else:
                on_success(value)

        self.root.after(60, poll)

    def listen(self):
        if not self.busy:
            self.heard.set("")
            self.status.set("Escuchando… di tu orden.")
            self.run_task(self.voice.listen, self.handle)

    def submit(self):
        if not self.busy:
            text = self.command_entry.get().strip()
            if text:
                self.command_entry.delete(0, "end")
                self.handle(text)

    def respond(self, text):
        self.status.set(text)
        if self.speak_enabled.get():
            self.worker.submit(self.speak, text)

    def speak(self, text):
        try:
            self.voice.speak(text)
        except Exception:
            # La respuesta sigue disponible por escrito si falta una voz del sistema.
            pass

    def cancel_timer(self):
        previous = self.timer_id
        if previous is not None:
            self.root.after_cancel(previous)
            self.timer_id = None
            self.timer_status.set("")
        return previous is not None

    def handle(self, text):
        if not text:
            self.respond("No escuché una orden. Pulsa Hablar e inténtalo otra vez.")
            return
        self.heard.set(f"Orden: {text}")
        try:
            command = understand(text)
            if command is None:
                self.respond(HELP)
            elif command.action == "time":
                self.respond(time_reply())
            elif command.action == "help":
                self.respond("Puedes consultar la hora, encender o apagar la tele, subir, bajar o silenciar el volumen y programar su apagado.")
            elif command.action == "cancel_timer":
                self.respond("Apagado programado cancelado." if self.cancel_timer() else "No hay un apagado programado.")
            else:
                client = HomeAssistant(
                    self.settings.get("url", ""), self.token,
                    self.settings.get("entity", ""), self.settings.get("scripts"),
                )
                if command.action == "schedule_off":
                    self.cancel_timer()
                    self.timer_id = self.root.after(command.minutes * 60_000, self.turn_off_on_timer, client)
                    self.timer_status.set(f"Apagado programado en {command.minutes} min")
                    self.respond(f"Programé el apagado para dentro de {command.minutes} minutos.")
                else:
                    self.status.set("Enviando orden…")
                    self.run_task(lambda: client.perform(command.action), self.respond)
        except AssistantError as error:
            self.respond(str(error))

    def turn_off_on_timer(self, client):
        self.timer_status.set("Apagado programado pendiente…")
        if self.busy:
            self.timer_id = self.root.after(500, self.turn_off_on_timer, client)
            return
        self.timer_id = None
        self.timer_status.set("")
        self.run_task(lambda: client.perform("turn_off"), self.respond)

    def close(self):
        self.cancel_timer()
        self.worker.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


if __name__ == "__main__":
    app = tk.Tk()
    AlexAi(app)
    app.mainloop()

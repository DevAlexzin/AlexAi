"""Ventana de AlexAi para Windows."""

import json
import os
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from tkinter import font, ttk

from assistant import AssistantError, HomeAssistant, time_reply, understand
from intelligence import Intelligence, OrbitX
from orb import Orb
from voice import Voice


CONFIG_FILE = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".config") / "AlexAi" / "config.json"
CREDENTIAL_SERVICE = "AlexAi Home Assistant"
AI_CREDENTIAL_ACCOUNT = "api-key"
AI_CREDENTIALS = {
    "OrbitX": ("AlexAi OrbitX", "ORBITX_API_KEY", OrbitX),
    "OpenAI": ("AlexAi OpenAI", "OPENAI_API_KEY", Intelligence),
}
BACKGROUND = "#070e1d"
SURFACE = "#101d32"
TEXT = "#eef5ff"
MUTED = "#9eafd0"
ACCENT = "#9cd9ff"
VOICE_STATES = {
    "standby": ("Di «Hola, Alex»", "Escucha en segundo plano"),
    "listening": ("Te escucho", "Haz una pregunta o da una orden"),
    "thinking": ("Procesando…", ""),
    "speaking": ("Respondiendo", ""),
    "paused": ("Micrófono en pausa", "Puedes escribir abajo"),
}


class AlexAi:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.voice = Voice()
        self.busy = False
        self.closing = False
        self.microphone_enabled = True
        self.wake_future = None
        self.wake_stop = None
        self.dialog = None
        self.direct_listening = False
        self.voice_state = "standby"
        self.mic_level = 0.0
        self.timer_id = None
        self.settings = {}
        self.token = os.environ.get("ALEXAI_HA_TOKEN", "").strip()
        self.config_warning = ""
        self.ai_clients = {}
        self.saved_ai_keys = set()
        self.environment_ai_keys = set()
        self.load_ai_clients()

        root.title("AlexAi · Asistente de voz")
        root.geometry("520x620")
        root.minsize(420, 555)
        root.configure(background=BACKGROUND)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.font_family = "Segoe UI" if os.name == "nt" else font.nametofont("TkDefaultFont").actual("family")
        self.setup_styles()
        self.read_settings()

        container = ttk.Frame(root, padding=(24, 18))
        container.pack(fill="both", expand=True)
        header = ttk.Frame(container)
        header.pack(fill="x")
        ttk.Label(header, text="AlexAi", style="Title.TLabel").pack(side="left")
        self.speak_enabled = tk.BooleanVar(value=True)
        settings_button = ttk.Menubutton(header, text="Ajustes", cursor="hand2")
        settings_button.pack(side="right")
        settings_menu = tk.Menu(settings_button, tearoff=False, background=SURFACE, foreground=TEXT,
                                activebackground="#254268", activeforeground=TEXT)
        settings_menu.add_command(label="Conversación y voz", command=self.configure_ai)
        settings_menu.add_command(label="Configurar televisor", command=self.configure_tv)
        settings_menu.add_separator()
        settings_menu.add_checkbutton(label="Responder en voz alta", variable=self.speak_enabled)
        settings_button.configure(menu=settings_menu)

        voice_panel = ttk.Frame(container)
        voice_panel.pack(fill="x", pady=(0, 18))
        self.orb = Orb(voice_panel, BACKGROUND)
        self.orb.pack(fill="x")
        self.voice_title = tk.StringVar()
        self.voice_detail = tk.StringVar()
        ttk.Label(voice_panel, textvariable=self.voice_title, style="Voice.TLabel").pack()
        ttk.Label(voice_panel, textvariable=self.voice_detail, style="Muted.TLabel").pack(pady=(4, 0))

        footer = ttk.Frame(container)
        footer.pack(side="bottom", fill="x")
        self.microphone_button = ttk.Button(
            footer, text="Pausar micrófono", style="Utility.TButton", command=self.toggle_microphone,
        )
        self.microphone_button.pack(side="left")
        self.voice_source = tk.StringVar()
        ttk.Label(footer, textvariable=self.voice_source, style="Muted.TLabel").pack(side="right")

        text_row = ttk.Frame(container)
        text_row.pack(side="bottom", fill="x", pady=(12, 8))
        ttk.Label(text_row, text="Escribir", style="Muted.TLabel").pack(side="left", padx=(0, 8))
        self.command_entry = ttk.Entry(text_row)
        self.command_entry.pack(side="left", expand=True, fill="x")
        self.command_entry.bind("<Return>", lambda _event: self.submit())
        self.send_button = ttk.Button(text_row, text="Enviar", style="Accent.TButton", command=self.submit)
        self.send_button.pack(side="right", padx=(8, 0))

        card = ttk.Frame(container, padding=(13, 8), style="Card.TFrame")
        card.pack(fill="both", expand=True)
        self.heard = tk.StringVar()
        heard_label = ttk.Label(card, textvariable=self.heard, style="Muted.Card.TLabel", wraplength=400)
        heard_label.pack(anchor="w", pady=(0, 4))
        self.status = tk.StringVar()
        self.response = tk.Text(
            card, height=2, wrap="word", background=SURFACE, foreground=TEXT,
            selectbackground="#38516d", font=(self.font_family, 12),
            relief="flat", borderwidth=0, highlightthickness=0,
        )
        self.timer_status = tk.StringVar()
        timer_label = ttk.Label(card, textvariable=self.timer_status, style="Muted.Card.TLabel")
        timer_label.pack(side="bottom", anchor="w")
        scroll = ttk.Scrollbar(
            card, orient="vertical", command=self.response.yview, style="Response.Vertical.TScrollbar",
        )

        def show_scrollbar(first, last):
            scroll.set(first, last)
            if float(first) > 0 or float(last) < 1:
                if not scroll.winfo_manager():
                    scroll.pack(side="right", fill="y", before=self.response)
            elif scroll.winfo_manager():
                scroll.pack_forget()

        self.response.configure(yscrollcommand=show_scrollbar)
        self.response.pack(side="left", fill="both", expand=True)
        card.bind("<Configure>", lambda event: heard_label.configure(wraplength=max(100, event.width - 30)))
        self.status.trace_add("write", self.update_response)
        self.status.set(self.config_warning or "Prueba diciendo «Dime qué hora es».")
        self.update_voice_source()
        self.set_voice_state("standby")
        self.animate_orb()
        for event in ("<FocusIn>", "<FocusOut>", "<Map>", "<Unmap>"):
            self.root.bind(event, self.schedule_focus_update, add="+")
        self.root.after_idle(self.update_focus)
        self.root.after_idle(self.start_wake)

    def setup_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background=BACKGROUND)
        style.configure("Card.TFrame", background=SURFACE)
        family = self.font_family
        style.configure("TLabel", background=BACKGROUND, foreground=TEXT, font=(family, 11))
        style.configure("Muted.Card.TLabel", background=SURFACE, foreground=MUTED, font=(family, 10))
        style.configure("Voice.TLabel", foreground=TEXT, font=(family, 24, "bold"))
        style.configure("Muted.TLabel", foreground=MUTED, font=(family, 10))
        style.configure("Title.TLabel", font=(family, 16, "bold"))
        style.configure("TButton", background=SURFACE, foreground=TEXT, padding=(12, 7), borderwidth=0,
                        font=(family, 10))
        style.map("TButton", background=[("active", "#2c405a")], foreground=[("disabled", MUTED)])
        style.configure("TMenubutton", background=SURFACE, foreground=TEXT, arrowcolor=MUTED,
                        padding=(10, 6), borderwidth=0, font=(family, 10))
        style.map("TMenubutton", background=[("active", "#254268")])
        style.configure("Utility.TButton", background=BACKGROUND, foreground=MUTED, padding=(0, 4))
        style.configure("Accent.TButton", background=ACCENT, foreground=BACKGROUND, font=(family, 11, "bold"))
        style.map("Accent.TButton", background=[("active", "#c5eaff"), ("disabled", SURFACE)])
        style.configure("TEntry", fieldbackground=SURFACE, foreground=TEXT, insertcolor=TEXT,
                        bordercolor="#243959", lightcolor=SURFACE, darkcolor=SURFACE, padding=8)
        style.configure("TCheckbutton", background=BACKGROUND, foreground=MUTED, font=(family, 10))
        style.map("TCheckbutton", background=[("active", BACKGROUND)], foreground=[("active", TEXT)])
        style.configure("Response.Vertical.TScrollbar", background="#344861", troughcolor=SURFACE,
                        bordercolor=SURFACE, lightcolor="#344861", darkcolor="#344861", arrowcolor=MUTED)

    def update_response(self, *_args):
        self.response.configure(state="normal")
        self.response.delete("1.0", "end")
        self.response.insert("1.0", self.status.get())
        self.response.configure(state="disabled")

    def set_voice_state(self, state):
        self.voice_state = state
        title, detail = VOICE_STATES[state]
        self.voice_title.set(title)
        self.voice_detail.set(detail)

    def animate_orb(self):
        if self.closing:
            return
        if self.root.state() != "iconic":
            self.orb.draw(self.voice_state, self.mic_level)
        self.root.after(32, self.animate_orb)

    def schedule_focus_update(self, _event):
        self.root.after_idle(self.update_focus)

    def update_focus(self):
        if self.closing:
            return
        focus = self.root.focus_get()
        direct = (self.root.state() in ("normal", "zoomed") and focus is not None
                  and focus.winfo_toplevel() is self.root and self.dialog is None)
        if direct != self.direct_listening:
            self.direct_listening = direct
            self.stop_wake()
            self.start_wake()

    def load_ai_clients(self):
        for provider, (service, variable, client) in AI_CREDENTIALS.items():
            key = os.environ.get(variable, "").strip()
            if key:
                self.environment_ai_keys.add(provider)
            else:
                try:
                    import keyring

                    key = keyring.get_password(service, AI_CREDENTIAL_ACCOUNT)
                    if key:
                        self.saved_ai_keys.add(provider)
                except Exception:
                    pass
            if key:
                self.ai_clients[provider] = client(key)

    def update_voice_source(self):
        self.voice_source.set("Voz generada por IA" if "OpenAI" in self.ai_clients else "Voz de Windows")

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

    def open_settings(self, title):
        if self.dialog is not None:
            self.dialog.lift()
            return None
        dialog = tk.Toplevel(self.root, background=BACKGROUND)
        self.dialog = dialog
        self.stop_wake()
        if not self.busy:
            self.set_voice_state("paused")
        dialog.title(title)
        dialog.transient(self.root)
        dialog.resizable(False, False)

        def closed(event):
            if event.widget is dialog:
                self.dialog = None
                if not self.closing:
                    self.root.focus_set()
                    self.root.after_idle(self.update_focus)
                    self.root.after_idle(self.start_wake)

        dialog.bind("<Destroy>", closed)
        dialog.grab_set()
        return dialog

    def configure_ai(self):
        dialog = self.open_settings("Conversación y voz")
        if dialog is None:
            return
        form = ttk.Frame(dialog, padding=20)
        form.pack(fill="both", expand=True)
        provider = tk.StringVar(value="OrbitX")
        provider_field = ttk.Combobox(form, values=tuple(AI_CREDENTIALS), state="readonly", textvariable=provider)
        ttk.Label(form, text="Proveedor").pack(anchor="w")
        provider_field.pack(fill="x", pady=(4, 10))
        description = tk.StringVar()
        ttk.Label(
            form, textvariable=description, wraplength=360, justify="left",
        ).pack(anchor="w")
        ttk.Label(form, text="Clave API").pack(anchor="w", pady=(12, 3))
        entry = ttk.Entry(form, width=47, show="*")
        entry.pack(fill="x")
        remember = tk.BooleanVar()
        save_option = ttk.Checkbutton(form, text="Guardar la clave en Windows", variable=remember)
        save_option.pack(anchor="w", pady=(9, 4))
        result = tk.StringVar()
        ttk.Label(form, textvariable=result, wraplength=360, style="Muted.TLabel").pack(anchor="w")

        def update_provider(_event=None):
            name = provider.get()
            description.set(
                "Envía tus preguntas a OrbitX para conversar. La prueba hace una consulta "
                "real y puede descontar solis."
                if name == "OrbitX" else
                "Genera una voz natural y permite conversar cuando OrbitX está sin configurar. "
                "OpenAI recibe texto y factura por uso."
            )
            env_key = name in self.environment_ai_keys
            entry.configure(state="normal")
            entry.delete(0, "end")
            if env_key:
                entry.configure(state="disabled")
            elif name in self.ai_clients:
                entry.insert(0, self.ai_clients[name].key)
            remember.set(name in self.saved_ai_keys)
            save_option.configure(state="disabled" if env_key else "normal")
            save_button.configure(state="disabled" if env_key else "normal")
            result.set(f"Usando la variable {AI_CREDENTIALS[name][1]}." if env_key else "")

        def save():
            if self.busy:
                result.set("Espera a que termine la respuesta actual.")
                return
            name = provider.get()
            service, _, client = AI_CREDENTIALS[name]
            key = entry.get().strip()
            save_key = bool(remember.get() and key)
            try:
                if save_key or name in self.saved_ai_keys:
                    import keyring

                    if save_key:
                        keyring.set_password(service, AI_CREDENTIAL_ACCOUNT, key)
                    elif keyring.get_password(service, AI_CREDENTIAL_ACCOUNT) is not None:
                        keyring.delete_password(service, AI_CREDENTIAL_ACCOUNT)
            except Exception:
                result.set("No pude actualizar la clave guardada en Windows. "
                           "Revisa el Administrador de credenciales.")
                return
            if save_key:
                self.saved_ai_keys.add(name)
            else:
                self.saved_ai_keys.discard(name)
            if key:
                self.ai_clients[name] = client(key)
            else:
                self.ai_clients.pop(name, None)
            self.update_voice_source()
            self.status.set(f"{name} configurado. Prueba «Recomiéndame una película»."
                            if key else f"Clave de {name} retirada.")
            dialog.destroy()

        def test():
            if self.busy:
                result.set("Espera a que termine la respuesta actual.")
                return
            name = provider.get()
            if name in self.environment_ai_keys:
                key = self.ai_clients[name].key
            else:
                key = entry.get().strip()
            if not key:
                result.set("Introduce una clave para probar la conexión.")
                return
            client = AI_CREDENTIALS[name][2](key)
            result.set(f"Probando {name}…")
            provider_field.configure(state="disabled")
            test_button.configure(state="disabled")

            def enable_fields():
                if dialog.winfo_exists():
                    provider_field.configure(state="readonly")
                    test_button.configure(state="normal")

            def connected(answer):
                result.set(f"{name} respondió correctamente." if answer.lower().strip(".") == "ok"
                           else f"{name} devolvió una respuesta.")

            self.run_task(
                lambda: client.answer("Responde solo con la palabra OK."),
                connected,
                on_error=result.set, on_finished=enable_fields,
            )

        buttons = ttk.Frame(form)
        buttons.pack(fill="x", pady=(10, 0))
        save_button = ttk.Button(buttons, text="Guardar", command=save, style="Accent.TButton")
        save_button.pack(side="left")
        test_button = ttk.Button(buttons, text="Probar conexión", command=test)
        test_button.pack(side="left", padx=8)
        ttk.Button(buttons, text="Cerrar", command=dialog.destroy).pack(side="right")
        provider_field.bind("<<ComboboxSelected>>", update_provider)
        update_provider()
        entry.focus_set()

    def configure_tv(self):
        dialog = self.open_settings("Configurar televisor")
        if dialog is None:
            return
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

    def stop_wake(self):
        if self.wake_stop is not None:
            self.wake_stop.set()
        self.mic_level = 0.0

    def start_wake(self):
        if self.closing or self.busy:
            return
        if not self.microphone_enabled or self.dialog is not None:
            self.set_voice_state("paused")
            return
        if self.wake_future is not None:
            return
        stop = Event()
        activated = Event()
        self.wake_stop = stop
        self.set_voice_state("listening" if self.direct_listening else "standby")

        def on_level(level):
            if not stop.is_set():
                self.mic_level = level

        future = self.worker.submit(
            self.voice.wait_for_command, stop, activated.set, on_level, direct=self.direct_listening,
        )
        self.wake_future = future

        def poll():
            if self.closing:
                return
            if activated.is_set() and not stop.is_set():
                self.set_voice_state("listening")
                activated.clear()
            if not future.done():
                self.root.after(60, poll)
                return
            self.wake_future = None
            self.wake_stop = None
            self.mic_level = 0.0
            if not stop.is_set():
                try:
                    command = future.result()
                except Exception as error:
                    self.microphone_enabled = False
                    self.microphone_button.configure(text="Activar micrófono")
                    self.status.set(str(error) if isinstance(error, AssistantError)
                                    else "El reconocimiento de voz falló. Puedes activarlo de nuevo.")
                else:
                    if command is not None:
                        self.handle(command)
            self.start_wake()

        self.root.after(60, poll)

    def toggle_microphone(self):
        self.microphone_enabled = not self.microphone_enabled
        self.microphone_button.configure(
            text="Pausar micrófono" if self.microphone_enabled else "Activar micrófono",
        )
        if self.microphone_enabled:
            self.start_wake()
        else:
            self.stop_wake()
            if not self.busy:
                self.set_voice_state("paused")

    def run_task(self, task, on_success, on_error=None, on_finished=None, state="thinking"):
        self.stop_wake()
        self.busy = True
        self.set_voice_state(state)
        self.send_button.configure(state="disabled")
        future = self.worker.submit(task)

        def poll():
            if self.closing:
                return
            if not future.done():
                self.root.after(60, poll)
                return
            self.busy = False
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
            self.start_wake()

        self.root.after(60, poll)

    def submit(self):
        if not self.busy and self.dialog is None:
            text = self.command_entry.get().strip()
            if text:
                self.command_entry.delete(0, "end")
                self.stop_wake()
                self.handle(text)
                self.start_wake()

    def respond(self, text, use_cloud_voice=True):
        self.status.set(text)
        if self.speak_enabled.get():
            intelligence = self.ai_clients.get("OpenAI") if use_cloud_voice else None
            self.run_task(
                lambda: self.speak(text, intelligence), self.voice_source.set,
                on_error=self.voice_source.set, state="speaking",
            )

    def speak(self, text, intelligence):
        if intelligence:
            try:
                import winsound

                winsound.PlaySound(intelligence.speech(text), winsound.SND_MEMORY)
                return "Voz generada por IA"
            except (AssistantError, ImportError, RuntimeError, OSError):
                pass
        try:
            self.voice.speak(text)
        except Exception:
            return "Voz no disponible"
        return "Voz de Windows"

    def cancel_timer(self):
        previous = self.timer_id
        if previous is not None:
            self.root.after_cancel(previous)
            self.timer_id = None
            self.timer_status.set("")
        return previous is not None

    def handle(self, text):
        if not text:
            self.heard.set("")
            self.respond("No escuché tu pregunta. Intenta decirla otra vez." if self.direct_listening
                         else "No escuché tu pregunta. Di «Hola, Alex» e inténtalo otra vez.")
            return
        self.heard.set(text)
        try:
            command = understand(text)
            if command is None:
                intelligence = self.ai_clients.get("OrbitX") or self.ai_clients.get("OpenAI")
                if intelligence:
                    self.status.set("Pensando tu respuesta…")
                    self.run_task(
                        lambda: intelligence.answer(text), self.respond,
                        on_error=lambda message: self.respond(message, use_cloud_voice=False),
                    )
                else:
                    self.respond("Para conversar, abre Ajustes, Conversación y voz, y añade tu clave de OrbitX.")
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
        self.closing = True
        self.stop_wake()
        self.cancel_timer()
        self.worker.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


if __name__ == "__main__":
    app = tk.Tk()
    AlexAi(app)
    app.mainloop()

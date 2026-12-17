import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from assistant import AssistantError, Command, HomeAssistant, understand


class UnderstandTest(unittest.TestCase):
    def test_spanish_commands(self):
        examples = {
            "¿Qué hora es?": Command("time"),
            "Dime qué hora es": Command("time"),
            "Me puedes decir qué hora es": Command("time"),
            "Hola, Princess, prende mi JVC": Command("turn_on"),
            "sube el volumen de la tele por favor": Command("volume_up"),
            "activa el sonido": Command("unmute"),
            "apaga la tele en treinta minutos": Command("schedule_off", 30),
            "apaga la tele en 30 minutos": Command("schedule_off", 30),
            "apaga mi televisor en una hora": Command("schedule_off", 60),
            "cancela el apagado": Command("cancel_timer"),
        }
        for question, expected in examples.items():
            with self.subTest(question=question):
                self.assertEqual(understand(question), expected)

    def test_ignores_unrecognized_and_negated_commands(self):
        self.assertIsNone(understand("no apagues la tele"))
        self.assertIsNone(understand("qué puedo mirar hoy"))
        with self.assertRaises(AssistantError):
            understand("apaga la tele en 300 minutos")


class FakeHomeAssistant(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_GET(self):
        self.handle_service()

    def do_POST(self):
        self.handle_service()

    def handle_service(self):
        request_body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        auth = self.headers.get("Authorization")
        self.server.calls.append((self.command, self.path, auth, json.loads(request_body) if request_body else None))
        if auth != "Bearer test-token":
            self.send_response(401)
        elif self.server.redirect:
            self.send_response(302)
            self.send_header("Location", "/other")
        else:
            self.send_response(200)
        self.end_headers()


class HomeAssistantTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeHomeAssistant)
        self.server.calls = []
        self.server.redirect = False
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_control_tv(self):
        client = HomeAssistant(self.base_url, "test-token", "media_player.jvc")
        client.check()
        client.perform("volume_up")
        client.perform("mute")
        self.assertEqual(self.server.calls, [
            ("GET", "/api/states/media_player.jvc", "Bearer test-token", None),
            ("POST", "/api/services/media_player/volume_up", "Bearer test-token", {"entity_id": "media_player.jvc"}),
            ("POST", "/api/services/media_player/volume_mute", "Bearer test-token",
             {"entity_id": "media_player.jvc", "is_volume_muted": True}),
        ])

    def test_run_infrared_script(self):
        client = HomeAssistant(self.base_url, "test-token", "", {"turn_on": "script.jvc_encender"})
        client.perform("turn_on")
        self.assertEqual(self.server.calls[0][1:], (
            "/api/services/script/turn_on", "Bearer test-token", {"entity_id": "script.jvc_encender"},
        ))

    def test_rejected_token(self):
        client = HomeAssistant(self.base_url, "invalid-token", "media_player.jvc")
        with self.assertRaisesRegex(AssistantError, "rechazó"):
            client.check()

    def test_redirect_is_not_followed(self):
        self.server.redirect = True
        client = HomeAssistant(self.base_url, "test-token", "")
        with self.assertRaisesRegex(AssistantError, "dirección final"):
            client.check()
        self.assertEqual(len(self.server.calls), 1)


if __name__ == "__main__":
    unittest.main()

import unittest

from voice import wake_command


class WakeCommandTest(unittest.TestCase):
    def test_wake_before_or_with_a_question(self):
        for phrase in ("hola alex", "Hola, Álex", "hola aleks"):
            with self.subTest(phrase=phrase):
                self.assertEqual(wake_command(phrase), "")
                self.assertEqual(wake_command(f"{phrase}, ¿qué hora es?"), "¿qué hora es?")

    def test_requires_the_wake_phrase_at_the_start(self):
        for conversation in ("¿qué hora es?", "le dije hola alex", "hola alexandra"):
            with self.subTest(conversation=conversation):
                self.assertIsNone(wake_command(conversation))

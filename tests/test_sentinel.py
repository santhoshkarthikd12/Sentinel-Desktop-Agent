import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import brain
import config
import credentials_store
import router
from skills import browser, system as sys_skills
from speech import SpeechOutput
from voice import VoiceInput


class TestCredentialsStore(unittest.TestCase):
    def tearDown(self):
        credentials_store._session_key = None

    def test_mask_api_key_never_exposes_full_key(self):
        key = "AIzaSyTestExampleKey1234567890"
        masked = credentials_store.mask_api_key(key)
        self.assertEqual(masked, "AIza...7890")
        self.assertNotIn("TestExample", masked)
        self.assertEqual(credentials_store.mask_api_key(None), "Not configured")

    def test_format_validation(self):
        ok, _ = credentials_store.validate_api_key_format("")
        self.assertFalse(ok)
        ok, _ = credentials_store.validate_api_key_format("short")
        self.assertFalse(ok)
        ok, _ = credentials_store.validate_api_key_format("valid_key_with spaces_123456")
        self.assertFalse(ok)
        ok, _ = credentials_store.validate_api_key_format("valid_gemini_key_1234567890")
        self.assertTrue(ok)

    def test_session_only_storage_and_removal(self):
        ok, msg = credentials_store.save_api_key("test_key_value_1234567890", session_only=True)
        self.assertTrue(ok)
        self.assertIn("memory", msg.lower())
        self.assertEqual(credentials_store.get_api_key(), "test_key_value_1234567890")

        with patch.object(credentials_store, "_get_keyring_backend", return_value=(None, "Unavailable")):
            ok, _ = credentials_store.remove_api_key()
            self.assertTrue(ok)
            self.assertIsNone(credentials_store._session_key)

    def test_rejects_plaintext_keyring_backend(self):
        class PlaintextKeyring:
            pass

        fake_backend = PlaintextKeyring()
        fake_kr = MagicMock()
        fake_kr.get_keyring.return_value = fake_backend
        with patch.dict(sys.modules, {"keyring": fake_kr}):
            kr, desc = credentials_store._get_keyring_backend()
            self.assertIsNone(kr)
            self.assertIn("insecure", desc.lower())


class TestDesktopAutomationSecurity(unittest.TestCase):
    def test_open_app_allows_only_allowlisted_apps_without_shell(self):
        with patch("skills.system.subprocess.Popen") as mock_popen:
            res = sys_skills.open_app("notepad")
            self.assertIn("Opening notepad", res)
            mock_popen.assert_called_once_with(["notepad.exe"], shell=False)

    def test_open_app_rejects_shell_interpreters_and_arbitrary_commands(self):
        for bad in ("cmd", "powershell", "terminal", "calc.exe & whoami", "evil.exe"):
            with self.assertRaises(sys_skills.SkillError):
                sys_skills.open_app(bad)

    def test_close_app_rejects_unallowlisted_process(self):
        with self.assertRaises(sys_skills.SkillError):
            sys_skills.close_app("lsass")

    def test_open_and_type_restricted_to_text_editor(self):
        with self.assertRaises(sys_skills.SkillError):
            sys_skills.open_and_type("chrome", "hello")
        with self.assertRaises(sys_skills.SkillError):
            sys_skills.open_and_type("powershell", "whoami")

    def test_screenshot_confined_to_pictures_directory(self):
        with patch("skills.system.pyautogui.screenshot") as mock_shot, \
             patch("skills.system.os.makedirs"):
            res = sys_skills.take_screenshot()
            self.assertIn("SENTINEL Screenshots", res)
            args, _ = mock_shot.call_args
            self.assertTrue(args[0].endswith(".png"))
            self.assertIn("SENTINEL Screenshots", args[0])


class TestBrowserSafety(unittest.TestCase):
    def test_validate_http_url_accepts_safe_urls(self):
        self.assertEqual(browser.validate_http_url("https://youtube.com"), "https://youtube.com")
        self.assertEqual(browser.validate_http_url("youtube.com"), "https://youtube.com")
        self.assertEqual(browser.validate_http_url("http://localhost:3000"), "http://localhost:3000")

    def test_validate_http_url_rejects_dangerous_schemes_and_flags(self):
        for bad in (
            "",
            "javascript:alert(1)",
            "file:///C:/Windows/System32/cmd.exe",
            "data:text/html,<script>alert(1)</script>",
            "vbscript:msgbox(1)",
            "--gpu-launcher=calc",
            "https://example.com\n--evil",
        ):
            with self.assertRaises(browser.BrowserError):
                browser.validate_http_url(bad)

    def test_open_url_and_search_web_and_youtube(self):
        with patch("skills.browser.webbrowser.open") as mock_open:
            res = browser.open_url("https://youtube.com")
            self.assertIn("https://youtube.com", res)
            mock_open.assert_called_with("https://youtube.com")

            res_search = browser.search_web("python security", "google")
            self.assertIn("Searching Google", res_search)
            self.assertIn("python+security", mock_open.call_args[0][0])

            res_yt = browser.play_youtube("lofi beats")
            self.assertIn("Searching YouTube", res_yt)
            self.assertIn("youtube.com/results?search_query=lofi+beats", mock_open.call_args[0][0])


class TestBrainAndRouter(unittest.IsolatedAsyncioTestCase):
    def test_validate_action_clamps_bounds_and_rejects_unknown(self):
        with self.assertRaises(brain.BrainError):
            brain._validate_action({"action": "run_shell", "params": {"cmd": "dir"}})

        validated = brain._validate_action({"action": "volume_up", "params": {"amount": 999}})
        self.assertEqual(validated["params"]["amount"], 100)

        validated_scroll = brain._validate_action({"action": "browser_scroll", "params": {"direction": "invalid", "amount": 500}})
        self.assertEqual(validated_scroll["params"]["direction"], "down")
        self.assertEqual(validated_scroll["params"]["amount"], 20)

    async def test_destructive_action_requires_confirmation_before_executing(self):
        with patch("brain.classify", return_value={"action": "shutdown", "params": {}}), \
             patch("skills.system.shutdown") as mock_shutdown:
            outcome = await router.route_input("shut down my computer")
            self.assertTrue(outcome.requires_confirmation)
            self.assertEqual(outcome.pending_action, "shutdown")
            mock_shutdown.assert_not_called()

    async def test_safe_open_app_executes_without_confirmation(self):
        with patch("brain.classify", return_value={"action": "open_app", "params": {"app": "notepad"}}), \
             patch("skills.system.subprocess.Popen") as mock_popen:
            outcome = await router.route_input("open notepad")
            self.assertFalse(outcome.requires_confirmation)
            self.assertTrue(outcome.success)
            self.assertIn("Opening notepad", outcome.reply)
            mock_popen.assert_called_once_with(["notepad.exe"], shell=False)

    async def test_unclear_command_falls_back_to_conversation(self):
        with patch("brain.classify", return_value={"action": "conversation", "params": {}}), \
             patch("brain.chat", return_value="I did not recognize a desktop command."):
            outcome = await router.route_input("blorp flibble")
            self.assertFalse(outcome.requires_confirmation)
            self.assertEqual(outcome.action_executed, "conversation")
            self.assertEqual(outcome.reply, "I did not recognize a desktop command.")


class TestVoiceAndSpeechSafety(unittest.TestCase):
    def test_voice_error_handling_and_stop(self):
        voice = VoiceInput()
        errors = []
        transcripts = []
        voice.set_error_callback(errors.append)
        voice.set_transcript_callback(lambda t, _f: transcripts.append(t))
        voice._running = True

        fake_audio = MagicMock()
        fake_audio.frame_data = b"\x00\x00" * 100

        import speech_recognition as sr
        with patch.object(voice._recognizer, "recognize_google", side_effect=sr.UnknownValueError()):
            voice._process_audio(fake_audio)
            self.assertTrue(any("Could not understand" in t for t in transcripts))

        with patch.object(voice._recognizer, "recognize_google", side_effect=sr.RequestError("offline")):
            voice._process_audio(fake_audio)
            self.assertTrue(any("unreachable" in e.lower() for e in errors))

        voice.stop()
        self.assertFalse(voice.is_running)
        self.assertFalse(voice.is_listening)

    def test_powershell_speech_uses_base64_not_raw_string_interpolation(self):
        speech = SpeechOutput()
        fake_proc = MagicMock()
        speech._ps_process = fake_proc
        payload = "hello'; Start-Process calc; echo '"
        speech._speak_powershell(payload)
        written = fake_proc.stdin.write.call_args[0][0]
        self.assertIn("FromBase64String", written)
        self.assertNotIn("Start-Process", written)


if __name__ == "__main__":
    unittest.main()

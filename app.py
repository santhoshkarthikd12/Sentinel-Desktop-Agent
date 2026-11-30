import asyncio
import logging
import re
import sys
import threading
from typing import Optional

from dotenv import load_dotenv

import brain
import config
import credentials_store
import router
from dashboard import Dashboard
from onboarding_dialog import ApiKeyDialog
from speech import SpeechOutput
from voice import VoiceInput

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    handlers=[
        logging.FileHandler(config.LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)

logger = logging.getLogger("sentinel.app")


class SentinelApp:
    def __init__(self):
        self._voice = VoiceInput()
        self._speech = SpeechOutput()
        self._dashboard: Optional[Dashboard] = None
        self._running = False
        self._speech_gen = 0
        self._awake = threading.Event()
        self._pending_confirmation: Optional[router.RouteOutcome] = None

    def run(self):
        self._dashboard = Dashboard()
        self._dashboard.set_on_send(self._on_text_send)
        self._dashboard.set_on_mute(lambda muted: self._speech.set_muted(muted))
        self._dashboard.set_on_voice_toggle(self._on_voice_toggle)
        self._dashboard.set_on_listen_toggle(self._on_listen_toggle)
        self._dashboard.set_on_settings(self._open_settings)
        self._dashboard.set_on_confirm(self._confirm_pending_action)
        self._dashboard.set_on_cancel(self._cancel_pending_action)
        self._dashboard.protocol("WM_DELETE_WINDOW", self._on_close)

        self._dashboard.after(150, self._startup_sequence)
        self._dashboard.mainloop()

    def _startup_sequence(self):
        if not credentials_store.get_api_key():
            dialog = ApiKeyDialog(
                self._dashboard,
                is_onboarding=True,
                on_configured=brain.reset_client,
                on_removed=brain.reset_client,
            )
            self._dashboard.wait_window(dialog)
            if not credentials_store.get_api_key():
                self._on_close()
                return

        self._init_speech()
        self._init_voice()
        self._running = True
        self._start_voice_loop()

        self._refresh_listening_ui()
        welcome = "Sentinel is ready. Click Start Listening or type a command."
        self._dashboard.append_chat(welcome, "Sentinel")
        self._dashboard.set_subtitle(welcome)
        self._speech.say(welcome)

    def _open_settings(self):
        ApiKeyDialog(
            self._dashboard,
            is_onboarding=False,
            on_configured=self._on_key_updated,
            on_removed=self._on_key_removed,
        )

    def _on_key_updated(self):
        brain.reset_client()
        self._dashboard.append_chat("Gemini API key updated.", "Sentinel")

    def _on_key_removed(self):
        brain.reset_client()
        self._dashboard.append_chat(
            "Gemini API key removed. Configure a key in Settings to resume AI commands.",
            "Sentinel",
        )

    def _init_voice(self):
        if not config.VOICE_INPUT_ENABLED:
            logger.info("Voice input disabled in config")
            return
        try:
            self._voice.set_transcript_callback(self._on_voice_transcript)
            self._voice.set_volume_callback(self._on_voice_volume)
            self._voice.set_error_callback(self._on_voice_error)
            self._voice.start()
        except Exception as exc:
            logger.warning("Voice input unavailable: %s", exc)
            self._on_voice_error("Microphone unavailable. You can still type commands below.")

    def _init_speech(self):
        if not config.VOICE_OUTPUT_ENABLED:
            return
        try:
            self._speech.set_callbacks(
                on_start=self._on_speech_start,
                on_end=self._on_speech_end,
                on_transcript=self._on_speech_transcript,
            )
            self._speech.start()
        except Exception as exc:
            logger.warning("Speech output unavailable: %s", exc)

    # ------------------------------------------------------------------
    # VOICE & LISTENING CONTROLS
    # ------------------------------------------------------------------
    def _on_voice_toggle(self, enabled: bool):
        if enabled:
            try:
                self._voice.set_transcript_callback(self._on_voice_transcript)
                self._voice.set_volume_callback(self._on_voice_volume)
                self._voice.set_error_callback(self._on_voice_error)
                self._voice.start()
            except Exception as exc:
                logger.warning("Voice start error: %s", exc)
                self._on_voice_error("Unable to access microphone.")
        else:
            self._awake.clear()
            self._voice.stop()
        self._refresh_listening_ui()

    def _on_listen_toggle(self):
        if not config.VOICE_INPUT_ENABLED:
            return
        if not self._voice.is_running:
            self._on_voice_toggle(True)
        if self._awake.is_set():
            self._awake.clear()
        else:
            self._awake.set()
        self._refresh_listening_ui()

    def _refresh_listening_ui(self):
        if not self._dashboard:
            return
        voice_on = config.VOICE_INPUT_ENABLED and self._voice.is_running
        awake = self._awake.is_set()
        self._dashboard.set_listen_button_state(awake, voice_on)
        if not voice_on:
            self._dashboard.set_status("MIC OFF")
            self._dashboard.set_mic_state("off")
        elif awake:
            self._dashboard.set_status("LISTENING")
            self._dashboard.set_mic_state("listening")
        else:
            self._dashboard.set_status("STANDBY")
            self._dashboard.set_mic_state("standby")

    def _on_voice_transcript(self, text: str, _is_final: bool):
        self._safe_dashboard(lambda d: d.set_subtitle(text, is_user=True))

    def _on_voice_volume(self, volume: float):
        self._safe_dashboard(lambda d: d.set_mic_volume(volume))

    def _on_voice_error(self, message: str):
        self._safe_dashboard(lambda d: d.append_chat(message, "Sentinel", is_error=True))
        self._safe_dashboard(lambda d: d.set_subtitle(message))
        self._safe_dashboard(lambda _d: self._refresh_listening_ui())

    def _on_speech_start(self):
        self._speech_gen += 1
        self._voice.pause()

        def update(d):
            d.set_status("GENERATING")
            d.set_mic_state("speaking")

        self._safe_dashboard(update)

    def _on_speech_end(self):
        gen = self._speech_gen

        def update(d):
            d.after(300, lambda g=gen: self._maybe_resume_voice(g))

        self._safe_dashboard(update)

    def _on_speech_transcript(self, text: str):
        self._safe_dashboard(lambda d: d.set_subtitle(text))

    def _maybe_resume_voice(self, gen: int):
        if gen == self._speech_gen:
            self._voice.resume()
            self._refresh_listening_ui()

    def _start_voice_loop(self):
        thread = threading.Thread(target=self._voice_loop, daemon=True)
        thread.start()

    def _voice_loop(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        async def listen():
            while self._running:
                try:
                    if not self._voice.is_running:
                        await asyncio.sleep(0.2)
                        continue
                    text = await self._voice.get_text()
                    if not text or not text.strip():
                        continue

                    if not self._awake.is_set():
                        text_lower = text.lower()
                        if config.SLEEP_WORD in text_lower:
                            continue
                        if config.WAKE_WORD in text_lower or "wake up" in text_lower:
                            self._awake.set()
                            self._safe_dashboard(lambda _d: self._refresh_listening_ui())
                            for phrase in (config.WAKE_WORD, "wake up"):
                                text = re.sub(re.escape(phrase), "", text, flags=re.IGNORECASE)
                            text = text.strip().strip(",").strip()
                            if not text:
                                reply = "Listening."
                                self._safe_dashboard(lambda d, r=reply: d.append_chat(r, "Sentinel"))
                                self._safe_dashboard(lambda d, r=reply: d.set_subtitle(r))
                                self._speech.say(reply)
                                continue
                        else:
                            continue

                    self._safe_dashboard(lambda d, t=text: d.append_chat(t, "You"))
                    self._safe_dashboard(lambda d, t=text: self._on_text_send(t))
                except Exception as exc:
                    logger.error("Voice loop error: %s", exc)
                await asyncio.sleep(0.05)

        try:
            loop.run_until_complete(listen())
        except Exception as exc:
            logger.error("Voice loop terminated: %s", exc)

    # ------------------------------------------------------------------
    # COMMAND PROCESSING & CONFIRMATION GATE
    # ------------------------------------------------------------------
    def _on_text_send(self, text: str):
        if not self._running:
            return
        self._speech.clear_queue()
        self._dashboard.set_status("THINKING")
        self._dashboard.set_mic_state("processing")
        threading.Thread(target=self._process_input, args=(text,), daemon=True).start()

    def _confirm_pending_action(self):
        pending = self._pending_confirmation
        self._pending_confirmation = None
        self._safe_dashboard(lambda d: d.hide_confirmation())
        if not pending:
            return
        outcome = router.execute_action(pending.pending_action, pending.pending_params)
        self._deliver_outcome(outcome)

    def _cancel_pending_action(self):
        if self._pending_confirmation is None:
            return
        self._pending_confirmation = None
        self._safe_dashboard(lambda d: d.hide_confirmation())
        reply = "Action cancelled."
        self._safe_dashboard(lambda d: d.append_chat(reply, "Sentinel"))
        self._safe_dashboard(lambda d: d.set_subtitle(reply))
        self._speech.say(reply)
        self._safe_dashboard(lambda _d: self._refresh_listening_ui())

    def _process_input(self, text: str):
        text = text.strip()
        if not text:
            return
        text_lower = text.lower()

        if self._pending_confirmation is not None:
            if text_lower in ("confirm", "yes", "proceed", "ok", "okay"):
                self._confirm_pending_action()
                return
            if text_lower in ("cancel", "no", "stop", "abort"):
                self._cancel_pending_action()
                return

        if config.SLEEP_WORD in text_lower:
            self._awake.clear()
            reply = "Entered standby mode. Click Start Listening or say Sentinel to resume."
            self._safe_dashboard(lambda d: d.append_chat(reply, "Sentinel"))
            self._safe_dashboard(lambda d: d.set_subtitle(reply))
            self._speech.say(reply)
            self._safe_dashboard(lambda _d: self._refresh_listening_ui())
            return

        if text_lower in ("wake up", "sentinel wake up", "wake"):
            self._awake.set()
            reply = "Listening."
            self._safe_dashboard(lambda d: d.append_chat(reply, "Sentinel"))
            self._safe_dashboard(lambda d: d.set_subtitle(reply))
            self._speech.say(reply)
            self._safe_dashboard(lambda _d: self._refresh_listening_ui())
            return

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            outcome = loop.run_until_complete(router.route_input(text))
            self._deliver_outcome(outcome)
        except Exception as exc:
            logger.warning("Input processing failed: %s", type(exc).__name__)
            err_msg = "Unable to process that request. Verify your Gemini API key and network connection."
            self._safe_dashboard(lambda d: d.append_chat(err_msg, "Sentinel", is_error=True))
            self._safe_dashboard(lambda d: d.set_subtitle(err_msg))
            self._speech.say(err_msg)
        finally:
            try:
                loop.close()
            except Exception:
                pass

    def _deliver_outcome(self, outcome: router.RouteOutcome):
        if outcome.requires_confirmation:
            self._pending_confirmation = outcome
            self._safe_dashboard(lambda d: d.set_status("CONFIRM"))
            self._safe_dashboard(lambda d, p=outcome.confirmation_prompt: d.show_confirmation(p))
            self._safe_dashboard(lambda d, r=outcome.reply: d.append_chat(r, "Sentinel"))
            self._safe_dashboard(lambda d, r=outcome.reply: d.set_subtitle(r))
            self._speech.say(outcome.confirmation_prompt + " Say confirm or cancel.")
            return

        if outcome.success:
            self._safe_dashboard(lambda d: d.set_status("EXECUTING"))
        else:
            self._safe_dashboard(lambda d: d.set_status("ERROR"))

        self._safe_dashboard(
            lambda d, r=outcome.reply, err=not outcome.success: d.append_chat(r, "Sentinel", is_error=err)
        )
        self._safe_dashboard(lambda d, r=outcome.reply: d.set_subtitle(r))
        if outcome.reply and outcome.reply.strip():
            self._speech.say(outcome.reply)
        else:
            self._safe_dashboard(lambda _d: self._refresh_listening_ui())

    def _safe_dashboard(self, fn):
        if self._dashboard:
            try:
                self._dashboard.after(0, fn, self._dashboard)
            except Exception:
                pass

    def _on_close(self):
        logger.info("Shutting down Sentinel...")
        self._running = False
        self._voice.stop()
        self._speech.stop()
        brain.reset_client()
        if self._dashboard:
            self._dashboard.destroy()
            self._dashboard.quit()

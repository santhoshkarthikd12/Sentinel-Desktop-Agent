import base64
import logging
import queue
import re
import subprocess
import threading
import time
from typing import Callable, Optional

import config

logger = logging.getLogger("sentinel.speech")

try:
    import pythoncom
except ImportError:
    pythoncom = None


class SpeechOutput:
    def __init__(self):
        self._speak_queue: queue.Queue[Optional[str]] = queue.Queue()
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._speaking = False
        self._muted = False
        self._engine_type: str | None = None

        # pyttsx3 engine — lazily created ON the speak-loop thread so COM
        # is initialised on the same thread that drives it.
        self._tts_engine = None
        self._tts_lock = threading.Lock()
        self._tts_initialised = threading.Event()

        # PowerShell fallback
        self._ps_process: Optional[subprocess.Popen] = None
        self._ps_lock = threading.Lock()

        self._on_start: Optional[Callable] = None
        self._on_end: Optional[Callable] = None
        self._on_transcript: Optional[Callable[[str], None]] = None

    @property
    def is_speaking(self) -> bool:
        return self._speaking

    @property
    def muted(self) -> bool:
        return self._muted

    def set_muted(self, muted: bool):
        self._muted = muted

    def set_callbacks(self, on_start=None, on_end=None, on_transcript=None):
        self._on_start = on_start
        self._on_end = on_end
        self._on_transcript = on_transcript

    def start(self):
        if self._running:
            return
        self._running = True

        # Engine initialisation happens lazily inside _speak_loop so it runs
        # on the correct thread for COM / pyttsx3.
        self._thread = threading.Thread(target=self._speak_loop, daemon=True)
        self._thread.start()
        logger.info("Speech output started (lazy init)")

    def stop(self):
        self._running = False
        self._speak_queue.put(None)  # wake up the loop
        if self._thread:
            self._thread.join(timeout=3)
            self._thread = None
        self._stop_powershell()
        with self._tts_lock:
            if self._tts_engine:
                try:
                    self._tts_engine.stop()
                except Exception:
                    pass
                self._tts_engine = None
        logger.info("Speech output stopped")

    def say(self, text: str):
        if text and text.strip():
            self._speak_queue.put(text)

    # ------------------------------------------------------------------
    # Lazy engine init (runs on speak-loop thread)
    # ------------------------------------------------------------------
    def _ensure_engine(self):
        if self._tts_initialised.is_set():
            return

        with self._tts_lock:
            if self._tts_initialised.is_set():
                return

            # Initialise COM on this thread so pyttsx3's SAPI5 driver works
            # cleanly (missing this causes crackling/garbled audio).
            if pythoncom:
                try:
                    pythoncom.CoInitialize()
                except Exception:
                    pass

            # Try pyttsx3 first
            if self._init_pyttsx3():
                self._engine_type = "pyttsx3"
                logger.info("Speech engine: pyttsx3")
            elif self._init_powershell():
                self._engine_type = "powershell"
                logger.info("Speech engine: PowerShell TTS")
            else:
                self._engine_type = "none"
                logger.warning("No TTS engine available — speech output disabled")

            self._tts_initialised.set()

    def _init_pyttsx3(self) -> bool:
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.setProperty("rate", config.TTS_RATE)
            engine.setProperty("volume", config.TTS_VOLUME)
            voices = engine.getProperty("voices")
            if voices:
                idx = min(config.TTS_VOICE_INDEX, len(voices) - 1)
                engine.setProperty("voice", voices[idx].id)
            self._tts_engine = engine
            return True
        except Exception as exc:
            logger.warning("pyttsx3 init failed: %s", exc)
            return False

    def _speak_pyttsx3(self, text: str):
        # NOTE: pyttsx3/SAPI5 on Windows silently stops producing audio (or
        # cracks) if the same engine instance is reused across multiple
        # say()+runAndWait() cycles. Fix: recreate the engine fresh for
        # every sentence spoken.
        with self._tts_lock:
            sentences = re.split(r'(?<=[.!?])\s+', text)
            for i, sentence in enumerate(sentences):
                s = sentence.strip()
                if not s:
                    continue
                try:
                    self._tts_engine = None
                    if not self._init_pyttsx3():
                        logger.error("pyttsx3 re-init failed before speaking")
                        self._try_reinit_engine()
                        return
                    self._tts_engine.say(s)
                    self._tts_engine.runAndWait()
                    if i < len(sentences) - 1:
                        time.sleep(config.TTS_SENTENCE_PAUSE)
                except Exception as exc:
                    logger.error("pyttsx3 error: %s", exc)
                    self._try_reinit_engine()

    def _init_powershell(self) -> bool:
        try:
            proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-Command", "-"],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            init = (
                "Add-Type -AssemblyName System.Speech; "
                "$global:synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "$global:synth.SetOutputToDefaultAudioDevice();\n"
            )
            proc.stdin.write(init)
            proc.stdin.flush()
            self._ps_process = proc
            return True
        except Exception as exc:
            logger.warning("PowerShell TTS init failed: %s", exc)
            self._ps_process = None
            return False

    def _stop_powershell(self):
        if self._ps_process:
            try:
                self._ps_process.stdin.write("exit\n")
                self._ps_process.stdin.flush()
                self._ps_process.wait(timeout=2)
            except Exception:
                try:
                    self._ps_process.kill()
                except Exception:
                    pass
            self._ps_process = None

    def _speak_powershell(self, text: str):
        if not self._ps_process:
            return
        try:
            encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
            rate = max(-10, min(10, (config.TTS_RATE - 150) // 10))
            volume = max(0, min(100, int(config.TTS_VOLUME * 100)))
            cmd = (
                f"$global:synth.Rate = {rate}; "
                f"$global:synth.Volume = {volume}; "
                f"$global:synth.Speak([System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{encoded}')));\n"
            )
            with self._ps_lock:
                self._ps_process.stdin.write(cmd)
                self._ps_process.stdin.flush()
        except Exception as exc:
            logger.error("PowerShell TTS error: %s", exc)

    def _try_reinit_engine(self):
        """Re-initialise the TTS engine after a failure so subsequent
        utterances can still be spoken instead of going permanently silent."""
        try:
            with self._tts_lock:
                self._tts_engine = None
                self._tts_initialised.clear()
                if self._init_pyttsx3():
                    self._engine_type = "pyttsx3"
                    logger.info("Speech engine re-initialised to pyttsx3")
                elif self._init_powershell():
                    self._engine_type = "powershell"
                    logger.info("Speech engine re-initialised to PowerShell")
                else:
                    self._engine_type = "none"
                    logger.warning("Could not re-initialise any TTS engine")
                self._tts_initialised.set()
        except Exception as exc:
            logger.exception("Engine re-init failed: %s", exc)

    # ------------------------------------------------------------------
    # Queue management — interrupt current speech on new user input
    # ------------------------------------------------------------------
    def clear_queue(self):
        """Remove any pending speech that hasn't been spoken yet."""
        emptied = 0
        while True:
            try:
                self._speak_queue.get_nowait()
                emptied += 1
            except queue.Empty:
                break

    # ------------------------------------------------------------------
    # Main speak loop
    # ------------------------------------------------------------------
    def _speak_loop(self):
        # Initialise TTS engine on this thread (the thread that drives it)
        self._ensure_engine()

        while self._running:
            try:
                text = self._speak_queue.get(timeout=0.5)
            except queue.Empty:
                continue

            if text is None or not self._running:
                break

            if not text.strip():
                continue

            self._speaking = True
            logger.info("Speaking: %.80s", text)

            if self._on_start:
                try:
                    self._on_start()
                except Exception as exc:
                    logger.exception("on_start callback error: %s", exc)

            if self._on_transcript:
                try:
                    self._on_transcript(text)
                except Exception as exc:
                    logger.exception("on_transcript callback error: %s", exc)

            if not self._muted:
                if self._engine_type == "pyttsx3":
                    self._speak_pyttsx3(text)
                elif self._engine_type == "powershell":
                    self._speak_powershell(text)
            else:
                logger.debug("Muted — skipped speech")

            self._speaking = False

            if self._on_end:
                try:
                    self._on_end()
                except Exception as exc:
                    logger.exception("on_end callback error: %s", exc)

    async def say_async(self, text: str):
        self.say(text)
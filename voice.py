import asyncio
import logging
import queue
import struct
import threading
import time
from typing import Callable, Optional

import speech_recognition as sr

import config

logger = logging.getLogger("sentinel.voice")


class VoiceInput:
    def __init__(self):
        self._recognizer = sr.Recognizer()
        self._recognizer.energy_threshold = config.MIC_ENERGY_THRESHOLD
        self._recognizer.pause_threshold = config.MIC_PAUSE_THRESHOLD
        self._recognizer.dynamic_energy_threshold = True

        self._running = False
        self._audio_queue: queue.Queue[Optional[str]] = queue.Queue()
        self._thread: Optional[threading.Thread] = None
        self._listening = False
        self._adjust_count = 0

        self._on_transcript: Optional[Callable[[str, bool], None]] = None
        self._on_volume: Optional[Callable[[float], None]] = None
        self._on_error: Optional[Callable[[str], None]] = None

        self._volume = 0.0
        self._device_index: int | None = config.MIC_DEVICE_INDEX
        self._paused = False

    @property
    def is_listening(self) -> bool:
        return self._listening

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def volume(self) -> float:
        return self._volume

    def set_transcript_callback(self, callback: Callable[[str, bool], None]):
        self._on_transcript = callback

    def set_volume_callback(self, callback: Callable[[float], None]):
        self._on_volume = callback

    def set_error_callback(self, callback: Callable[[str], None]):
        self._on_error = callback

    def pause(self):
        self._paused = True

    def resume(self):
        self._paused = False

    def start(self):
        if self._running:
            return
        if self._device_index is None:
            detected = config.detect_microphone()
            if detected is not None:
                self._device_index = detected
                logger.info("Using microphone index: %d", self._device_index)
        self._paused = False
        self._running = True
        self._thread = threading.Thread(target=self._listen_loop, daemon=True)
        self._thread.start()
        logger.info("Voice input started (device=%s)", self._device_index)

    def stop(self):
        self._running = False
        self._listening = False
        if self._thread:
            self._thread.join(timeout=3)
            self._thread = None
        self._volume = 0.0
        if self._on_volume:
            try:
                self._on_volume(0.0)
            except Exception:
                pass
        logger.info("Voice input stopped")

    def restart(self):
        self.stop()
        self._audio_queue = queue.Queue()
        self._paused = False
        self.start()

    async def get_text(self) -> str:
        while self._running:
            try:
                text = await asyncio.get_running_loop().run_in_executor(
                    None, self._audio_queue.get, True, 0.1
                )
                if text is None:
                    continue
                return text
            except queue.Empty:
                continue
        return ""

    def _get_microphone(self):
        for attempt in range(3):
            try:
                return sr.Microphone(device_index=self._device_index)
            except OSError as exc:
                logger.warning("Mic device %s failed (attempt %d): %s", self._device_index, attempt + 1, exc)
                if self._device_index is not None:
                    self._device_index = None
                else:
                    time.sleep(0.5)
        raise RuntimeError("No microphone available. Check Windows microphone permissions and audio devices.")

    def _listen_loop(self):
        try:
            source = self._get_microphone()
            with source:
                while self._running:
                    if self._paused:
                        self._listening = False
                        time.sleep(0.1)
                        continue
                    try:
                        self._listening = True
                        if self._adjust_count % config.MIC_ADJUST_INTERVAL == 0:
                            self._recognizer.adjust_for_ambient_noise(source, duration=0.3)
                        self._adjust_count += 1

                        audio = self._recognizer.listen(
                            source,
                            timeout=config.MIC_TIMEOUT,
                            phrase_time_limit=config.MIC_PHRASE_TIME_LIMIT,
                        )
                        self._listening = False
                        if self._running and not self._paused:
                            self._process_audio(audio)
                    except sr.WaitTimeoutError:
                        self._listening = False
                        continue
                    except Exception as exc:
                        logger.error("Voice input error: %s", exc)
                        self._listening = False
                        time.sleep(0.5)
        except Exception as exc:
            logger.error("Microphone unavailable: %s", exc)
            self._running = False
            self._listening = False
            if self._on_error:
                try:
                    self._on_error(str(exc))
                except Exception:
                    pass

    def _process_audio(self, audio: sr.AudioData):
        if self._paused or not self._running:
            return

        self._update_volume(audio)

        if self._on_transcript:
            self._on_transcript("Processing speech...", True)

        try:
            text = self._recognizer.recognize_google(audio)
            if not text or not text.strip():
                return
            logger.info("Voice recognition received utterance (%d chars)", len(text))
            if self._on_transcript:
                self._on_transcript(text, True)
            self._audio_queue.put(text)
        except sr.UnknownValueError:
            if self._on_transcript:
                self._on_transcript("Could not understand audio. Please try again.", True)
        except sr.RequestError as exc:
            logger.error("Speech recognition service error: %s", exc)
            if self._on_error:
                self._on_error("Speech recognition service is unreachable. Check internet connection or type your command.")

    def _update_volume(self, audio: sr.AudioData):
        try:
            data = struct.unpack_from(f"{len(audio.frame_data) // 2}h", audio.frame_data)
            if data:
                rms = (sum(sample * sample for sample in data) / len(data)) ** 0.5
                self._volume = min(1.0, rms / 5000.0)
                if self._on_volume:
                    self._on_volume(self._volume)
        except Exception:
            pass

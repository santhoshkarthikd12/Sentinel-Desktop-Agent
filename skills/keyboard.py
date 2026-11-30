import logging

import pyautogui

import config

logger = logging.getLogger("sentinel.skills.keyboard")


class TypingError(Exception):
    pass


pyautogui.FAILSAFE = True


def type_text(text: str) -> str:
    if not text:
        raise TypingError("No text to type.")
    pyautogui.write(text, interval=config.TYPE_INTERVAL)
    return "Typed it."


def press(key: str):
    pyautogui.press(key)


def hotkey(*keys):
    pyautogui.hotkey(*keys)

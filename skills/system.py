import logging
import os
import subprocess
import time

import pyautogui

import config

logger = logging.getLogger("sentinel.skills.system")


class SkillError(Exception):
    pass


def is_allowed_app(app_name: str) -> bool:
    key = (app_name or "").strip().lower()
    return key in config.SAFE_APP_PATHS or key in config.WEB_APPS


def _resolve_allowed_app_command(app_name: str) -> str:
    key = (app_name or "").strip().lower()
    if key not in config.SAFE_APP_PATHS:
        raise SkillError(f"Application '{app_name}' is not in the allowed applications list.")
    return config.SAFE_APP_PATHS[key]


def open_app(app_name: str) -> str:
    if not app_name or not app_name.strip():
        raise SkillError("No application name given.")
    key = app_name.strip().lower()

    if key in config.WEB_APPS:
        from skills.browser import open_url
        open_url(config.WEB_APPS[key])
        return f"Opening {app_name}."

    command = _resolve_allowed_app_command(app_name)

    # Windows Settings URI is an allowlisted system URI; all other entries are executables
    if command == "ms-settings:":
        try:
            os.startfile(command)
            return "Opening Settings."
        except OSError as exc:
            raise SkillError(f"Could not open Settings: {exc}") from exc

    try:
        subprocess.Popen([command], shell=False)
        return f"Opening {app_name}."
    except FileNotFoundError:
        try:
            # Some Windows GUI apps registered in App Paths resolve via os.startfile without shell
            os.startfile(command)
            return f"Opening {app_name}."
        except OSError as exc:
            raise SkillError(f"Could not open {app_name}: {exc}") from exc
    except OSError as exc:
        raise SkillError(f"Could not open {app_name}: {exc}") from exc


def _resolve_process_name(app_name: str) -> str:
    command = _resolve_allowed_app_command(app_name)
    if command.endswith(":"):
        raise SkillError(f"Closing '{app_name}' is not supported.")
    name = os.path.basename(command)
    if not name.lower().endswith(".exe"):
        name += ".exe"
    return name


def close_app(app_name: str) -> str:
    if not app_name or not app_name.strip():
        raise SkillError("No application name given.")
    key = app_name.strip().lower()

    if key in config.WEB_APPS:
        from skills.browser import browser_tab
        browser_tab("close")
        return f"Closed {app_name}."

    process_name = _resolve_process_name(app_name)
    try:
        result = subprocess.run(
            ["taskkill", "/IM", process_name, "/F"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            return f"Closed {app_name}."
        raise SkillError(f"{app_name} does not appear to be running.")
    except SkillError:
        raise
    except Exception as exc:
        raise SkillError(f"Could not close {app_name}: {exc}") from exc


def open_and_type(app_name: str, text: str) -> str:
    key = (app_name or "").strip().lower()
    if key not in config.TEXT_ENTRY_APPS:
        raise SkillError(
            f"Automated typing after launch is restricted to: {', '.join(sorted(config.TEXT_ENTRY_APPS))}."
        )
    open_app(app_name)
    time.sleep(config.APP_LAUNCH_TO_TYPE_DELAY)
    try:
        from skills.keyboard import type_text as kb_type
        kb_type(text)
    except Exception as exc:
        raise SkillError(f"Opened {app_name}, but could not type: {exc}") from exc
    return f"Opened {app_name} and typed your text."


def shutdown() -> str:
    try:
        subprocess.run(["shutdown", "/s", "/t", "3"], check=True, timeout=5)
        return "Shutting down the system in 3 seconds."
    except Exception as exc:
        raise SkillError(f"Could not shut down: {exc}") from exc


def restart() -> str:
    try:
        subprocess.run(["shutdown", "/r", "/t", "3"], check=True, timeout=5)
        return "Restarting the system in 3 seconds."
    except Exception as exc:
        raise SkillError(f"Could not restart: {exc}") from exc


def sleep() -> str:
    try:
        subprocess.run(
            ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"],
            check=True,
            timeout=5,
        )
        return "Putting the system to sleep."
    except Exception as exc:
        raise SkillError(f"Could not sleep: {exc}") from exc


def lock_pc() -> str:
    try:
        subprocess.run(
            ["rundll32.exe", "user32.dll,LockWorkStation"],
            check=True,
            timeout=5,
        )
        return "Locking the workstation."
    except Exception as exc:
        raise SkillError(f"Could not lock workstation: {exc}") from exc


def take_screenshot() -> str:
    try:
        screenshot_dir = os.path.join(os.path.expanduser("~"), "Pictures", "SENTINEL Screenshots")
        os.makedirs(screenshot_dir, exist_ok=True)
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        safe_path = os.path.join(screenshot_dir, f"screenshot_{timestamp}.png")
        pyautogui.screenshot(safe_path)
        return f"Screenshot saved to {safe_path}."
    except Exception as exc:
        raise SkillError(f"Could not take screenshot: {exc}") from exc


def clipboard_copy(text: str) -> str:
    if not text:
        raise SkillError("No text to copy.")
    try:
        import pyperclip
        pyperclip.copy(text)
        return "Copied to clipboard."
    except ImportError:
        try:
            subprocess.run(["clip"], input=text.strip(), text=True, check=True, timeout=5)
            return "Copied to clipboard."
        except Exception as exc:
            raise SkillError(f"Could not copy: {exc}") from exc


def clipboard_paste() -> str:
    try:
        import pyperclip
        text = pyperclip.paste()
        from skills.keyboard import type_text as kb_type
        kb_type(text)
        return "Pasted from clipboard."
    except ImportError:
        from skills.keyboard import hotkey
        hotkey("ctrl", "v")
        return "Pasted from clipboard."


def volume_up(amount: int = 10) -> str:
    amount = max(1, min(100, int(amount)))
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        volume = cast(interface, POINTER(IAudioEndpointVolume))
        current = volume.GetMasterVolumeLevelScalar()
        new_vol = min(1.0, current + amount / 100.0)
        volume.SetMasterVolumeLevelScalar(new_vol, None)
        return f"Volume set to {int(new_vol * 100)}%."
    except Exception as exc:
        raise SkillError(f"Could not change volume: {exc}") from exc


def volume_down(amount: int = 10) -> str:
    amount = max(1, min(100, int(amount)))
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        volume = cast(interface, POINTER(IAudioEndpointVolume))
        current = volume.GetMasterVolumeLevelScalar()
        new_vol = max(0.0, current - amount / 100.0)
        volume.SetMasterVolumeLevelScalar(new_vol, None)
        return f"Volume set to {int(new_vol * 100)}%."
    except Exception as exc:
        raise SkillError(f"Could not change volume: {exc}") from exc


def mute() -> str:
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        volume = cast(interface, POINTER(IAudioEndpointVolume))
        volume.SetMute(1, None)
        return "System muted."
    except Exception:
        from skills.keyboard import press
        press("volumemute")
        return "System muted."


def set_brightness(level: int = 50) -> str:
    level = max(0, min(100, int(level)))
    try:
        import screen_brightness_control as sbc
        sbc.set_brightness(level)
        return f"Brightness set to {level}%."
    except ImportError:
        raise SkillError("screen_brightness_control is not installed.")
    except Exception as exc:
        raise SkillError(f"Could not set brightness: {exc}") from exc

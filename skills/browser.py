import logging
import subprocess
import time
import urllib.parse
import webbrowser

import pyautogui

import config

logger = logging.getLogger("sentinel.skills.browser")


class BrowserError(Exception):
    pass


def validate_http_url(raw_url: str) -> str:
    """Validate and normalize an HTTP/HTTPS URL, rejecting unsafe schemes."""
    if not raw_url or not isinstance(raw_url, str):
        raise BrowserError("No URL given.")

    cleaned = raw_url.strip()
    if not cleaned or any(ch.isspace() or ord(ch) < 32 for ch in cleaned):
        raise BrowserError("Invalid URL characters.")
    if cleaned.startswith("-"):
        raise BrowserError("Invalid URL.")

    # Reject explicit non-HTTP(S) schemes such as javascript:, file:, data:, vbscript:
    if ":" in cleaned.split("/")[0]:
        parsed_initial = urllib.parse.urlparse(cleaned)
        if parsed_initial.scheme.lower() not in ("http", "https"):
            raise BrowserError(f"Blocked unsupported URL scheme: {parsed_initial.scheme or 'unknown'}.")
    else:
        cleaned = "https://" + cleaned

    parsed = urllib.parse.urlparse(cleaned)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise BrowserError(f"Blocked unsupported URL scheme: {scheme}.")
    if not parsed.netloc or "." not in parsed.netloc and parsed.hostname not in ("localhost",):
        raise BrowserError("Invalid website host.")

    return urllib.parse.urlunparse(
        (scheme, parsed.netloc, parsed.path, parsed.params, parsed.query, parsed.fragment)
    )


def open_browser(browser_name: str = None) -> str:
    browser_name = browser_name or config.DEFAULT_BROWSER
    try:
        webbrowser.open("about:blank")
        return f"Opening {browser_name}."
    except webbrowser.Error as exc:
        raise BrowserError(f"Could not open browser: {exc}") from exc


def open_url(url: str) -> str:
    safe_url = validate_http_url(url)
    try:
        webbrowser.open(safe_url)
        return f"Opening {safe_url}."
    except webbrowser.Error as exc:
        raise BrowserError(f"Could not open URL: {exc}") from exc


def search_web(query: str, engine: str = "google") -> str:
    if not query or not query.strip():
        raise BrowserError("No search query given.")
    engines = {
        "google": "https://www.google.com/search?q={}",
        "bing": "https://www.bing.com/search?q={}",
        "duckduckgo": "https://duckduckgo.com/?q={}",
    }
    chosen_engine = (engine or "google").strip().lower()
    if chosen_engine not in engines:
        chosen_engine = "google"
    url = engines[chosen_engine].format(urllib.parse.quote_plus(query.strip()))
    try:
        webbrowser.open(url)
        return f"Searching {chosen_engine.title()} for {query.strip()}."
    except webbrowser.Error as exc:
        raise BrowserError(f"Could not search web: {exc}") from exc


def play_youtube(query: str) -> str:
    if not query or not query.strip():
        raise BrowserError("No video name given.")
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query.strip())
    try:
        webbrowser.open(url)
        return f"Searching YouTube for {query.strip()}."
    except webbrowser.Error as exc:
        raise BrowserError(f"Could not open YouTube: {exc}") from exc


def browser_navigate(direction: str) -> str:
    if direction == "back":
        pyautogui.hotkey("alt", "left")
        return "Navigated back."
    if direction == "forward":
        pyautogui.hotkey("alt", "right")
        return "Navigated forward."
    raise BrowserError(f"Unknown navigation direction: {direction}")


def browser_refresh() -> str:
    pyautogui.press("f5")
    return "Page refreshed."


def browser_stop() -> str:
    pyautogui.press("escape")
    return "Page load stopped."


def browser_scroll(direction: str, amount: int = 1) -> str:
    amount = max(1, min(20, int(amount)))
    if direction == "up":
        for _ in range(amount):
            pyautogui.press("pageup")
        return f"Scrolled up {amount} page(s)."
    if direction == "down":
        for _ in range(amount):
            pyautogui.press("pagedown")
        return f"Scrolled down {amount} page(s)."
    if direction == "top":
        pyautogui.hotkey("ctrl", "home")
        return "Scrolled to top."
    if direction == "bottom":
        pyautogui.hotkey("ctrl", "end")
        return "Scrolled to bottom."
    raise BrowserError(f"Unknown scroll direction: {direction}")


def browser_zoom(level: str) -> str:
    if level == "in":
        pyautogui.hotkey("ctrl", "add")
        return "Zoomed in."
    if level == "out":
        pyautogui.hotkey("ctrl", "subtract")
        return "Zoomed out."
    if level == "reset":
        pyautogui.hotkey("ctrl", "0")
        return "Zoom reset to default."
    raise BrowserError(f"Unknown zoom level: {level}")


def browser_tab(action: str) -> str:
    if action == "new":
        pyautogui.hotkey("ctrl", "t")
        return "New tab opened."
    if action == "close":
        pyautogui.hotkey("ctrl", "w")
        return "Tab closed."
    if action == "next":
        pyautogui.hotkey("ctrl", "tab")
        return "Switched to next tab."
    if action == "previous":
        pyautogui.hotkey("ctrl", "shift", "tab")
        return "Switched to previous tab."
    if action == "reopen":
        pyautogui.hotkey("ctrl", "shift", "t")
        return "Reopened last closed tab."
    raise BrowserError(f"Unknown tab action: {action}")


def browser_find(text: str = "") -> str:
    pyautogui.hotkey("ctrl", "f")
    if text:
        time.sleep(0.3)
        pyautogui.write(text, interval=config.TYPE_INTERVAL)
        pyautogui.press("enter")
        return "Searching on page."
    return "Find bar opened."


def browser_bookmark() -> str:
    pyautogui.hotkey("ctrl", "d")
    time.sleep(0.3)
    pyautogui.press("enter")
    return "Page bookmarked."


def browser_history() -> str:
    pyautogui.hotkey("ctrl", "h")
    return "History opened."


def browser_downloads() -> str:
    pyautogui.hotkey("ctrl", "j")
    return "Downloads opened."


def browser_fullscreen() -> str:
    pyautogui.press("f11")
    return "Toggled fullscreen."


def browser_go_home() -> str:
    pyautogui.hotkey("alt", "home")
    return "Went to homepage."


def browser_print() -> str:
    pyautogui.hotkey("ctrl", "p")
    return "Print dialog opened."


def browser_save() -> str:
    pyautogui.hotkey("ctrl", "s")
    return "Save dialog opened."


def browser_devtools() -> str:
    pyautogui.press("f12")
    return "Developer tools toggled."


def browser_reload_hard() -> str:
    pyautogui.hotkey("ctrl", "shift", "r")
    return "Hard reload performed."


def browser_incognito() -> str:
    pyautogui.hotkey("ctrl", "shift", "n")
    return "Incognito window opened."


def browser_new_window() -> str:
    pyautogui.hotkey("ctrl", "n")
    return "New browser window opened."


def browser_close_window() -> str:
    pyautogui.hotkey("ctrl", "shift", "w")
    return "Current window closed."


def browser_clear_browsing_data() -> str:
    pyautogui.hotkey("ctrl", "shift", "delete")
    return "Opened browser clear-data dialog."


def browser_click(button: str = "left") -> str:
    if button == "right":
        pyautogui.rightClick()
    elif button == "middle":
        pyautogui.middleClick()
    else:
        pyautogui.click()
    return "Clicked."


def web_app_launch(url: str, browser: str = None) -> str:
    browser = (browser or config.DEFAULT_BROWSER).strip().lower()
    safe_url = validate_http_url(url)
    try:
        if browser == "chrome":
            subprocess.Popen(["chrome", "--new-window", "--", safe_url], shell=False)
        elif browser == "edge":
            subprocess.Popen(["msedge", "--new-window", "--", safe_url], shell=False)
        else:
            webbrowser.open(safe_url)
        return f"Launching {safe_url}."
    except Exception as exc:
        raise BrowserError(f"Could not launch web app: {exc}") from exc


def browser_switch_tab(tab_index: int = None) -> str:
    if tab_index is not None and 1 <= tab_index <= 8:
        pyautogui.hotkey("ctrl", str(tab_index))
        return f"Switched to tab {tab_index}."
    if tab_index == 9:
        pyautogui.hotkey("ctrl", "9")
        return "Switched to last tab."
    pyautogui.hotkey("ctrl", "tab")
    return "Cycled to next tab."


def browser_duplicate_tab() -> str:
    pyautogui.hotkey("ctrl", "d")
    time.sleep(0.1)
    pyautogui.hotkey("ctrl", "c")
    time.sleep(0.1)
    pyautogui.hotkey("ctrl", "t")
    time.sleep(0.2)
    pyautogui.hotkey("ctrl", "v")
    pyautogui.press("enter")
    return "Duplicated current tab."


def browser_pip_mode() -> str:
    pyautogui.hotkey("ctrl", "p")
    return "Toggled picture-in-picture mode."


def browser_reader_mode() -> str:
    pyautogui.press("f9")
    return "Toggled reader mode."


def browser_mute_tab() -> str:
    pyautogui.hotkey("ctrl", "m")
    return "Toggled tab mute."


def browser_switch_profile(profile_num: int = 1) -> str:
    profile_num = max(1, min(10, int(profile_num)))
    pyautogui.hotkey("ctrl", "shift", "m")
    time.sleep(0.3)
    for _ in range(profile_num - 1):
        pyautogui.press("down")
    pyautogui.press("enter")
    return f"Switched to profile {profile_num}."


def browser_show_source() -> str:
    pyautogui.hotkey("ctrl", "u")
    return "Page source opened."


def browser_clear_cache() -> str:
    pyautogui.hotkey("ctrl", "shift", "delete")
    return "Opened browser clear-data dialog."

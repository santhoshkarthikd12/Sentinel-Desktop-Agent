import os
import logging

logger = logging.getLogger("sentinel.config")

# --------------------------------------------------------------------------
# Gemini / LLM settings
# --------------------------------------------------------------------------
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
GEMINI_FALLBACK_MODELS = [
    "gemini-3.5-flash",
    "gemini-flash-latest",
    "gemini-3.1-flash-lite",
]
GEMINI_KEY_URL = "https://aistudio.google.com/apikey"
GEMINI_DOCS_URL = "https://ai.google.dev/gemini-api/docs/api-key"

GEMINI_TIMEOUT = 60
ROUTING_TEMPERATURE = 0
CHAT_TEMPERATURE = 0.7
MAX_JSON_RETRIES = 3

# --------------------------------------------------------------------------
# Voice / Speech settings
# --------------------------------------------------------------------------
VOICE_INPUT_ENABLED = True
VOICE_OUTPUT_ENABLED = True

WAKE_WORD = "sentinel"
SLEEP_WORD = "sentinel rest"

TTS_RATE = 165
TTS_VOLUME = 1.0
TTS_VOICE_INDEX = 0
TTS_SENTENCE_PAUSE = 0.15

MIC_ENERGY_THRESHOLD = 300
MIC_PAUSE_THRESHOLD = 0.8
MIC_TIMEOUT = 2
MIC_PHRASE_TIME_LIMIT = 15
MIC_DEVICE_INDEX = None
MIC_SAMPLE_RATE = 16000
MIC_CHUNK = 1024
MIC_ADJUST_INTERVAL = 15

# --------------------------------------------------------------------------
# Explicit application allowlist (no arbitrary shell or script interpreters)
# --------------------------------------------------------------------------
SAFE_APP_PATHS = {
    "chrome": "chrome",
    "google chrome": "chrome",
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "paint": "mspaint.exe",
    "word": "winword",
    "excel": "excel",
    "vscode": "code",
    "visual studio code": "code",
    "spotify": "spotify",
    "vlc": "vlc",
    "obs": "obs64",
    "settings": "ms-settings:",
    "control panel": "control",
    "discord": "discord",
    "slack": "slack",
    "outlook": "outlook",
}

# Only safe non-shell editors may receive automated typing after launch
TEXT_ENTRY_APPS = {"notepad"}

WEB_APPS = {
    "youtube": "https://youtube.com",
    "whatsapp": "https://web.whatsapp.com",
    "gmail": "https://mail.google.com",
    "facebook": "https://facebook.com",
    "instagram": "https://instagram.com",
    "twitter": "https://twitter.com",
    "x": "https://x.com",
    "netflix": "https://netflix.com",
    "amazon": "https://amazon.com",
    "linkedin": "https://linkedin.com",
    "reddit": "https://reddit.com",
    "github": "https://github.com",
    "maps": "https://maps.google.com",
    "google maps": "https://maps.google.com",
    "drive": "https://drive.google.com",
    "google drive": "https://drive.google.com",
}

DEFAULT_BROWSER = "chrome"
APP_LAUNCH_TO_TYPE_DELAY = 1.5
TYPE_INTERVAL = 0.02

# --------------------------------------------------------------------------
# Supported actions and confirmation gates
# --------------------------------------------------------------------------
SUPPORTED_ACTIONS = [
    "open_app",
    "close_app",
    "open_and_type",
    "type_text",
    "search_web",
    "play_youtube",
    "open_url",
    "browser_back",
    "browser_forward",
    "browser_refresh",
    "browser_stop",
    "browser_scroll",
    "browser_zoom",
    "browser_tab",
    "browser_find",
    "browser_bookmark",
    "browser_history",
    "browser_downloads",
    "browser_fullscreen",
    "browser_go_home",
    "browser_print",
    "browser_save",
    "browser_devtools",
    "browser_reload_hard",
    "browser_incognito",
    "browser_new_window",
    "browser_close_window",
    "browser_clear_browsing_data",
    "browser_click",
    "web_app_launch",
    "browser_switch_tab",
    "browser_duplicate_tab",
    "browser_pip",
    "browser_reader",
    "browser_mute_tab",
    "browser_profile",
    "browser_show_source",
    "browser_clear_cache",
    "shutdown",
    "restart",
    "sleep",
    "lock_pc",
    "screenshot",
    "clipboard_copy",
    "clipboard_paste",
    "volume_up",
    "volume_down",
    "mute",
    "brightness_set",
    "conversation",
]

CONFIRMATION_REQUIRED_ACTIONS = {
    "shutdown",
    "restart",
    "sleep",
    "lock_pc",
    "close_app",
    "browser_clear_browsing_data",
    "browser_clear_cache",
}

# --------------------------------------------------------------------------
# Dashboard / UI settings (minimal professional desktop palette)
# --------------------------------------------------------------------------
DASHBOARD_TITLE = "Sentinel - Desktop Voice Assistant"
DASHBOARD_THEME = "dark"
DASHBOARD_COLOR_THEME = "dark-blue"

COLOR_ACCENT = "#38bdf8"
COLOR_ACCENT_HOVER = "#7dd3fc"
COLOR_DARK_BG = "#0f1419"
COLOR_DARK_PANEL = "#161d26"
COLOR_DARK_SURFACE = "#1c2530"
COLOR_BORDER = "#263241"
COLOR_TEXT_PRIMARY = "#e2e8f0"
COLOR_TEXT_SECONDARY = "#94a3b8"
COLOR_SUCCESS = "#34d399"
COLOR_WARNING = "#fbbf24"
COLOR_ERROR = "#f87171"

COLOR_STATUS_ONLINE = "#34d399"
COLOR_STATUS_LISTENING = "#38bdf8"
COLOR_STATUS_THINKING = "#a78bfa"
COLOR_STATUS_EXECUTING = "#fbbf24"
COLOR_STATUS_DONE = "#34d399"

PANEL_CORNER_RADIUS = 10
BUTTON_CORNER_RADIUS = 8
FONT_FAMILY = "Segoe UI"
FONT_MONO = "Cascadia Code"

MONITOR_REFRESH_MS = 2000
ANIMATION_FRAME_MS = 33


def detect_microphone() -> int | None:
    """Return the first real microphone device index, or None if unavailable."""
    try:
        import speech_recognition as sr

        blocked = (
            "sound mapper",
            "stereo mix",
            "primary sound capture driver",
            "pc speaker",
            "virtual",
            "loopback",
        )
        names = list(sr.Microphone.list_microphone_names())
        filtered = [
            (i, name) for i, name in enumerate(names)
            if not any(b in name.lower() for b in blocked)
        ]

        for i, name in filtered:
            if "microphone" in name.lower():
                logger.info("Auto-detected microphone [%d]: %s", i, name)
                return i

        for i, name in filtered:
            lower = name.lower()
            if "mic" in lower or "input" in lower:
                logger.info("Auto-detected microphone [%d]: %s", i, name)
                return i

        if filtered:
            i, name = filtered[0]
            logger.info("Using first non-blocked audio device [%d]: %s", i, name)
            return i

        return None
    except Exception as exc:
        logger.warning("Microphone detection failed: %s", exc)
        return None


# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
LOG_DIR = os.path.join(BASE_DIR, "logs")
SKILLS_DIR = os.path.join(BASE_DIR, "skills")

os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "sentinel.log")

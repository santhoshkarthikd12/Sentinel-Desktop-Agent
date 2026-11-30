import logging
from dataclasses import dataclass, field

import brain
import config
from skills import browser, keyboard, system as sys_skills

logger = logging.getLogger("sentinel.router")


@dataclass
class RouteOutcome:
    reply: str
    requires_confirmation: bool = False
    pending_action: str = ""
    pending_params: dict = field(default_factory=dict)
    confirmation_prompt: str = ""
    action_executed: str = "conversation"
    success: bool = True


def _handle_open_app(params: dict) -> str:
    return sys_skills.open_app(params.get("app", ""))


def _handle_close_app(params: dict) -> str:
    return sys_skills.close_app(params.get("app", ""))


def _handle_open_and_type(params: dict) -> str:
    return sys_skills.open_and_type(params.get("app", ""), params.get("text", ""))


def _handle_type_text(params: dict) -> str:
    return keyboard.type_text(params.get("text", ""))


def _handle_search_web(params: dict) -> str:
    return browser.search_web(params.get("query", ""), params.get("engine", "google"))


def _handle_play_youtube(params: dict) -> str:
    return browser.play_youtube(params.get("query", ""))


def _handle_open_url(params: dict) -> str:
    return browser.open_url(params.get("url", ""))


def _handle_browser_back(params: dict) -> str:
    return browser.browser_navigate("back")


def _handle_browser_forward(params: dict) -> str:
    return browser.browser_navigate("forward")


def _handle_browser_refresh(params: dict) -> str:
    return browser.browser_refresh()


def _handle_browser_stop(params: dict) -> str:
    return browser.browser_stop()


def _handle_browser_scroll(params: dict) -> str:
    return browser.browser_scroll(params.get("direction", "down"), params.get("amount", 1))


def _handle_browser_zoom(params: dict) -> str:
    return browser.browser_zoom(params.get("level", "in"))


def _handle_browser_tab(params: dict) -> str:
    return browser.browser_tab(params.get("action", "new"))


def _handle_browser_find(params: dict) -> str:
    return browser.browser_find(params.get("text", ""))


def _handle_browser_bookmark(params: dict) -> str:
    return browser.browser_bookmark()


def _handle_browser_history(params: dict) -> str:
    return browser.browser_history()


def _handle_browser_downloads(params: dict) -> str:
    return browser.browser_downloads()


def _handle_browser_fullscreen(params: dict) -> str:
    return browser.browser_fullscreen()


def _handle_browser_go_home(params: dict) -> str:
    return browser.browser_go_home()


def _handle_browser_print(params: dict) -> str:
    return browser.browser_print()


def _handle_browser_save(params: dict) -> str:
    return browser.browser_save()


def _handle_browser_devtools(params: dict) -> str:
    return browser.browser_devtools()


def _handle_browser_reload_hard(params: dict) -> str:
    return browser.browser_reload_hard()


def _handle_browser_incognito(params: dict) -> str:
    return browser.browser_incognito()


def _handle_browser_new_window(params: dict) -> str:
    return browser.browser_new_window()


def _handle_browser_close_window(params: dict) -> str:
    return browser.browser_close_window()


def _handle_browser_clear_browsing_data(params: dict) -> str:
    return browser.browser_clear_browsing_data()


def _handle_browser_click(params: dict) -> str:
    return browser.browser_click(params.get("button", "left"))


def _handle_web_app_launch(params: dict) -> str:
    return browser.web_app_launch(params.get("url", ""), params.get("browser", ""))


def _handle_browser_switch_tab(params: dict) -> str:
    return browser.browser_switch_tab(params.get("tab_index"))


def _handle_browser_duplicate_tab(params: dict) -> str:
    return browser.browser_duplicate_tab()


def _handle_browser_pip(params: dict) -> str:
    return browser.browser_pip_mode()


def _handle_browser_reader(params: dict) -> str:
    return browser.browser_reader_mode()


def _handle_browser_mute_tab(params: dict) -> str:
    return browser.browser_mute_tab()


def _handle_browser_profile(params: dict) -> str:
    return browser.browser_switch_profile(params.get("profile", 1))


def _handle_browser_show_source(params: dict) -> str:
    return browser.browser_show_source()


def _handle_browser_clear_cache(params: dict) -> str:
    return browser.browser_clear_cache()


def _handle_shutdown(params: dict) -> str:
    return sys_skills.shutdown()


def _handle_restart(params: dict) -> str:
    return sys_skills.restart()


def _handle_sleep(params: dict) -> str:
    return sys_skills.sleep()


def _handle_lock_pc(params: dict) -> str:
    return sys_skills.lock_pc()


def _handle_screenshot(params: dict) -> str:
    return sys_skills.take_screenshot()


def _handle_clipboard_copy(params: dict) -> str:
    return sys_skills.clipboard_copy(params.get("text", ""))


def _handle_clipboard_paste(params: dict) -> str:
    return sys_skills.clipboard_paste()


def _handle_volume_up(params: dict) -> str:
    return sys_skills.volume_up(params.get("amount", 10))


def _handle_volume_down(params: dict) -> str:
    return sys_skills.volume_down(params.get("amount", 10))


def _handle_mute(params: dict) -> str:
    return sys_skills.mute()


def _handle_brightness_set(params: dict) -> str:
    return sys_skills.set_brightness(params.get("level", 50))


_DISPATCH_TABLE = {
    "open_app": _handle_open_app,
    "close_app": _handle_close_app,
    "open_and_type": _handle_open_and_type,
    "type_text": _handle_type_text,
    "search_web": _handle_search_web,
    "play_youtube": _handle_play_youtube,
    "open_url": _handle_open_url,
    "browser_back": _handle_browser_back,
    "browser_forward": _handle_browser_forward,
    "browser_refresh": _handle_browser_refresh,
    "browser_stop": _handle_browser_stop,
    "browser_scroll": _handle_browser_scroll,
    "browser_zoom": _handle_browser_zoom,
    "browser_tab": _handle_browser_tab,
    "browser_find": _handle_browser_find,
    "browser_bookmark": _handle_browser_bookmark,
    "browser_history": _handle_browser_history,
    "browser_downloads": _handle_browser_downloads,
    "browser_fullscreen": _handle_browser_fullscreen,
    "browser_go_home": _handle_browser_go_home,
    "browser_print": _handle_browser_print,
    "browser_save": _handle_browser_save,
    "browser_devtools": _handle_browser_devtools,
    "browser_reload_hard": _handle_browser_reload_hard,
    "browser_incognito": _handle_browser_incognito,
    "browser_new_window": _handle_browser_new_window,
    "browser_close_window": _handle_browser_close_window,
    "browser_clear_browsing_data": _handle_browser_clear_browsing_data,
    "browser_click": _handle_browser_click,
    "web_app_launch": _handle_web_app_launch,
    "browser_switch_tab": _handle_browser_switch_tab,
    "browser_duplicate_tab": _handle_browser_duplicate_tab,
    "browser_pip": _handle_browser_pip,
    "browser_reader": _handle_browser_reader,
    "browser_mute_tab": _handle_browser_mute_tab,
    "browser_profile": _handle_browser_profile,
    "browser_show_source": _handle_browser_show_source,
    "browser_clear_cache": _handle_browser_clear_cache,
    "shutdown": _handle_shutdown,
    "restart": _handle_restart,
    "sleep": _handle_sleep,
    "lock_pc": _handle_lock_pc,
    "screenshot": _handle_screenshot,
    "clipboard_copy": _handle_clipboard_copy,
    "clipboard_paste": _handle_clipboard_paste,
    "volume_up": _handle_volume_up,
    "volume_down": _handle_volume_down,
    "mute": _handle_mute,
    "brightness_set": _handle_brightness_set,
}


def describe_confirmation(action: str, params: dict) -> str:
    if action == "shutdown":
        return "Shut down the computer?"
    if action == "restart":
        return "Restart the computer?"
    if action == "sleep":
        return "Put the computer to sleep?"
    if action == "lock_pc":
        return "Lock the workstation?"
    if action == "close_app":
        app_name = params.get("app", "this application")
        return f"Force close {app_name}?"
    if action == "browser_clear_browsing_data":
        return "Open and confirm clearing browser data?"
    if action == "browser_clear_cache":
        return "Clear browser cache?"
    return f"Execute {action}?"


def execute_action(action: str, params: dict) -> RouteOutcome:
    handler = _DISPATCH_TABLE.get(action)
    if handler is None:
        logger.warning("Rejected unknown action: %s", action)
        return RouteOutcome(
            reply="That action is not supported.",
            action_executed=action,
            success=False,
        )

    try:
        reply = handler(params)
        logger.info("Action executed: %s -> ok", action)
        return RouteOutcome(reply=reply, action_executed=action, success=True)
    except Exception as exc:
        logger.warning("Action failed: %s -> %s", action, exc)
        return RouteOutcome(reply=str(exc), action_executed=action, success=False)


async def route_input(user_text: str) -> RouteOutcome:
    if not user_text or not user_text.strip():
        return RouteOutcome(reply="No command received.", success=False)

    user_text = user_text.strip()
    action_json = await brain.classify(user_text)
    action = action_json.get("action", "conversation")
    params = action_json.get("params", {})

    logger.info("Classified intent: %s", action)

    if action == "conversation":
        reply = await brain.chat(user_text)
        return RouteOutcome(reply=reply, action_executed="conversation", success=True)

    if action not in _DISPATCH_TABLE:
        reply = await brain.chat(user_text)
        return RouteOutcome(reply=reply, action_executed="conversation", success=True)

    if action in config.CONFIRMATION_REQUIRED_ACTIONS:
        if action == "close_app":
            app_name = params.get("app", "")
            if not sys_skills.is_allowed_app(app_name):
                return RouteOutcome(
                    reply=f"'{app_name or 'unknown'}' is not in the allowed applications list.",
                    action_executed=action,
                    success=False,
                )
        prompt = describe_confirmation(action, params)
        return RouteOutcome(
            reply=f"Confirmation required: {prompt} Click Confirm or say 'confirm' to proceed, or 'cancel' to abort.",
            requires_confirmation=True,
            pending_action=action,
            pending_params=params,
            confirmation_prompt=prompt,
            action_executed=action,
            success=True,
        )

    return execute_action(action, params)


async def handle_input(user_text: str) -> str:
    outcome = await route_input(user_text)
    return outcome.reply

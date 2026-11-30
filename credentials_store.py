import logging
import os
from typing import Optional, Tuple

logger = logging.getLogger("sentinel.credentials")

SERVICE_NAME = "sentinel-desktop-agent"
ACCOUNT_NAME = "gemini_api_key"

_session_key: Optional[str] = None


def _get_keyring_backend():
    try:
        import keyring
        backend = keyring.get_keyring()
        backend_name = type(backend).__name__
        module_name = type(backend).__module__
        # Reject insecure plaintext or null backends
        if "Plaintext" in backend_name or "Null" in backend_name or "fail" in module_name.lower():
            return None, f"{backend_name} (insecure/unavailable)"
        return keyring, backend_name
    except Exception as exc:
        logger.warning("OS credential backend unavailable: %s", exc)
        return None, "Unavailable"


def get_storage_status() -> Tuple[bool, str]:
    """Return (is_secure_available, human_readable_backend_name)."""
    kr, name = _get_keyring_backend()
    if kr is None:
        return False, name
    if "WinVault" in name:
        return True, "Windows Credential Manager"
    if "Keychain" in name:
        return True, "macOS Keychain"
    if "SecretService" in name or "KWallet" in name:
        return True, f"Linux Keyring ({name})"
    return True, name


def mask_api_key(key: Optional[str]) -> str:
    if not key:
        return "Not configured"
    cleaned = key.strip()
    if len(cleaned) <= 8:
        return "****"
    return f"{cleaned[:4]}...{cleaned[-4:]}"


def get_api_key() -> Optional[str]:
    """Return the active Gemini API key from session memory, OS vault, or env."""
    if _session_key:
        return _session_key

    kr, _ = _get_keyring_backend()
    if kr is not None:
        try:
            stored = kr.get_password(SERVICE_NAME, ACCOUNT_NAME)
            if stored and stored.strip():
                return stored.strip()
        except Exception as exc:
            logger.warning("Failed to read credential from OS vault: %s", exc)

    env_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if env_key:
        return env_key
    return None


def save_api_key(api_key: str, session_only: bool = False) -> Tuple[bool, str]:
    """Store the API key in OS credential storage, or session memory when requested.

    Never writes plaintext keys to disk files.
    """
    global _session_key
    cleaned = (api_key or "").strip()
    if not cleaned:
        return False, "API key cannot be empty."

    if session_only:
        _session_key = cleaned
        return True, "Stored in memory for this session only (not saved to disk)."

    kr, backend_name = _get_keyring_backend()
    if kr is None:
        return False, (
            f"Secure OS credential storage is unavailable ({backend_name}). "
            "Choose session-only mode to keep the key in memory without writing plaintext to disk."
        )

    try:
        kr.set_password(SERVICE_NAME, ACCOUNT_NAME, cleaned)
        _session_key = cleaned
        _, friendly = get_storage_status()
        return True, f"Saved securely in {friendly}."
    except Exception as exc:
        logger.warning("Could not write to OS credential store: %s", exc)
        return False, "Could not save key to OS credential storage."


def remove_api_key() -> Tuple[bool, str]:
    """Remove the stored API key from session memory and OS credential storage."""
    global _session_key
    _session_key = None

    kr, _ = _get_keyring_backend()
    if kr is not None:
        try:
            existing = kr.get_password(SERVICE_NAME, ACCOUNT_NAME)
            if existing is not None:
                kr.delete_password(SERVICE_NAME, ACCOUNT_NAME)
        except Exception as exc:
            logger.warning("Failed to remove key from OS credential store: %s", exc)
            return False, "Cleared session key, but could not remove entry from OS credential store."

    return True, "API key removed."


def validate_api_key_format(api_key: str) -> Tuple[bool, str]:
    cleaned = (api_key or "").strip()
    if len(cleaned) < 16 or any(ch.isspace() for ch in cleaned):
        return False, "Please enter a valid Gemini API key (no spaces)."
    return True, "Format valid."


def validate_gemini_api_key(api_key: str) -> Tuple[bool, str]:
    """Validate a Gemini API key safely against the official Gemini API."""
    ok, msg = validate_api_key_format(api_key)
    if not ok:
        return False, msg

    cleaned = api_key.strip()
    try:
        try:
            import truststore
            truststore.inject_into_ssl()
        except Exception:
            pass

        from google import genai
        import config

        client = genai.Client(api_key=cleaned)
        models = [config.GEMINI_MODEL] + [
            m for m in config.GEMINI_FALLBACK_MODELS if m != config.GEMINI_MODEL
        ]
        last_err = None
        for model in models:
            try:
                response = client.models.generate_content(model=model, contents="ping")
                if response is not None:
                    return True, f"Verified with model {model}."
            except Exception as exc:
                last_err = exc
                err_str = str(exc).lower()
                if "api_key_invalid" in err_str or "invalid api key" in err_str or "401" in err_str or "403" in err_str:
                    return False, "The Gemini API key was rejected by Google. Check that the key is active."
                continue

        if last_err is not None:
            return False, "Could not reach Gemini API right now. Check network access and try again."
        return False, "Validation failed."
    except Exception:
        return False, "Validation failed due to a client configuration error."

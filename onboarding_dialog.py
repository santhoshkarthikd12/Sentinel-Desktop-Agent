import threading
import webbrowser
from typing import Callable, Optional

import customtkinter as ctk

import config
import credentials_store


class ApiKeyDialog(ctk.CTkToplevel):
    """Modal dialog used for both onboarding and Settings API key management."""

    def __init__(
        self,
        master,
        is_onboarding: bool = False,
        on_configured: Optional[Callable[[], None]] = None,
        on_removed: Optional[Callable[[], None]] = None,
    ):
        super().__init__(master)
        self._is_onboarding = is_onboarding
        self._on_configured = on_configured
        self._on_removed = on_removed
        self._completed = False
        self._busy = False

        self.title("Sentinel - Setup" if is_onboarding else "Sentinel - Settings & API Key")
        self.geometry("560x540")
        self.resizable(False, False)
        self.configure(fg_color=config.COLOR_DARK_BG)
        self.transient(master)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._build_ui()
        self._refresh_status()

    @property
    def completed(self) -> bool:
        return self._completed

    def _build_ui(self):
        pad = {"padx": 24}

        title_text = "Welcome to Sentinel" if self._is_onboarding else "API Key & Privacy Settings"
        ctk.CTkLabel(
            self,
            text=title_text,
            font=(config.FONT_FAMILY, 20, "bold"),
            text_color=config.COLOR_TEXT_PRIMARY,
        ).pack(anchor="w", pady=(22, 4), **pad)

        intro_text = (
            "Sentinel requires your personal Google Gemini API key to interpret voice commands "
            "and answer questions. No developer API key is included."
        )
        ctk.CTkLabel(
            self,
            text=intro_text,
            font=(config.FONT_FAMILY, 12),
            text_color=config.COLOR_TEXT_SECONDARY,
            wraplength=510,
            justify="left",
        ).pack(anchor="w", pady=(0, 14), **pad)

        # Official instructions card
        docs_card = ctk.CTkFrame(
            self,
            fg_color=config.COLOR_DARK_PANEL,
            border_width=1,
            border_color=config.COLOR_BORDER,
            corner_radius=config.PANEL_CORNER_RADIUS,
        )
        docs_card.pack(fill="x", pady=(0, 14), **pad)

        ctk.CTkLabel(
            docs_card,
            text="How to get a Gemini API key",
            font=(config.FONT_FAMILY, 12, "bold"),
            text_color=config.COLOR_TEXT_PRIMARY,
        ).pack(anchor="w", padx=14, pady=(10, 4))

        ctk.CTkLabel(
            docs_card,
            text=(
                "1. Sign in to Google AI Studio and create an API key.\n"
                "2. You are responsible for your own Google account, usage charges, and terms.\n"
                "3. Paste your key below to validate and save it."
            ),
            font=(config.FONT_FAMILY, 11),
            text_color=config.COLOR_TEXT_SECONDARY,
            justify="left",
        ).pack(anchor="w", padx=14, pady=(0, 8))

        btn_row = ctk.CTkFrame(docs_card, fg_color="transparent")
        btn_row.pack(anchor="w", padx=14, pady=(0, 12))

        ctk.CTkButton(
            btn_row,
            text="Open Google AI Studio",
            height=30,
            font=(config.FONT_FAMILY, 11, "bold"),
            fg_color=config.COLOR_DARK_SURFACE,
            hover_color=config.COLOR_BORDER,
            border_width=1,
            border_color=config.COLOR_BORDER,
            command=lambda: webbrowser.open(config.GEMINI_KEY_URL),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_row,
            text="Official API Docs",
            height=30,
            font=(config.FONT_FAMILY, 11),
            fg_color="transparent",
            hover_color=config.COLOR_DARK_SURFACE,
            border_width=1,
            border_color=config.COLOR_BORDER,
            command=lambda: webbrowser.open(config.GEMINI_DOCS_URL),
        ).pack(side="left")

        # Storage status & current key info
        secure_ok, backend_name = credentials_store.get_storage_status()
        storage_text = (
            f"Credential storage: {backend_name}"
            if secure_ok
            else f"Secure OS vault unavailable ({backend_name}). Key will stay in session memory only."
        )
        self._storage_label = ctk.CTkLabel(
            self,
            text=storage_text,
            font=(config.FONT_FAMILY, 11),
            text_color=config.COLOR_SUCCESS if secure_ok else config.COLOR_WARNING,
            wraplength=510,
            justify="left",
        )
        self._storage_label.pack(anchor="w", pady=(0, 6), **pad)

        self._current_key_label = ctk.CTkLabel(
            self,
            text="",
            font=(config.FONT_MONO, 11),
            text_color=config.COLOR_TEXT_SECONDARY,
        )
        self._current_key_label.pack(anchor="w", pady=(0, 10), **pad)

        # API Key input
        ctk.CTkLabel(
            self,
            text="Gemini API Key",
            font=(config.FONT_FAMILY, 12, "bold"),
            text_color=config.COLOR_TEXT_PRIMARY,
        ).pack(anchor="w", pady=(0, 4), **pad)

        self._key_entry = ctk.CTkEntry(
            self,
            placeholder_text="Paste your Gemini API key",
            show="*",
            height=38,
            font=(config.FONT_MONO, 12),
            fg_color=config.COLOR_DARK_SURFACE,
            border_color=config.COLOR_BORDER,
        )
        self._key_entry.pack(fill="x", pady=(0, 8), **pad)

        self._session_only_var = ctk.BooleanVar(value=not secure_ok)
        self._session_chk = ctk.CTkCheckBox(
            self,
            text="Session-only mode (keep in memory only, do not store in OS vault)",
            variable=self._session_only_var,
            font=(config.FONT_FAMILY, 11),
            text_color=config.COLOR_TEXT_SECONDARY,
            state="disabled" if not secure_ok else "normal",
        )
        self._session_chk.pack(anchor="w", pady=(0, 10), **pad)

        self._feedback_label = ctk.CTkLabel(
            self,
            text="",
            font=(config.FONT_FAMILY, 11),
            text_color=config.COLOR_TEXT_SECONDARY,
            wraplength=510,
            justify="left",
        )
        self._feedback_label.pack(anchor="w", pady=(0, 10), **pad)

        # Action buttons
        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", pady=(4, 10), **pad)

        self._save_btn = ctk.CTkButton(
            actions,
            text="Validate & Save Key",
            height=36,
            font=(config.FONT_FAMILY, 12, "bold"),
            fg_color=config.COLOR_ACCENT,
            hover_color=config.COLOR_ACCENT_HOVER,
            text_color=config.COLOR_DARK_BG,
            command=self._on_validate_and_save,
        )
        self._save_btn.pack(side="left", padx=(0, 8))

        if not self._is_onboarding:
            self._remove_btn = ctk.CTkButton(
                actions,
                text="Remove Stored Key",
                height=36,
                font=(config.FONT_FAMILY, 12),
                fg_color="transparent",
                hover_color="#3b1d24",
                border_width=1,
                border_color=config.COLOR_ERROR,
                text_color=config.COLOR_ERROR,
                command=self._on_remove_key,
            )
            self._remove_btn.pack(side="left", padx=(0, 8))

        self._continue_btn = ctk.CTkButton(
            actions,
            text="Continue" if self._is_onboarding else "Close",
            height=36,
            font=(config.FONT_FAMILY, 12),
            fg_color=config.COLOR_DARK_SURFACE,
            hover_color=config.COLOR_BORDER,
            command=self._on_continue,
            state="disabled" if self._is_onboarding and not credentials_store.get_api_key() else "normal",
        )
        self._continue_btn.pack(side="right")

        # Privacy disclosure
        ctk.CTkLabel(
            self,
            text=(
                "Privacy notice: Voice mode sends short audio clips to Google Speech Recognition "
                "and text commands to Google Gemini. No audio files are recorded to disk."
            ),
            font=(config.FONT_FAMILY, 10),
            text_color=config.COLOR_TEXT_SECONDARY,
            wraplength=510,
            justify="left",
        ).pack(anchor="w", pady=(6, 14), **pad)

    def _refresh_status(self):
        current = credentials_store.get_api_key()
        self._current_key_label.configure(
            text=f"Current key: {credentials_store.mask_api_key(current)}"
        )
        if not self._is_onboarding and hasattr(self, "_remove_btn"):
            self._remove_btn.configure(state="normal" if current else "disabled")

    def _on_validate_and_save(self):
        if self._busy:
            return
        raw_key = self._key_entry.get().strip()
        ok, msg = credentials_store.validate_api_key_format(raw_key)
        if not ok:
            self._feedback_label.configure(text=msg, text_color=config.COLOR_ERROR)
            return

        self._busy = True
        self._save_btn.configure(state="disabled", text="Validating...")
        self._feedback_label.configure(text="Validating key with Gemini API...", text_color=config.COLOR_TEXT_SECONDARY)

        session_only = bool(self._session_only_var.get())
        threading.Thread(
            target=self._validate_worker,
            args=(raw_key, session_only),
            daemon=True,
        ).start()

    def _validate_worker(self, raw_key: str, session_only: bool):
        valid, val_msg = credentials_store.validate_gemini_api_key(raw_key)
        if not valid:
            self.after(0, lambda: self._finish_validation(False, val_msg))
            return

        saved, save_msg = credentials_store.save_api_key(raw_key, session_only=session_only)
        combined = f"{val_msg} {save_msg}" if saved else save_msg
        self.after(0, lambda: self._finish_validation(saved, combined))

    def _finish_validation(self, success: bool, message: str):
        self._busy = False
        self._save_btn.configure(state="normal", text="Validate & Save Key")
        if success:
            self._completed = True
            self._key_entry.delete(0, "end")
            self._feedback_label.configure(text=message, text_color=config.COLOR_SUCCESS)
            self._continue_btn.configure(state="normal")
            self._refresh_status()
            if self._on_configured:
                self._on_configured()
        else:
            self._feedback_label.configure(text=message, text_color=config.COLOR_ERROR)

    def _on_remove_key(self):
        ok, msg = credentials_store.remove_api_key()
        self._feedback_label.configure(
            text=msg,
            text_color=config.COLOR_SUCCESS if ok else config.COLOR_WARNING,
        )
        self._refresh_status()
        if self._on_removed:
            self._on_removed()

    def _on_continue(self):
        if self._is_onboarding and not credentials_store.get_api_key():
            self._feedback_label.configure(
                text="Please validate and save an API key before continuing.",
                text_color=config.COLOR_ERROR,
            )
            return
        self._completed = bool(credentials_store.get_api_key())
        self.destroy()

    def _on_close(self):
        if not self._is_onboarding:
            self.destroy()
            return
        self._completed = bool(credentials_store.get_api_key())
        self.destroy()

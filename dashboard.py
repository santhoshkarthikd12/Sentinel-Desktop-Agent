import asyncio
import logging
import threading
import time

import customtkinter as ctk

import config
from system_monitor import SystemMonitor
from widgets import DashboardPanel, MicWidget, StatusIndicator, SubtitleLabel

logger = logging.getLogger("sentinel.dashboard")


class Dashboard(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title(config.DASHBOARD_TITLE)
        self.geometry("1120x700")
        self.minsize(860, 560)
        self.configure(fg_color=config.COLOR_DARK_BG)
        ctk.set_appearance_mode(config.DASHBOARD_THEME)
        ctk.set_default_color_theme(config.DASHBOARD_COLOR_THEME)

        self._status_state = "OFFLINE"
        self._voice_enabled = config.VOICE_INPUT_ENABLED
        self._is_muted = False
        self._chat_history: list[dict] = []

        self._on_send_callback = None
        self._on_mute_callback = None
        self._on_voice_toggle_callback = None
        self._on_listen_toggle_callback = None
        self._on_settings_callback = None
        self._on_confirm_callback = None
        self._on_cancel_callback = None
        self._typing_active = False

        self._build_layout()
        self._init_monitor()
        self._start_dashboard_updates()

    def set_on_send(self, callback):
        self._on_send_callback = callback

    def set_on_mute(self, callback):
        self._on_mute_callback = callback

    def set_on_voice_toggle(self, callback):
        self._on_voice_toggle_callback = callback

    def set_on_listen_toggle(self, callback):
        self._on_listen_toggle_callback = callback

    def set_on_settings(self, callback):
        self._on_settings_callback = callback

    def set_on_confirm(self, callback):
        self._on_confirm_callback = callback

    def set_on_cancel(self, callback):
        self._on_cancel_callback = callback

    def set_status(self, status: str):
        self._status_state = status
        if hasattr(self, "_status_indicator"):
            self._status_indicator.set_state(status)
        if status in ("THINKING", "GENERATING"):
            self._typing_active = True
            self._update_typing_indicator()
        else:
            self._typing_active = False

    def set_listen_button_state(self, awake: bool, voice_enabled: bool):
        if not hasattr(self, "_listen_btn"):
            return
        if not voice_enabled:
            self._listen_btn.configure(text="Mic Off", state="disabled")
        elif awake:
            self._listen_btn.configure(text="Pause Listening", state="normal")
        else:
            self._listen_btn.configure(text="Start Listening", state="normal")

    def show_confirmation(self, prompt_text: str):
        if hasattr(self, "_confirm_frame"):
            self._confirm_label.configure(text=f"Confirmation required: {prompt_text}")
            self._confirm_frame.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 8))

    def hide_confirmation(self):
        if hasattr(self, "_confirm_frame"):
            self._confirm_frame.grid_forget()

    def append_chat(self, message: str, sender: str = "User", is_error: bool = False):
        timestamp = time.strftime("%H:%M")
        self._chat_history.append({
            "sender": sender,
            "text": message,
            "time": timestamp,
            "is_error": is_error,
        })
        self._render_chat()

    def set_subtitle(self, text: str, is_user: bool = False):
        self._typing_active = False
        if hasattr(self, "_subtitle_label"):
            prefix = "You" if is_user else "Sentinel"
            display = f"{prefix}: {text}" if text else "Ready."
            self._subtitle_label.show_text(display)

    def _update_typing_indicator(self):
        if not self._typing_active:
            return
        dots = "." * ((int(time.time() * 2) % 3) + 1)
        if hasattr(self, "_subtitle_label"):
            self._subtitle_label.show_text(f"Sentinel is processing{dots}")
        self.after(500, self._update_typing_indicator)

    def set_mic_volume(self, volume: float):
        if hasattr(self, "_mic_widget"):
            self._mic_widget.set_volume(volume)

    def set_mic_state(self, state: str):
        if hasattr(self, "_mic_widget"):
            self._mic_widget.set_state(state)

    # ------------------------------------------------------------------
    # LAYOUT
    # ------------------------------------------------------------------
    def _build_layout(self):
        self.grid_columnconfigure(0, weight=0, minsize=230)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._left_frame = self._build_left_sidebar()
        self._left_frame.grid(row=0, column=0, sticky="nsew")

        self._center_frame = self._build_center_area()
        self._center_frame.grid(row=0, column=1, sticky="nsew")

    def _build_left_sidebar(self):
        frame = ctk.CTkFrame(
            self,
            width=230,
            corner_radius=0,
            fg_color=config.COLOR_DARK_PANEL,
            border_width=0,
        )
        frame.pack_propagate(False)

        ctk.CTkLabel(
            frame,
            text="SYSTEM MONITOR",
            font=(config.FONT_FAMILY, 11, "bold"),
            text_color=config.COLOR_TEXT_SECONDARY,
        ).pack(pady=(16, 8), padx=14, anchor="w")

        scroll = ctk.CTkScrollableFrame(frame, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=8, pady=(0, 10))

        self._stat_labels = {}
        stats_config = [
            ("cpu", "CPU", "%"),
            ("ram", "RAM", "%"),
            ("gpu", "GPU", "%"),
            ("storage", "Storage", "%"),
            ("battery", "Battery", ""),
            ("internet", "Network", ""),
            ("net_up", "Upload", " MB/s"),
            ("net_down", "Download", " MB/s"),
            ("uptime", "Uptime", ""),
            ("time", "Time", ""),
            ("date", "Date", ""),
        ]

        for key, title, unit in stats_config:
            panel = DashboardPanel(scroll, title=title, unit=unit)
            panel.pack(fill="x", padx=4, pady=3)
            self._stat_labels[key] = panel

        return frame

    def _build_center_area(self):
        frame = ctk.CTkFrame(self, corner_radius=0, fg_color=config.COLOR_DARK_BG)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=0)
        frame.grid_rowconfigure(1, weight=0)
        frame.grid_rowconfigure(2, weight=0)
        frame.grid_rowconfigure(3, weight=1)
        frame.grid_rowconfigure(4, weight=0)

        # Top toolbar
        toolbar = ctk.CTkFrame(
            frame,
            fg_color=config.COLOR_DARK_PANEL,
            corner_radius=0,
            height=56,
        )
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            toolbar,
            text="SENTINEL",
            font=(config.FONT_FAMILY, 16, "bold"),
            text_color=config.COLOR_TEXT_PRIMARY,
        ).grid(row=0, column=0, padx=(18, 14), pady=12)

        left_status = ctk.CTkFrame(toolbar, fg_color="transparent")
        left_status.grid(row=0, column=1, sticky="w", pady=8)

        self._status_indicator = StatusIndicator(left_status, initial_state=self._status_state)
        self._status_indicator.pack(side="left", padx=(0, 14))

        self._mic_widget = MicWidget(left_status)
        self._mic_widget.pack(side="left")

        controls = ctk.CTkFrame(toolbar, fg_color="transparent")
        controls.grid(row=0, column=2, padx=16, pady=8, sticky="e")

        self._listen_btn = ctk.CTkButton(
            controls,
            text="Start Listening",
            width=120,
            height=32,
            font=(config.FONT_FAMILY, 12, "bold"),
            fg_color=config.COLOR_ACCENT,
            hover_color=config.COLOR_ACCENT_HOVER,
            text_color=config.COLOR_DARK_BG,
            command=self._on_listen_toggle,
        )
        self._listen_btn.pack(side="left", padx=(0, 8))

        self._mode_toggle = ctk.CTkSwitch(
            controls,
            text="Voice Input",
            font=(config.FONT_FAMILY, 11),
            text_color=config.COLOR_TEXT_SECONDARY,
            command=self._on_mode_toggle,
            progress_color=config.COLOR_ACCENT,
            button_color=config.COLOR_TEXT_PRIMARY,
        )
        self._mode_toggle.pack(side="left", padx=(0, 10))
        if self._voice_enabled:
            self._mode_toggle.select()

        self._mute_btn = ctk.CTkButton(
            controls,
            text="Audio: On",
            width=84,
            height=32,
            font=(config.FONT_FAMILY, 11),
            fg_color=config.COLOR_DARK_SURFACE,
            hover_color=config.COLOR_BORDER,
            border_width=1,
            border_color=config.COLOR_BORDER,
            command=self._on_mute_toggle,
        )
        self._mute_btn.pack(side="left", padx=(0, 8))

        self._settings_btn = ctk.CTkButton(
            controls,
            text="Settings",
            width=80,
            height=32,
            font=(config.FONT_FAMILY, 11),
            fg_color=config.COLOR_DARK_SURFACE,
            hover_color=config.COLOR_BORDER,
            border_width=1,
            border_color=config.COLOR_BORDER,
            command=self._on_settings_click,
        )
        self._settings_btn.pack(side="left")

        # Live status / subtitle bar
        status_wrap = ctk.CTkFrame(frame, fg_color="transparent")
        status_wrap.grid(row=1, column=0, sticky="ew", padx=16, pady=(12, 8))
        status_wrap.grid_columnconfigure(0, weight=1)

        self._subtitle_label = SubtitleLabel(status_wrap, text="Initializing...")
        self._subtitle_label.grid(row=0, column=0, sticky="ew")

        # Confirmation banner (shown only when a sensitive action awaits approval)
        self._confirm_frame = ctk.CTkFrame(
            frame,
            fg_color=config.COLOR_DARK_PANEL,
            border_width=1,
            border_color=config.COLOR_WARNING,
            corner_radius=config.PANEL_CORNER_RADIUS,
        )
        self._confirm_frame.grid_columnconfigure(0, weight=1)
        self._confirm_label = ctk.CTkLabel(
            self._confirm_frame,
            text="",
            font=(config.FONT_FAMILY, 12, "bold"),
            text_color=config.COLOR_WARNING,
            anchor="w",
        )
        self._confirm_label.grid(row=0, column=0, padx=14, pady=10, sticky="w")

        confirm_btns = ctk.CTkFrame(self._confirm_frame, fg_color="transparent")
        confirm_btns.grid(row=0, column=1, padx=12, pady=8, sticky="e")

        ctk.CTkButton(
            confirm_btns,
            text="Confirm",
            width=84,
            height=30,
            font=(config.FONT_FAMILY, 11, "bold"),
            fg_color=config.COLOR_WARNING,
            hover_color="#fcd34d",
            text_color=config.COLOR_DARK_BG,
            command=lambda: self._on_confirm_callback and self._on_confirm_callback(),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            confirm_btns,
            text="Cancel",
            width=76,
            height=30,
            font=(config.FONT_FAMILY, 11),
            fg_color=config.COLOR_DARK_SURFACE,
            hover_color=config.COLOR_BORDER,
            command=lambda: self._on_cancel_callback and self._on_cancel_callback(),
        ).pack(side="left")

        # Conversation history area
        self._history_frame = ctk.CTkScrollableFrame(
            frame,
            fg_color=config.COLOR_DARK_PANEL,
            border_width=1,
            border_color=config.COLOR_BORDER,
            corner_radius=config.PANEL_CORNER_RADIUS,
        )
        self._history_frame.grid(row=3, column=0, sticky="nsew", padx=16, pady=(0, 12))
        self._render_chat()

        # Bottom input bar
        input_frame = ctk.CTkFrame(frame, fg_color=config.COLOR_DARK_PANEL, corner_radius=0)
        input_frame.grid(row=4, column=0, sticky="ew")
        input_frame.grid_columnconfigure(0, weight=1)

        self._entry = ctk.CTkEntry(
            input_frame,
            placeholder_text="Type a command (e.g. 'Open Notepad', 'Open YouTube') or speak when listening...",
            height=38,
            font=(config.FONT_FAMILY, 13),
            fg_color=config.COLOR_DARK_SURFACE,
            border_color=config.COLOR_BORDER,
        )
        self._entry.grid(row=0, column=0, sticky="ew", padx=(16, 8), pady=12)
        self._entry.bind("<Return>", lambda _e: self._on_send())

        self._send_btn = ctk.CTkButton(
            input_frame,
            text="Send",
            width=88,
            height=38,
            font=(config.FONT_FAMILY, 12, "bold"),
            fg_color=config.COLOR_ACCENT,
            hover_color=config.COLOR_ACCENT_HOVER,
            text_color=config.COLOR_DARK_BG,
            command=self._on_send,
        )
        self._send_btn.grid(row=0, column=1, padx=(0, 16), pady=12)

        return frame

    # ------------------------------------------------------------------
    # SYSTEM MONITOR LOOP
    # ------------------------------------------------------------------
    def _init_monitor(self):
        self._monitor = SystemMonitor()
        self._monitor_thread = threading.Thread(target=self._run_monitor, daemon=True)
        self._monitor_thread.start()

    def _run_monitor(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(self._monitor.start())

    def _start_dashboard_updates(self):
        self._update_dashboard()

    def _update_dashboard(self):
        stats = self._monitor.stats
        self._update_stat("cpu", f"{stats.cpu_percent:.1f}")
        self._update_stat("ram", f"{stats.ram_percent:.1f}")
        self._update_stat("gpu", f"{stats.gpu_percent:.1f}" if stats.gpu_percent > 0 else "N/A")
        self._update_stat("storage", f"{stats.storage_percent:.1f}")

        if stats.battery_percent >= 0:
            suffix = "% (Charging)" if stats.battery_charging else "%"
            self._update_stat("battery", f"{stats.battery_percent:.0f}{suffix}")
        else:
            self._update_stat("battery", "AC / Desktop")

        self._update_stat("internet", "Up" if stats.internet else "Offline")
        self._update_stat("net_up", f"{stats.net_sent_mb:.2f}")
        self._update_stat("net_down", f"{stats.net_recv_mb:.2f}")

        uptime_h = stats.uptime_hours
        self._update_stat("uptime", f"{uptime_h:.1f}h" if uptime_h < 24 else f"{uptime_h / 24:.1f}d")
        self._update_stat("time", stats.current_time[:5])
        self._update_stat("date", stats.current_date)

        self.after(config.MONITOR_REFRESH_MS, self._update_dashboard)

    def _update_stat(self, key: str, value: str):
        if hasattr(self, "_stat_labels") and key in self._stat_labels:
            try:
                self._stat_labels[key].update_value(value)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # INTERACTIONS
    # ------------------------------------------------------------------
    def _on_send(self):
        text = self._entry.get().strip()
        if not text:
            return
        self._entry.delete(0, "end")
        self.append_chat(text, "You")
        self.set_subtitle(text, is_user=True)
        if self._on_send_callback:
            self._on_send_callback(text)

    def _on_mode_toggle(self):
        self._voice_enabled = bool(self._mode_toggle.get())
        config.VOICE_INPUT_ENABLED = self._voice_enabled
        if self._on_voice_toggle_callback:
            self._on_voice_toggle_callback(self._voice_enabled)

    def _on_listen_toggle(self):
        if self._on_listen_toggle_callback:
            self._on_listen_toggle_callback()

    def _on_mute_toggle(self):
        self._is_muted = not self._is_muted
        self._mute_btn.configure(text="Audio: Muted" if self._is_muted else "Audio: On")
        if self._on_mute_callback:
            self._on_mute_callback(self._is_muted)

    def _on_settings_click(self):
        if self._on_settings_callback:
            self._on_settings_callback()

    def _render_chat(self):
        for widget in self._history_frame.winfo_children():
            widget.destroy()

        history = self._chat_history[-50:]
        if not history:
            ctk.CTkLabel(
                self._history_frame,
                text="No commands yet. Click 'Start Listening' or type a command below.",
                font=(config.FONT_FAMILY, 12),
                text_color=config.COLOR_TEXT_SECONDARY,
            ).pack(pady=24)
            return

        for entry in history:
            sender = entry["sender"]
            text = entry["text"]
            ts = entry["time"]
            is_user = sender == "You"
            is_error = entry.get("is_error", False)

            bg = "#1b2838" if is_user else config.COLOR_DARK_SURFACE
            border = "#2d435c" if is_user else (config.COLOR_ERROR if is_error else config.COLOR_BORDER)
            header_color = config.COLOR_ACCENT if not is_user else config.COLOR_TEXT_SECONDARY
            if is_error:
                header_color = config.COLOR_ERROR

            card = ctk.CTkFrame(
                self._history_frame,
                fg_color=bg,
                border_width=1,
                border_color=border,
                corner_radius=8,
            )
            card.pack(fill="x", padx=8, pady=4)

            ctk.CTkLabel(
                card,
                text=f"{sender}  {ts}",
                font=(config.FONT_MONO, 10),
                text_color=header_color,
                anchor="w",
            ).pack(fill="x", padx=12, pady=(8, 2))

            ctk.CTkLabel(
                card,
                text=text,
                font=(config.FONT_FAMILY, 12),
                text_color=config.COLOR_TEXT_PRIMARY,
                wraplength=680,
                justify="left",
                anchor="w",
            ).pack(fill="x", padx=12, pady=(0, 8))

        self.after(20, lambda: self._history_frame._parent_canvas.yview_moveto(1.0))

    def destroy(self):
        if hasattr(self, "_mic_widget"):
            self._mic_widget.stop()
        if hasattr(self, "_monitor"):
            self._monitor.stop()
        super().destroy()

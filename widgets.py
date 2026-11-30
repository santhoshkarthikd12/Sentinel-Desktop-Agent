import tkinter as tk

import customtkinter as ctk

import config


class GlassPanel(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", config.COLOR_DARK_SURFACE)
        kwargs.setdefault("corner_radius", config.PANEL_CORNER_RADIUS)
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", config.COLOR_BORDER)
        super().__init__(master, **kwargs)


class StatusIndicator(ctk.CTkFrame):
    STATES = {
        "ONLINE": config.COLOR_STATUS_ONLINE,
        "STANDBY": config.COLOR_TEXT_SECONDARY,
        "LISTENING": config.COLOR_STATUS_LISTENING,
        "THINKING": config.COLOR_STATUS_THINKING,
        "GENERATING": config.COLOR_STATUS_THINKING,
        "EXECUTING": config.COLOR_STATUS_EXECUTING,
        "CONFIRM": config.COLOR_WARNING,
        "DONE": config.COLOR_STATUS_DONE,
        "MIC OFF": config.COLOR_TEXT_SECONDARY,
        "ERROR": config.COLOR_ERROR,
        "OFFLINE": config.COLOR_TEXT_SECONDARY,
    }

    def __init__(self, master, initial_state: str = "OFFLINE", **kwargs):
        kwargs.setdefault("fg_color", config.COLOR_DARK_SURFACE)
        kwargs.setdefault("corner_radius", 6)
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", config.COLOR_BORDER)
        super().__init__(master, **kwargs)

        self._dot = tk.Canvas(
            self,
            width=10,
            height=10,
            bg=config.COLOR_DARK_SURFACE,
            highlightthickness=0,
        )
        self._dot.pack(side="left", padx=(10, 6), pady=6)
        self._oval = self._dot.create_oval(1, 1, 9, 9, fill=config.COLOR_TEXT_SECONDARY, outline="")

        self._label = ctk.CTkLabel(
            self,
            text=initial_state,
            font=(config.FONT_FAMILY, 11, "bold"),
            text_color=config.COLOR_TEXT_SECONDARY,
        )
        self._label.pack(side="left", padx=(0, 10), pady=4)

        self._current_state = initial_state
        self.set_state(initial_state)

    def set_state(self, state: str):
        self._current_state = state
        color = self.STATES.get(state, config.COLOR_TEXT_SECONDARY)
        self._dot.itemconfig(self._oval, fill=color)
        self._label.configure(text=state, text_color=color)


class SubtitleLabel(ctk.CTkLabel):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("font", (config.FONT_FAMILY, 13))
        kwargs.setdefault("text_color", config.COLOR_TEXT_PRIMARY)
        kwargs.setdefault("wraplength", 680)
        kwargs.setdefault("justify", "left")
        kwargs.setdefault("anchor", "w")
        kwargs.setdefault("fg_color", config.COLOR_DARK_SURFACE)
        kwargs.setdefault("corner_radius", 8)
        kwargs.setdefault("padx", 14)
        kwargs.setdefault("pady", 10)
        super().__init__(master, **kwargs)

    def show_text(self, text: str):
        self.configure(text=text or "")


class MicWidget(ctk.CTkFrame):
    """Minimal horizontal audio level bar and listening indicator."""

    def __init__(self, master, **kwargs):
        kwargs.setdefault("fg_color", "transparent")
        super().__init__(master, **kwargs)

        self._state = "idle"
        self._volume = 0.0

        self._state_label = ctk.CTkLabel(
            self,
            text="Mic: Idle",
            font=(config.FONT_FAMILY, 11, "bold"),
            text_color=config.COLOR_TEXT_SECONDARY,
        )
        self._state_label.pack(side="left", padx=(0, 10))

        self._level_bar = ctk.CTkProgressBar(
            self,
            width=140,
            height=8,
            progress_color=config.COLOR_ACCENT,
            fg_color=config.COLOR_DARK_SURFACE,
        )
        self._level_bar.pack(side="left")
        self._level_bar.set(0.0)

    def set_state(self, state: str):
        self._state = state
        labels = {
            "listening": ("Mic: Listening", config.COLOR_STATUS_LISTENING),
            "standby": ("Mic: Standby (say 'Sentinel')", config.COLOR_TEXT_SECONDARY),
            "speaking": ("Audio: Speaking", config.COLOR_STATUS_THINKING),
            "processing": ("Status: Processing", config.COLOR_STATUS_THINKING),
            "off": ("Mic: Off", config.COLOR_TEXT_SECONDARY),
            "idle": ("Mic: Ready", config.COLOR_STATUS_ONLINE),
        }
        text, color = labels.get(state, ("Mic: Ready", config.COLOR_TEXT_SECONDARY))
        self._state_label.configure(text=text, text_color=color)
        if state == "off":
            self._level_bar.set(0.0)

    def set_volume(self, volume: float):
        self._volume = min(1.0, max(0.0, volume))
        self._level_bar.set(self._volume)

    def stop(self):
        self._level_bar.set(0.0)


class DashboardPanel(GlassPanel):
    def __init__(self, master, title: str, unit: str = "", **kwargs):
        kwargs.setdefault("height", 56)
        super().__init__(master, **kwargs)

        self._title = ctk.CTkLabel(
            self,
            text=title,
            font=(config.FONT_FAMILY, 10),
            text_color=config.COLOR_TEXT_SECONDARY,
        )
        self._title.pack(anchor="nw", padx=10, pady=(6, 0))

        self._value_label = ctk.CTkLabel(
            self,
            text="--",
            font=(config.FONT_FAMILY, 14, "bold"),
            text_color=config.COLOR_TEXT_PRIMARY,
        )
        self._value_label.pack(anchor="nw", padx=10, pady=(0, 6))

        self._unit = unit

    def update_value(self, value: str):
        display = f"{value}{self._unit}" if self._unit else str(value)
        self._value_label.configure(text=display)

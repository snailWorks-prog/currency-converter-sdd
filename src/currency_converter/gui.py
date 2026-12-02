"""Russian-language Tkinter desktop interface for Currency Converter."""

from __future__ import annotations

import sys
import threading
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from currency_converter.converter import format_amount, format_effective_rate
from currency_converter.models import (
    BASE_CURRENCY,
    BASE_CURRENCY_NAME,
    BNM_SOURCE,
    BnmParseError,
    ConversionRequest,
    NetworkError,
    RateTable,
    SavedRateResponse,
    UnusableSourceError,
    ValidationError,
)
from currency_converter.service import (
    CacheOfferOutcome,
    CurrencyConverterService,
    ErrorOutcome,
    NoRatesOutcome,
    ServiceOutcome,
    SuccessOutcome,
)
from currency_converter.validation import parse_amount, parse_requested_date

# Palette constants
COLOR_BG = "#F3F5F9"
COLOR_CARD = "#FFFFFF"
COLOR_BORDER = "#DDE2EA"
COLOR_TEXT = "#1B2330"
COLOR_MUTED = "#6B7488"
COLOR_ACCENT = "#3B6BFF"
COLOR_ACCENT_HOVER = "#2F58D6"
COLOR_ACCENT_PRESSED = "#2748B5"
COLOR_DISABLED_BG = "#CBD5E1"
COLOR_DISABLED_FG = "#6B7488"
COLOR_SUCCESS = "#1E9E6A"
COLOR_SUCCESS_BG = "#E8F7F0"
COLOR_WARNING = "#B7791F"
COLOR_WARNING_BG = "#FEF5E7"
COLOR_ERROR = "#D64545"
COLOR_ERROR_BG = "#FDECEC"
COLOR_INPUT_BG = "#FFFFFF"
COLOR_FOCUS = "#3B6BFF"

_DEFAULT_CURRENCIES: list[tuple[str, str]] = [
    (BASE_CURRENCY, BASE_CURRENCY_NAME),
    ("EUR", "Euro"),
    ("USD", "US Dollar"),
    ("RUB", "Russian Ruble"),
    ("RON", "Romanian Leu"),
    ("UAH", "Ukraine Hryvnia"),
    ("GBP", "Pound Sterling"),
    ("CHF", "Swiss Franc"),
]

_PRIORITY_CODES = ("MDL", "EUR", "USD")
_PLACEHOLDER_RESULT_TEXT = "Введите сумму, выберите валюты и нажмите «Конвертировать»"


def _enable_windows_dpi_awareness() -> None:
    """Enable per-monitor/system DPI awareness on Windows before creating Tk root."""
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


def _resolve_font_family(root: tk.Tk) -> str:
    try:
        available = set(tkfont.families(root))
        if "Segoe UI" in available:
            return "Segoe UI"
        return tkfont.nametofont("TkDefaultFont").actual("family")
    except tk.TclError:
        return "Segoe UI"


def _format_currency_option(code: str, name: str) -> str:
    return f"{code} — {name}" if name else code


def _extract_currency_code(display_value: str) -> str:
    return display_value.split(" — ", 1)[0].strip().upper()


def _build_currency_options(rate_table: RateTable | None) -> list[str]:
    if rate_table is None:
        return [_format_currency_option(code, name) for code, name in _DEFAULT_CURRENCIES]

    entries: dict[str, str] = {BASE_CURRENCY: BASE_CURRENCY_NAME}
    for code, rate in rate_table.rates.items():
        if code != BASE_CURRENCY:
            entries[code] = rate.name

    ordered_codes = [code for code in _PRIORITY_CODES if code in entries]
    remaining_codes = sorted(code for code in entries if code not in _PRIORITY_CODES)
    ordered_codes.extend(remaining_codes)
    return [_format_currency_option(code, entries[code]) for code in ordered_codes]


class CurrencyConverterApp:
    """Main Tkinter window controller for the Currency Converter."""

    def __init__(
        self,
        root: tk.Tk,
        service: CurrencyConverterService | None = None,
    ) -> None:
        self.root = root
        self.service = service or CurrencyConverterService()
        self._is_loading = False
        self._destroyed = False
        self._pending_cache_request: ConversionRequest | None = None
        self._pending_cache_saved: SavedRateResponse | None = None

        self.root.title("Конвертер валют — БНМ")
        self.root.configure(bg=COLOR_BG)
        self.root.resizable(True, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.amount_var = tk.StringVar(value="")
        self.from_var = tk.StringVar(value="")
        self.to_var = tk.StringVar(value="")
        self.date_var = tk.StringVar(value=self.service.today().strftime("%d.%m.%Y"))
        self.date_hint_var = tk.StringVar(value="")

        self.status_var = tk.StringVar(value="Загрузка списка валют БНМ...")
        self.result_amount_var = tk.StringVar(value="—")
        self.result_rate_var = tk.StringVar(value="—")
        self.result_date_var = tk.StringVar(value="—")
        self.result_source_var = tk.StringVar(value="—")
        self.result_status_var = tk.StringVar(value="—")
        self.result_details_var = tk.StringVar(value="")
        self.result_notes_var = tk.StringVar(value="")
        self.message_var = tk.StringVar(value="")

        self._font_family = _resolve_font_family(self.root)
        self._configure_styles()
        self._build_ui()
        self._init_currency_choices()
        self._bind_events()
        self._update_convert_button_state()
        self._configure_window_geometry()
        self._bring_to_front_once()
        self._load_initial_currencies()

    def _configure_styles(self) -> None:
        family = self._font_family
        self._font_title = (family, 18, "bold")
        self._font_label = (family, 10)
        self._font_badge = (family, 10, "bold")
        self._font_input = (family, 12)
        self._font_button = (family, 12, "bold")
        self._font_result = (family, 28, "bold")

        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure("App.TFrame", background=COLOR_BG)
        style.configure("CardInner.TFrame", background=COLOR_CARD)

        style.configure(
            "Title.TLabel",
            background=COLOR_BG,
            foreground=COLOR_TEXT,
            font=self._font_title,
        )
        style.configure(
            "Subtitle.TLabel",
            background=COLOR_BG,
            foreground=COLOR_MUTED,
            font=self._font_label,
        )
        style.configure(
            "Footer.TLabel",
            background=COLOR_BG,
            foreground=COLOR_MUTED,
            font=self._font_label,
        )
        style.configure(
            "FieldLabel.TLabel",
            background=COLOR_CARD,
            foreground=COLOR_MUTED,
            font=self._font_label,
        )
        style.configure(
            "Hint.TLabel",
            background=COLOR_CARD,
            foreground=COLOR_MUTED,
            font=self._font_label,
        )
        style.configure(
            "FieldError.TLabel",
            background=COLOR_CARD,
            foreground=COLOR_ERROR,
            font=self._font_label,
        )
        style.configure(
            "Placeholder.TLabel",
            background=COLOR_CARD,
            foreground=COLOR_MUTED,
            font=self._font_label,
        )
        style.configure(
            "ResultAmount.TLabel",
            background=COLOR_CARD,
            foreground=COLOR_TEXT,
            font=self._font_result,
        )
        style.configure(
            "ResultDetails.TLabel",
            background=COLOR_CARD,
            foreground=COLOR_MUTED,
            font=self._font_label,
        )
        style.configure(
            "WeekendNote.TLabel",
            background=COLOR_CARD,
            foreground=COLOR_MUTED,
            font=self._font_label,
        )

        style.configure(
            "App.TEntry",
            fieldbackground=COLOR_INPUT_BG,
            foreground=COLOR_TEXT,
            insertcolor=COLOR_TEXT,
            bordercolor=COLOR_BORDER,
            lightcolor=COLOR_BORDER,
            darkcolor=COLOR_BORDER,
            borderwidth=1,
            padding=(10, 8),
        )
        style.map(
            "App.TEntry",
            bordercolor=[("focus", COLOR_FOCUS)],
            lightcolor=[("focus", COLOR_FOCUS)],
            darkcolor=[("focus", COLOR_FOCUS)],
        )

        style.configure(
            "App.TCombobox",
            fieldbackground=COLOR_INPUT_BG,
            background=COLOR_BG,
            foreground=COLOR_TEXT,
            arrowcolor=COLOR_TEXT,
            bordercolor=COLOR_BORDER,
            lightcolor=COLOR_BORDER,
            darkcolor=COLOR_BORDER,
            selectbackground=COLOR_ACCENT,
            selectforeground="#FFFFFF",
            borderwidth=1,
            padding=(10, 8),
        )
        style.map(
            "App.TCombobox",
            fieldbackground=[("readonly", COLOR_INPUT_BG), ("focus", COLOR_INPUT_BG)],
            foreground=[("readonly", COLOR_TEXT)],
            bordercolor=[("focus", COLOR_FOCUS)],
            lightcolor=[("focus", COLOR_FOCUS)],
            darkcolor=[("focus", COLOR_FOCUS)],
        )

        self.root.option_add("*TCombobox*Listbox.font", self._font_input)
        self.root.option_add("*TCombobox*Listbox.background", COLOR_CARD)
        self.root.option_add("*TCombobox*Listbox.foreground", COLOR_TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", COLOR_ACCENT)
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")

        style.configure(
            "Accent.TButton",
            background=COLOR_ACCENT,
            foreground="#FFFFFF",
            bordercolor=COLOR_ACCENT,
            lightcolor=COLOR_ACCENT,
            darkcolor=COLOR_ACCENT,
            focuscolor="#FFFFFF",
            focusthickness=2,
            relief="flat",
            font=self._font_button,
            padding=(16, 11),
        )
        style.map(
            "Accent.TButton",
            background=[
                ("disabled", COLOR_DISABLED_BG),
                ("pressed", COLOR_ACCENT_PRESSED),
                ("active", COLOR_ACCENT_HOVER),
            ],
            foreground=[
                ("disabled", COLOR_DISABLED_FG),
                ("pressed", "#FFFFFF"),
                ("active", "#FFFFFF"),
            ],
            bordercolor=[
                ("disabled", COLOR_DISABLED_BG),
                ("focus", COLOR_TEXT),
                ("pressed", COLOR_ACCENT_PRESSED),
                ("active", COLOR_ACCENT_HOVER),
            ],
            lightcolor=[
                ("disabled", COLOR_DISABLED_BG),
                ("focus", COLOR_TEXT),
                ("pressed", COLOR_ACCENT_PRESSED),
                ("active", COLOR_ACCENT_HOVER),
            ],
            darkcolor=[
                ("disabled", COLOR_DISABLED_BG),
                ("focus", COLOR_TEXT),
                ("pressed", COLOR_ACCENT_PRESSED),
                ("active", COLOR_ACCENT_HOVER),
            ],
        )

        style.configure(
            "CacheAccept.TButton",
            background=COLOR_ACCENT,
            foreground="#FFFFFF",
            bordercolor=COLOR_ACCENT,
            lightcolor=COLOR_ACCENT,
            darkcolor=COLOR_ACCENT,
            focuscolor="#FFFFFF",
            focusthickness=1,
            relief="flat",
            font=self._font_badge,
            padding=(12, 7),
        )
        style.map(
            "CacheAccept.TButton",
            background=[("pressed", COLOR_ACCENT_PRESSED), ("active", COLOR_ACCENT_HOVER)],
            foreground=[("pressed", "#FFFFFF"), ("active", "#FFFFFF")],
        )

        style.configure(
            "CacheDecline.TButton",
            background=COLOR_CARD,
            foreground=COLOR_TEXT,
            bordercolor=COLOR_BORDER,
            lightcolor=COLOR_BORDER,
            darkcolor=COLOR_BORDER,
            focuscolor=COLOR_FOCUS,
            focusthickness=1,
            relief="flat",
            font=self._font_label,
            padding=(12, 7),
        )
        style.map(
            "CacheDecline.TButton",
            background=[("pressed", COLOR_BG), ("active", COLOR_BG)],
            bordercolor=[("focus", COLOR_FOCUS)],
        )

    def _create_card(self, parent: ttk.Frame) -> tuple[tk.Frame, ttk.Frame]:
        border_frame = tk.Frame(
            parent,
            bg=COLOR_CARD,
            highlightbackground=COLOR_BORDER,
            highlightcolor=COLOR_BORDER,
            highlightthickness=1,
            bd=0,
        )
        inner = ttk.Frame(border_frame, style="CardInner.TFrame", padding=20)
        inner.pack(fill="both", expand=True)
        inner.columnconfigure(0, weight=1)
        return border_frame, inner

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        outer = ttk.Frame(self.root, style="App.TFrame", padding=24)
        outer.grid(row=0, column=0, sticky="nsew")
        outer.columnconfigure(0, weight=1)

        self.column_frame = ttk.Frame(outer, style="App.TFrame")
        self.column_frame.grid(row=0, column=0, sticky="new")
        self.column_frame.columnconfigure(0, weight=1)

        # Title row
        header_frame = ttk.Frame(self.column_frame, style="App.TFrame")
        header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        header_frame.columnconfigure(0, weight=1)

        ttk.Label(header_frame, text="Конвертер валют", style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(header_frame, text=BNM_SOURCE, style="Subtitle.TLabel").grid(
            row=1, column=0, sticky="w", pady=(2, 0)
        )

        # Input card
        input_card_outer, input_card = self._create_card(self.column_frame)
        input_card_outer.grid(row=1, column=0, sticky="ew", pady=(0, 16))

        ttk.Label(input_card, text="Сумма", style="FieldLabel.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 4)
        )
        self.amount_entry = ttk.Entry(
            input_card,
            textvariable=self.amount_var,
            style="App.TEntry",
            font=self._font_input,
        )
        self.amount_entry.grid(row=1, column=0, sticky="ew", pady=(0, 14))

        currency_row = ttk.Frame(input_card, style="CardInner.TFrame")
        currency_row.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        currency_row.columnconfigure(0, weight=1, uniform="currency")
        currency_row.columnconfigure(1, weight=1, uniform="currency")

        ttk.Label(currency_row, text="Из валюты", style="FieldLabel.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 8), pady=(0, 4)
        )
        ttk.Label(currency_row, text="В валюту", style="FieldLabel.TLabel").grid(
            row=0, column=1, sticky="w", padx=(8, 0), pady=(0, 4)
        )

        self.from_combo = ttk.Combobox(
            currency_row,
            textvariable=self.from_var,
            state="readonly",
            style="App.TCombobox",
            font=self._font_input,
        )
        self.from_combo.grid(row=1, column=0, sticky="ew", padx=(0, 8))

        self.to_combo = ttk.Combobox(
            currency_row,
            textvariable=self.to_var,
            state="readonly",
            style="App.TCombobox",
            font=self._font_input,
        )
        self.to_combo.grid(row=1, column=1, sticky="ew", padx=(8, 0))

        date_header = ttk.Frame(input_card, style="CardInner.TFrame")
        date_header.grid(row=3, column=0, sticky="ew", pady=(0, 4))
        date_header.columnconfigure(0, weight=1)

        ttk.Label(date_header, text="Дата курса", style="FieldLabel.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(date_header, text="ДД.ММ.ГГГГ", style="Hint.TLabel").grid(
            row=0, column=1, sticky="e"
        )

        self.date_entry = ttk.Entry(
            input_card,
            textvariable=self.date_var,
            style="App.TEntry",
            font=self._font_input,
        )
        self.date_entry.grid(row=4, column=0, sticky="ew")

        self.date_hint_label = ttk.Label(
            input_card,
            textvariable=self.date_hint_var,
            style="FieldError.TLabel",
            justify="left",
        )
        self.date_hint_label.grid(row=5, column=0, sticky="ew", pady=(6, 0))
        self.date_hint_label.grid_remove()

        # Primary Convert button (~44 px height)
        self.convert_button = ttk.Button(
            self.column_frame,
            text="Конвертировать",
            style="Accent.TButton",
            command=self._on_convert_clicked,
        )
        self.convert_button.grid(row=2, column=0, sticky="ew", pady=(0, 16))

        # Result card
        result_card_outer, self.result_card = self._create_card(self.column_frame)
        result_card_outer.grid(row=3, column=0, sticky="ew", pady=(0, 12))

        self.placeholder_label = ttk.Label(
            self.result_card,
            text=_PLACEHOLDER_RESULT_TEXT,
            style="Placeholder.TLabel",
            justify="left",
        )
        self.placeholder_label.grid(row=0, column=0, sticky="ew", pady=8)

        self.result_content_frame = ttk.Frame(self.result_card, style="CardInner.TFrame")
        self.result_content_frame.columnconfigure(0, weight=1)

        self.result_amount_label = ttk.Label(
            self.result_content_frame,
            textvariable=self.result_amount_var,
            style="ResultAmount.TLabel",
        )
        self.result_amount_label.grid(row=0, column=0, sticky="w")

        self.result_details_label = ttk.Label(
            self.result_content_frame,
            textvariable=self.result_details_var,
            style="ResultDetails.TLabel",
            justify="left",
        )
        self.result_details_label.grid(row=1, column=0, sticky="ew", pady=(6, 10))

        badge_row = ttk.Frame(self.result_content_frame, style="CardInner.TFrame")
        badge_row.grid(row=2, column=0, sticky="w")
        self.status_badge_label = tk.Label(
            badge_row,
            textvariable=self.result_status_var,
            font=self._font_badge,
            bg=COLOR_SUCCESS_BG,
            fg=COLOR_SUCCESS,
            padx=10,
            pady=4,
            bd=0,
        )
        self.status_badge_label.pack(side="left")

        self.result_notes_label = ttk.Label(
            self.result_content_frame,
            textvariable=self.result_notes_var,
            style="WeekendNote.TLabel",
            justify="left",
        )
        self.result_notes_label.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        self.result_notes_label.grid_remove()

        # Error / Cache-offer banner
        self.banner_frame = tk.Frame(
            self.column_frame,
            bg=COLOR_ERROR_BG,
            highlightbackground=COLOR_ERROR,
            highlightcolor=COLOR_ERROR,
            highlightthickness=1,
            bd=0,
            padx=16,
            pady=12,
        )
        self.banner_frame.columnconfigure(0, weight=1)

        self.message_label = tk.Label(
            self.banner_frame,
            textvariable=self.message_var,
            font=self._font_label,
            bg=COLOR_ERROR_BG,
            fg=COLOR_ERROR,
            justify="left",
            anchor="w",
        )
        self.message_label.grid(row=0, column=0, sticky="ew")

        self.cache_offer_frame = tk.Frame(self.banner_frame, bg=COLOR_ERROR_BG)
        self.accept_cache_button = ttk.Button(
            self.cache_offer_frame,
            text="Использовать сохранённые курсы",
            style="CacheAccept.TButton",
            command=self._on_accept_cache,
        )
        self.accept_cache_button.pack(side="left", padx=(0, 8))
        self.decline_cache_button = ttk.Button(
            self.cache_offer_frame,
            text="Отмена",
            style="CacheDecline.TButton",
            command=self._on_decline_cache,
        )
        self.decline_cache_button.pack(side="left")

        # Footer status line
        self.status_label = ttk.Label(
            self.column_frame,
            textvariable=self.status_var,
            style="Footer.TLabel",
            justify="left",
        )
        self.status_label.grid(row=5, column=0, sticky="ew", pady=(4, 0))

    def _configure_window_geometry(self) -> None:
        self.root.update_idletasks()
        req_w = self.root.winfo_reqwidth()
        req_h = self.root.winfo_reqheight()

        default_w = max(560, req_w + 24)
        default_h = max(560, req_h + 48)
        min_w = max(500, req_w)
        min_h = max(520, req_h + 24)

        self.root.minsize(min_w, min_h)
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        pos_x = max(0, (screen_w - default_w) // 2)
        pos_y = max(0, (screen_h - default_h) // 2)
        self.root.geometry(f"{default_w}x{default_h}+{pos_x}+{pos_y}")
        self._update_wraplengths(default_w - 88)

    def _update_wraplengths(self, content_width: int) -> None:
        wrap = max(320, content_width)
        self.date_hint_label.configure(wraplength=wrap)
        self.placeholder_label.configure(wraplength=wrap)
        self.result_details_label.configure(wraplength=wrap)
        self.result_notes_label.configure(wraplength=wrap)
        self.message_label.configure(wraplength=wrap - 16)
        self.status_label.configure(wraplength=wrap + 40)

    def _on_window_configure(self, event: tk.Event[tk.Misc]) -> None:
        if event.widget is self.root:
            self._update_wraplengths(event.width - 88)

    def _bring_to_front_once(self) -> None:
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.after(
            300,
            lambda: None if self._destroyed else self.root.attributes("-topmost", False),
        )
        self.root.focus_force()
        self.amount_entry.focus_set()

    def _init_currency_choices(self) -> None:
        cached = self.service.load_cached_rate_table()
        if cached is not None:
            saved, cached_table = cached
            self._populate_currencies(cached_table)
            self.status_var.set(
                f"Загружен сохранённый список валют (дата курсов: "
                f"{saved.rate_date.strftime('%d.%m.%Y')}). Проверка актуальных курсов..."
            )
        else:
            self._populate_currencies(None)

    def _bind_events(self) -> None:
        self.amount_var.trace_add("write", lambda *_: self._update_convert_button_state())
        self.from_var.trace_add("write", lambda *_: self._update_convert_button_state())
        self.to_var.trace_add("write", lambda *_: self._update_convert_button_state())
        self.date_var.trace_add("write", lambda *_: self._on_date_edited())
        self.amount_entry.bind("<Return>", lambda _event: self._on_enter_pressed())
        self.root.bind("<Return>", lambda _event: self._on_enter_pressed())
        self.root.bind("<Configure>", self._on_window_configure)

    def _on_close(self) -> None:
        self._destroyed = True
        self.root.destroy()

    def _on_enter_pressed(self) -> None:
        if str(self.convert_button["state"]) != "disabled":
            self._on_convert_clicked()

    def _ensure_window_fits(self) -> None:
        self.root.update_idletasks()
        cur_w = self.root.winfo_width()
        cur_h = self.root.winfo_height()
        req_h = self.root.winfo_reqheight()
        if req_h > cur_h:
            self.root.minsize(self.root.minsize()[0], req_h)
            self.root.geometry(f"{cur_w}x{req_h}")

    def _on_date_edited(self) -> None:
        try:
            parse_requested_date(self.date_var.get(), today=self.service.today())
        except ValidationError as exc:
            self.date_hint_var.set(str(exc))
            self.date_hint_label.grid()
        else:
            self.date_hint_var.set("")
            self.date_hint_label.grid_remove()
        self._ensure_window_fits()

    def _populate_currencies(self, rate_table: RateTable | None) -> None:
        options = _build_currency_options(rate_table)
        prev_from = _extract_currency_code(self.from_var.get()) if self.from_var.get() else ""
        prev_to = _extract_currency_code(self.to_var.get()) if self.to_var.get() else ""

        self.from_combo["values"] = options
        self.to_combo["values"] = options

        code_to_option = {_extract_currency_code(opt): opt for opt in options}
        if prev_from in code_to_option:
            self.from_var.set(code_to_option[prev_from])
        if prev_to in code_to_option:
            self.to_var.set(code_to_option[prev_to])

    def _update_convert_button_state(self) -> None:
        ready = (
            not self._is_loading
            and bool(self.amount_var.get().strip())
            and bool(self.from_var.get().strip())
            and bool(self.to_var.get().strip())
        )
        self.convert_button.configure(state="normal" if ready else "disabled")

    def _clear_result(self) -> None:
        self.result_amount_var.set("—")
        self.result_rate_var.set("—")
        self.result_date_var.set("—")
        self.result_source_var.set("—")
        self.result_status_var.set("—")
        self.result_details_var.set("")
        self.result_notes_var.set("")
        self.result_notes_label.grid_remove()
        self.result_content_frame.grid_remove()
        self.placeholder_label.grid(row=0, column=0, sticky="ew", pady=8)

    def _show_error_banner(self, message: str) -> None:
        self.message_var.set(message)
        self.banner_frame.grid(row=4, column=0, sticky="ew", pady=(0, 12))
        self._ensure_window_fits()

    def _hide_error_banner(self) -> None:
        self.message_var.set("")
        self.banner_frame.grid_remove()

    def _show_cache_offer(self, request: ConversionRequest, outcome: CacheOfferOutcome) -> None:
        self._pending_cache_request = request
        self._pending_cache_saved = outcome.saved
        self.cache_offer_frame.grid(row=1, column=0, sticky="w", pady=(10, 0))
        self._show_error_banner(outcome.message)

    def _hide_cache_offer(self) -> None:
        self._pending_cache_request = None
        self._pending_cache_saved = None
        self.cache_offer_frame.grid_remove()

    def _load_initial_currencies(self) -> None:
        def worker() -> None:
            try:
                table = self.service.fetch_rates()
            except (NetworkError, UnusableSourceError, BnmParseError, OSError) as exc:
                error_msg = str(exc)
                self._dispatch_to_ui(lambda msg=error_msg: self._on_initial_load_failed(msg))
                return
            self._dispatch_to_ui(lambda t=table: self._on_initial_load_succeeded(t))

        threading.Thread(target=worker, daemon=True).start()

    def _dispatch_to_ui(self, callback: object) -> None:
        if self._destroyed:
            return
        try:
            self.root.after(0, callback)  # type: ignore[arg-type]
        except tk.TclError:
            pass

    def _on_initial_load_succeeded(self, rate_table: RateTable) -> None:
        self._populate_currencies(rate_table)
        self.status_var.set(
            f"Список валют загружен (дата курсов: {rate_table.rate_date.strftime('%d.%m.%Y')})."
        )

    def _on_initial_load_failed(self, error_text: str) -> None:
        cached = self.service.load_cached_rate_table()
        if cached is not None:
            saved, _ = cached
            self.status_var.set(
                f"Нет связи с БНМ. Доступны сохранённые курсы на "
                f"{saved.rate_date.strftime('%d.%m.%Y')}."
            )
        else:
            self.status_var.set(
                f"Не удалось загрузить курсы при запуске ({error_text}). Сохранённые курсы отсутствуют."
            )

    def _on_convert_clicked(self) -> None:
        if self._is_loading:
            return

        self._hide_cache_offer()
        self._hide_error_banner()

        try:
            amount = parse_amount(self.amount_var.get())
            requested_date = parse_requested_date(
                self.date_var.get(),
                today=self.service.today(),
            )
        except ValidationError as exc:
            self._clear_result()
            self._show_error_banner(str(exc))
            self.status_var.set("Ошибка проверки ввода.")
            return

        from_code = _extract_currency_code(self.from_var.get())
        to_code = _extract_currency_code(self.to_var.get())
        if not from_code or not to_code:
            self._clear_result()
            self._show_error_banner("Выберите исходную и целевую валюты.")
            self.status_var.set("Ошибка проверки ввода.")
            return

        request = ConversionRequest(
            amount=amount,
            from_code=from_code,
            to_code=to_code,
            requested_date=requested_date,
        )

        self._is_loading = True
        self._update_convert_button_state()
        self.status_var.set("Выполняется запрос курсов БНМ...")

        def worker() -> None:
            try:
                outcome = self.service.convert(request)
            except Exception as exc:
                outcome = ErrorOutcome(message=f"Ошибка выполнения конвертации: {exc}")
            self._dispatch_to_ui(
                lambda req=request, out=outcome: self._on_conversion_finished(req, out)
            )

        threading.Thread(target=worker, daemon=True).start()

    def _style_status_badge(self, status_text: str) -> None:
        if status_text == "live":
            self.status_badge_label.configure(bg=COLOR_SUCCESS_BG, fg=COLOR_SUCCESS)
        else:
            self.status_badge_label.configure(bg=COLOR_WARNING_BG, fg=COLOR_WARNING)

    def _display_success(self, request: ConversionRequest, outcome: SuccessOutcome) -> None:
        self._populate_currencies(outcome.rate_table)
        res = outcome.result
        rate_str = f"1 {request.from_code} = {format_effective_rate(res.rate)} {request.to_code}"
        date_str = res.rate_date.strftime("%d.%m.%Y")

        self.result_amount_var.set(f"{format_amount(res.amount)} {request.to_code}")
        self.result_rate_var.set(rate_str)
        self.result_date_var.set(date_str)
        self.result_source_var.set(outcome.source)
        self.result_status_var.set(res.status)
        self.result_details_var.set(f"{rate_str}  •  {date_str}  •  {outcome.source}")
        self._style_status_badge(res.status)

        notes = [part for part in (outcome.explanation, outcome.weekend_note) if part]
        if notes:
            self.result_notes_var.set("\n".join(notes))
            self.result_notes_label.grid()
        else:
            self.result_notes_var.set("")
            self.result_notes_label.grid_remove()

        self.placeholder_label.grid_remove()
        self.result_content_frame.grid(row=0, column=0, sticky="ew")
        self.status_var.set("Конвертация выполнена успешно.")
        self._ensure_window_fits()

    def _on_conversion_finished(
        self,
        request: ConversionRequest,
        outcome: ServiceOutcome,
    ) -> None:
        self._is_loading = False
        self._update_convert_button_state()

        if isinstance(outcome, SuccessOutcome):
            self._hide_cache_offer()
            self._hide_error_banner()
            self._display_success(request, outcome)
        elif isinstance(outcome, CacheOfferOutcome):
            self._clear_result()
            self.status_var.set("Ожидание решения по использованию сохранённых курсов.")
            self._show_cache_offer(request, outcome)
        elif isinstance(outcome, NoRatesOutcome):
            self._hide_cache_offer()
            self._clear_result()
            self._show_error_banner(outcome.message)
            self.status_var.set("Курсы недоступны.")
        elif isinstance(outcome, ErrorOutcome):
            self._hide_cache_offer()
            self._clear_result()
            self._show_error_banner(outcome.message)
            self.status_var.set("Операция не выполнена.")

    def _on_accept_cache(self) -> None:
        request = self._pending_cache_request
        saved = self._pending_cache_saved
        self._hide_cache_offer()
        self._hide_error_banner()
        if request is None:
            return
        outcome = self.service.convert_with_cache(request, saved=saved)
        self._on_conversion_finished(request, outcome)

    def _on_decline_cache(self) -> None:
        self._hide_cache_offer()
        self._clear_result()
        self._show_error_banner("Использование сохранённых курсов отклонено. Конвертация не выполнена.")
        self.status_var.set("Конвертация отменена.")


def run_app() -> None:
    """Start the Currency Converter Tkinter event loop."""
    _enable_windows_dpi_awareness()
    root = tk.Tk()
    CurrencyConverterApp(root)
    root.mainloop()

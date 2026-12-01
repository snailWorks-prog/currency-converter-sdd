"""Russian-language Tkinter desktop interface for Currency Converter."""

from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk

from currency_converter.converter import format_amount, format_effective_rate
from currency_converter.models import (
    BASE_CURRENCY,
    BASE_CURRENCY_NAME,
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
        self.root.resizable(False, False)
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
        self.message_var = tk.StringVar(value="")

        self._build_ui()
        self._init_currency_choices()
        self._bind_events()
        self._update_convert_button_state()
        self._load_initial_currencies()

    def _build_ui(self) -> None:
        main_frame = ttk.Frame(self.root, padding=16)
        main_frame.grid(row=0, column=0, sticky="nsew")

        ttk.Label(main_frame, text="Сумма:").grid(row=0, column=0, sticky="w", pady=(0, 8))
        self.amount_entry = ttk.Entry(main_frame, textvariable=self.amount_var, width=32)
        self.amount_entry.grid(row=0, column=1, sticky="ew", pady=(0, 8), padx=(12, 0))

        ttk.Label(main_frame, text="Из валюты:").grid(row=1, column=0, sticky="w", pady=(0, 8))
        self.from_combo = ttk.Combobox(
            main_frame,
            textvariable=self.from_var,
            state="readonly",
            width=30,
        )
        self.from_combo.grid(row=1, column=1, sticky="ew", pady=(0, 8), padx=(12, 0))

        ttk.Label(main_frame, text="В валюту:").grid(row=2, column=0, sticky="w", pady=(0, 8))
        self.to_combo = ttk.Combobox(
            main_frame,
            textvariable=self.to_var,
            state="readonly",
            width=30,
        )
        self.to_combo.grid(row=2, column=1, sticky="ew", pady=(0, 8), padx=(12, 0))

        ttk.Label(main_frame, text="Дата курса (ДД.ММ.ГГГГ):").grid(
            row=3, column=0, sticky="w", pady=(0, 4)
        )
        self.date_entry = ttk.Entry(main_frame, textvariable=self.date_var, width=32)
        self.date_entry.grid(row=3, column=1, sticky="ew", pady=(0, 4), padx=(12, 0))

        self.date_hint_label = ttk.Label(
            main_frame,
            textvariable=self.date_hint_var,
            wraplength=400,
            justify="left",
        )
        self.date_hint_label.grid(row=4, column=0, columnspan=2, sticky="w", pady=(0, 6))

        self.convert_button = ttk.Button(
            main_frame,
            text="Конвертировать",
            command=self._on_convert_clicked,
        )
        self.convert_button.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(4, 12))

        result_frame = ttk.LabelFrame(main_frame, text="Результат", padding=12)
        result_frame.grid(row=6, column=0, columnspan=2, sticky="ew")
        result_frame.columnconfigure(1, weight=1)

        rows = [
            ("Сумма к получению:", self.result_amount_var),
            ("Эффективный курс:", self.result_rate_var),
            ("Дата курса:", self.result_date_var),
            ("Источник:", self.result_source_var),
            ("Статус:", self.result_status_var),
        ]
        for idx, (label_text, var) in enumerate(rows):
            ttk.Label(result_frame, text=label_text).grid(
                row=idx, column=0, sticky="w", pady=2
            )
            ttk.Label(result_frame, textvariable=var).grid(
                row=idx, column=1, sticky="w", padx=(12, 0), pady=2
            )

        self.message_label = ttk.Label(
            main_frame,
            textvariable=self.message_var,
            wraplength=400,
            justify="left",
        )
        self.message_label.grid(row=7, column=0, columnspan=2, sticky="w", pady=(10, 0))

        self.cache_offer_frame = ttk.Frame(main_frame)
        self.accept_cache_button = ttk.Button(
            self.cache_offer_frame,
            text="Использовать сохранённые курсы",
            command=self._on_accept_cache,
        )
        self.accept_cache_button.pack(side="left", padx=(0, 8))
        self.decline_cache_button = ttk.Button(
            self.cache_offer_frame,
            text="Отмена",
            command=self._on_decline_cache,
        )
        self.decline_cache_button.pack(side="left")

        self.status_label = ttk.Label(
            main_frame,
            textvariable=self.status_var,
            wraplength=400,
            justify="left",
        )
        self.status_label.grid(row=9, column=0, columnspan=2, sticky="w", pady=(6, 0))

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
        self.root.bind("<Return>", lambda _event: self._on_enter_pressed())

    def _on_close(self) -> None:
        self._destroyed = True
        self.root.destroy()

    def _on_enter_pressed(self) -> None:
        if str(self.convert_button["state"]) != "disabled":
            self._on_convert_clicked()

    def _on_date_edited(self) -> None:
        try:
            parse_requested_date(self.date_var.get(), today=self.service.today())
        except ValidationError as exc:
            self.date_hint_var.set(str(exc))
        else:
            self.date_hint_var.set("")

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

    def _show_cache_offer(self, request: ConversionRequest, outcome: CacheOfferOutcome) -> None:
        self._pending_cache_request = request
        self._pending_cache_saved = outcome.saved
        self.cache_offer_frame.grid(row=8, column=0, columnspan=2, sticky="w", pady=(8, 0))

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

        try:
            amount = parse_amount(self.amount_var.get())
            requested_date = parse_requested_date(
                self.date_var.get(),
                today=self.service.today(),
            )
        except ValidationError as exc:
            self._clear_result()
            self.message_var.set(str(exc))
            self.status_var.set("Ошибка проверки ввода.")
            return

        from_code = _extract_currency_code(self.from_var.get())
        to_code = _extract_currency_code(self.to_var.get())
        if not from_code or not to_code:
            self._clear_result()
            self.message_var.set("Выберите исходную и целевую валюты.")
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
        self.message_var.set("")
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

    def _display_success(self, request: ConversionRequest, outcome: SuccessOutcome) -> None:
        self._populate_currencies(outcome.rate_table)
        res = outcome.result
        self.result_amount_var.set(f"{format_amount(res.amount)} {request.to_code}")
        self.result_rate_var.set(
            f"1 {request.from_code} = {format_effective_rate(res.rate)} {request.to_code}"
        )
        self.result_date_var.set(res.rate_date.strftime("%d.%m.%Y"))
        self.result_source_var.set(outcome.source)
        self.result_status_var.set(res.status)

        notes = [part for part in (outcome.explanation, outcome.weekend_note) if part]
        self.message_var.set("\n".join(notes))
        self.status_var.set("Конвертация выполнена успешно.")

    def _on_conversion_finished(
        self,
        request: ConversionRequest,
        outcome: ServiceOutcome,
    ) -> None:
        self._is_loading = False
        self._update_convert_button_state()

        if isinstance(outcome, SuccessOutcome):
            self._hide_cache_offer()
            self._display_success(request, outcome)
        elif isinstance(outcome, CacheOfferOutcome):
            self._clear_result()
            self.message_var.set(outcome.message)
            self.status_var.set("Ожидание решения по использованию сохранённых курсов.")
            self._show_cache_offer(request, outcome)
        elif isinstance(outcome, NoRatesOutcome):
            self._hide_cache_offer()
            self._clear_result()
            self.message_var.set(outcome.message)
            self.status_var.set("Курсы недоступны.")
        elif isinstance(outcome, ErrorOutcome):
            self._hide_cache_offer()
            self._clear_result()
            self.message_var.set(outcome.message)
            self.status_var.set("Операция не выполнена.")

    def _on_accept_cache(self) -> None:
        request = self._pending_cache_request
        saved = self._pending_cache_saved
        self._hide_cache_offer()
        if request is None:
            return
        outcome = self.service.convert_with_cache(request, saved=saved)
        self._on_conversion_finished(request, outcome)

    def _on_decline_cache(self) -> None:
        self._hide_cache_offer()
        self._clear_result()
        self.message_var.set("Использование сохранённых курсов отклонено. Конвертация не выполнена.")
        self.status_var.set("Конвертация отменена.")


def run_app() -> None:
    """Start the Currency Converter Tkinter event loop."""
    root = tk.Tk()
    CurrencyConverterApp(root)
    root.mainloop()

"""Russian-language Tkinter desktop interface for Currency Converter."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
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
    UnusableSourceError,
)
from currency_converter.service import (
    CurrencyConverterService,
    ErrorOutcome,
    ServiceOutcome,
    SuccessOutcome,
)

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

        self.root.title("Конвертер валют — БНМ")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.amount_var = tk.StringVar(value="")
        self.from_var = tk.StringVar(value="")
        self.to_var = tk.StringVar(value="")

        self.status_var = tk.StringVar(value="Загрузка списка валют БНМ...")
        self.result_amount_var = tk.StringVar(value="—")
        self.result_rate_var = tk.StringVar(value="—")
        self.result_date_var = tk.StringVar(value="—")
        self.result_source_var = tk.StringVar(value="—")
        self.result_status_var = tk.StringVar(value="—")
        self.message_var = tk.StringVar(value="")

        self._build_ui()
        self._populate_currencies(None)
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

        self.convert_button = ttk.Button(
            main_frame,
            text="Конвертировать",
            command=self._on_convert_clicked,
        )
        self.convert_button.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 12))

        result_frame = ttk.LabelFrame(main_frame, text="Результат", padding=12)
        result_frame.grid(row=4, column=0, columnspan=2, sticky="ew")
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
            wraplength=380,
            justify="left",
        )
        self.message_label.grid(row=5, column=0, columnspan=2, sticky="w", pady=(10, 0))

        self.status_label = ttk.Label(
            main_frame,
            textvariable=self.status_var,
            wraplength=380,
            justify="left",
        )
        self.status_label.grid(row=6, column=0, columnspan=2, sticky="w", pady=(6, 0))

    def _bind_events(self) -> None:
        self.amount_var.trace_add("write", lambda *_: self._update_convert_button_state())
        self.from_var.trace_add("write", lambda *_: self._update_convert_button_state())
        self.to_var.trace_add("write", lambda *_: self._update_convert_button_state())
        self.root.bind("<Return>", lambda _event: self._on_enter_pressed())

    def _on_close(self) -> None:
        self._destroyed = True
        self.root.destroy()

    def _on_enter_pressed(self) -> None:
        if str(self.convert_button["state"]) != "disabled":
            self._on_convert_clicked()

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

    def _load_initial_currencies(self) -> None:
        def worker() -> None:
            try:
                table = self.service.fetch_rates()
            except (NetworkError, UnusableSourceError, BnmParseError) as exc:
                self._dispatch_to_ui(lambda: self._on_initial_load_failed(str(exc)))
                return
            self._dispatch_to_ui(lambda: self._on_initial_load_succeeded(table))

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
        self.status_var.set(f"Не удалось загрузить курсы при запуске: {error_text}")

    def _on_convert_clicked(self) -> None:
        if self._is_loading:
            return

        raw_amount = self.amount_var.get().strip().replace(",", ".")
        try:
            amount = Decimal(raw_amount)
        except InvalidOperation:
            self._clear_result()
            self.message_var.set("Введите корректную положительную сумму.")
            return

        if not amount.is_finite() or amount <= 0:
            self._clear_result()
            self.message_var.set("Сумма должна быть положительным конечным числом.")
            return

        from_code = _extract_currency_code(self.from_var.get())
        to_code = _extract_currency_code(self.to_var.get())
        if not from_code or not to_code:
            self._clear_result()
            self.message_var.set("Выберите исходную и целевую валюты.")
            return

        request = ConversionRequest(
            amount=amount,
            from_code=from_code,
            to_code=to_code,
            requested_date=self.service.today(),
        )

        self._is_loading = True
        self._update_convert_button_state()
        self.message_var.set("")
        self.status_var.set("Выполняется запрос курсов БНМ...")

        def worker() -> None:
            outcome = self.service.convert(request)
            self._dispatch_to_ui(lambda: self._on_conversion_finished(request, outcome))

        threading.Thread(target=worker, daemon=True).start()

    def _on_conversion_finished(
        self,
        request: ConversionRequest,
        outcome: ServiceOutcome,
    ) -> None:
        self._is_loading = False
        self._update_convert_button_state()

        if isinstance(outcome, SuccessOutcome):
            self._populate_currencies(outcome.rate_table)
            res = outcome.result
            self.result_amount_var.set(f"{format_amount(res.amount)} {request.to_code}")
            self.result_rate_var.set(
                f"1 {request.from_code} = {format_effective_rate(res.rate)} {request.to_code}"
            )
            self.result_date_var.set(res.rate_date.strftime("%d.%m.%Y"))
            self.result_source_var.set(outcome.source)
            self.result_status_var.set(res.status)
            self.message_var.set(outcome.explanation or "")
            self.status_var.set("Конвертация выполнена успешно.")
        elif isinstance(outcome, ErrorOutcome):
            self._clear_result()
            self.message_var.set(outcome.message)
            self.status_var.set("Операция не выполнена.")


def run_app() -> None:
    """Start the Currency Converter Tkinter event loop."""
    root = tk.Tk()
    CurrencyConverterApp(root)
    root.mainloop()

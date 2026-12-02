# Quickstart: Currency Converter

## Prerequisites

- Python 3.12 (Python 3.11 is the minimum supported version).
- A Python installation with Tk support. Check with `python -m tkinter`; a test
  window should open.
- Network access to the official BNM source for live-rate scenarios.

## Install Development Dependency

From the repository root in PowerShell:

```powershell
python -m pip install -r requirements-dev.txt
```

The file contains pytest only; the application runtime uses the Python standard
library.

## Run Offline Tests

From the repository root:

```powershell
python -m pytest
```

All tests use local fixtures, fakes, or synthesized responses and must complete
without calling BNM.

## Run the Application

From the repository root in PowerShell:

```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
python -m currency_converter
```

The window opens in Russian. The amount and currency selections enable Convert when
complete. Enter a date in `02.12.2026` format or keep today's default, then convert.

## Acceptance Walkthroughs

1. **Live conversion**: With a normal network connection, convert between two
   currencies. Verify the amount, effective rate, BNM response date, source, and `live`
   status; target the specified 3-second outcome for a usable requested date.
2. **Decimal and same-currency behavior**: Try `1,25`, convert a currency to itself,
   and confirm the accepted amount and rate 1.
3. **Invalid input**: Try empty, text, zero, negative, NaN, infinity, a value above
   `999999999999.99`, and a date after today. Each must show a Russian error and no
   result.
4. **Offline persistence**: Fetch usable rates once, close and restart the app with
   network disabled, accept the offered cache, and confirm the original rate date and
   fetch date are shown.
5. **Fallback and weekend**: Use controlled fixtures/fakes in tests to verify
   descending earlier-date search, weekend note, HTTP 404, empty and malformed XML,
   and preservation of the last successful cache. No acceptance test needs live
   requests for error fixtures.

## Related Design

- Data and validation rules: [data-model.md](data-model.md)
- External source behavior: [contracts/bnm-source.md](contracts/bnm-source.md)
- User-visible behavior: [contracts/user-interface.md](contracts/user-interface.md)

## Результаты ручной приёмки (Phase 3)

- Дата проверки: <02.12.2026>
- Коммит `main`, на котором проводилась проверка: <6adc7f5>
- Среда: Windows, запуск `$env:PYTHONPATH="src"; python -m currency_converter`
- Проверку выполнил автор вручную. Сценарии, которые вручную воспроизвести нельзя (HTTP 404, пустой ответ, некорректный XML, исчерпанное окно поиска в 10 дней), покрыты автоматическими тестами (`python -m pytest`, 120 passed) и в этот протокол не включены (см. T034).

### T032. Живая конвертация (SC-001, SC-003, SC-004, SC-005)

| Сценарий | Ожидание по spec.md | Результат |
|---|---|---|
| USD → EUR и EUR → USD, суммы 10.00 / 123.45 / 10 000.00 | Показаны результат (2 знака), курс, дата курса, источник БНМ, статус live | Пройден |
| MDL → EUR и EUR → MDL, те же суммы | То же | Пройден |
| Круговая конвертация MDL → EUR → MDL (SC-003) | Отклонение от исходной суммы не больше 0.005 × (1 + r), r ≈ 20 (около 0.1); для EUR → MDL → EUR не больше 0.01 | Пройден; отклонение для MDL → EUR → MDL наблюдалось порядка сотых долей (например, 10.00 → около 10.07), в пределах допуска |
| Сумма с десятичной запятой (`12,5`) | Принимается как 12.5 | Пройден |
| Одинаковые валюты | Результат равен сумме, курс 1, без ошибки | Пройден |
| Очень малая сумма (`0.0001`) | Корректный результат без ошибки, округление до 2 знаков | Пройден |
| Очень большая сумма | Значение выше допустимого предела отклоняется с сообщением, значение в пределах принимается | Пройден |
| Неверный ввод: пусто, `abc`, `0`, `-5`, `NaN`, `inf` (SC-004) | Русское сообщение об ошибке, результат не показывается, окно не закрывается | Пройден |
| Время от нажатия «Конвертировать» до результата (SC-001) | Не более 3 секунд при обычном соединении | Пройден, около <ВРЕМЯ> с |

Расхождений с `spec.md` не выявлено.

### T033. Офлайн и кэш (SC-002, SC-006)

| Сценарий | Ожидание по spec.md | Результат |
|---|---|---|
| Файл кэша после успешной конвертации | `%LOCALAPPDATA%\CurrencyConverter\cache.json` создан | Пройден |
| Сеть отключена, приложение перезапущено, есть кэш | Предлагается использовать сохранённые курсы с указанием даты курса и даты получения, статус `cached (fetched on <дата>)`, окно не закрывается | Пройден |
| Сеть отключена, кэш удалён (переименован) | Понятное сообщение об отсутствии курсов, результат не показывается, окно остаётся открытым | Пройден |

Расхождений с `spec.md` не выявлено.

### T034. Даты и источник

Выполняется отдельно, результаты будут добавлены ниже.
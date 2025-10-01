import json
import logging
import os
from datetime import datetime
from functools import wraps
from typing import Any, Callable, Dict, List, Optional

import pandas as pd
from dateutil.relativedelta import relativedelta

# Настройка логирования
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)


def json_serial(obj: Any) -> str:
    """Сериализатор для объектов, не поддерживаемых JSON по умолчанию, например, datetime."""
    if isinstance(obj, (datetime, pd.Timestamp)):
        return obj.isoformat()  # type: ignore[no-any-return]
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def log_to_file(filename: Optional[str] = None) -> Callable:
    """
    Декоратор, который записывает результат функции в JSON-файл.
    Если имя файла не предоставлено, используется имя функции и текущая дата.
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            result = func(*args, **kwargs)

            if filename is None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                log_filename = f"{func.__name__}_{timestamp}.json"
            else:
                log_filename = filename

            try:
                with open(log_filename, "w", encoding="utf-8") as f:
                    if isinstance(result, str):
                        # Если результат уже строка, предполагаем, что это готовый JSON
                        f.write(result)
                    else:
                        # Иначе, сериализуем с кастомным обработчиком
                        json.dump(
                            result, f, ensure_ascii=False, indent=2, default=json_serial
                        )
                logging.info(
                    f"Результат функции '{func.__name__}' записан в файл {log_filename}"
                )
            except Exception as e:
                logging.error(
                    f"Ошибка при записи результата в файл {log_filename}: {e}"
                )

            return result

        return wrapper

    return decorator


@log_to_file()
def spending_by_category(
    transactions: pd.DataFrame, category: str, date_str: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Фильтрует транзакции по заданной категории за последние три месяца.
    """
    logging.info(f"Анализ трат по категории '{category}'")
    try:
        end_date = (
            datetime.strptime(date_str, "%Y-%m-%d") if date_str else datetime.now()
        )
    except ValueError:
        logging.error("Неверный формат даты. Используйте YYYY-MM-DD.")
        return []

    start_date = end_date - relativedelta(months=3)

    mask = (
        (transactions["Дата операции"] >= start_date)
        & (transactions["Дата операции"] <= end_date)
        & (transactions["Категория"].str.lower() == category.lower())
    )
    filtered_df = transactions.loc[mask]

    result_list = filtered_df.to_dict("records")
    logging.info(
        f"Найдено {len(result_list)} транзакций в категории '{category}' за последние 3 месяца."
    )

    return result_list  # type: ignore[no-any-return]


@log_to_file()
def spending_by_weekday(
    transactions: pd.DataFrame, date_str: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Возвращает средние траты по дням недели за последние 3 месяца.
    """
    try:
        end_date = (
            datetime.strptime(date_str, "%Y-%m-%d") if date_str else datetime.now()
        )
    except ValueError:
        return []

    start_date = end_date - relativedelta(months=3)
    df = transactions.copy()

    if not pd.api.types.is_datetime64_any_dtype(df.get("Дата операции")):
        df["Дата операции"] = pd.to_datetime(df["Дата операции"], errors="coerce")
    df = df.dropna(subset=["Дата операции"])

    if "Сумма платежа" not in df.columns:
        return []

    period_mask = (df["Дата операции"] >= start_date) & (
        df["Дата операции"] <= end_date
    )
    df_period = df.loc[period_mask]
    if df_period.empty:
        return []

    df_period = df_period[df_period["Сумма платежа"].astype(float) < 0].copy()
    if df_period.empty:
        return []

    locale_to_use = "ru_RU.UTF-8" if os.name != "nt" else "ru_RU"
    try:
        df_period["weekday"] = df_period["Дата операции"].dt.day_name(
            locale=locale_to_use
        )
    except Exception:
        weekday_map = {
            0: "Понедельник",
            1: "Вторник",
            2: "Среда",
            3: "Четверг",
            4: "Пятница",
            5: "Суббота",
            6: "Воскресенье",
        }
        df_period["weekday"] = df_period["Дата операции"].dt.weekday.map(weekday_map)

    df_period["amount"] = df_period["Сумма платежа"].astype(float).abs()
    grouped = df_period.groupby("weekday")["amount"].mean().round(2)

    result = [{"weekday": k, "amount": float(v)} for k, v in grouped.items()]
    return result

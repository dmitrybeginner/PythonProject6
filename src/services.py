import json
import logging
import re
from datetime import datetime
from math import ceil
from typing import Any, Dict, List, Union

import pandas as pd

# Настройка логирования
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)


def _ensure_dataframe(
    transactions: Union[pd.DataFrame, List[Dict[str, Any]]],
) -> pd.DataFrame:
    """Приводит входные транзакции к DataFrame, если нужно."""
    if isinstance(transactions, pd.DataFrame):
        return transactions.copy()
    return pd.DataFrame(transactions)


def find_transactions(transactions: pd.DataFrame, query: str) -> str:
    """
    Фильтрует транзакции по строке поиска в описании или категории.

    Args:
        transactions: DataFrame с транзакциями.
        query: Строка для поиска.

    Returns:
        Строка в формате JSON со списком найденных транзакций.
    """
    logging.info(f"Выполняется поиск по запросу: '{query}'")

    if query is None or not query.strip():
        logging.warning("Поисковый запрос пуст.")
        return json.dumps([], ensure_ascii=False, indent=2)

    # Поиск без учета регистра
    query_lower = query.lower()

    # Фильтруем NaN значения в 'Описание' и 'Категория' перед использованием .str.contains()
    description_mask = transactions["Описание"].notna() & transactions[
        "Описание"
    ].str.lower().str.contains(query_lower)
    category_mask = transactions["Категория"].notna() & transactions[
        "Категория"
    ].str.lower().str.contains(query_lower)

    # Объединяем маски через OR
    result_df = transactions[description_mask | category_mask]

    # Преобразуем в список словарей
    result_list = result_df.to_dict("records")

    # Конвертируем Timestamp в строки
    for record in result_list:
        for key, value in record.items():
            if isinstance(value, pd.Timestamp):
                record[key] = value.strftime("%Y-%m-%d %H:%M:%S")

    logging.info(f"Найдено {len(result_list)} транзакций.")

    return json.dumps(result_list, ensure_ascii=False, indent=2)


def calculate_cashback_categories(
    year: int, month: int, transactions: Union[pd.DataFrame, List[Dict[str, Any]]]
) -> str:
    """
    Выгодные категории повышенного кешбэка: считает потенциальный кешбэк по категориям
    за указанный месяц и год. Ставка кешбэка принята 1 ₽ на каждые 100 ₽ расходов.

    Args:
        year: Год анализа.
        month: Месяц анализа (1-12).
        transactions: Список словарей или DataFrame с полями 'Дата операции', 'Категория', 'Сумма платежа'.

    Returns:
        JSON-строка с маппингом {Категория: сумма_кешбэка}.
    """
    logging.info(f"Анализ выгодных категорий кешбэка за {year}-{month:02d}")
    df = _ensure_dataframe(transactions)

    # Приводим даты
    if not pd.api.types.is_datetime64_any_dtype(df.get("Дата операции")):
        df["Дата операции"] = pd.to_datetime(df["Дата операции"], errors="coerce")
    df = df.dropna(subset=["Дата операции"])

    # Фильтр по месяцу/году
    mask_month = (df["Дата операции"].dt.year == year) & (
        df["Дата операции"].dt.month == month
    )
    df_month = df.loc[mask_month]

    if df_month.empty:
        logging.warning("Нет транзакций за указанный период.")
        return json.dumps({}, ensure_ascii=False, indent=2)

    # Считаем расходы (отрицательные суммы платежа). Берём модуль значений.
    expenses = df_month.copy()
    if "Сумма платежа" not in expenses.columns:
        logging.warning("Отсутствует поле 'Сумма платежа'.")
        return json.dumps({}, ensure_ascii=False, indent=2)

    expenses["abs_amount"] = expenses["Сумма платежа"].astype(float).abs()
    expenses = expenses[expenses["Сумма платежа"].astype(float) < 0]

    if expenses.empty:
        return json.dumps({}, ensure_ascii=False, indent=2)

    # 1 ₽ на каждые 100 ₽
    grouped = expenses.groupby("Категория", dropna=False)["abs_amount"].sum()
    cashback = (grouped // 100).astype(int)

    result = {
        str(cat) if pd.notna(cat) else "Не указано": int(amount)
        for cat, amount in cashback.items()
    }
    logging.info("Рассчитан кешбэк по категориям")
    return json.dumps(result, ensure_ascii=False, indent=2)


def investment_bank(
    month: str, transactions: Union[pd.DataFrame, List[Dict[str, Any]]], limit: int
) -> float:
    """
    Инвесткопилка: суммирует округления расходов до кратности 'limit' за указанный месяц (YYYY-MM).

    Для каждой расходной операции вычисляется: ceil(|amount| / limit) * limit - |amount|.
    Учитываются только траты (отрицательные 'Сумма платежа').
    """
    logging.info(f"Расчет Инвесткопилки за {month} с лимитом округления {limit}")
    df = _ensure_dataframe(transactions)

    # Приводим дату, фильтруем по месяцу
    if not pd.api.types.is_datetime64_any_dtype(df.get("Дата операции")):
        df["Дата операции"] = pd.to_datetime(df["Дата операции"], errors="coerce")
    df = df.dropna(subset=["Дата операции"])

    try:
        target = datetime.strptime(month, "%Y-%m")
    except ValueError:
        logging.error("Неверный формат месяца. Используйте 'YYYY-MM'.")
        return 0.0

    df = df[
        (df["Дата операции"].dt.year == target.year)
        & (df["Дата операции"].dt.month == target.month)
    ]
    if df.empty or "Сумма платежа" not in df.columns:
        return 0.0

    # Только расходы
    expenses = df[df["Сумма платежа"].astype(float) < 0].copy()
    if expenses.empty:
        return 0.0

    abs_amounts = expenses["Сумма платежа"].astype(float).abs()
    rounded = abs_amounts.apply(lambda x: ceil(x / limit) * limit)
    diffs = rounded - abs_amounts
    total = float(diffs.sum())
    logging.info(f"Итоговая сумма Инвесткопилки: {total}")
    return total


def find_phone_transactions(
    transactions: Union[pd.DataFrame, List[Dict[str, Any]]],
) -> str:
    """
    Поиск по телефонным номерам в описании. Возвращает JSON найденных транзакций.
    Распознаются российские мобильные форматы вида: +7 9XX XXX-XX-XX с доп. пробелами/дефисами.
    """
    if isinstance(transactions, pd.DataFrame):
        transactions_list = transactions.to_dict("records")
    else:
        transactions_list = transactions

    phone_pattern = re.compile(r"\+7\s*9\d{2}[\s-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}")

    def has_phone(transaction: Dict[str, Any]) -> bool:
        description = transaction.get("Описание")
        if isinstance(description, str):
            return bool(phone_pattern.search(description))
        return False

    filtered_transactions = list(filter(has_phone, transactions_list))

    # Обработка datetime для сериализации в JSON
    for record in filtered_transactions:
        for key, value in record.items():
            if isinstance(value, pd.Timestamp):
                record[key] = value.isoformat()

    return json.dumps(filtered_transactions, ensure_ascii=False, indent=2)


def find_person_transfers(
    transactions: Union[pd.DataFrame, List[Dict[str, Any]]],
) -> str:
    """
    Поиск переводов физическим лицам: категория 'Переводы' и в описании 'Имя И.' (кириллица).
    Возвращает JSON найденных транзакций.
    """
    df = _ensure_dataframe(transactions)
    if "Категория" not in df.columns or "Описание" not in df.columns:
        return json.dumps([], ensure_ascii=False, indent=2)

    name_initial_pattern = re.compile(r"\b[А-ЯЁ][а-яё]+\s[А-ЯЁ]\.")
    mask = df["Категория"].fillna("").astype(str).str.fullmatch(r"\s*Переводы\s*") & df[
        "Описание"
    ].fillna("").astype(str).str.contains(name_initial_pattern)

    result_df = df.loc[mask]
    records = result_df.to_dict("records")
    for rec in records:
        for k, v in list(rec.items()):
            if isinstance(v, pd.Timestamp):
                rec[k] = v.strftime("%Y-%m-%d %H:%M:%S")
    return json.dumps(records, ensure_ascii=False, indent=2)

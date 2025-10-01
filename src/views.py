import json
from datetime import datetime, timedelta

import pandas as pd

from src.utils import (
    get_currency_rates,
    get_greeting,
    get_stock_prices,
    get_user_settings,
)


def get_main_page_data(df: pd.DataFrame, date_str: str) -> str:
    """
    Формирует JSON-ответ для главной страницы на основе предоставленной даты.

    Args:
        df: DataFrame с транзакциями.
        date_str: Строка с датой и временем в формате YYYY-MM-DD HH:MM:SS.

    Returns:
        Строка в формате JSON с данными для главной страницы.
    """
    try:
        input_date = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return json.dumps(
            {"error": "Неверный формат даты. Используйте YYYY-MM-DD HH:MM:SS"},
            ensure_ascii=False,
        )

    # Загрузка настроек
    user_settings = get_user_settings("user_settings.json")

    if df.empty:
        return json.dumps(
            {"error": "Не удалось прочитать данные по транзакциям"}, ensure_ascii=False
        )

    # Фильтрация данных по дате (с начала месяца до указанной даты)
    start_of_month = input_date.replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    mask = (df["Дата операции"] >= start_of_month) & (df["Дата операции"] <= input_date)
    df_filtered = df[mask].copy()

    # 1. Приветствие
    greeting = get_greeting()

    # 2. Анализ по картам
    card_info = []
    # Убираем NaN, пустые строки и дубликаты
    valid_cards = df_filtered["Номер карты"].dropna().unique()
    for card in valid_cards:
        if isinstance(card, str) and card.strip():
            card_df = df_filtered[df_filtered["Номер карты"] == card]
            # Расходы - это отрицательные транзакции
            total_spent = card_df[card_df["Сумма платежа"] < 0]["Сумма платежа"].sum()
            # Кешбэк 1% от расходов
            cashback = abs(total_spent) * 0.01
            card_info.append(
                {
                    "last_digits": card,
                    "total_spent": abs(round(total_spent, 2)),
                    "cashback": round(cashback, 2),
                }
            )

    # 3. Топ-5 транзакций
    # Создаем копию, чтобы избежать предупреждения SettingWithCopyWarning
    df_top = df_filtered.copy()
    df_top["abs_amount"] = df_top["Сумма платежа"].abs()
    top_transactions_df = df_top.sort_values(by="abs_amount", ascending=False).head(5)

    formatted_top_transactions = [
        {
            "date": pd.to_datetime(t["Дата операции"]).strftime("%d.%m.%Y"),
            "amount": t["Сумма платежа"],
            "category": t["Категория"],
            "description": t["Описание"],
        }
        for t in top_transactions_df.to_dict("records")
    ]

    # 4. Курсы валют и 5. Цены на акции
    currency_rates = get_currency_rates(user_settings.get("user_currencies", []))
    stock_prices = get_stock_prices(user_settings.get("user_stocks", []))

    # Сборка финального JSON
    result = {
        "greeting": greeting,
        "cards": card_info,
        "top_transactions": formatted_top_transactions,
        "currency_rates": currency_rates,
        "stock_prices": stock_prices,
    }

    return json.dumps(result, ensure_ascii=False, indent=2)


def get_events_page_data(df: pd.DataFrame, date_str: str, period: str = "M") -> str:
    """
    Формирует JSON-ответ для страницы "События".

    Args:
        df: DataFrame с транзакциями.
        date_str: Строка с датой и временем в формате YYYY-MM-DD HH:MM:SS.
        period: Период для анализа ('W', 'M', 'Y', 'ALL'). По умолчанию 'M'.

    Returns:
        Строка в формате JSON с данными для страницы "События".
    """
    try:
        end_date = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return json.dumps(
            {"error": "Неверный формат даты. Используйте YYYY-MM-DD HH:MM:SS"},
            ensure_ascii=False,
        )

    if df.empty:
        return json.dumps(
            {"error": "Не удалось прочитать данные по транзакциям"}, ensure_ascii=False
        )

    # Логика определения начальной даты в зависимости от периода
    if period == "W":
        start_date = end_date - timedelta(days=end_date.weekday())
        start_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == "Y":
        start_date = end_date.replace(
            month=1, day=1, hour=0, minute=0, second=0, microsecond=0
        )
    elif period == "ALL":
        start_date = df["Дата операции"].min()
    else:  # "M"
        start_date = end_date.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    mask = (df["Дата операции"] >= start_date) & (df["Дата операции"] <= end_date)
    df_filtered = df[mask].copy()

    # Расчет расходов
    expenses_df = df_filtered[df_filtered["Сумма платежа"] < 0].copy()
    total_expenses = int(abs(round(expenses_df["Сумма платежа"].sum())))

    # Раздел "Переводы и наличные"
    transfer_cash_categories = ["Наличные", "Переводы"]
    transfers_cash_df = expenses_df[
        expenses_df["Категория"].isin(transfer_cash_categories)
    ]
    transfers_and_cash_grouped = (
        transfers_cash_df.groupby("Категория")["Сумма платежа"]
        .sum()
        .abs()
        .round()
        .astype(int)
        .reset_index()
    )
    transfers_and_cash_list = sorted(
        transfers_and_cash_grouped.rename(columns={"Сумма платежа": "amount"}).to_dict(
            "records"
        ),
        key=lambda x: x["amount"],
        reverse=True,
    )

    # Раздел "Основные" расходы
    main_expenses_df = expenses_df[
        ~expenses_df["Категория"].isin(transfer_cash_categories)
    ]
    main_expenses_grouped = (
        main_expenses_df.groupby("Категория")["Сумма платежа"]
        .sum()
        .abs()
        .round()
        .astype(int)
        .sort_values(ascending=False)
    )

    main_expenses_list = []
    if len(main_expenses_grouped) > 7:
        top_7 = main_expenses_grouped.head(7)
        other_sum = main_expenses_grouped.iloc[7:].sum()
        for category, amount in top_7.items():
            main_expenses_list.append({"category": category, "amount": int(amount)})
        if other_sum > 0:
            main_expenses_list.append(
                {"category": "Остальное", "amount": int(other_sum)}
            )
    else:
        main_expenses_list = [
            {"category": cat, "amount": int(amt)}
            for cat, amt in main_expenses_grouped.items()
        ]

    expenses_structure = {
        "total_amount": total_expenses,
        "main": main_expenses_list,
        "transfers_and_cash": transfers_and_cash_list,
    }

    # Расчет доходов
    income_df = df_filtered[df_filtered["Сумма платежа"] > 0].copy()
    total_income = int(round(income_df["Сумма платежа"].sum()))
    income_grouped = (
        income_df.groupby("Категория")["Сумма платежа"]
        .sum()
        .round()
        .astype(int)
        .sort_values(ascending=False)
    )
    income_list = [
        {"category": cat, "amount": int(amt)} for cat, amt in income_grouped.items()
    ]

    income_structure = {
        "total_amount": total_income,
        "main": income_list,
    }

    # Загрузка настроек для курсов и акций
    user_settings = get_user_settings("user_settings.json")
    currency_rates = get_currency_rates(user_settings.get("user_currencies", []))
    stock_prices = get_stock_prices(user_settings.get("user_stocks", []))

    # Финальная сборка
    result = {
        "expenses": expenses_structure,
        "income": income_structure,
        "currency_rates": currency_rates,
        "stock_prices": stock_prices,
    }

    return json.dumps(result, ensure_ascii=False, indent=2)

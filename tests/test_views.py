import json
from unittest.mock import Mock, patch

import pandas as pd

from src.views import get_events_page_data, get_main_page_data


@patch("src.views.get_stock_prices")
@patch("src.views.get_currency_rates")
@patch("src.views.get_user_settings")
@patch("src.views.get_greeting")
def test_get_main_page_data_success(
    mock_get_greeting: Mock,
    mock_get_user_settings: Mock,
    mock_get_currency_rates: Mock,
    mock_get_stock_prices: Mock,
) -> None:
    """Тест успешного формирования JSON-ответа для главной страницы."""
    # Настройка моков
    mock_get_greeting.return_value = "Тестовое приветствие"
    mock_get_user_settings.return_value = {"user_currencies": ["USD"], "user_stocks": ["AAPL"]}
    mock_df = pd.DataFrame(
        {
            "Дата операции": pd.to_datetime(["2021-12-15 12:00:00", "2021-12-10 10:00:00"]),
            "Номер карты": ["*1234", "*1234"],
            "Сумма платежа": [-1000.0, -500.0],
            "Категория": ["Еда", "Транспорт"],
            "Описание": ["Ресторан", "Такси"],
        }
    )
    mock_get_currency_rates.return_value = [{"currency": "USD", "rate": 90.0}]
    mock_get_stock_prices.return_value = [{"stock": "AAPL", "price": 150.0}]

    date_input = "2021-12-31 23:59:59"
    result_json_str = get_main_page_data(mock_df, date_input)
    result_data = json.loads(result_json_str)

    # Проверка всех ключей верхнего уровня
    assert "greeting" in result_data
    assert "cards" in result_data
    assert "top_transactions" in result_data
    assert "currency_rates" in result_data
    assert "stock_prices" in result_data

    # Проверка содержимого
    assert result_data["greeting"] == "Тестовое приветствие"
    assert result_data["currency_rates"][0]["rate"] == 90.0
    assert result_data["stock_prices"][0]["price"] == 150.0

    # Проверка логики агрегации по картам
    assert len(result_data["cards"]) == 1
    card_summary = result_data["cards"][0]
    assert card_summary["last_digits"] == "*1234"
    assert card_summary["total_spent"] == 1500.0  # -1000 + -500
    assert card_summary["cashback"] == 15.0  # 1% от 1500

    # Проверка топа транзакций
    assert len(result_data["top_transactions"]) == 2
    assert result_data["top_transactions"][0]["amount"] == -1000.0


def test_get_main_page_data_invalid_date() -> None:
    """Тест на случай передачи неверного формата даты."""
    date_input = "31-12-2021"
    result_data = json.loads(get_main_page_data(pd.DataFrame(), date_input))
    assert "error" in result_data
    assert "Неверный формат даты" in result_data["error"]


@patch("src.views.get_stock_prices")
@patch("src.views.get_currency_rates")
@patch("src.views.get_user_settings")
def test_get_events_page_data_success(
    mock_get_user_settings: Mock,
    mock_get_currency_rates: Mock,
    mock_get_stock_prices: Mock,
) -> None:
    """Тест успешного формирования JSON для страницы Событий."""
    mock_get_user_settings.return_value = {"user_currencies": [], "user_stocks": []}
    mock_get_currency_rates.return_value = []
    mock_get_stock_prices.return_value = []

    test_df = pd.DataFrame(
        {
            "Дата операции": pd.to_datetime(
                [
                    "2021-12-15 12:00:00",
                    "2021-12-10 10:00:00",
                    "2021-11-05 18:00:00",
                ]
            ),
            "Сумма платежа": [-1000.0, 2500.0, -500.0],
            "Категория": ["Еда", "Зарплата", "Транспорт"],
            "Описание": ["Ресторан", "Аванс", "Такси"],
        }
    )

    date_input = "2021-12-20 15:30:00"
    result_json_str = get_events_page_data(test_df, date_input, period="M")
    result_data = json.loads(result_json_str)

    assert "expenses" in result_data
    assert "income" in result_data
    assert result_data["expenses"]["total_amount"] == 1000
    assert result_data["income"]["total_amount"] == 2500
    assert result_data["income"]["main"][0]["category"] == "Зарплата"
    assert result_data["expenses"]["main"][0]["category"] == "Еда"


def test_get_events_page_data_invalid_date() -> None:
    """Тест на случай неверного формата даты для страницы Событий."""
    test_df = pd.DataFrame({"Сумма платежа": [100]})
    result_data = json.loads(get_events_page_data(test_df, "invalid-date"))
    assert "error" in result_data
    assert "Неверный формат даты" in result_data["error"]


def test_get_events_page_data_empty_df() -> None:
    """Тест на случай пустого DataFrame для страницы Событий."""
    empty_df = pd.DataFrame()
    result_data = json.loads(get_events_page_data(empty_df, "2021-12-20 15:30:00"))
    assert "error" in result_data
    assert "Не удалось прочитать данные по транзакциям" in result_data["error"]
import json
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import requests
from pytest import MonkeyPatch

from src.utils import get_currency_rates, get_greeting, get_stock_prices, get_user_settings, read_transactions


@pytest.fixture
def dummy_csv_path(tmp_path: Path) -> str:
    """Фикстура для создания временного CSV-файла для тестов."""
    header = (
        "Дата операции,Дата платежа,Номер карты,Статус,Сумма операции,Валюта операции,"
        "Сумма платежа,Валюта платежа,Кэшбэк,Категория,MCC,Описание"
    )
    row1 = '31.12.2021 16:44:00,31.12.2021,*7197,OK,"-160,89",RUB,"-160,89",RUB,3,Супермаркеты,5411,Колхоз'
    row2 = '30.12.2021 22:22:03,31.12.2021,*7197,OK,"-20000,00",RUB,"-20000,00",RUB,0,Переводы,,Константин Л.'
    csv_content = f"{header}\n{row1}\n{row2}\n"
    csv_path = tmp_path / "transactions.csv"
    csv_path.write_text(csv_content, encoding="utf-8")
    return str(csv_path)


def test_read_transactions_success(dummy_csv_path: str) -> None:
    """Тест успешного чтения и обработки транзакций из CSV."""
    df = read_transactions(dummy_csv_path)
    assert not df.empty
    assert len(df) == 2
    assert "Сумма платежа" in df.columns
    assert df["Сумма платежа"].dtype == "float64"
    assert df.iloc[0]["Сумма платежа"] == -160.89


def test_read_transactions_file_not_found() -> None:
    """Тест обработки ошибки, когда файл не найден."""
    df = read_transactions("non_existent_file.csv")
    assert df.empty


@pytest.mark.parametrize(
    "hour, expected_greeting",
    [
        (7, "Доброе утро"),
        (12, "Добрый день"),
        (19, "Добрый вечер"),
        (23, "Доброй ночи"),
        (4, "Доброй ночи"),
    ],
)
@patch("src.utils.datetime")
def test_get_greeting(mock_datetime: Mock, hour: int, expected_greeting: str) -> None:
    """Тест функции приветствия для разного времени суток."""
    mock_datetime.now.return_value = datetime(2023, 1, 1, hour)
    assert get_greeting() == expected_greeting


@patch("src.utils.requests.get")
def test_get_currency_rates_success(mock_get: Mock, monkeypatch: MonkeyPatch) -> None:
    """Тест успешного получения курсов валют."""
    monkeypatch.setattr("src.utils.APILAYER_KEY", "test_key")
    mock_response = mock_get.return_value
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = {
        "success": True,
        "rates": {"USD": 0.011, "EUR": 0.010},
    }
    rates = get_currency_rates(currencies=["USD", "EUR"])
    assert len(rates) == 2
    assert rates[0] == {"currency": "USD", "rate": 90.91}
    assert rates[1] == {"currency": "EUR", "rate": 100.00}


@patch("src.utils.requests.get")
def test_get_currency_rates_api_error(mock_get: Mock, monkeypatch: MonkeyPatch) -> None:
    """Тест обработки ошибки при запросе к API курсов валют."""
    monkeypatch.setattr("src.utils.APILAYER_KEY", "test_key")
    mock_get.side_effect = requests.exceptions.RequestException("API is down")
    rates = get_currency_rates(currencies=["USD"])
    assert rates == []


def test_get_currency_rates_no_api_key(monkeypatch: MonkeyPatch) -> None:
    """Тест возврата заглушек, если API-ключ отсутствует."""
    monkeypatch.setattr("src.utils.APILAYER_KEY", None)
    rates = get_currency_rates(currencies=["USD"])
    assert rates[0]["rate"] == 90.50


@patch("src.utils.requests.get")
def test_get_stock_prices_success(mock_get: Mock, monkeypatch: MonkeyPatch) -> None:
    """Тест успешного получения цен на акции."""
    monkeypatch.setattr("src.utils.FINANCIALMODELPREP_KEY", "test_key")
    mock_response = mock_get.return_value
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = [{"symbol": "AAPL", "price": 175.50}]
    prices = get_stock_prices(stocks=["AAPL"])
    assert prices == [{"stock": "AAPL", "price": 175.50}]


@patch("src.utils.requests.get")
def test_get_stock_prices_api_error(mock_get: Mock, monkeypatch: MonkeyPatch) -> None:
    """Тест обработки ошибки при запросе к API акций."""
    monkeypatch.setattr("src.utils.FINANCIALMODELPREP_KEY", "test_key")
    mock_get.side_effect = requests.exceptions.RequestException("API is down")
    prices = get_stock_prices(stocks=["TSLA"])
    assert prices == []


def test_get_stock_prices_no_api_key(monkeypatch: MonkeyPatch) -> None:
    """Тест возврата заглушек для акций, если API-ключ отсутствует."""
    monkeypatch.setattr("src.utils.FINANCIALMODELPREP_KEY", None)
    prices = get_stock_prices(stocks=["AAPL"])
    assert prices[0]["price"] == 150.12


def test_get_user_settings_success(tmp_path: Path) -> None:
    """Тест успешного чтения файла настроек."""
    settings_data = {"user_currencies": ["CHF"], "user_stocks": ["GOOGL"]}
    settings_file = tmp_path / "settings.json"
    with open(settings_file, "w") as f:
        json.dump(settings_data, f)

    settings = get_user_settings(str(settings_file))
    assert settings["user_currencies"] == ["CHF"]


def test_get_user_settings_file_not_found() -> None:
    """Тест возврата дефолтных настроек, если файл не найден."""
    settings = get_user_settings("non_existent_settings.json")
    assert settings["user_currencies"] == ["USD", "EUR"]
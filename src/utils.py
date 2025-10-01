from typing import Any, cast
import json
import logging
import os
from datetime import datetime

import pandas as pd
import requests
from dotenv import load_dotenv

# Загрузка переменных окружения
load_dotenv()
APILAYER_KEY = os.getenv("APILAYER_KEY")
FINANCIALMODELPREP_KEY = os.getenv("FINANCIALMODELPREP_KEY")

# Настройка логирования
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)


def read_transactions(file_path: str) -> pd.DataFrame:
    """Читает транзакции из CSV-файла и возвращает их в виде pandas DataFrame."""
    try:
        # Используем кодировку cp1251, так как файл скорее всего создан в Windows
        df = pd.read_csv(file_path, sep=",", encoding="utf-8")
        logging.info(f"Файл {file_path} успешно прочитан.")

        # Преобразование данных
        df["Дата операции"] = pd.to_datetime(df["Дата операции"], dayfirst=True)
        df["Сумма платежа"] = pd.to_numeric(
            df["Сумма платежа"].astype(str).str.replace(",", ".")
        )

        if "Кэшбэк" in df.columns:
            df["Кэшбэк"] = pd.to_numeric(
                df["Кэшбэк"].astype(str).str.replace(",", "."), errors="coerce"
            ).fillna(0)
        else:
            df["Кэшбэк"] = 0

        return df
    except FileNotFoundError:
        logging.error(f"Файл не найден: {file_path}")
        return pd.DataFrame()
    except Exception as e:
        logging.error(f"Ошибка при чтении или обработке файла {file_path}: {e}")
        return pd.DataFrame()


def get_greeting() -> str:
    """Возвращает приветствие в зависимости от текущего времени суток."""
    current_hour = datetime.now().hour
    if 5 <= current_hour < 12:
        return "Доброе утро"
    elif 12 <= current_hour < 18:
        return "Добрый день"
    elif 18 <= current_hour < 22:
        return "Добрый вечер"
    else:
        return "Доброй ночи"


def get_currency_rates(currencies: list[str]) -> list[dict[str, Any]]:
    """Получает курсы валют с внешнего API (apilayer)."""
    if not APILAYER_KEY:
        logging.warning("API-ключ для курсов валют не найден. Возвращаются заглушки.")
        return [{"currency": "USD", "rate": 90.50}, {"currency": "EUR", "rate": 100.20}]

    rates = []
    headers = {"apikey": APILAYER_KEY}
    params = {"base": "RUB", "symbols": ",".join(currencies)}
    try:
        response = requests.get(
            "https://api.apilayer.com/exchangerates_data/latest",
            headers=headers,
            params=params,
        )
        response.raise_for_status()
        data = response.json()
        logging.info("Курсы валют успешно получены от apilayer.")
        if data.get("success"):
            for currency in currencies:
                if currency in data.get("rates", {}):
                    # API возвращает, сколько стоит 1 RUB в целевой валюте.
                    # Нам нужно обратное значение: сколько рублей в 1 единице целевой валюты.
                    rate = 1 / data["rates"][currency]
                    rates.append({"currency": currency, "rate": round(rate, 2)})
    except requests.exceptions.RequestException as e:
        logging.error(f"Ошибка при получении курсов валют от apilayer: {e}")
    except (KeyError, TypeError) as e:
        logging.error(f"Неожиданный формат ответа от apilayer: {e}")
    return rates


def get_stock_prices(stocks: list[str]) -> list[dict[str, Any]]:
    """Получает стоимость акций с внешнего API (использует заглушки при отсутствии ключа)."""
    if not FINANCIALMODELPREP_KEY:
        logging.warning("API-ключ для акций не найден. Будут использованы заглушки.")
        return [
            {"stock": "AAPL", "price": 150.12},
            {"stock": "AMZN", "price": 3173.18},
            {"stock": "GOOGL", "price": 2742.39},
            {"stock": "MSFT", "price": 296.71},
            {"stock": "TSLA", "price": 1007.08},
        ]

    prices = []
    for stock in stocks:
        try:
            url = f"https://financialmodelingprep.com/api/v3/quote-short/{stock}?apikey={FINANCIALMODELPREP_KEY}"
            response = requests.get(url)
            response.raise_for_status()
            data = response.json()
            if data:
                prices.append({"stock": stock, "price": round(data[0]["price"], 2)})
                logging.info(f"Цена на акцию {stock} успешно получена.")
        except requests.exceptions.RequestException as e:
            logging.error(f"Ошибка при получении цен на акции для {stock}: {e}")
        except (IndexError, KeyError, TypeError) as e:
            logging.error(f"Неожиданный формат ответа для акции {stock}: {e}")
    return prices


def get_user_settings(file_path: str) -> dict[str, list[str]]:
    """Загружает пользовательские настройки из JSON-файла."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return cast(dict[str, list[str]], json.load(f))
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logging.error(f"Ошибка при чтении файла настроек {file_path}: {e}")
        return {
            "user_currencies": ["USD", "EUR"],
            "user_stocks": ["AAPL", "AMZN", "GOOGL", "MSFT", "TSLA"],
        }

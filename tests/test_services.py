import json

import pandas as pd
import pytest

from src.services import (
    calculate_cashback_categories,
    find_person_transfers,
    find_transactions,
    investment_bank,
)


@pytest.fixture
def sample_transactions_for_services() -> pd.DataFrame:
    """Более полная фикстура для тестирования всех сервисов."""
    data = {
        "Дата операции": pd.to_datetime(
            [
                "2022-03-15",
                "2022-03-10",
                "2022-02-28",
                "2022-03-01",
                "2022-03-20",
                "2022-01-05",
                "2022-03-18",
                "2022-03-12",
                "2022-03-11",
                "2022-03-13",
            ]
        ),
        "Категория": [
            "Фастфуд",
            "Связь",
            "Супермаркеты",
            "Фастфуд",
            "Переводы",
            "Одежда",
            "Развлечения",
            "Переводы",
            None,
            "Связь",
        ],
        "Описание": [
            "Burger King",
            "МТС Mobile +7 981 333-44-55",
            "Perekrestok",
            "KFC",
            "Перевод Валерий А.",
            "Zara",
            "Кино",
            "Перевод Сергей З.",
            "Покупка на рынке",
            "Билайн +7921112233",
        ],
        "Сумма платежа": [
            -150.00,
            -1000.00,
            -1250.50,
            -300.00,
            -2000.00,
            -5000.00,
            800.00,
            -1500.00,
            -450.00,
            -500.00,
        ],
    }
    return pd.DataFrame(data)


@pytest.mark.parametrize(
    "query, expected_len, expected_content",
    [
        ("Burger King", 1, {"Описание": "Burger King"}),
        ("Одежда", 1, {"Категория": "Одежда"}),
        ("супермаркеты", 1, {"Категория": "Супермаркеты"}),
        ("Несуществующий запрос", 0, None),
        ("   ", 0, None),
    ],
)
def test_find_transactions(
    sample_transactions_for_services: pd.DataFrame,
    query: str,
    expected_len: int,
    expected_content: dict | None,
):
    """Тестирует поиск транзакций с различными запросами."""
    result_data = json.loads(find_transactions(sample_transactions_for_services, query))
    assert len(result_data) == expected_len
    if expected_content:
        # Проверяем, что ключевое поле в первом результате соответствует ожидаемому
        key, value = list(expected_content.items())[0]
        assert result_data[0][key] == value


class TestCalculateCashback:
    def test_cashback_calculation(self, sample_transactions_for_services: pd.DataFrame):
        """Тестирует корректность расчета кешбэка."""
        year, month = 2022, 3
        result = json.loads(
            calculate_cashback_categories(year, month, sample_transactions_for_services)
        )

        expected_cashback = {
            "Фастфуд": 4,
            "Связь": 15,
            "Переводы": 35,
            "Не указано": 4,
        }

        assert result == expected_cashback

    def test_cashback_no_transactions_in_month(
        self, sample_transactions_for_services: pd.DataFrame
    ):
        """Тестирует месяц без транзакций."""
        year, month = 2023, 1
        result = json.loads(
            calculate_cashback_categories(year, month, sample_transactions_for_services)
        )
        assert result == {}

    def test_cashback_only_income_in_month(
        self, sample_transactions_for_services: pd.DataFrame
    ):
        """Тестирует месяц, в котором были только поступления."""
        df = sample_transactions_for_services.copy()
        new_row = pd.DataFrame(
            [
                {
                    "Дата операции": pd.to_datetime("2022-02-10"),
                    "Сумма платежа": 5000,
                    "Категория": "Зарплата",
                }
            ]
        )
        df = pd.concat([df, new_row], ignore_index=True)

        year, month = 2022, 2
        result = json.loads(calculate_cashback_categories(year, month, df))
        assert result == {"Супермаркеты": 12}

    def test_cashback_with_list_of_dicts(
        self, sample_transactions_for_services: pd.DataFrame
    ):
        """Тестирует, что функция работает со списком словарей."""
        transactions_list = sample_transactions_for_services.to_dict("records")
        year, month = 2022, 3
        result = json.loads(
            calculate_cashback_categories(year, month, transactions_list)
        )
        assert "Фастфуд" in result
        assert result["Фастфуд"] == 4


class TestInvestmentBank:
    def test_investment_bank_calculation(
        self, sample_transactions_for_services: pd.DataFrame
    ):
        """Тестирует основной расчет инвесткопилки."""
        month = "2022-03"
        limit = 100
        expected_total = 100.0
        result = investment_bank(month, sample_transactions_for_services, limit)
        assert result == expected_total

    def test_investment_bank_different_limit(
        self, sample_transactions_for_services: pd.DataFrame
    ):
        """Тестирует расчет с другим лимитом округления."""
        month = "2022-02"
        limit = 50
        expected_total = 49.5
        result = investment_bank(month, sample_transactions_for_services, limit)
        assert result == expected_total

    def test_investment_bank_no_transactions(
        self, sample_transactions_for_services: pd.DataFrame
    ):
        """Тестирует месяц без расходов."""
        month = "2023-01"
        limit = 100
        result = investment_bank(month, sample_transactions_for_services, limit)
        assert result == 0.0

    def test_investment_bank_invalid_month_format(
        self, sample_transactions_for_services: pd.DataFrame
    ):
        """Тестирует неверный формат месяца."""
        month = "03-2022"
        limit = 100
        result = investment_bank(month, sample_transactions_for_services, limit)
        assert result == 0.0

    def test_investment_bank_with_list_input(
        self, sample_transactions_for_services: pd.DataFrame
    ):
        """Тестирует работу с входными данными в виде списка словарей."""
        transactions_list = sample_transactions_for_services.to_dict("records")
        month = "2022-03"
        limit = 100
        expected_total = 100.0
        result = investment_bank(month, transactions_list, limit)
        assert result == expected_total


class TestFindPersonTransfers:
    def test_find_person_transfers_found(
        self, sample_transactions_for_services: pd.DataFrame
    ):
        """Тестирует нахождение переводов физлицам."""
        result = json.loads(find_person_transfers(sample_transactions_for_services))
        assert len(result) == 2
        descriptions = {item["Описание"] for item in result}
        assert "Перевод Валерий А." in descriptions
        assert "Перевод Сергей З." in descriptions

    def test_find_person_transfers_wrong_category(
        self, sample_transactions_for_services: pd.DataFrame
    ):
        """Тестирует, что транзакция с именем, но неверной категорией, игнорируется."""
        df = sample_transactions_for_services.copy()
        df.loc[df["Описание"] == "Перевод Валерий А.", "Категория"] = "Фастфуд"
        result = json.loads(find_person_transfers(df))
        # Ожидаем найти только один перевод (Сергею З.)
        assert len(result) == 1
        assert result[0]["Описание"] == "Перевод Сергей З."

    def test_find_person_transfers_no_match(
        self, sample_transactions_for_services: pd.DataFrame
    ):
        """Тестирует случай, когда нет подходящих транзакций."""
        df = sample_transactions_for_services.copy()
        df = df[df["Категория"] != "Переводы"]
        result = json.loads(find_person_transfers(df))
        assert len(result) == 0

    def test_find_person_transfers_with_list_input(
        self, sample_transactions_for_services: pd.DataFrame
    ):
        """Тестирует работу с входными данными в виде списка словарей."""
        transactions_list = sample_transactions_for_services.to_dict("records")
        result = json.loads(find_person_transfers(transactions_list))
        assert len(result) == 2

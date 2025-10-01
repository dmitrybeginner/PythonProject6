from datetime import datetime
from unittest.mock import mock_open, patch

import pandas as pd
import pytest

from src.reports import log_to_file, spending_by_category, spending_by_weekday


@pytest.fixture
def sample_transactions_for_reports() -> pd.DataFrame:
    """Фикстура для создания тестового DataFrame для отчетов."""
    data = {
        "Дата операции": pd.to_datetime(
            [
                "2022-03-15",
                "2022-02-10",
                "2022-01-05",
                "2021-12-20",
                "2022-03-20",
                "2022-02-05",
            ]
        ),
        "Категория": [
            "Фастфуд",
            "Фастфуд",
            "Супермаркеты",
            "Фастфуд",
            "Супермаркеты",
            "Одежда",
        ],
        "Сумма платежа": [-100, -200, -500, -50, -300, -1500],
        "Описание": ["Burger", "KFC", "Lenta", "Snack", "Perekrestok", "Zara"],
    }
    return pd.DataFrame(data)


@pytest.mark.parametrize(
    "category, date_str, expected_len, expected_descriptions",
    [
        ("Фастфуд", "2022-03-31", 2, {"Burger", "KFC"}),
        ("Супермаркеты", "2022-03-31", 2, {"Lenta", "Perekrestok"}),
        ("Несуществующая категория", "2022-03-31", 0, None),
        ("Фастфуд", "2021-12-31", 1, {"Snack"}),  # Test date filtering
    ],
)
def test_spending_by_category(
    sample_transactions_for_reports: pd.DataFrame,
    category: str,
    date_str: str,
    expected_len: int,
    expected_descriptions: set | None,
):
    """Тестирует поиск трат по категории с различными параметрами."""
    result_data = spending_by_category(
        sample_transactions_for_reports, category, date_str
    )
    assert len(result_data) == expected_len
    if expected_descriptions:
        descriptions = {item["Описание"] for item in result_data}
        assert descriptions == expected_descriptions


@patch("builtins.open", new_callable=mock_open)
def test_log_to_file_decorator_creates_file(mock_file, sample_transactions_for_reports):
    """Тестирует, что декоратор log_to_file создает и записывает в файл."""

    @log_to_file(filename="test_log.json")
    def dummy_function(data):
        return data.to_dict("records")

    dummy_function(sample_transactions_for_reports)

    mock_file.assert_called_once_with("test_log.json", "w", encoding="utf-8")

    handle = mock_file()
    # Проверяем, что json.dump вызвал write
    assert handle.write.called


@patch("src.reports.datetime")
def test_spending_by_weekday_logic(mock_datetime, sample_transactions_for_reports):
    """Проверяет логику расчета трат по дням недели."""
    # Мокаем текущую дату для предсказуемости теста
    mock_datetime.now.return_value = datetime(2022, 4, 1)
    # Ожидаемый результат для дат с января по март 2022
    expected_weekdays = ["Вторник", "Четверг", "Среда", "Суббота", "Воскресенье"]

    result = spending_by_weekday(sample_transactions_for_reports)
    # Проверяем, что результат - это список
    assert isinstance(result, list)
    assert len(result) == len(expected_weekdays)
    # Проверяем, что все ожидаемые дни недели присутствуют в результате
    result_weekdays = [item["weekday"] for item in result]
    assert all(day in result_weekdays for day in expected_weekdays)
    # Проверим конкретное значение
    for item in result:
        if item["weekday"] == "Вторник":
            # 15 марта 2022 (Вторник), сумма -100. Среднее должно быть 100.0
            assert item["amount"] == 100.0

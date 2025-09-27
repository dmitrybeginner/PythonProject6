from src.utils import read_transactions
from src.views import get_events_page_data, get_main_page_data


def main() -> None:
    """
    Главная функция для демонстрации работы.
    Вызывает функции для главной страницы и страницы событий с тестовой датой и выводит результат.
    """
    # Дата из предоставленного набора данных для примера
    sample_date = "2021-12-20 15:30:00"
    df = read_transactions("data/operations.csv")

    print("--- Данные для Главной страницы ---")
    main_page_json = get_main_page_data(df, sample_date)
    print(main_page_json)

    print("\n--- Данные для страницы Событий (период 'M') ---")
    events_page_json_m = get_events_page_data(df, sample_date, "M")
    print(events_page_json_m)

    print("\n--- Данные для страницы Событий (период 'W') ---")
    events_page_json_w = get_events_page_data(df, sample_date, "W")
    print(events_page_json_w)

    print("\n--- Данные для страницы Событий (период 'Y') ---")
    events_page_json_y = get_events_page_data(df, sample_date, "Y")
    print(events_page_json_y)


if __name__ == "__main__":
    main()

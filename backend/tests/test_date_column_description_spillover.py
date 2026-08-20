from experiments.generic_parser.parse_transactions import (
    _recover_date_column_description_spillover,
)


def word(
    text: str,
    x0: float,
    x1: float,
) -> dict:
    return {
        "text": text,
        "bounding_box": {
            "x0": x0,
            "y0": 10.0,
            "x1": x1,
            "y1": 20.0,
        },
    }


def test_recovers_word_after_numeric_date() -> None:
    result = (
        _recover_date_column_description_spillover(
            [
                word(
                    "15/10/2022",
                    148.0,
                    201.0,
                ),
                word(
                    "Agio",
                    218.0,
                    239.0,
                ),
            ],
            date_value="15/10/2022",
        )
    )

    assert result == "Agio"


def test_recovers_only_description_word() -> None:
    result = (
        _recover_date_column_description_spillover(
            [
                word(
                    "27/11/2022",
                    148.0,
                    201.0,
                ),
                word(
                    "Paie",
                    218.0,
                    239.0,
                ),
            ],
            date_value="27/11/2022",
        )
    )

    assert result == "Paie"


def test_text_month_date_is_not_stolen() -> None:
    result = (
        _recover_date_column_description_spillover(
            [
                word("13", 10.0, 20.0),
                word("Oct", 22.0, 42.0),
                word("2022", 44.0, 70.0),
            ],
            date_value="13 Oct 2022",
        )
    )

    assert result is None


def test_numeric_fragment_is_not_description() -> None:
    result = (
        _recover_date_column_description_spillover(
            [
                word(
                    "15/10/2022",
                    10.0,
                    60.0,
                ),
                word(
                    "12345",
                    62.0,
                    90.0,
                ),
            ],
            date_value="15/10/2022",
        )
    )

    assert result is None
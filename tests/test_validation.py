import pytest
from validation import normalize_title


def test_trim_title():
    assert normalize_title("  Préparer le pipeline  ") == "Préparer le pipeline"


@pytest.mark.parametrize("title", ["", "   ", "x" * 121])
def test_reject_invalid_title(title):
    with pytest.raises(ValueError):
        normalize_title(title)

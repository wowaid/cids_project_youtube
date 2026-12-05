import pytest

from stats import END, START, average, memory_to_mib, replace_section


def test_memory_units():
    assert memory_to_mib("135.4MiB / 7.6GiB") == pytest.approx(135.4)
    assert memory_to_mib("1GiB / 7.6GiB") == 1024
    assert memory_to_mib("-- / --") is None


def test_average_of_runs():
    rows = [{"percent": "25", "metric": "m", "value": v} for v in ("1", "3")]
    assert average(rows) == {(25, "m"): 2}


def test_replace_section_is_repeatable():
    document = f"a\n{START}\nold\n{END}\nb\n"
    once = replace_section(document, "new")
    assert replace_section(once, "new") == once
    assert "old" not in once and once.endswith("b\n")

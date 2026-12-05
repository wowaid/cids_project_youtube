import pytest

from pipeline.config import Settings
from pipeline.extract import get_dataset, sha256_of


def test_local_file_with_matching_checksum_is_accepted(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("a,b\n1,2\n")
    settings = Settings(data_file=str(path), data_sha256=sha256_of(path))
    assert get_dataset(settings) == path


def test_wrong_checksum_is_rejected(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("a,b\n")
    with pytest.raises(ValueError, match="Checksum mismatch"):
        get_dataset(Settings(data_file=str(path), data_sha256="0" * 64))


def test_empty_environment_variable_falls_back_to_default(monkeypatch):
    monkeypatch.setenv("DATA_URL", "")
    assert Settings().data_url.startswith("https://")

"""Step 1 (GET): obtain the dataset and check that it is the expected file."""

import hashlib
import tempfile
import time
import urllib.request
from pathlib import Path

from pipeline.config import Settings

ATTEMPTS = 3


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, target: Path) -> None:
    for attempt in range(1, ATTEMPTS + 1):
        try:
            urllib.request.urlretrieve(url, target)
            return
        except OSError as error:
            if attempt == ATTEMPTS:
                raise
            print(f"Download failed ({error}), retrying {attempt}/{ATTEMPTS}")
            time.sleep(2 * attempt)


def get_dataset(settings: Settings) -> Path:
    """Return a local path to the verified dataset."""
    if settings.data_file:
        path = Path(settings.data_file)
        print(f"Using local dataset {path}")
    else:
        path = Path(tempfile.gettempdir()) / "youtube_trending.csv"
        print(f"Downloading {settings.data_url}")
        download(settings.data_url, path)

    actual = sha256_of(path)
    if actual != settings.data_sha256:
        raise ValueError(f"Checksum mismatch for {path}: got {actual}")
    return path

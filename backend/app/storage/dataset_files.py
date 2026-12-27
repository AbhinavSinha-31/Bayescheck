"""Keeps the files of each dataset. Paths are built only from generated identifiers.

A dataset is prepared in ``staging`` and moved into place as a whole, so a dataset folder is always
complete. Anything left in ``staging`` is unfinished or deleted, and is removed at startup.
"""

import logging
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from app.core.exceptions import StorageUnavailableError

ORIGINAL = "original"
PROFILE = "profile.json"

logger = logging.getLogger("bayescheck.storage")


@contextmanager
def storage_errors() -> Iterator[None]:
    """Report file system failures without revealing paths."""
    try:
        yield
    except OSError as exc:
        raise StorageUnavailableError("The dataset files cannot be read or written.") from exc


class DatasetFiles:
    def __init__(self, data_dir: Path) -> None:
        self._staging = data_dir / "staging"
        self._datasets = data_dir / "datasets"

    def prepare(self) -> None:
        with storage_errors():
            self._datasets.mkdir(parents=True, exist_ok=True)
            self._staging.mkdir(parents=True, exist_ok=True)
            for leftover in self._staging.iterdir():
                self.discard(leftover)

    def stage(self) -> Path:
        """Create an empty folder in which to assemble a dataset."""
        folder = self._staging / uuid4().hex
        with storage_errors():
            folder.mkdir()
        return folder

    def discard(self, folder: Path) -> None:
        shutil.rmtree(folder, ignore_errors=True)
        if folder.exists():
            logger.warning("Files in staging could not be removed; the next start will retry")

    def publish(self, folder: Path, dataset_id: str) -> None:
        with storage_errors():
            folder.rename(self._datasets / dataset_id)

    def withdraw(self, dataset_id: str) -> Path | None:
        """Move a dataset back to staging. Returns None if it has no files."""
        folder = self._staging / uuid4().hex
        with storage_errors():
            try:
                (self._datasets / dataset_id).rename(folder)
            except FileNotFoundError:
                return None
        return folder

    def read(self, dataset_id: str, name: str) -> bytes:
        with storage_errors():
            return (self._datasets / dataset_id / name).read_bytes()

    def stored_ids(self) -> set[str]:
        with storage_errors():
            return {folder.name for folder in self._datasets.iterdir()}

    def used_bytes(self) -> int:
        with storage_errors():
            return sum(f.stat().st_size for f in self._datasets.rglob("*") if f.is_file())

"""Runtime configuration, read from ``BAYESCHECK_*`` environment variables."""

from pathlib import Path
from typing import Literal

from pydantic import PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="BAYESCHECK_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    environment: Literal["development", "test", "production"] = "development"
    data_dir: Path = Path(".bayescheck")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # JSON list, for example: ["http://localhost:5173"]
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Dataset routes store private data without accounts, so production must opt in explicitly.
    enable_datasets: bool | None = None
    # Host names the dataset routes answer to. Stops a website from reaching a local API by
    # pointing its own domain name at this computer.
    allowed_hosts: list[str] = ["localhost", "127.0.0.1", "::1"]
    max_upload_bytes: PositiveInt = 50_000_000
    max_cells: PositiveInt = 5_000_000
    max_columns: PositiveInt = 500
    # Size of an XLSX workbook once it is decompressed.
    max_expanded_bytes: PositiveInt = 200_000_000
    max_storage_bytes: PositiveInt = 1_000_000_000

    @property
    def datasets_enabled(self) -> bool:
        if self.enable_datasets is None:
            return self.environment != "production"
        return self.enable_datasets

    @property
    def database_path(self) -> Path:
        return self.data_dir / "bayescheck.db"

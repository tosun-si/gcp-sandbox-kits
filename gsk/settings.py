"""Settings of gsk, from GSK_* environment variables."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GSK_")

    config_dir: Path = Path.home() / ".config" / "gsk"
    sbx_command: str = "sbx"

    @property
    def profiles_file(self) -> Path:
        return self.config_dir / "profiles.json"

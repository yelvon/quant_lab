from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="QLAB_", extra="ignore")

    default_initial_cash: float = 1_000_000.0
    default_commission_rate: float = 0.0003
    default_slippage_bps: float = 5.0

    cache_dir: Path = Field(default=Path(".cache/market_data"))
    database_url: str = "sqlite+pysqlite:///./quant_lab.db"


settings = Settings()

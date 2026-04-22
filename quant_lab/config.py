from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="QLAB_", extra="ignore")

    default_initial_cash: float = 1_000_000.0
    default_commission_rate: float = 0.0003
    default_slippage_bps: float = 5.0

    cache_dir: Path = Field(default=Path(".cache/market_data"))
    #: 默认与本仓库 `docker-compose.yml` 中 Postgres 账号一致；本地自建库请改为你的连接串。仍可用 SQLite：`sqlite+pysqlite:///./quant_lab.db`
    database_url: str = "postgresql+psycopg://quant_lab:quant_lab@127.0.0.1:5432/quant_lab"

    #: Tushare Pro token；不设则「链中含 tushare」时自动跳过该档
    tushare_token: Optional[str] = None

    #: 日线拉取顺序（DSA 风格故障切换），逗号分隔：`tushare`, `akshare`, `baostock`, `adata`
    bar_source_chain: str = "tushare,akshare,baostock,adata"


settings = Settings()

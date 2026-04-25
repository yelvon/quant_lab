from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="QLAB_", extra="ignore")

    default_initial_cash: float = 1_000_000.0
    default_commission_rate: float = 0.0003
    default_slippage_bps: float = 5.0
    #: 卖出单边印花税比例（A 股常见约 0.0005）；0 表示不计
    default_stamp_duty_rate_sell: float = 0.0
    #: 单笔佣金下限（元）；0 表示不启用
    default_min_commission: float = 0.0
    #: A 股 T+1：当日买入份额当日不可卖（日线按 bar 内先买后卖处理）
    default_t1_rules: bool = True

    cache_dir: Path = Field(default=Path(".cache/market_data"))
    #: 默认与本仓库 `docker-compose.yml` 中 Postgres 账号一致；本地自建库请改为你的连接串。仍可用 SQLite：`sqlite+pysqlite:///./quant_lab.db`
    database_url: str = "postgresql+psycopg://quant_lab:quant_lab@127.0.0.1:5432/quant_lab"

    #: Tushare Pro token；不设则「链中含 tushare」时自动跳过该档
    tushare_token: Optional[str] = None

    #: 日线拉取顺序（DSA 风格故障切换），逗号分隔：`tushare`, `akshare`, `baostock`, `adata`
    bar_source_chain: str = "tushare,akshare,baostock,adata"

    #: 写入 `sync_bar_days.bar_source` 的标记（当前同步路径经 adata 多源链）
    bar_source_label: str = "adata_chain"
    #: 写入 `sync_bar_days.adj_type`：数据源实际复权口径请在文档中说明；此处为可追溯占位
    bar_adj_type: str = "unknown"

    #: 逗号分隔的 CORS 源；不设则使用开发默认（5173）。设为 `*` 允许任意源（不推荐生产）
    cors_origins: Optional[str] = None

    #: 若设置，则除 `/health` 与 `/docs` 外需在请求头携带 `X-API-Key: <值>`
    api_key: Optional[str] = None

    #: JSON 一行日志（便于 grep/采集）；false 时沿用普通文本
    log_json: bool = False

    #: 本地已构建前端目录（与 `QLAB_SERVE_STATIC` 联用）
    static_web_dist: Path = Field(default=Path("web/dist"))
    #: 为 true 且 `static_web_dist` 为有效目录时，挂载 SPA（避免干扰默认 /docs，默认关闭）
    serve_static: bool = False


settings = Settings()

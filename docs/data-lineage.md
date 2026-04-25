# 行情口径与可追溯性

## 落库字段

同步写入表 `sync_bar_days` 时除 OHLCV 外会记录：

| 列 | 含义 |
|----|------|
| `bar_source` | 写入路径标签，默认来自环境变量 `QLAB_BAR_SOURCE_LABEL`（如 `adata_chain`），表示经本仓库多源链拉取后落库，**不等于**交易所官方认定。 |
| `adj_type` | 复权/价格口径占位，默认 `QLAB_BAR_ADJ_TYPE`（默认 `unknown`）。各上游（Tushare / AkShare / Baostock / adata）对「前复权 / 后复权 / 不复权」定义可能不同，回测前请自行核对数据源文档。 |

历史库在升级后由迁移或启动时 `_ensure_sync_bar_day_metadata_columns` 补齐列时，旧行会标为 `bar_source=legacy`、`adj_type=unknown`。

## 缺日策略

`LocalDbBarProvider` 对请求区间内**每一个**交易日要求在 `sync_bar_days` 中有行，否则抛出 `ValueError`（硬失败），避免静默跳过停牌日导致信号错位。若需「跳过缺日」等策略，需在引擎与日历层单独设计，当前 MVP 不包含。

## 公司行为

当前回测**不**根据分红送转调整持仓成本或股数；若使用复权价序列，绩效为「复权口径下」的近似。生产或对外报告时须在界面或文档中显著说明。

## 相关环境变量

见根目录 `.env.example`：`QLAB_BAR_SOURCE_LABEL`、`QLAB_BAR_ADJ_TYPE`、`QLAB_SERVE_STATIC` 等。

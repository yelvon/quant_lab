# 行情同步与回测

## 多数据源（日线）

同步时使用 **`AdataProvider`**，按 **`QLAB_BAR_SOURCE_CHAIN`** 依次尝试，直至成功：

默认：**tushare → akshare → baostock → adata**（东财 + 可选百度回退）。

- **Tushare**：需配置 `QLAB_TUSHARE_TOKEN`；未配置则自动跳过该档。  
- **AkShare / Baostock**：免费链路，无需 token。  
- **adata**：最后一档；股票代码会规范为 **6 位数字** 再请求（带 `.SH` / `.SZ` 的写法会收敛为 6 位）。

详见实现：`quant_lab/data/providers/multi_source_daily.py`。

## 同步流程（写入本地库）

- 按 **adata** 深交所日历枚举区间内**交易日**，分段拉取日线，写入 **`sync_bar_days`**，状态写入 **`sync_day_status`**。  
- 前端「同步」页或下列 HTTP 接口触发（见下文）。

## 回测前提

- 回测引擎使用 **`LocalDbBarProvider`**，**只读** `sync_bar_days`。  
- **不会**在回测时实时请求行情接口。  
- 提交回测前，须在**同一代码、同一区间、同一周期（如 `1d`）**完成同步；否则 `get_bars` 会因缺日返回 **422**。

## 主要 HTTP 接口（摘要）

完整参数见 **`http://127.0.0.1:8000/docs`**。

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 |
| POST | `/api/v1/backtests` | 运行回测（本地库须有完整日线） |
| GET | `/api/v1/backtests/{run_id}` | 回测详情（净值、回撤、月度收益、成交等） |
| POST | `/api/v1/sync/bars` | 按交易日同步日线（汇总返回） |
| POST | `/api/v1/sync/bars/stream` | 同上，NDJSON 流式进度 |
| POST | `/api/v1/sync/bars/retry` | 重试不完整日 |
| POST | `/api/v1/sync/bars/retry/stream` | 重试，流式 |
| GET | `/api/v1/sync/bars/status` | 区间内每日同步状态 |
| GET | `/api/v1/sync/inventory` | 已落库汇总（代码、区间、成功天数等） |
| POST | `/api/v1/sync/bars/clear-failed` | 清除失败/不完整记录 |

回测详情中会包含扩展绩效（如胜率、盈亏比、平均持仓天数等）及资金曲线、回撤、月度收益等字段（以实际 API 响应为准）。

## CLI

```bash
python -m quant_lab.interfaces.cli run \
  --symbol 600000.SH \
  --start 2024-01-01 \
  --end 2025-01-01
```

同样需要本地库已同步对应区间。

## 前端生产构建（可选）

```bash
cd web
npm run build
```

产物在 `web/dist`。部署时将 `VITE_API_BASE` 设为公网 API 地址，或由反代同域转发到后端。示例见 `web/.env.example`。

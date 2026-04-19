import ReactECharts from "echarts-for-react";
import { useCallback, useMemo, useState } from "react";
import {
  getBacktest,
  runBacktest,
  type BacktestDetail,
  type BacktestRunPayload,
  type BacktestRunResponse,
} from "../api/client";

const LS_RUN_ID = "quant_lab_last_run_id";

const chartText = { color: "#71767b" };
const chartTooltip = {
  trigger: "axis" as const,
  backgroundColor: "rgba(22, 24, 28, 0.95)",
  borderColor: "#2f3336",
  textStyle: { color: "#e7e9ea" },
};

function buildEquityChartOption(curve: [string, number][]) {
  const dates = curve.map(([t]) => t.slice(0, 10));
  const values = curve.map(([, v]) => v);
  return {
    backgroundColor: "transparent",
    textStyle: chartText,
    tooltip: chartTooltip,
    grid: { left: "2%", right: "3%", bottom: "4%", top: "10%", containLabel: true },
    xAxis: {
      type: "category",
      data: dates,
      boundaryGap: false,
      axisLine: { lineStyle: { color: "#2f3336" } },
      axisLabel: { color: "#71767b", fontSize: 11 },
    },
    yAxis: {
      type: "value",
      scale: true,
      splitLine: { lineStyle: { color: "#2f3336", type: "dashed" as const } },
      axisLabel: { color: "#71767b" },
    },
    series: [
      {
        name: "净值",
        type: "line",
        data: values,
        smooth: true,
        symbol: "none",
        lineStyle: { width: 2, color: "#1d9bf0" },
        areaStyle: {
          color: {
            type: "linear",
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: "rgba(29, 155, 240, 0.35)" },
              { offset: 1, color: "rgba(29, 155, 240, 0)" },
            ],
          },
        },
      },
    ],
  };
}

function buildDrawdownChartOption(curve: [string, number][]) {
  const dates = curve.map(([t]) => t.slice(0, 10));
  const dds = curve.map(([, v]) => v * 100);
  return {
    backgroundColor: "transparent",
    textStyle: chartText,
    tooltip: chartTooltip,
    grid: { left: "2%", right: "3%", bottom: "4%", top: "10%", containLabel: true },
    xAxis: {
      type: "category",
      data: dates,
      axisLine: { lineStyle: { color: "#2f3336" } },
      axisLabel: { color: "#71767b", fontSize: 11 },
    },
    yAxis: {
      type: "value",
      axisLabel: {
        color: "#71767b",
        formatter: (v: number) => `${v}%`,
      },
      splitLine: { lineStyle: { color: "#2f3336", type: "dashed" as const } },
    },
    series: [
      {
        name: "回撤",
        type: "line",
        data: dds,
        smooth: true,
        symbol: "none",
        lineStyle: { width: 2, color: "#f4212e" },
        areaStyle: {
          color: {
            type: "linear",
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: "rgba(244, 33, 46, 0.25)" },
              { offset: 1, color: "rgba(244, 33, 46, 0)" },
            ],
          },
        },
      },
    ],
  };
}

function buildMonthlyChartOption(monthly: [string, number][]) {
  const months = monthly.map(([m]) => m);
  const vals = monthly.map(([, r]) => r * 100);
  return {
    backgroundColor: "transparent",
    textStyle: chartText,
    tooltip: chartTooltip,
    grid: { left: "2%", right: "3%", bottom: "8%", top: "10%", containLabel: true },
    xAxis: {
      type: "category",
      data: months,
      axisLine: { lineStyle: { color: "#2f3336" } },
      axisLabel: { color: "#71767b", fontSize: 11, rotate: 45 },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: "#71767b", formatter: (v: number) => `${v}%` },
      splitLine: { lineStyle: { color: "#2f3336", type: "dashed" as const } },
    },
    series: [
      {
        name: "月度收益",
        type: "bar",
        data: vals.map((v) => ({
          value: v,
          itemStyle: {
            color: v >= 0 ? "#00ba7c" : "#f4212e",
          },
        })),
      },
    ],
  };
}

export function BacktestPage() {
  const [symbol, setSymbol] = useState("600000.SH");
  const [start, setStart] = useState("2020-01-01");
  const [end, setEnd] = useState("2024-01-01");
  const [strategy, setStrategy] = useState("ma_cross");
  const [initialCash, setInitialCash] = useState(1_000_000);
  const [shortWindow, setShortWindow] = useState(5);
  const [longWindow, setLongWindow] = useState(20);
  const [commissionRate, setCommissionRate] = useState(0.0003);
  const [slippageBps, setSlippageBps] = useState(5);
  const [positionRatio, setPositionRatio] = useState(0.3);
  const [stopLoss, setStopLoss] = useState("");
  const [takeProfit, setTakeProfit] = useState("");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [summary, setSummary] = useState<BacktestRunResponse | null>(null);
  const [detail, setDetail] = useState<BacktestDetail | null>(null);
  const [lookupId, setLookupId] = useState("");
  const [chartTab, setChartTab] = useState<"nav" | "dd" | "month">("nav");

  const loadDetail = useCallback(async (runId: string) => {
    const d = await getBacktest(runId);
    setDetail(d);
    localStorage.setItem(LS_RUN_ID, runId);
  }, []);

  const buildPayload = (): BacktestRunPayload => ({
    strategy,
    symbol,
    start,
    end,
    initial_cash: initialCash,
    commission_rate: commissionRate,
    slippage_bps: slippageBps,
    position_ratio: positionRatio,
    short_window: shortWindow,
    long_window: longWindow,
    stop_loss_pct: stopLoss.trim() === "" ? null : Number(stopLoss),
    take_profit_pct: takeProfit.trim() === "" ? null : Number(takeProfit),
  });

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (longWindow <= shortWindow) {
      setError("长周期必须大于短周期");
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const res = await runBacktest(buildPayload());
      setSummary(res);
      await loadDetail(res.run_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setSummary(null);
      setDetail(null);
    } finally {
      setLoading(false);
    }
  };

  const onLookup = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!lookupId.trim()) return;
    setError(null);
    setLoading(true);
    try {
      await loadDetail(lookupId.trim());
      setSummary(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setDetail(null);
    } finally {
      setLoading(false);
    }
  };

  const equityOption = useMemo(() => {
    if (!detail?.equity_curve?.length) return null;
    return buildEquityChartOption(detail.equity_curve);
  }, [detail]);

  const ddOption = useMemo(() => {
    if (!detail?.drawdown_curve?.length) return null;
    return buildDrawdownChartOption(detail.drawdown_curve);
  }, [detail]);

  const monthlyOption = useMemo(() => {
    if (!detail?.monthly_returns?.length) return null;
    return buildMonthlyChartOption(detail.monthly_returns);
  }, [detail]);

  const metrics = summary
    ? {
        total_return: summary.total_return,
        annual_return: summary.annual_return,
        max_drawdown: summary.max_drawdown,
        sharpe: summary.sharpe,
        win_rate: summary.win_rate,
        profit_factor: summary.profit_factor,
        avg_holding_days: summary.avg_holding_days,
        win_count: summary.win_count,
        lose_count: summary.lose_count,
        trades: summary.trades,
      }
    : detail?.metrics;

  const tradeCount = summary?.trades ?? detail?.trades.length ?? 0;

  const showStats = !!metrics;

  const activeChartOption =
    chartTab === "nav" ? equityOption : chartTab === "dd" ? ddOption : monthlyOption;

  return (
    <>
      {loading && (
        <div className="loading-overlay">
          <div className="loading-spinner" />
          <div className="loading-text">正在请求后端…</div>
        </div>
      )}

      <div className="main-layout backtest-layout">
        <div>
          <div className="section-title">回测参数</div>
          <div className="card">
            <div className="card-body">
              <form onSubmit={onSubmit}>
                <div className="form-grid" style={{ marginBottom: 16 }}>
                  <div className="form-group">
                    <label className="form-label">标的代码</label>
                    <input
                      className="form-input"
                      value={symbol}
                      onChange={(e) => setSymbol(e.target.value)}
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">策略</label>
                    <input
                      className="form-input"
                      value={strategy}
                      onChange={(e) => setStrategy(e.target.value)}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">短均线</label>
                    <input
                      className="form-input"
                      type="number"
                      min={2}
                      value={shortWindow}
                      onChange={(e) => setShortWindow(Number(e.target.value))}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">长均线</label>
                    <input
                      className="form-input"
                      type="number"
                      min={3}
                      value={longWindow}
                      onChange={(e) => setLongWindow(Number(e.target.value))}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">开始日期</label>
                    <input
                      className="form-input"
                      type="date"
                      value={start}
                      onChange={(e) => setStart(e.target.value)}
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">结束日期</label>
                    <input
                      className="form-input"
                      type="date"
                      value={end}
                      onChange={(e) => setEnd(e.target.value)}
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">初始资金</label>
                    <input
                      className="form-input"
                      type="number"
                      value={initialCash}
                      onChange={(e) => setInitialCash(Number(e.target.value))}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">仓位上限</label>
                    <input
                      className="form-input"
                      type="number"
                      step={0.05}
                      min={0.01}
                      max={1}
                      value={positionRatio}
                      onChange={(e) => setPositionRatio(Number(e.target.value))}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">手续费率</label>
                    <input
                      className="form-input"
                      type="number"
                      step={0.0001}
                      value={commissionRate}
                      onChange={(e) => setCommissionRate(Number(e.target.value))}
                      title="如 0.0003 为万三"
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">滑点(基点)</label>
                    <input
                      className="form-input"
                      type="number"
                      step={0.5}
                      value={slippageBps}
                      onChange={(e) => setSlippageBps(Number(e.target.value))}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">止损比例(可选)</label>
                    <input
                      className="form-input"
                      type="number"
                      step={0.01}
                      placeholder="如 0.05"
                      value={stopLoss}
                      onChange={(e) => setStopLoss(e.target.value)}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label">止盈比例(可选)</label>
                    <input
                      className="form-input"
                      type="number"
                      step={0.01}
                      placeholder="如 0.15"
                      value={takeProfit}
                      onChange={(e) => setTakeProfit(e.target.value)}
                    />
                  </div>
                  <div className="form-group">
                    <label className="form-label" style={{ opacity: 0 }}>
                      运行
                    </label>
                    <button type="submit" className="btn btn-primary" disabled={loading} style={{ width: "100%" }}>
                      运行回测
                    </button>
                  </div>
                </div>
              </form>

              <form onSubmit={onLookup} className="form-row-inline">
                <input
                  className="form-input"
                  placeholder="输入 run_id 加载历史结果"
                  value={lookupId}
                  onChange={(e) => setLookupId(e.target.value)}
                />
                <button type="submit" className="btn btn-secondary" disabled={loading}>
                  加载
                </button>
              </form>
            </div>
          </div>
        </div>

        <div>
          {error && <div className="alert-error">{error}</div>}

          {showStats && metrics && (
            <>
              <div className="section-title">绩效摘要</div>
              <div className="stats-grid">
                <div className="stat-card">
                  <div className="stat-label">Run ID</div>
                  <div className="stat-value sm" title={summary?.run_id ?? detail?.run_id}>
                    {(summary?.run_id ?? detail?.run_id ?? "—").slice(0, 16)}
                    {(summary?.run_id ?? detail?.run_id ?? "").length > 16 ? "…" : ""}
                  </div>
                </div>
                <div
                  className={`stat-card ${
                    metrics.total_return >= 0 ? "positive" : "negative"
                  }`}
                >
                  <div className="stat-label">总收益率</div>
                  <div className="stat-value">{(metrics.total_return * 100).toFixed(2)}%</div>
                </div>
                <div className="stat-card">
                  <div className="stat-label">年化收益</div>
                  <div className="stat-value">{(metrics.annual_return * 100).toFixed(2)}%</div>
                </div>
                <div className="stat-card negative">
                  <div className="stat-label">最大回撤</div>
                  <div className="stat-value">{(metrics.max_drawdown * 100).toFixed(2)}%</div>
                </div>
                <div className="stat-card">
                  <div className="stat-label">夏普比率</div>
                  <div className="stat-value">{metrics.sharpe.toFixed(4)}</div>
                </div>
                <div className="stat-card">
                  <div className="stat-label">胜率</div>
                  <div className="stat-value">{(metrics.win_rate * 100).toFixed(1)}%</div>
                  <div className="stat-label" style={{ marginTop: 6 }}>
                    {metrics.win_count} 胜 / {metrics.lose_count} 负
                  </div>
                </div>
                <div className="stat-card">
                  <div className="stat-label">盈亏比</div>
                  <div className="stat-value">{metrics.profit_factor.toFixed(2)}</div>
                </div>
                <div className="stat-card">
                  <div className="stat-label">平均持仓天数</div>
                  <div className="stat-value">{metrics.avg_holding_days.toFixed(1)}</div>
                </div>
                <div className="stat-card">
                  <div className="stat-label">成交笔数</div>
                  <div className="stat-value">{tradeCount}</div>
                </div>
              </div>
            </>
          )}

          {detail && activeChartOption && (
            <div className="card">
              <div className="card-header">
                <span className="card-title">回测分析</span>
                <div className="tabs">
                  <button
                    type="button"
                    className={`tab${chartTab === "nav" ? " active" : ""}`}
                    onClick={() => setChartTab("nav")}
                  >
                    资金曲线
                  </button>
                  <button
                    type="button"
                    className={`tab${chartTab === "dd" ? " active" : ""}`}
                    onClick={() => setChartTab("dd")}
                    disabled={!ddOption}
                  >
                    回撤
                  </button>
                  <button
                    type="button"
                    className={`tab${chartTab === "month" ? " active" : ""}`}
                    onClick={() => setChartTab("month")}
                    disabled={!monthlyOption}
                  >
                    月度收益
                  </button>
                </div>
              </div>
              <div className="card-body">
                <div className="chart-container">
                  <ReactECharts
                    option={activeChartOption}
                    style={{ height: 420 }}
                    notMerge
                  />
                </div>
              </div>
            </div>
          )}

          {detail && detail.trades.length > 0 && (
            <>
              <div className="section-title">成交明细</div>
              <div className="card">
                <div className="table-container">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>时间</th>
                        <th>方向</th>
                        <th>数量</th>
                        <th>价格</th>
                        <th>手续费</th>
                      </tr>
                    </thead>
                    <tbody>
                      {detail.trades.map((t, i) => (
                        <tr key={i}>
                          <td>{t.traded_at}</td>
                          <td>
                            <span className={t.side === "BUY" ? "tag tag-buy" : "tag tag-sell"}>
                              {t.side}
                            </span>
                          </td>
                          <td>{t.quantity}</td>
                          <td>{t.price.toFixed(4)}</td>
                          <td>{t.commission.toFixed(4)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </>
  );
}

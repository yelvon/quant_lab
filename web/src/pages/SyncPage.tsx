import { useCallback, useState } from "react";
import {
  clearSyncFailed,
  getSyncStatus,
  retrySyncFailed,
  syncBars,
  type DayStatusRow,
  type SyncSummary,
} from "../api/client";

function statusTagClass(status: string): string {
  if (status === "complete") return "tag tag-status ok";
  if (status === "pending") return "tag tag-status";
  if (status === "incomplete") return "tag tag-status warn";
  if (status === "failed") return "tag tag-status err";
  return "tag tag-status";
}

export function SyncPage() {
  const [symbol, setSymbol] = useState("600000.SH");
  const [timeframe, setTimeframe] = useState("1d");
  const [start, setStart] = useState("2024-01-01");
  const [end, setEnd] = useState("2024-03-01");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [rows, setRows] = useState<DayStatusRow[]>([]);
  const [lastSummary, setLastSummary] = useState<SyncSummary | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());

  const refreshStatus = useCallback(async () => {
    const r = await getSyncStatus({ symbol, timeframe, start, end });
    setRows(r.rows);
  }, [symbol, timeframe, start, end]);

  const onSync = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const s = await syncBars({ symbol, timeframe, start, end });
      setLastSummary(s);
      await refreshStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  const onRetry = async () => {
    setError(null);
    setLoading(true);
    try {
      const s = await retrySyncFailed({ symbol, timeframe, start, end });
      setLastSummary(s);
      await refreshStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  const onClear = async () => {
    const ok = window.confirm(
      "将删除所选日期的失败/不完整数据与状态，确定？（不会删除已完整日）"
    );
    if (!ok) return;
    setError(null);
    setLoading(true);
    try {
      await clearSyncFailed({
        symbol,
        timeframe,
        dates: selected.size > 0 ? Array.from(selected) : undefined,
        all_failed_in_range: selected.size === 0 ? true : undefined,
        start: selected.size === 0 ? start : undefined,
        end: selected.size === 0 ? end : undefined,
      });
      setSelected(new Set());
      await refreshStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  const toggle = (d: string) => {
    setSelected((prev) => {
      const n = new Set(prev);
      if (n.has(d)) n.delete(d);
      else n.add(d);
      return n;
    });
  };

  return (
    <>
      {loading && (
        <div className="loading-overlay">
          <div className="loading-spinner" />
          <div className="loading-text">正在同步数据…</div>
        </div>
      )}

      <p className="hint">
        按<strong style={{ color: "var(--text-primary)" }}>交易日</strong>
        从 adata 拉取日线；校验失败会记录状态。已完整日不会重复请求接口。可多选失败日后「清除失败数据」。
      </p>

      <div className="section-title">同步参数</div>
      <div className="card">
        <div className="card-body">
          <form onSubmit={onSync}>
            <div className="form-grid" style={{ marginBottom: 16 }}>
              <div className="form-group">
                <label className="form-label">股票代码</label>
                <input
                  className="form-input"
                  value={symbol}
                  onChange={(e) => setSymbol(e.target.value)}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label">周期</label>
                <select
                  className="form-select"
                  value={timeframe}
                  onChange={(e) => setTimeframe(e.target.value)}
                >
                  <option value="1d">日线 1d</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">开始</label>
                <input
                  className="form-input"
                  type="date"
                  value={start}
                  onChange={(e) => setStart(e.target.value)}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label">结束</label>
                <input
                  className="form-input"
                  type="date"
                  value={end}
                  onChange={(e) => setEnd(e.target.value)}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" style={{ opacity: 0 }}>
                  操作
                </label>
                <button type="submit" className="btn btn-primary" disabled={loading} style={{ width: "100%" }}>
                  开始同步
                </button>
              </div>
            </div>
          </form>

          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            <button type="button" className="btn btn-success" onClick={onRetry} disabled={loading}>
              仅重试失败 / 不完整
            </button>
            <button type="button" className="btn btn-danger" onClick={onClear} disabled={loading}>
              清除失败数据
              {selected.size > 0 ? `（已选 ${selected.size} 日）` : "（区间内全部失败/不完整）"}
            </button>
            <button type="button" className="btn btn-ghost" onClick={() => refreshStatus()} disabled={loading}>
              刷新状态
            </button>
          </div>
        </div>
      </div>

      {lastSummary && (
        <p className="summary-line">
          上次任务：共 <strong>{lastSummary.processed}</strong> 个交易日，跳过已完整{" "}
          <strong>{lastSummary.skipped_complete}</strong>，成功 <strong>{lastSummary.succeeded}</strong>，失败{" "}
          <strong style={{ color: "var(--accent-red)" }}>{lastSummary.failed}</strong>
        </p>
      )}

      {error && <div className="alert-error">{error}</div>}

      <div className="section-title">交易日状态</div>
      <div className="card">
        <div className="card-header">
          <span className="card-title">{symbol} · {timeframe}</span>
          <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>
            {rows.length} 行
          </span>
        </div>
        <div className="table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th style={{ width: 40 }} />
                <th>日期</th>
                <th>状态</th>
                <th>说明</th>
                <th>更新时间</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.trade_date}>
                  <td>
                    {(r.status === "failed" || r.status === "incomplete") && (
                      <input
                        type="checkbox"
                        checked={selected.has(r.trade_date)}
                        onChange={() => toggle(r.trade_date)}
                        aria-label={`选择 ${r.trade_date}`}
                      />
                    )}
                  </td>
                  <td>{r.trade_date}</td>
                  <td>
                    <span className={statusTagClass(r.status)}>{r.status}</span>
                  </td>
                  <td style={{ color: "var(--text-secondary)", maxWidth: 360 }}>
                    {r.error_message ?? "—"}
                  </td>
                  <td style={{ color: "var(--text-secondary)", whiteSpace: "nowrap" }}>
                    {r.updated_at ? r.updated_at.slice(0, 19) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {rows.length === 0 && !loading && (
          <div className="card-body hint" style={{ margin: 0, borderTop: "1px solid var(--border-color)" }}>
            暂无数据，请先执行同步或点击「刷新状态」。
          </div>
        )}
      </div>
    </>
  );
}

import { useCallback, useEffect, useRef, useState } from "react";
import {
  clearSyncFailed,
  formatApiError,
  getSyncInventory,
  getSyncStatus,
  isAbortError,
  retrySyncStream,
  syncBarsStream,
  type DayStatusRow,
  type SyncInventoryItem,
  type SyncStreamEvent,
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
  const [symbol, setSymbol] = useState("600000");
  const [timeframe, setTimeframe] = useState("1d");
  const [start, setStart] = useState("2024-01-01");
  const [end, setEnd] = useState("2025-01-01");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [rows, setRows] = useState<DayStatusRow[]>([]);
  const [lastSummary, setLastSummary] = useState<SyncSummary | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [syncProgress, setSyncProgress] = useState<{
    current: number;
    total: number;
  } | null>(null);
  const [syncLogLines, setSyncLogLines] = useState<string[]>([]);
  const syncLogRef = useRef<HTMLPreElement | null>(null);
  const [inventory, setInventory] = useState<SyncInventoryItem[]>([]);
  const [inventoryLoading, setInventoryLoading] = useState(false);
  /** 流式同步中止（停止同步按钮） */
  const syncAbortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const el = syncLogRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [syncLogLines]);

  const appendLog = (line: string) => {
    setSyncLogLines((prev) => {
      const next = [...prev, line];
      return next.length > 120 ? next.slice(-120) : next;
    });
  };

  const handleStreamEvent = (ev: SyncStreamEvent) => {
    if (ev.type === "start") {
      setSyncProgress({ current: 0, total: ev.total });
      appendLog(
        `开始：${ev.symbol} ${ev.timeframe} 共 ${ev.total} 个交易日（${ev.start} ~ ${ev.end}）`
      );
      return;
    }
    if (ev.type === "progress") {
      setSyncProgress({ current: ev.current, total: ev.total });
      const label =
        ev.result === "skipped_complete"
          ? "跳过(已完整)"
          : ev.result === "ok"
            ? "成功"
            : "失败";
      appendLog(`[${ev.current}/${ev.total}] ${ev.trade_date} ${label}`);
      return;
    }
    if (ev.type === "done") {
      appendLog(
        `完成：处理 ${ev.processed} 日，跳过 ${ev.skipped_complete}，成功 ${ev.succeeded}，失败 ${ev.failed}`
      );
    }
  };

  const refreshStatus = useCallback(async () => {
    const r = await getSyncStatus({ symbol, timeframe, start, end });
    setRows(r.rows);
  }, [symbol, timeframe, start, end]);

  const loadInventory = useCallback(async () => {
    setInventoryLoading(true);
    try {
      const r = await getSyncInventory();
      setInventory(r.items);
    } catch {
      setInventory([]);
    } finally {
      setInventoryLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadInventory();
  }, [loadInventory]);

  const onSync = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSyncLogLines([]);
    setSyncProgress(null);
    syncAbortRef.current?.abort();
    const ac = new AbortController();
    syncAbortRef.current = ac;
    setLoading(true);
    try {
      const s = await syncBarsStream(
        { symbol, timeframe, start, end },
        handleStreamEvent,
        ac.signal
      );
      setLastSummary(s);
      await refreshStatus();
      await loadInventory();
    } catch (err) {
      if (isAbortError(err)) {
        appendLog("已手动停止同步（已成功写入的交易日仍保留）");
        await refreshStatus();
        await loadInventory();
      } else {
        setError(formatApiError(err));
      }
    } finally {
      syncAbortRef.current = null;
      setLoading(false);
      setSyncProgress(null);
    }
  };

  const onRetry = async () => {
    setError(null);
    setSyncLogLines([]);
    setSyncProgress(null);
    syncAbortRef.current?.abort();
    const ac = new AbortController();
    syncAbortRef.current = ac;
    setLoading(true);
    try {
      const s = await retrySyncStream(
        { symbol, timeframe, start, end },
        handleStreamEvent,
        ac.signal
      );
      setLastSummary(s);
      await refreshStatus();
      await loadInventory();
    } catch (err) {
      if (isAbortError(err)) {
        appendLog("已手动停止同步（已成功写入的交易日仍保留）");
        await refreshStatus();
        await loadInventory();
      } else {
        setError(formatApiError(err));
      }
    } finally {
      syncAbortRef.current = null;
      setLoading(false);
      setSyncProgress(null);
    }
  };

  const onStopSync = () => {
    syncAbortRef.current?.abort();
  };

  /** 中止请求并强制收起遮罩（后端无响应、断网时仍可操作页面） */
  const forceCloseSyncOverlay = useCallback(() => {
    syncAbortRef.current?.abort();
    syncAbortRef.current = null;
    setLoading(false);
    setSyncProgress(null);
  }, []);

  useEffect(() => {
    if (!loading) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        forceCloseSyncOverlay();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [loading, forceCloseSyncOverlay]);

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
      await loadInventory();
    } catch (err) {
      setError(formatApiError(err));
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
          <div className="sync-progress-panel">
            <div className="sync-progress-header">
              <div className="loading-spinner" />
              <div className="sync-progress-header-main">
                <div className="sync-progress-title-row">
                  <div className="sync-progress-title">正在同步行情</div>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={onStopSync}
                  >
                    停止同步
                  </button>
                </div>
                {syncProgress && syncProgress.total > 0 ? (
                  <>
                    <div className="sync-progress-bar-wrap">
                      <div
                        className="sync-progress-bar"
                        style={{
                          width: `${Math.min(
                            100,
                            (syncProgress.current / syncProgress.total) * 100
                          )}%`,
                        }}
                      />
                    </div>
                    <div className="sync-progress-meta">
                      {syncProgress.current} / {syncProgress.total} 个交易日
                    </div>
                  </>
                ) : (
                  <div className="loading-text" style={{ marginTop: 8 }}>
                    准备中…
                  </div>
                )}
                <p className="sync-progress-hint">
                  顶部 Tab 始终可切换页面。若卡住：按 Esc 或点「结束并关闭遮罩」。
                </p>
                <div className="sync-progress-actions">
                  <button
                    type="button"
                    className="btn btn-ghost"
                    onClick={forceCloseSyncOverlay}
                  >
                    结束并关闭遮罩
                  </button>
                </div>
              </div>
            </div>
            {syncLogLines.length > 0 && (
              <pre ref={syncLogRef} className="sync-progress-log">
                {syncLogLines.join("\n")}
              </pre>
            )}
          </div>
        </div>
      )}

      <p className="hint">
        按<strong style={{ color: "var(--text-primary)" }}>交易日</strong>
        从 adata 拉取日线；校验失败会记录状态。已完整日不会重复请求接口。可多选失败日后「清除失败数据」。
      </p>

      <div className="section-title">已同步标的概览</div>
      <div className="card">
        <div className="card-header">
          <span className="card-title">本地库已有 K 线的标的</span>
          <button
            type="button"
            className="btn btn-ghost"
            onClick={() => loadInventory()}
            disabled={inventoryLoading || loading}
          >
            {inventoryLoading ? "加载中…" : "刷新列表"}
          </button>
        </div>
        <p className="hint" style={{ margin: "0 16px 12px", fontSize: 13 }}>
          起止日期为库内该标的<strong>实际最小～最大交易日</strong>。
          <strong> 区间内交易日总数</strong>为 A 股日历在该区间内的天数；
          <strong> 已成功同步天数</strong>为库中已有 K 线的天数（若有缺口则小于总数）。
          简称来自 adata 全市场代码表，首次加载可能稍慢。
        </p>
        <div className="table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th>代码</th>
                <th>名称</th>
                <th>周期</th>
                <th>库内开始</th>
                <th>库内结束</th>
                <th>区间内交易日总数</th>
                <th>已成功同步天数</th>
                <th>缺口</th>
              </tr>
            </thead>
            <tbody>
              {inventory.map((row) => {
                const gap = row.total_trade_days - row.synced_days;
                return (
                  <tr key={`${row.symbol}-${row.timeframe}`}>
                    <td>{row.symbol}</td>
                    <td>{row.short_name || "—"}</td>
                    <td>{row.timeframe}</td>
                    <td>{row.start ?? "—"}</td>
                    <td>{row.end ?? "—"}</td>
                    <td>{row.total_trade_days}</td>
                    <td>{row.synced_days}</td>
                    <td style={{ color: gap > 0 ? "var(--accent-yellow)" : "var(--text-secondary)" }}>
                      {gap > 0 ? gap : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        {!inventoryLoading && inventory.length === 0 && (
          <div className="card-body hint" style={{ margin: 0, borderTop: "1px solid var(--border-color)" }}>
            尚无已落库行情，完成同步后将在此处汇总。
          </div>
        )}
      </div>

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

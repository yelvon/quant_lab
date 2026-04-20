const base = import.meta.env.VITE_API_BASE?.replace(/\/$/, "") || "";

/** 将 fetch 失败、502 非 JSON 等转成可读中文提示 */
export function formatApiError(err: unknown): string {
  if (err instanceof TypeError) {
    if (
      err.message === "Failed to fetch" ||
      err.message.includes("NetworkError") ||
      err.message.includes("Load failed")
    ) {
      return (
        "网络请求失败：请确认后端 API 已启动（如 http://127.0.0.1:8000）。开发环境用 npm run dev 时 " +
        "勿设置错误的 VITE_API_BASE；若已设置 .env，可清空后重启前端。"
      );
    }
  }
  if (err instanceof Error) return err.message;
  return String(err);
}

async function json<T>(res: Response): Promise<T> {
  const text = await res.text();
  if (!res.ok) {
    let detail = text;
    try {
      const j = JSON.parse(text) as { detail?: string };
      if (j.detail) detail = j.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail || `HTTP ${res.status}`);
  }
  if (!text) return {} as T;
  try {
    return JSON.parse(text) as T;
  } catch {
    throw new Error(
      `接口返回非 JSON（HTTP ${res.status}）：多为后端未启动或代理 502，请检查终端 uvicorn 是否在运行。`
    );
  }
}

export function getHealth(): Promise<{ status: string }> {
  return fetch(`${base}/health`).then((r) => json(r));
}

export type BacktestRunPayload = {
  strategy: string;
  symbol: string;
  start: string;
  end: string;
  initial_cash: number;
  commission_rate?: number;
  slippage_bps?: number;
  position_ratio?: number;
  short_window?: number;
  long_window?: number;
  stop_loss_pct?: number | null;
  take_profit_pct?: number | null;
};

export type BacktestRunResponse = {
  run_id: string;
  symbol: string;
  total_return: number;
  annual_return: number;
  max_drawdown: number;
  sharpe: number;
  trades: number;
  win_rate: number;
  profit_factor: number;
  avg_holding_days: number;
  win_count: number;
  lose_count: number;
};

export function runBacktest(
  payload: BacktestRunPayload
): Promise<BacktestRunResponse> {
  return fetch(`${base}/api/v1/backtests`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then((r) => json(r));
}

export type BacktestDetail = {
  run_id: string;
  symbol: string;
  metrics: {
    total_return: number;
    annual_return: number;
    max_drawdown: number;
    sharpe: number;
    win_rate: number;
    profit_factor: number;
    avg_holding_days: number;
    win_count: number;
    lose_count: number;
  };
  equity_curve: [string, number][];
  drawdown_curve: [string, number][];
  monthly_returns: [string, number][];
  trades: {
    symbol: string;
    side: string;
    quantity: number;
    price: number;
    commission: number;
    traded_at: string;
  }[];
};

export function getBacktest(runId: string): Promise<BacktestDetail> {
  return fetch(`${base}/api/v1/backtests/${encodeURIComponent(runId)}`).then(
    (r) => json(r)
  );
}

export type SyncBarsPayload = {
  symbol: string;
  timeframe: string;
  start: string;
  end: string;
};

export type SyncSummary = {
  symbol: string;
  timeframe: string;
  processed: number;
  skipped_complete: number;
  succeeded: number;
  failed: number;
};

export function syncBars(payload: SyncBarsPayload): Promise<SyncSummary> {
  return fetch(`${base}/api/v1/sync/bars`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then((r) => json(r));
}

export type SyncStreamEvent =
  | {
      type: "start";
      symbol: string;
      timeframe: string;
      total: number;
      start: string;
      end: string;
    }
  | {
      type: "progress";
      current: number;
      total: number;
      trade_date: string;
      result: string;
    }
  | {
      type: "done";
      symbol: string;
      timeframe: string;
      processed: number;
      skipped_complete: number;
      succeeded: number;
      failed: number;
    };

function isAbortError(e: unknown): boolean {
  return (
    (e instanceof DOMException && e.name === "AbortError") ||
    (e instanceof Error && e.name === "AbortError")
  );
}

async function postSyncNdjsonStream(
  path: string,
  payload: SyncBarsPayload,
  onEvent: (ev: SyncStreamEvent) => void,
  signal?: AbortSignal
): Promise<SyncSummary> {
  let res: Response;
  try {
    res = await fetch(`${base}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal,
    });
  } catch (e) {
    if (isAbortError(e)) throw e;
    throw new Error(formatApiError(e));
  }
  if (!res.ok) {
    const text = await res.text();
    let detail = text;
    try {
      const j = JSON.parse(text) as { detail?: string };
      if (j.detail) detail = j.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail || `HTTP ${res.status}`);
  }
  const reader = res.body?.getReader();
  if (!reader) throw new Error("响应无 body");
  const decoder = new TextDecoder();
  let buffer = "";
  let summary: SyncSummary | null = null;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
      for (const line of lines) {
        if (!line.trim()) continue;
        const ev = JSON.parse(line) as SyncStreamEvent;
        onEvent(ev);
        if (ev.type === "done") {
          summary = {
            symbol: ev.symbol,
            timeframe: ev.timeframe,
            processed: ev.processed,
            skipped_complete: ev.skipped_complete,
            succeeded: ev.succeeded,
            failed: ev.failed,
          };
        }
      }
    }
  } catch (e) {
    if (isAbortError(e) || signal?.aborted) {
      try {
        await reader.cancel();
      } catch {
        /* ignore */
      }
      throw new DOMException("The user aborted a request.", "AbortError");
    }
    throw e;
  }
  const tail = buffer.trim();
  if (tail) {
    let ev: SyncStreamEvent;
    try {
      ev = JSON.parse(tail) as SyncStreamEvent;
    } catch {
      throw new Error("同步流末尾非合法 JSON，请重试或查看后端 uvicorn 日志");
    }
    onEvent(ev);
    if (ev.type === "done") {
      summary = {
        symbol: ev.symbol,
        timeframe: ev.timeframe,
        processed: ev.processed,
        skipped_complete: ev.skipped_complete,
        succeeded: ev.succeeded,
        failed: ev.failed,
      };
    }
  }
  if (signal?.aborted) {
    throw new DOMException("The user aborted a request.", "AbortError");
  }
  if (!summary) throw new Error("同步流未返回结束事件");
  return summary;
}

export { isAbortError };

/** NDJSON 流式同步，便于展示进度；传入 `signal` 可在前端中止（AbortController） */
export function syncBarsStream(
  payload: SyncBarsPayload,
  onEvent: (ev: SyncStreamEvent) => void,
  signal?: AbortSignal
): Promise<SyncSummary> {
  return postSyncNdjsonStream(
    "/api/v1/sync/bars/stream",
    payload,
    onEvent,
    signal
  );
}

export function retrySyncStream(
  payload: SyncBarsPayload,
  onEvent: (ev: SyncStreamEvent) => void,
  signal?: AbortSignal
): Promise<SyncSummary> {
  return postSyncNdjsonStream(
    "/api/v1/sync/bars/retry/stream",
    payload,
    onEvent,
    signal
  );
}

export type DayStatusRow = {
  trade_date: string;
  status: string;
  error_message: string | null;
  updated_at: string | null;
};

export function getSyncStatus(params: {
  symbol: string;
  timeframe: string;
  start: string;
  end: string;
}): Promise<{ rows: DayStatusRow[] }> {
  const q = new URLSearchParams(params);
  return fetch(`${base}/api/v1/sync/bars/status?${q}`).then((r) => json(r));
}

export type SyncInventoryItem = {
  symbol: string;
  short_name: string;
  timeframe: string;
  start: string | null;
  end: string | null;
  total_trade_days: number;
  synced_days: number;
};

/** 已落库 K 线汇总（按 symbol + timeframe 聚合） */
export function getSyncInventory(): Promise<{ items: SyncInventoryItem[] }> {
  return fetch(`${base}/api/v1/sync/inventory`).then((r) => json(r));
}

export function retrySyncFailed(payload: SyncBarsPayload): Promise<SyncSummary> {
  return fetch(`${base}/api/v1/sync/bars/retry`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then((r) => json(r));
}

export type ClearFailedPayload = {
  symbol: string;
  timeframe: string;
  dates?: string[];
  all_failed_in_range?: boolean;
  start?: string;
  end?: string;
};

export function clearSyncFailed(payload: ClearFailedPayload): Promise<{
  deleted_status: number;
  deleted_bars: number;
}> {
  return fetch(`${base}/api/v1/sync/bars/clear-failed`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then((r) => json(r));
}

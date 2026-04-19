const base = import.meta.env.VITE_API_BASE?.replace(/\/$/, "") || "";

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
  return text ? (JSON.parse(text) as T) : ({} as T);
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

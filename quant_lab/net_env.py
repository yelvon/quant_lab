"""
网络环境：将东方财富相关域名并入 NO_PROXY，使 requests/urllib3 对这些主机直连，
避免系统 HTTP(S) 代理误伤 adata 行情请求（与 Clash「DIRECT」规则同理）。

若需完全自行控制代理，可设置环境变量：QLAB_SKIP_EASTMONEY_NO_PROXY=1
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

# 与 adata 东方财富数据源相关的常见主机（含日志里出现的 push2 子域）
_EASTMONEY_NO_PROXY_PARTS: tuple[str, ...] = (
    "localhost",
    "127.0.0.1",
    "eastmoney.com",
    ".eastmoney.com",
    "push2his.eastmoney.com",
    "push2.eastmoney.com",
    "push2ssl.eastmoney.com",
    "82.push2.eastmoney.com",
    "quote.eastmoney.com",
    "www.eastmoney.com",
)


def ensure_eastmoney_no_proxy() -> None:
    """合并 NO_PROXY / no_proxy；并关闭 adata 内置代理开关（与官方 adata.proxy 一致）。"""
    if os.environ.get("QLAB_SKIP_EASTMONEY_NO_PROXY", "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    ):
        logger.debug("已跳过东方财富 NO_PROXY 合并（QLAB_SKIP_EASTMONEY_NO_PROXY）")
        return

    for key in ("NO_PROXY", "no_proxy"):
        cur = os.environ.get(key, "")
        parts = [p.strip() for p in cur.split(",") if p.strip()]
        seen = set(parts)
        for h in _EASTMONEY_NO_PROXY_PARTS:
            if h not in seen:
                parts.append(h)
                seen.add(h)
        os.environ[key] = ",".join(parts)

    try:
        import adata

        adata.proxy(is_proxy=False)
    except Exception as exc:
        logger.debug("adata.proxy(is_proxy=False): %s", exc)

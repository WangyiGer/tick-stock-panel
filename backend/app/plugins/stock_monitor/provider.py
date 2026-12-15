"""stock-monitor 真实库 → Tick Stock Panel 数据源插件。

数据口径（重要）：
- `research_long.db` 的 kline 为前复权序列（2021-01-04 ~ 2026-12-04，研究池，
  约 1435 个交易日）；`real_market.db` 的 market_kline 为同口径前复权快照
  （最近 5 个交易日，800+ 个标的）。两者都已经是前复权价，因此本插件
  的 adj_factor 数据集显式返回空，避免 pipeline 二次复权。
- 成交量：`research_long` 为股，按 TSP 契约 /100 转手；`real_market`
  已经是手，直接使用。
- 价格：不重采样、不插值、不生成演示数据。只返回源库真实行。
"""

from __future__ import annotations

import os
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from datetime import date, datetime, time as dt_time
from pathlib import Path
from zoneinfo import ZoneInfo

import polars as pl

CN_TZ = ZoneInfo("Asia/Shanghai")
_DATASETS = ("daily", "adj_factor", "realtime")
_DAILY_SCHEMA = {
    "symbol": pl.Utf8,
    "date": pl.Date,
    "open": pl.Float64,
    "high": pl.Float64,
    "low": pl.Float64,
    "close": pl.Float64,
    "volume": pl.Float64,
    "amount": pl.Float64,
}
_ADJ_SCHEMA = {"symbol": pl.Utf8, "trade_date": pl.Date, "ex_factor": pl.Float64}


def _root() -> Path:
    """stock-monitor 仓库位置：环境变量优先，其次仓库同级目录。

    项目从 E: 迁到 K: 后不再写死盘符；同级目录不存在时才退回历史默认路径。
    """
    raw = os.getenv("STOCK_MONITOR_DIR", "").strip()
    if raw:
        return Path(raw).expanduser()
    repo = Path(__file__).resolve().parents[4]
    for candidate in (repo.parent / "stock-monitor", Path(r"E:\只能监控\stock-monitor")):
        if candidate.exists():
            return candidate
    return repo.parent / "stock-monitor"


def _data_dir() -> Path:
    # 可选：指向 C 盘快照，避免 E 盘被其他大文件下载抢占时首屏读库过慢。
    snapshot = os.getenv("STOCK_MONITOR_DB_DIR", "").strip()
    if snapshot:
        return Path(snapshot).expanduser()
    return _root() / "backend" / "data"


def _db(name: str) -> Path:
    return _data_dir() / name


def availability() -> tuple[bool, str]:
    """loader 启动自检：真实库存在且有行情表即可用，不加载大表。"""
    for name in ("research_long.db", "real_market.db"):
        p = _db(name)
        if not p.exists():
            return False, f"缺少 {p}"
    try:
        con = sqlite3.connect(f"file:{_db('research_long.db').as_posix()}?mode=ro", uri=True)
        try:
            # 只确认 kline 表可读，不要 count(*)；在机械盘/大库上全表计数会让
            # 插件加载自检卡住几十秒，拖慢应用启动。limit 1 是 O(1) 探测。
            row = con.execute("select 1 from kline limit 1").fetchone()
            if row is None:
                return False, "research_long.db 的 kline 为空"
        finally:
            con.close()
    except Exception as exc:  # noqa: BLE001
        return False, f"读取真实库失败: {exc}"
    return True, "ok"


def _sym(raw: str) -> str:
    """sh600519 / sz000001 / 600519.SH → 标准 TSP symbol。"""
    s = str(raw or "").strip()
    if not s:
        return ""
    if "." in s:
        return s.upper()
    low = s.lower()
    if len(low) > 2 and low[:2] in {"sh", "sz", "bj"}:
        return f"{low[2:]}.{low[:2].upper()}"
    # 裸代码兜底：6/9 开头沪市，0/3 开头深市，4/8 开头北交所。
    if low.startswith(("6", "9")):
        return f"{low}.SH"
    if low.startswith(("4", "8")):
        return f"{low}.BJ"
    return f"{low}.SZ"


def _date(raw) -> date | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, date) and not isinstance(raw, datetime):
        return raw
    try:
        return date.fromisoformat(str(raw)[:10])
    except ValueError:
        return None


def _num(raw) -> float | None:
    if raw is None or raw == "":
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _frame(rows: list[dict], schema: dict) -> pl.DataFrame:
    if not rows:
        return pl.DataFrame(schema=schema)
    df = pl.DataFrame(rows)
    for col, dtype in schema.items():
        if col not in df.columns:
            df = df.with_columns(pl.lit(None, dtype=dtype).alias(col))
        else:
            df = df.with_columns(pl.col(col).cast(dtype, strict=False))
    return df.select(list(schema))


def _read(path: Path, sql: str) -> list[sqlite3.Row]:
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return list(con.execute(sql))
    finally:
        con.close()


@dataclass
class _Config:
    name: str = "stock_monitor"
    display_name: str = "Stock Monitor 真实库"
    datasets: dict = field(default_factory=lambda: {k: {} for k in _DATASETS})
    path: None = None
    builtin: bool = True


class StockMonitorProvider:
    """把 stock-monitor 的两个 SQLite 真实库映射成 TSP 标准行情。"""

    name = "stock_monitor"
    builtin = True

    def __init__(self) -> None:
        self.config = _Config()
        self._lock = threading.RLock()
        self._loaded = False
        self._stock_daily = pl.DataFrame(schema=_DAILY_SCHEMA)
        self._index_daily = pl.DataFrame(schema=_DAILY_SCHEMA)
        self._instruments: list[dict] = []
        self._index_instruments: list[dict] = []
        self._names: dict[str, str] = {}
        self._realtime: list[dict] = []
        self._realtime_indices: list[dict] = []
        self._realtime_at = 0.0
        self._valuation: dict[str, dict] = {}

    def close(self) -> None:
        self._loaded = False
        self._realtime_at = 0.0

    # ---------- load ----------
    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._lock:
            if self._loaded:
                return
            research = _db("research_long.db")
            real = _db("real_market.db")

            research_name = {
                _sym(r["stock_code"]): (r["stock_name"] or _sym(r["stock_code"]))
                for r in _read(research, "select stock_code, stock_name from universe")
            }
            self._names.update(research_name)

            # 1) 研究池 5.7 年研究级日线（前复权，volume 股 → 手）
            rows: dict[tuple[str, date], dict] = {}
            for r in _read(
                research,
                "select stock_code, trade_date, open, high, low, close, volume, amount "
                "from kline order by trade_date, stock_code",
            ):
                d = _date(r["trade_date"])
                if d is None:
                    continue
                sym = _sym(r["stock_code"])
                rows[(sym, d)] = {
                    "symbol": sym,
                    "date": d,
                    "open": _num(r["open"]),
                    "high": _num(r["high"]),
                    "low": _num(r["low"]),
                    "close": _num(r["close"]),
                    "volume": (_num(r["volume"]) / 100.0) if _num(r["volume"]) is not None else None,
                    "amount": _num(r["amount"]),
                }

            # 2) 806 只最近 5 日快照（前复权，volume 已是手）
            real_rows: list[dict] = []
            for r in _read(
                real,
                "select stock_code, trade_date, open, high, low, close, pre_close, pct_chg, "
                "volume, amount from market_kline where is_index='0' order by trade_date, stock_code",
            ):
                d = _date(r["trade_date"])
                if d is None:
                    continue
                sym = _sym(r["stock_code"])
                item = {
                    "symbol": sym,
                    "date": d,
                    "open": _num(r["open"]),
                    "high": _num(r["high"]),
                    "low": _num(r["low"]),
                    "close": _num(r["close"]),
                    "volume": _num(r["volume"]),
                    "amount": _num(r["amount"]),
                    "_pre_close": _num(r["pre_close"]),
                    "_pct_chg": _num(r["pct_chg"]),
                }
                real_rows.append(item)
                rows.setdefault((sym, d), item)
                self._names.setdefault(sym, sym)

            # 3) 标的名称已在 research_universe / real_market 中覆盖；
            # 不再扫描 679MB 的 stock_monitor.db，避免插件初始化被无关表拖慢。

            self._stock_daily = _frame(sorted(rows.values(), key=lambda x: (x["symbol"], x["date"])), _DAILY_SCHEMA)

            # 4) 指数日线（research_long，volume 股 → 手）
            idx_rows: dict[tuple[str, date], dict] = {}
            for r in _read(
                research,
                "select stock_code, trade_date, open, high, low, close, volume, amount "
                "from index_kline order by trade_date, stock_code",
            ):
                d = _date(r["trade_date"])
                if d is None:
                    continue
                sym = _sym(r["stock_code"])
                idx_rows[(sym, d)] = {
                    "symbol": sym,
                    "date": d,
                    "open": _num(r["open"]),
                    "high": _num(r["high"]),
                    "low": _num(r["low"]),
                    "close": _num(r["close"]),
                    "volume": (_num(r["volume"]) / 100.0) if _num(r["volume"]) is not None else None,
                    "amount": _num(r["amount"]),
                }
            self._index_daily = _frame(sorted(idx_rows.values(), key=lambda x: (x["symbol"], x["date"])), _DAILY_SCHEMA)

            # 5) 估值快照：换手率（百分数 → 小数）、市值/股本
            latest_val: dict[str, dict] = {}
            for r in _read(
                real,
                "select stock_code, trade_date, close, turnover_rate, total_mv, float_mv "
                "from market_valuation order by trade_date, stock_code",
            ):
                d = _date(r["trade_date"])
                if d is None:
                    continue
                sym = _sym(r["stock_code"])
                old = latest_val.get(sym)
                if old is None or d >= old["_date"]:
                    latest_val[sym] = {
                        "_date": d,
                        "close": _num(r["close"]),
                        "turnover_rate": _num(r["turnover_rate"]),
                        "total_mv": _num(r["total_mv"]),
                        "float_mv": _num(r["float_mv"]),
                    }
            self._valuation = latest_val

            # 6) 标的维表
            stock_syms = set(self._stock_daily["symbol"].unique().to_list()) if not self._stock_daily.is_empty() else set()
            real_universe = {
                _sym(r["stock_code"]): (r["stock_name"] or "").strip()
                for r in _read(real, "select stock_code, stock_name from market_universe where is_index='0'")
            }
            for sym, name in real_universe.items():
                if name:
                    self._names[sym] = name
            self._instruments = []
            for sym in sorted(stock_syms):
                val = self._valuation.get(sym) or {}
                close = val.get("close") or None
                total_shares = None
                float_shares = None
                if close and val.get("total_mv"):
                    total_shares = int(val["total_mv"] / close)
                if close and val.get("float_mv"):
                    float_shares = int(val["float_mv"] / close)
                code, _, ex = sym.partition(".")
                self._instruments.append({
                    "symbol": sym,
                    "name": self._names.get(sym) or sym,
                    "code": code,
                    "exchange": ex,
                    "region": "CN",
                    "type": "stock",
                    "asset_type": "stock",
                    "source": "stock_monitor",
                    "ext": {
                        "listing_date": None,
                        "total_shares": total_shares,
                        "float_shares": float_shares,
                        "tick_size": None,
                    },
                })

            self._index_instruments = []
            for sym in sorted(set(self._index_daily["symbol"].unique().to_list())) if not self._index_daily.is_empty() else []:
                code, _, ex = sym.partition(".")
                self._index_instruments.append({
                    "symbol": sym,
                    "name": sym,
                    "code": code,
                    "exchange": ex,
                    "region": "CN",
                    "type": "index",
                    "asset_type": "index",
                    "source": "stock_monitor",
                    "ext": {},
                })

            self._realtime = self._build_realtime(real_rows)
            self._realtime_indices = self._build_index_realtime()
            self._loaded = True

    def _build_realtime(self, real_rows: list[dict]) -> list[dict]:
        by_sym: dict[str, list[dict]] = {}
        for r in real_rows:
            by_sym.setdefault(r["symbol"], []).append(r)
        out: list[dict] = []
        for sym, rows in by_sym.items():
            rows.sort(key=lambda x: x["date"])
            last = rows[-1]
            prev = rows[-2] if len(rows) >= 2 else None
            prev_close = (prev or {}).get("close") or last.get("_pre_close")
            last_price = last.get("close")
            change_amount = None
            if last_price is not None and prev_close not in (None, 0):
                change_amount = last_price - prev_close
            pct = last.get("_pct_chg")
            if pct is not None:
                change_pct = pct / 100.0
            elif change_amount is not None and prev_close:
                change_pct = change_amount / prev_close
            else:
                change_pct = None
            turnover = (self._valuation.get(sym) or {}).get("turnover_rate")
            amplitude = None
            if last.get("high") is not None and last.get("low") is not None and prev_close:
                amplitude = (last["high"] - last["low"]) / prev_close
            ts = int(datetime.combine(last["date"], dt_time(15, 0), tzinfo=CN_TZ).timestamp() * 1000)
            out.append({
                "symbol": sym,
                "name": self._names.get(sym) or sym,
                "last_price": last_price,
                "prev_close": prev_close,
                "open": last.get("open"),
                "high": last.get("high"),
                "low": last.get("low"),
                "volume": last.get("volume"),
                "amount": last.get("amount"),
                "change_pct": change_pct,
                "change_amount": change_amount,
                "amplitude": amplitude,
                "turnover_rate": (turnover / 100.0) if turnover is not None else None,
                "timestamp": ts,
                "session": None,
            })
        return out

    def _build_index_realtime(self) -> list[dict]:
        if self._index_daily.is_empty():
            return []
        out = []
        for sym in self._index_daily["symbol"].unique().to_list():
            rows = self._index_daily.filter(pl.col("symbol") == sym).sort("date")
            if rows.is_empty():
                continue
            last = rows.tail(1).to_dicts()[0]
            prev = rows.tail(2).head(1).to_dicts()
            prev_close = prev[0]["close"] if prev else None
            change_amount = None
            change_pct = None
            if last["close"] is not None and prev_close:
                change_amount = last["close"] - prev_close
                change_pct = change_amount / prev_close
            ts = int(datetime.combine(last["date"], dt_time(15, 0), tzinfo=CN_TZ).timestamp() * 1000)
            out.append({
                "symbol": sym,
                "name": self._names.get(sym) or sym,
                "last_price": last["close"],
                "prev_close": prev_close,
                "open": last["open"],
                "high": last["high"],
                "low": last["low"],
                "volume": last["volume"],
                "amount": last["amount"],
                "change_pct": change_pct,
                "change_amount": change_amount,
                "amplitude": None,
                "turnover_rate": None,
                "timestamp": ts,
                "session": None,
            })
        return out

    # ---------- provider contract ----------
    def get_instruments(self, asset_type: str = "stock") -> list[dict]:
        self._ensure_loaded()
        return list(self._index_instruments if asset_type == "index" else self._instruments)

    def _select_daily(self, symbols: list[str], asset_type: str) -> pl.DataFrame:
        self._ensure_loaded()
        if asset_type not in ("stock", "index"):
            return pl.DataFrame(schema=_DAILY_SCHEMA)
        frame = self._index_daily if asset_type == "index" else self._stock_daily
        if frame.is_empty():
            return frame
        wanted = [_sym(s) for s in symbols if s]
        return frame.filter(pl.col("symbol").is_in(wanted))

    def get_daily(self, symbols, start_time=None, end_time=None, asset_type="stock", on_chunk_done=None):
        chunks = [
            df for df in self.iter_daily(
                symbols, start_time=start_time, end_time=end_time,
                asset_type=asset_type, on_chunk_done=on_chunk_done,
            ) if not df.is_empty()
        ]
        return pl.concat(chunks, how="vertical_relaxed") if chunks else pl.DataFrame(schema=_DAILY_SCHEMA)

    def iter_daily(self, symbols, start_time=None, end_time=None, asset_type="stock", on_chunk_done=None):
        if not symbols:
            return
        frame = self._select_daily(list(dict.fromkeys(symbols)), asset_type)
        if frame.is_empty():
            return
        start = start_time.date() if isinstance(start_time, datetime) else start_time
        end = end_time.date() if isinstance(end_time, datetime) else end_time
        if start:
            frame = frame.filter(pl.col("date") >= start)
        if end:
            frame = frame.filter(pl.col("date") <= end)
        if frame.is_empty():
            return
        syms = frame["symbol"].unique().to_list()
        total = max(1, len(syms))
        # 一次性返回全池，减少 staging 的“每个日期 × 每个分块”文件数；
        # 143k 行仅约 10MB，内存可控。
        for i in range(0, len(syms), 5000):
            batch = syms[i:i + 5000]
            df = frame.filter(pl.col("symbol").is_in(batch)).sort(["symbol", "date"])
            if not df.is_empty():
                yield df
            if on_chunk_done:
                on_chunk_done(min(i + len(batch), len(syms)), len(syms))

    def get_adj_factors(self, symbols, start_time=None, end_time=None, asset_type="stock", on_chunk_done=None):
        # 源库已经是前复权序列，不能再叠加复权因子。
        return pl.DataFrame(schema=_ADJ_SCHEMA)

    def get_realtime(self) -> list[dict]:
        self._ensure_loaded()
        now = time.time()
        if now - self._realtime_at > 30:
            self._realtime_at = now
        return list(self._realtime)

    def get_realtime_symbols(self, symbols: list[str], *, asset_type="stock") -> list[dict] | None:
        self._ensure_loaded()
        wanted = {_sym(s) for s in (symbols or [])}
        if asset_type == "index":
            return [r for r in self._realtime_indices if r["symbol"] in wanted]
        return [r for r in self._realtime if r["symbol"] in wanted]

    def get_realtime_indices(self, symbols: list[str]) -> list[dict] | None:
        self._ensure_loaded()
        wanted = {_sym(s) for s in (symbols or [])}
        return [r for r in self._realtime_indices if r["symbol"] in wanted]

    def test_dataset(self, dataset: str, symbols: list[str] | None = None) -> dict:
        if dataset == "daily":
            syms = symbols or ["600519.SH", "000001.SZ"]
            df = self.get_daily(syms, None, None)
            return {
                "provider": self.name,
                "dataset": dataset,
                "rows": df.height,
                "columns": df.columns,
                "preview": df.head(5).to_dicts(),
            }
        if dataset == "realtime":
            rows = self.get_realtime()
            return {
                "provider": self.name,
                "dataset": dataset,
                "rows": len(rows),
                "columns": list(rows[0].keys()) if rows else [],
                "preview": rows[:5],
            }
        if dataset == "adj_factor":
            return {
                "provider": self.name,
                "dataset": dataset,
                "rows": 0,
                "columns": list(_ADJ_SCHEMA),
                "preview": [],
                "note": "源数据已前复权，复权因子显式返回空，避免二次复权",
            }
        return {"provider": self.name, "dataset": dataset, "rows": 0, "error": "dataset 未声明"}

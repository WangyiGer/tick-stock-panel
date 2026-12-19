"""Stock Monitor × Tick Stock Panel 融合页后端。

只读两个 SQLite 库的小表，不复制、不改写 stock-monitor 数据。
TSP 自身行情仍由 backend/app/plugins/stock_monitor 提供。
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.extensions import BACKEND_EXTENSION_API_VERSION, BackendExtensionRegistrar

CN_TZ = ZoneInfo("Asia/Shanghai")
EXTENSION_ID = "stock_monitor.fusion"
EXTENSION_API_VERSION = BACKEND_EXTENSION_API_VERSION


def _root() -> Path:
    """与 provider 保持同一解析顺序：环境变量 → 与 TSP 同级的 stock-monitor。"""
    raw = os.getenv("STOCK_MONITOR_DIR", "").strip()
    if raw:
        return Path(raw).expanduser()
    repo = Path(__file__).resolve().parents[3]
    return repo.parent / "stock-monitor"


def _db(name: str) -> Path:
    return _root() / "backend" / "data" / name


def _connect(name: str) -> sqlite3.Connection:
    path = _db(name)
    if not path.exists():
        raise FileNotFoundError(path)
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=8)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA busy_timeout=8000")
    return con


def _sym(raw: str) -> str:
    s = str(raw or "").strip()
    if not s:
        return ""
    if "." in s:
        return s.upper()
    low = s.lower()
    if len(low) > 2 and low[:2] in {"sh", "sz", "bj"}:
        return f"{low[2:]}.{low[:2].upper()}"
    # 与 TSP stock_monitor provider 的裸代码口径保持一致，否则 real_market
    # 的股票名无法匹配 trade_plan / stock_position 里的 600519 这类代码。
    if low.startswith(("6", "9")):
        return f"{low}.SH"
    if low.startswith(("4", "8")):
        return f"{low}.BJ"
    return f"{low}.SZ"


def _raw_code(raw: str) -> str:
    """把 600519.SH 还原成 real_market 的 sh600519 口径。"""
    s = _sym(raw)
    if "." in s:
        code, exchange = s.split(".", 1)
        return f"{exchange.lower()}{code}"
    return s.lower()


def _one(con: sqlite3.Connection, sql: str, default=None):
    try:
        row = con.execute(sql).fetchone()
        return row[0] if row else default
    except Exception:
        return default


def _count(con: sqlite3.Connection, table: str) -> int:
    return int(_one(con, f"select count(*) from {table}", 0) or 0)


def _latest_date(con: sqlite3.Connection, table: str = "market_kline") -> str | None:
    return _one(con, f"select max(trade_date) from {table}")


def _build_real_market() -> dict:
    try:
        con = _connect("real_market.db")
        try:
            latest = _latest_date(con)
            universe = int(_one(con, "select count(*) from market_universe where ifnull(is_index,0)=0", 0) or 0)
            index_count = int(_one(con, "select count(*) from market_universe where ifnull(is_index,0)=1", 0) or 0)
            kline = _count(con, "market_kline")
            valuation = _count(con, "market_valuation")
            announcements = _count(con, "market_announcement")
            news = _count(con, "market_news")
            real_codes = {
                _sym(str(r[0]))
                for r in con.execute("select stock_code from market_universe where ifnull(is_index,0)=0")
                if r[0]
            }
            research_codes: set[str] = set()
            try:
                research = _connect("research_long.db")
                try:
                    research_codes = {
                        _sym(str(r[0]))
                        for r in research.execute("select distinct stock_code from kline")
                        if r[0]
                    }
                finally:
                    research.close()
            except Exception:
                pass
            return {
                "ok": True,
                "universe": universe,
                "combined_universe": len(real_codes | research_codes) or universe,
                "index_count": index_count,
                "kline_rows": kline,
                "valuation_rows": valuation,
                "announcements": announcements,
                "news": news,
                "latest_date": latest,
            }
        finally:
            con.close()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def _build_research() -> dict:
    try:
        con = _connect("research_long.db")
        try:
            return {
                "ok": True,
                "symbols": int(_one(con, "select count(distinct stock_code) from kline", 0) or 0),
                "kline_rows": _count(con, "kline"),
                "index_rows": _count(con, "index_kline"),
                "start": _one(con, "select min(trade_date) from kline"),
                "end": _one(con, "select max(trade_date) from kline"),
            }
        finally:
            con.close()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def _has_table(con: sqlite3.Connection, table: str) -> bool:
    try:
        return con.execute(
            "select 1 from sqlite_master where type='table' and name=?", (table,)
        ).fetchone() is not None
    except Exception:  # noqa: BLE001
        return False


def _row_get(row: sqlite3.Row, key: str, default=None):
    try:
        return row[key]
    except (IndexError, KeyError):
        return default


def _json_obj(raw) -> dict:
    try:
        value = json.loads(raw) if raw else {}
        return value if isinstance(value, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _num_or_none(raw):
    try:
        return float(raw) if raw not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _trim_text(raw, limit: int) -> str:
    text = " ".join(str(raw or "").split())
    return text if len(text) <= limit else text[: max(0, limit - 1)].rstrip() + "…"


def _news_tags(raw, real_names: dict[str, str]) -> list[str]:
    """把 market_news.symbols 里的 sh600519 / 600519.SH 转成可读名称，最多返回前 2 个。"""
    tags: list[str] = []
    for token in str(raw or "").replace(",", " ").split():
        code = _sym(token)
        if not code:
            continue
        label = real_names.get(code) or code
        if label not in tags:
            tags.append(label)
        if len(tags) >= 2:
            break
    return tags


def _build_news_feed(real_names: dict[str, str]) -> dict:
    """读取 real_market.db 里缓存的本地资讯与公告，只展示最新少量条目。"""
    empty = {
        "ok": False,
        "error": None,
        "news": [],
        "announcements": [],
        "news_count": 0,
        "announcement_count": 0,
    }
    try:
        con = _connect("real_market.db")
        try:
            news: list[dict] = []
            announcements: list[dict] = []
            if _has_table(con, "market_news"):
                cols = {row[1] for row in con.execute("pragma table_info('market_news')")}
                order = " order by published_at desc, id desc" if "published_at" in cols else " order by id desc"
                select_cols = [
                    col if col in cols else f"null as {col}"
                    for col in ("id", "title", "summary", "source", "url", "published_at", "symbols")
                ]
                try:
                    rows = con.execute(
                        f"select {', '.join(select_cols)} from market_news{order} limit 8"
                    ).fetchall()
                except Exception:  # noqa: BLE001
                    rows = []
                for row in rows:
                    item = dict(row)
                    news.append({
                        "id": item.get("id"),
                        "title": _trim_text(item.get("title"), 96),
                        "summary": _trim_text(item.get("summary"), 150),
                        "source": str(item.get("source") or "本地快讯").strip(),
                        "url": str(item.get("url") or "").strip(),
                        "published_at": str(item.get("published_at") or "").strip() or None,
                        "tags": _news_tags(item.get("symbols"), real_names),
                    })
            if _has_table(con, "market_announcement"):
                cols = {row[1] for row in con.execute("pragma table_info('market_announcement')")}
                order = " order by published_at desc, id desc" if "published_at" in cols else " order by id desc"
                select_cols = [
                    col if col in cols else f"null as {col}"
                    for col in ("id", "stock_code", "title", "url", "published_at", "source")
                ]
                try:
                    rows = con.execute(
                        f"select {', '.join(select_cols)} from market_announcement{order} limit 8"
                    ).fetchall()
                except Exception:  # noqa: BLE001
                    rows = []
                for row in rows:
                    item = dict(row)
                    symbol = _sym(str(item.get("stock_code") or ""))
                    announcements.append({
                        "id": item.get("id"),
                        "stock_code": symbol or None,
                        "stock_name": real_names.get(symbol) or symbol or None,
                        "title": _trim_text(item.get("title"), 96),
                        "url": str(item.get("url") or "").strip(),
                        "published_at": str(item.get("published_at") or "").strip() or None,
                        "source": str(item.get("source") or "本地公告").strip(),
                    })
            return {
                "ok": bool(news or announcements),
                "error": None,
                "news": news,
                "announcements": announcements,
                "news_count": len(news),
                "announcement_count": len(announcements),
            }
        finally:
            con.close()
    except Exception as exc:  # noqa: BLE001
        return {**empty, "error": str(exc)}


def _build_picks(con: sqlite3.Connection, real_names: dict[str, str]) -> dict:
    """只取每个选股引擎最新一个交易日批次，按标的去重并保留最高质量分。"""
    empty = {
        "ok": False,
        "error": None,
        "latest_date": None,
        "engine_count": 0,
        "batch_count": 0,
        "raw_candidate_count": 0,
        "candidate_count": 0,
        "batches": [],
        "candidates": [],
    }
    if not _has_table(con, "pick_daily_batch") or not _has_table(con, "pick_candidate"):
        return {**empty, "error": "pick_daily_batch / pick_candidate 表不存在"}
    try:
        batch_rows = con.execute(
            "select id, engine, trade_date, env_state, status, candidate_cnt, empty_reason "
            "from pick_daily_batch where ifnull(is_deleted,0)=0 "
            "order by trade_date desc, id desc limit 80"
        ).fetchall()
        latest_batches: dict[str, sqlite3.Row] = {}
        for row in batch_rows:
            engine = (row["engine"] or "").strip()
            if engine and engine not in latest_batches:
                latest_batches[engine] = row
        batches = [{
            "engine": engine,
            "batch_id": row["id"],
            "trade_date": row["trade_date"],
            "env_state": row["env_state"],
            "status": row["status"],
            "candidate_cnt": int(row["candidate_cnt"] or 0),
            "empty_reason": row["empty_reason"],
        } for engine, row in latest_batches.items()]
        latest_date = max((b["trade_date"] or "" for b in batches), default=None)

        has_evidence = _has_table(con, "pick_evidence")
        merged: dict[str, dict] = {}
        raw_count = 0
        for engine, batch in latest_batches.items():
            if has_evidence:
                rows = con.execute(
                    "select c.id, c.stock_code, c.stock_name, c.quality_score, c.advice, c.horizon, "
                    "c.buy_zone, c.stop_loss, c.industry, "
                    "e.signal_score, e.resonance_star, e.confidence, e.rr_ratio, e.bt_win_rate, e.bt_samples "
                    "from pick_candidate c "
                    "left join pick_evidence e on e.candidate_id = c.id and ifnull(e.is_deleted,0)=0 "
                    "where c.batch_id = ? and ifnull(c.is_deleted,0)=0 "
                    "order by c.quality_score desc, c.id desc limit 30",
                    (batch["id"],),
                ).fetchall()
            else:
                rows = con.execute(
                    "select id, stock_code, stock_name, quality_score, advice, horizon, "
                    "buy_zone, stop_loss, industry, "
                    "null as signal_score, null as resonance_star, null as confidence, "
                    "null as rr_ratio, null as bt_win_rate, null as bt_samples "
                    "from pick_candidate where batch_id = ? and ifnull(is_deleted,0)=0 "
                    "order by quality_score desc, id desc limit 30",
                    (batch["id"],),
                ).fetchall()
            for row in rows:
                raw_count += 1
                symbol = _sym(row["stock_code"])
                if not symbol:
                    continue
                name = (row["stock_name"] or "").strip() or real_names.get(symbol) or symbol
                item = {
                    "id": row["id"],
                    "symbol": symbol,
                    "name": name,
                    "engine": engine,
                    "engines": [engine],
                    "trade_date": batch["trade_date"],
                    "env_state": batch["env_state"],
                    "quality_score": _num_or_none(row["quality_score"]),
                    "advice": row["advice"],
                    "horizon": row["horizon"],
                    "buy_zone": row["buy_zone"],
                    "stop_loss": _num_or_none(row["stop_loss"]),
                    "industry": row["industry"],
                    "signal_score": _num_or_none(row["signal_score"]),
                    "resonance_star": int(row["resonance_star"]) if row["resonance_star"] not in (None, "") else None,
                    "confidence": _num_or_none(row["confidence"]),
                    "rr_ratio": _num_or_none(row["rr_ratio"]),
                    "bt_win_rate": _num_or_none(row["bt_win_rate"]),
                    "bt_samples": int(row["bt_samples"]) if row["bt_samples"] not in (None, "") else None,
                }
                prev = merged.get(symbol)
                if prev is None:
                    merged[symbol] = item
                else:
                    engines = sorted(set(prev.get("engines") or [prev["engine"]]) | {engine})
                    if (item["quality_score"] or 0) > (prev["quality_score"] or 0):
                        item["engines"] = engines
                        merged[symbol] = item
                    else:
                        prev["engines"] = engines
        candidates = sorted(
            merged.values(),
            key=lambda item: (-(item.get("quality_score") or 0), item.get("symbol") or ""),
        )[:12]
        return {
            "ok": True,
            "error": None,
            "latest_date": latest_date,
            "engine_count": len(batches),
            "batch_count": len(batches),
            "raw_candidate_count": raw_count,
            "candidate_count": len(merged),
            "batches": batches,
            "candidates": candidates,
        }
    except Exception as exc:  # noqa: BLE001
        return {**empty, "error": str(exc)}


def _build_forecast(con: sqlite3.Connection) -> dict:
    empty = {"ok": False, "available": False, "error": None}
    if not _has_table(con, "market_forecast"):
        return {**empty, "error": "market_forecast 表不存在"}
    try:
        row = con.execute(
            "select * from market_forecast where ifnull(is_deleted,0)=0 "
            "order by base_date desc, id desc limit 1"
        ).fetchone()
        if not row:
            return {**empty, "ok": True, "error": "暂无市场研判记录"}
        analysis = _json_obj(_row_get(row, "analysis_json"))
        evidence = analysis.get("evidence")
        if not isinstance(evidence, list):
            evidence = []
        return {
            "ok": True,
            "available": True,
            "error": None,
            "base_date": _row_get(row, "base_date"),
            "target_date": _row_get(row, "target_date"),
            "benchmark_code": _row_get(row, "benchmark_code"),
            "benchmark_name": _row_get(row, "benchmark_name"),
            "base_close": _num_or_none(_row_get(row, "base_close")),
            "prob_up": _num_or_none(_row_get(row, "prob_up")),
            "prob_flat": _num_or_none(_row_get(row, "prob_flat")),
            "prob_down": _num_or_none(_row_get(row, "prob_down")),
            "expected_return": _num_or_none(_row_get(row, "expected_return")),
            "return_p10": _num_or_none(_row_get(row, "return_p10")),
            "return_p90": _num_or_none(_row_get(row, "return_p90")),
            "confidence": _row_get(row, "confidence"),
            "sample_size": _row_get(row, "sample_size"),
            "model_version": _row_get(row, "model_version"),
            "is_reference_only": bool(_row_get(row, "is_reference_only")),
            "predicted_label": _row_get(row, "predicted_label"),
            "actual_return": _num_or_none(_row_get(row, "actual_return")),
            "actual_label": _row_get(row, "actual_label"),
            "direction_hit": _row_get(row, "direction_hit"),
            "reviewed_at": _row_get(row, "reviewed_at"),
            "generated_at": _row_get(row, "generated_at"),
            "analysis_summary": str(analysis.get("summary") or "").strip(),
            "evidence": [str(item) for item in evidence[:3]],
        }
    except Exception as exc:  # noqa: BLE001
        return {**empty, "error": str(exc)}


def _build_judgment(con: sqlite3.Connection) -> dict:
    empty = {"ok": False, "available": False, "error": None}
    if not _has_table(con, "model_judgment"):
        return {**empty, "error": "model_judgment 表不存在"}
    try:
        row = con.execute(
            "select id, trade_date, provider, pick_target, pick_logic, risk_tips, "
            "is_reference_only, is_simulated, update_time "
            "from model_judgment where ifnull(is_deleted,0)=0 "
            "order by trade_date desc, id desc limit 1"
        ).fetchone()
        if not row:
            return {**empty, "ok": True, "error": "暂无模型研判记录"}
        return {
            "ok": True,
            "available": True,
            "error": None,
            "id": row["id"],
            "trade_date": row["trade_date"],
            "provider": row["provider"],
            "pick_target": (row["pick_target"] or "").strip(),
            "pick_logic": (row["pick_logic"] or "").strip(),
            "risk_tips": (row["risk_tips"] or "").strip(),
            "is_reference_only": bool(row["is_reference_only"]),
            "is_simulated": bool(row["is_simulated"]),
            "update_time": row["update_time"],
        }
    except Exception as exc:  # noqa: BLE001
        return {**empty, "error": str(exc)}


def _build_strategy_health(con: sqlite3.Connection) -> dict:
    empty = {
        "ok": False,
        "error": None,
        "strategy_count": 0,
        "env_rows": 0,
        "normal_count": 0,
        "invalid_count": 0,
        "avg_rolling10_win": None,
        "items": [],
        "skill": {"available": False},
    }
    if not _has_table(con, "strategy_health"):
        return {**empty, "error": "strategy_health 表不存在"}
    try:
        rows = con.execute(
            "select strategy, env_state, rolling10_win, gap_vs_all, status, check_date "
            "from strategy_health where ifnull(is_deleted,0)=0 "
            "order by check_date desc, id desc limit 300"
        ).fetchall()
        latest: dict[tuple[str, str], sqlite3.Row] = {}
        for row in rows:
            strategy = (row["strategy"] or "").strip()
            env_state = (row["env_state"] or "").strip()
            if strategy and env_state:
                latest.setdefault((strategy, env_state), row)
        grouped: dict[str, list[sqlite3.Row]] = {}
        for (strategy, _), row in latest.items():
            grouped.setdefault(strategy, []).append(row)

        items = []
        normal_total = 0
        invalid_total = 0
        win_values: list[float] = []
        for strategy, envs in grouped.items():
            wins = [_num_or_none(row["rolling10_win"]) for row in envs]
            valid_wins = [value for value in wins if value is not None]
            gaps = [_num_or_none(row["gap_vs_all"]) for row in envs]
            valid_gaps = [value for value in gaps if value is not None]
            normal = sum(1 for row in envs if (row["status"] or "").lower() == "normal")
            invalid = sum(1 for row in envs if (row["status"] or "").lower() == "invalid")
            normal_total += normal
            invalid_total += invalid
            win_values.extend(valid_wins)
            items.append({
                "strategy": strategy,
                "env_count": len(envs),
                "avg_win": round(sum(valid_wins) / len(valid_wins), 1) if valid_wins else None,
                "worst_gap": round(min(valid_gaps), 2) if valid_gaps else None,
                "normal_count": normal,
                "invalid_count": invalid,
                "envs": [{
                    "env_state": row["env_state"],
                    "rolling10_win": _num_or_none(row["rolling10_win"]),
                    "gap_vs_all": _num_or_none(row["gap_vs_all"]),
                    "status": row["status"],
                    "check_date": row["check_date"],
                } for row in sorted(envs, key=lambda r: r["env_state"] or "")],
            })
        items.sort(key=lambda item: (-(item["avg_win"] or 0), item["strategy"]))

        skill = {"available": False}
        if _has_table(con, "strategy_skill"):
            skill_rows = con.execute(
                "select state, win_rate_3d, enabled from strategy_skill where ifnull(is_deleted,0)=0"
            ).fetchall()
            state_counts: dict[str, int] = {}
            skill_wins: list[float] = []
            for row in skill_rows:
                state = (row["state"] or "").strip() or "未知"
                state_counts[state] = state_counts.get(state, 0) + 1
                win = _num_or_none(row["win_rate_3d"])
                if win is not None:
                    skill_wins.append(win)
            skill = {
                "available": True,
                "enabled_count": sum(1 for row in skill_rows if row["enabled"]),
                "state_counts": state_counts,
                "avg_win_rate_3d": round(sum(skill_wins) / len(skill_wins), 1) if skill_wins else None,
            }
        return {
            "ok": True,
            "error": None,
            "strategy_count": len(items),
            "env_rows": len(latest),
            "normal_count": normal_total,
            "invalid_count": invalid_total,
            "avg_rolling10_win": round(sum(win_values) / len(win_values), 1) if win_values else None,
            "items": items,
            "skill": skill,
        }
    except Exception as exc:  # noqa: BLE001
        return {**empty, "error": str(exc)}


def _build_stock_monitor() -> dict:
    try:
        con = _connect("stock_monitor.db")
        try:
            cash_row = con.execute(
                "select setting_value,remark from app_setting where setting_key='cash' and ifnull(is_deleted,0)=0 "
                "order by id desc limit 1"
            ).fetchone()
            cash = cash_row["setting_value"] if cash_row else None
            cash_remark = (cash_row["remark"] or "").strip() if cash_row else ""
            demo_mode = "演示" in cash_remark
            equity_row = con.execute(
                "select trade_date,total_equity,daily_pnl_pct,max_drawdown_pct from equity_snapshot "
                "where ifnull(is_deleted,0)=0 order by trade_date desc limit 1"
            ).fetchone()
            total_equity = float(equity_row["total_equity"]) if equity_row and equity_row["total_equity"] else None
            equity_date = equity_row["trade_date"] if equity_row else None
            daily_pnl_pct = float(equity_row["daily_pnl_pct"]) if equity_row and equity_row["daily_pnl_pct"] is not None else None
            max_drawdown_pct = float(equity_row["max_drawdown_pct"]) if equity_row and equity_row["max_drawdown_pct"] is not None else None
            cash_value = float(cash) if cash not in (None, "") else None

            positions = []
            for r in con.execute(
                "select id,stock_code,stock_name,shares,cost_price,stop_loss,take_profit,opened_date "
                "from stock_position where status='open' and ifnull(is_deleted,0)=0 order by id"
            ):
                positions.append({
                    "id": r["id"],
                    "symbol": _sym(r["stock_code"]),
                    "name": r["stock_name"],
                    "shares": r["shares"],
                    "cost_price": r["cost_price"],
                    "stop_loss": r["stop_loss"],
                    "take_profit": r["take_profit"],
                    "opened_date": r["opened_date"],
                    "market_price": None,
                    "market_value": None,
                    "market_date": None,
                    "unrealized_pnl": None,
                    "unrealized_pnl_pct": None,
                })
            plans = []
            real_names = {}
            try:
                real = _connect("real_market.db")
                try:
                    real_names = {
                        _sym(r["stock_code"]): (r["stock_name"] or "").strip()
                        for r in real.execute("select stock_code,stock_name from market_universe")
                    }
                    # 持仓现价按 real_market 最新日线回填；同时兼容 sh600519 与 600519.SH 两种代码口径。
                    for item in positions:
                        if not item["symbol"]:
                            continue
                        codes = sorted({item["symbol"], _raw_code(item["symbol"])})
                        placeholders = ",".join("?" for _ in codes)
                        try:
                            quote = real.execute(
                                f"select trade_date,close from market_kline "
                                f"where stock_code in ({placeholders}) and close is not null "
                                f"order by trade_date desc limit 1",
                                codes,
                            ).fetchone()
                        except Exception:
                            quote = None
                        if quote and quote["close"] is not None:
                            price = float(quote["close"])
                            shares = float(item["shares"] or 0)
                            item["market_price"] = price
                            item["market_date"] = quote["trade_date"]
                            item["market_value"] = price * shares
                            cost = float(item["cost_price"]) if item["cost_price"] is not None else None
                            if cost and cost > 0:
                                item["unrealized_pnl"] = (price - cost) * shares
                                item["unrealized_pnl_pct"] = (price / cost - 1) * 100
                finally:
                    real.close()
            except Exception:
                pass
            for r in con.execute(
                "select id,stock_code,buy_logic,entry_price,stop_loss,take_profit,position_pct,rr_ratio,executable "
                "from trade_plan where ifnull(is_deleted,0)=0 order by id desc"
            ):
                code = _sym(r["stock_code"])
                name = real_names.get(code)
                plans.append({
                    "id": r["id"],
                    "symbol": code,
                    "name": name or code,
                    "buy_logic": r["buy_logic"],
                    "entry_price": r["entry_price"],
                    "stop_loss": r["stop_loss"],
                    "take_profit": r["take_profit"],
                    "position_pct": r["position_pct"],
                    "rr_ratio": r["rr_ratio"],
                    "executable": bool(r["executable"]),
                })

            alerts = []
            for r in con.execute(
                "select id,alert_type,stock_code,level,reason from risk_alert "
                "where ifnull(is_deleted,0)=0 order by id desc limit 6"
            ):
                code = _sym(r["stock_code"]) if r["stock_code"] else None
                alerts.append({
                    "id": r["id"],
                    "alert_type": r["alert_type"],
                    "symbol": code,
                    "name": real_names.get(code) if code else None,
                    "level": r["level"],
                    "reason": r["reason"],
                })
            alert_count = int(_one(
                con,
                "select count(*) from risk_alert where ifnull(is_deleted,0)=0",
                0,
            ) or 0)
            level_rank = {"danger": 3, "warn": 2, "info": 1}
            risk_level = "ok"
            if alerts:
                risk_level = max(alerts, key=lambda item: level_rank.get(item["level"], 0))["level"]
            if max_drawdown_pct is not None and max_drawdown_pct <= -8:
                risk_level = "danger"
            elif max_drawdown_pct is not None and max_drawdown_pct <= -3 and risk_level == "ok":
                risk_level = "warn"

            equity_reset_suspected = bool(
                not demo_mode
                and total_equity is not None
                and cash_value is not None
                and abs(total_equity - cash_value) < 0.01
                and max_drawdown_pct is not None
                and max_drawdown_pct <= -1
            )
            if total_equity is None:
                cash_note = "未找到权益快照，现金口径无法与权益核对。"
            elif cash_value is None:
                cash_note = "未找到 app_setting.cash，权益快照可用但现金口径缺失。"
            elif demo_mode:
                cash_note = (
                    f"当前 stock_monitor.db 为演示账户（现金备注：{cash_remark or '演示账户'}）；"
                    "权益、持仓和预警仅用于联调，不是真实账户。"
                )
            elif equity_reset_suspected:
                cash_note = (
                    f"源库现金与权益快照均为 {cash_value:,.2f}，但历史最大回撤为 {max_drawdown_pct:.2f}%；"
                    "权益快照疑似被重置为初始现金，需回补原始权益后再作为真实权益使用。"
                )
            elif abs(total_equity - cash_value) < 0.01:
                cash_note = f"源库现金与权益快照一致，均为 {cash_value:,.2f}。"
            else:
                cash_note = (
                    f"源库 cash 为 {cash_value:,.2f}，权益快照为 {total_equity:,.2f}，"
                    f"差额 {total_equity - cash_value:,.2f} 未回补，按待校准展示。"
                )

            if demo_mode:
                positions_note = f"当前为演示账户，open 持仓 {len(positions)} 笔，不是真实持仓。"
            else:
                positions_note = f"当前 open 持仓数为 {len(positions)}，权益快照为最近一次收盘权益。"

            picks = _build_picks(con, real_names)
            forecast = _build_forecast(con)
            judgment = _build_judgment(con)
            strategy_health = _build_strategy_health(con)
            news_feed = _build_news_feed(real_names)

            return {
                "ok": True,
                "demo_mode": demo_mode,
                "cash_remark": cash_remark,
                "cash": cash_value,
                "cash_note": cash_note,
                "total_equity": total_equity,
                "equity_date": equity_date,
                "daily_pnl_pct": daily_pnl_pct,
                "max_drawdown_pct": max_drawdown_pct,
                "equity_reset_suspected": equity_reset_suspected,
                "risk_level": risk_level,
                "risk_alert_count": alert_count,
                "risk_alerts": alerts,
                "open_positions": positions,
                "open_position_count": len(positions),
                "positions_note": positions_note,
                "trade_plans": plans,
                "trade_plan_count": len(plans),
                "picks": picks,
                "forecast": forecast,
                "judgment": judgment,
                "strategy_health": strategy_health,
                "news_feed": news_feed,
            }
        finally:
            con.close()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def _data_dir() -> Path:
    return Path(__file__).resolve().parents[3] / "data"


def _strategy_count() -> int:
    total = 0
    for sub in ("custom", "ai", "composite"):
        folder = _data_dir() / "strategies" / sub
        if folder.is_dir():
            total += len(list(folder.glob("*.py")))
    return total


STATE_LABELS = {
    "strong": "强势",
    "lean_strong": "偏强",
    "range": "震荡",
    "lean_weak": "偏弱",
    "weak": "弱势",
}


def _regime_filter_label(config: dict) -> str | None:
    rf = config.get("regime_filter") or {}
    states = tuple(rf.get("states") or [])
    if not states:
        min_score = rf.get("min_score")
        return f"环境评分≥{min_score}" if min_score is not None else None
    if set(states) == {"strong"}:
        return "仅强势"
    if set(states) == {"strong", "lean_strong"}:
        return "强势+偏强"
    return "环境:" + "/".join(STATE_LABELS.get(s, s) for s in states)


def _run_summary(payload: dict, path: Path) -> dict:
    config = payload.get("config") or {}
    stats = payload.get("stats") or payload.get("result_summary") or {}
    initial_capital = config.get("initial_capital")
    if stats.get("initial_capital") is None and initial_capital is not None:
        stats = dict(stats)
        stats["initial_capital"] = initial_capital
    if (
        stats.get("final_equity") is None
        and initial_capital is not None
        and stats.get("total_return") is not None
    ):
        stats = dict(stats)
        stats["final_equity"] = round(
            float(initial_capital) * (1 + float(stats["total_return"])), 2
        )
    strategy = payload.get("strategy") or {}
    meta = strategy.get("meta") or {}
    symbols = (
        ((payload.get("data") or {}).get("datasets") or {})
        .get("daily_matrix", {})
        .get("symbols")
    )
    if symbols is None:
        symbols = len(config.get("symbols") or [])
    regime_states = tuple((config.get("regime_filter") or {}).get("states") or [])
    regime_label = _regime_filter_label(config)
    base_name = meta.get("name") or config.get("strategy_id") or path.stem
    return {
        "run_id": payload.get("run_id") or path.stem,
        "strategy_id": config.get("strategy_id"),
        "strategy_name": base_name,
        "display_name": f"{base_name} · {regime_label}" if regime_label else base_name,
        "regime_label": regime_label,
        "regime_states": list(regime_states),
        "start": config.get("start"),
        "end": config.get("end"),
        "created_at": payload.get("created_at"),
        "full_period": bool(
            str(config.get("start") or "") <= "2021-01-07"
            and str(config.get("end") or "") >= "2026-12-01"
            and (symbols or 0) >= 95
        ),
        "stats": {
            "total_return": stats.get("total_return"),
            "annual_return": stats.get("annual_return"),
            "max_drawdown": stats.get("max_drawdown"),
            "sharpe": stats.get("sharpe"),
            "win_rate": stats.get("win_rate"),
            "profit_factor": stats.get("profit_factor"),
            "n_trades": stats.get("n_trades"),
            "final_equity": stats.get("final_equity"),
            "initial_capital": stats.get("initial_capital"),
        },
        "data": {"symbols": symbols, "rows": (
            ((payload.get("data") or {}).get("datasets") or {})
            .get("daily_matrix", {})
            .get("rows")
        )},
    }


def _load_walkforward(path) -> dict | None:
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        details = []
        for fold in payload.get("folds_detail") or []:
            test = fold.get("test") or {}
            train = fold.get("train") or {}
            details.append({
                "fold": fold.get("fold"),
                "test_start": test.get("start"),
                "test_end": test.get("end"),
                "selected_vol_max": train.get("selected_vol_max"),
                "return": test.get("return"),
                "max_drawdown": test.get("max_drawdown"),
                "sharpe": test.get("sharpe"),
                "n_trades": test.get("n_trades"),
                "win_rate": test.get("win_rate"),
                "benchmark": test.get("benchmark"),
            })
        return {
            "folds": payload.get("folds"),
            "valid": payload.get("valid_tests"),
            "positive": payload.get("positive"),
            "beat_pool": payload.get("beat_pool"),
            "compounded_return": payload.get("compounded_return"),
            "benchmark_compounded": payload.get("benchmark_compounded"),
            "selected_values": payload.get("selected_values"),
            "details": details,
            "verdict": (
                "no_stable_edge"
                if (payload.get("positive") or 0) <= (payload.get("valid_tests") or 0) / 2
                and (payload.get("compounded_return") or 0) < (payload.get("benchmark_compounded") or 0)
                else "mixed"
            ),
        }
    except Exception:
        return None


def _build_expanded() -> dict | None:
    """Extended research-pool results, kept separate from the original 100-symbol baseline."""
    path = _data_dir() / "backtest_analysis" / "lowvol_300_full.json"
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        bench = (payload.get("benchmark") or {}).get("all") or {}
        stats = payload.get("stats") or {}
        return {
            "ok": bool(payload.get("run_id")),
            "symbols": payload.get("symbols"),
            "run_id": payload.get("run_id"),
            "start": "2021-01-04",
            "end": "2026-12-04",
            "stats": stats,
            "benchmark": bench,
            "walkforward": _load_walkforward(
                _data_dir() / "backtest_analysis" / "lowvol_walkforward_300.json"
            ),
        }
    except Exception:
        return None


def _build_pit() -> dict | None:
    """Point-in-time HS300 pool results (2021 members, delisted names retained)."""
    path = _data_dir() / "backtest_analysis" / "lowvol_pit_hs300.json"
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        splits = {str(row.get("name")): row for row in (payload.get("splits") or [])}
        full = splits.get("full")
        if not full:
            return None
        return {
            "ok": True,
            "pool": payload.get("pool"),
            "symbols": payload.get("symbols"),
            "run_id": full.get("run_id"),
            "stats": full.get("stats") or {},
            "benchmark": full.get("benchmark") or {},
            "splits": [
                {
                    "name": row.get("name"),
                    "start": row.get("start"),
                    "end": row.get("end"),
                    "run_id": row.get("run_id"),
                    "stats": row.get("stats") or {},
                    "benchmark": row.get("benchmark") or {},
                }
                for row in (payload.get("splits") or [])
            ],
            "walkforward": _load_walkforward(
                _data_dir() / "backtest_analysis" / "lowvol_walkforward_pit_hs300.json"
            ),
            "note": payload.get("note"),
        }
    except Exception:
        return None


def _build_pit_dynamic() -> dict | None:
    """HS300 2021/2023/2026 membership snapshots, point-in-time union pool."""
    path = _data_dir() / "backtest_analysis" / "lowvol_pit_dynamic_hs300.json"
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        splits = [row for row in (payload.get("splits") or []) if row.get("name")]
        full = next((row for row in splits if row.get("name") == "full"), None)
        if not full:
            return None
        return {
            "ok": True,
            "pool": payload.get("pool"),
            "symbols": payload.get("universe_symbols") or payload.get("symbols"),
            "run_id": full.get("run_id"),
            "stats": full.get("stats") or {},
            "benchmark": full.get("benchmark") or {},
            "splits": splits,
            "excluded_splits": payload.get("excluded_splits") or [],
            "notes": payload.get("notes") or [],
            "walkforward": None,
            "note": "按最近一次成分快照生效；已调出/退市后不再新开仓，已有持仓可按 MA20 退出。",
        }
    except Exception:
        return None


def _build_backtest() -> dict:
    runs_dir = _data_dir() / "backtest_runs"
    files = (
        sorted(
            [p for p in runs_dir.glob("*.json") if p.name != "research_benchmark.json"],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if runs_dir.is_dir()
        else []
    )
    strategy_count = _strategy_count()
    benchmark = None
    benchmark_path = runs_dir / "research_benchmark.json"
    if benchmark_path.exists():
        try:
            benchmark = json.loads(benchmark_path.read_text(encoding="utf-8"))
        except Exception:
            benchmark = None
    rolling = None
    rolling_path = _data_dir() / "backtest_analysis" / "lowvol_rolling.json"
    if rolling_path.exists():
        try:
            payload = json.loads(rolling_path.read_text(encoding="utf-8"))
            rolling = {
                key: payload.get(key)
                for key in ("windows", "valid", "positive", "beat_pool", "median_return", "mean_return")
            }
        except Exception:
            rolling = None
    walkforward = _load_walkforward(
        _data_dir() / "backtest_analysis" / "lowvol_walkforward.json"
    )
    expanded = _build_expanded()
    pit = _build_pit()
    pit_dynamic = _build_pit_dynamic()
    if not files:
        return {
            "ok": True,
            "strategy_count": strategy_count,
            "run_count": 0,
            "full_run_count": 0,
            "latest": None,
            "featured": None,
            "comparison": [],
            "benchmark": benchmark,
            "rolling": rolling,
            "walkforward": walkforward,
            "expanded": expanded,
            "pit": pit,
            "pit_dynamic": pit_dynamic,
        }
    try:
        runs = []
        for path in files:
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                runs.append(_run_summary(payload, path))
            except Exception:
                continue
        full_runs = sorted(
            [r for r in runs if r.get("full_period")],
            key=lambda r: str(r.get("created_at") or ""),
            reverse=True,
        )
        # 原始 100 只研究池基线；扩展池单列，避免同策略被 296 只结果覆盖后
        # 与 100 只 walk-forward 混在一张卡里。
        baseline_runs = [
            r for r in full_runs
            if ((r.get("data") or {}).get("symbols") or 0) <= 120
        ]
        # 同一策略 + 同一环境过滤只保留最近一次，避免重复行。
        picked: dict[tuple, dict] = {}
        for row in baseline_runs:
            key = (row.get("strategy_id"), tuple(row.get("regime_states") or ()))
            if key not in picked:
                picked[key] = row
        comparison = sorted(
            picked.values(),
            key=lambda r: (r["stats"].get("total_return") is not None, r["stats"].get("total_return") or -9e9),
            reverse=True,
        )
        # 页面主体固定展示 296 只当前上市研究池；只认该池的主策略，
        # 避免测试用的点池策略 run（同为 296 只）把主体数字顶掉。
        display_runs = [
            r for r in full_runs
            if ((r.get("data") or {}).get("symbols") or 0) == 296
            and r.get("strategy_id") in {"low_vol_leader", "custom_low_vol_leader"}
        ]
        latest = display_runs[0] if display_runs else (full_runs[0] if full_runs else (runs[0] if runs else None))
        featured = comparison[0] if comparison else latest
        return {
            "ok": True,
            "strategy_count": strategy_count,
            "run_count": len(runs),
            "full_run_count": len(full_runs),
            "latest": latest,
            "featured": featured,
            "comparison": comparison,
            "benchmark": benchmark,
            "rolling": rolling,
            "walkforward": walkforward,
            "expanded": expanded,
            "pit": pit,
            "pit_dynamic": pit_dynamic,
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "strategy_count": strategy_count,
            "run_count": len(files),
            "full_run_count": 0,
            "error": str(exc),
            "latest": None,
            "featured": None,
            "comparison": [],
            "benchmark": benchmark,
            "rolling": rolling,
            "walkforward": walkforward,
            "expanded": expanded,
            "pit": pit,
            "pit_dynamic": pit_dynamic,
        }


def _build_regime() -> dict:
    try:
        from app.services import regime_builder

        df = regime_builder.load_regime_history(_data_dir())
        if df is None or df.is_empty():
            return {"ok": False, "error": "regime_history 为空"}
        df = df.sort("date")
        latest = df.tail(1).to_dicts()[0]
        total = df.height
        counts = df.group_by("state").len().sort("len", descending=True).to_dicts()
        distribution = [
            {
                "state": row["state"],
                "label": STATE_LABELS.get(str(row["state"]), str(row["state"])),
                "count": int(row["len"]),
                "pct": round(int(row["len"]) / total * 100, 1) if total else 0,
            }
            for row in counts
        ]
        strong_days = sum(item["count"] for item in distribution if item["state"] in {"strong", "lean_strong"})
        return {
            "ok": True,
            "days": total,
            "start": str(df.head(1).to_dicts()[0].get("date"))[:10],
            "end": str(latest.get("date"))[:10],
            "latest": {
                "date": str(latest.get("date"))[:10],
                "state": latest.get("state"),
                "label": STATE_LABELS.get(str(latest.get("state")), str(latest.get("state"))),
                "score": latest.get("score"),
                "phase": latest.get("phase"),
            },
            "distribution": distribution,
            "strong_pct": round(strong_days / total * 100, 1) if total else 0,
            "strong_only_allowed": str(latest.get("state")) == "strong",
            "strong_or_lean_allowed": str(latest.get("state")) in {"strong", "lean_strong"},
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def _overview() -> dict:
    real_market = _build_real_market()
    research = _build_research()
    stock_monitor = _build_stock_monitor()
    backtest = _build_backtest()
    regime = _build_regime()
    notes = [
        "价格为前复权；TSP 复权因子显式为空，避免二次复权。",
        "realtime 是最近交易日收盘快照，不是盘中 tick。",
    ]
    if stock_monitor.get("ok"):
        demo_mode = bool(stock_monitor.get("demo_mode"))
        equity = stock_monitor.get("total_equity")
        cash = stock_monitor.get("cash")
        if demo_mode:
            notes.append(
                "工作台台账当前为演示账户；权益、持仓、交易计划和预警仅用于联调，"
                "不是真实账户，历史备份中的 149.65 万和 5 笔持仓也是演示数据。"
            )
        if equity is not None:
            label = "演示权益快照" if demo_mode else "权益快照"
            notes.append(
                f"工作台台账 {label} {equity:,.2f}"
                f"（{stock_monitor.get('equity_date') or '日期未知'}），"
                f"现金 {cash:,.2f}。" if cash is not None else
                f"工作台台账 {label} {equity:,.2f}"
                f"（{stock_monitor.get('equity_date') or '日期未知'}）。"
            )
        drawdown = stock_monitor.get("max_drawdown_pct")
        if drawdown is not None:
            notes.append(f"工作台台账历史最大回撤 {drawdown:.2f}%。")
        if stock_monitor.get("equity_reset_suspected"):
            notes.append(
                "权益快照与现金相同且历史最大回撤非零，疑似被重置；"
                "当前按源库原值展示，未伪造回补。"
            )
        picks = stock_monitor.get("picks") or {}
        if picks.get("ok") and picks.get("candidate_count"):
            top = (picks.get("candidates") or [{}])[0]
            top_score = top.get("quality_score")
            top_label = f"{top.get('name') or ''} {top.get('symbol') or ''}".strip()
            notes.append(
                f"工作台最新选股批次 {picks.get('latest_date') or '日期未知'}"
                f"（{picks.get('engine_count')} 个引擎）：去重后 {picks.get('candidate_count')} 只候选，"
                f"最高质量分 {top_score:.2f}（{top_label}）。候选来自本地选股引擎，"
                "尚未经过 TSP 样本外验证，只作研究参考。"
                if top_score is not None else
                f"工作台最新选股批次 {picks.get('latest_date') or '日期未知'}："
                f"去重后 {picks.get('candidate_count')} 只候选，质量分缺失；只作研究参考。"
            )
        forecast = stock_monitor.get("forecast") or {}
        if forecast.get("ok") and forecast.get("available"):
            forecast_note = (
                f"工作台次日研判（{forecast.get('benchmark_name') or '基准'} "
                f"{forecast.get('base_date')} → {forecast.get('target_date')}）："
                f"上涨/平盘/下跌概率 {forecast.get('prob_up')}% / {forecast.get('prob_flat')}% / "
                f"{forecast.get('prob_down')}%，预期收益 {forecast.get('expected_return')}%，"
                f"置信度 {forecast.get('confidence') or '未知'}。"
            )
            if forecast.get("direction_hit") is not None:
                hit_text = "命中" if int(forecast.get("direction_hit") or 0) else "未命中"
                forecast_note += f"目标日已复盘（{hit_text}），"
            else:
                forecast_note += "目标日尚未复盘，"
            forecast_note += "模型输出只作参考，不构成涨跌预测。"
            notes.append(forecast_note)
        judgment = stock_monitor.get("judgment") or {}
        if judgment.get("ok") and judgment.get("available"):
            mode = "离线模拟输出" if judgment.get("is_simulated") else "模型输出"
            notes.append(
                f"工作台模型研判（{judgment.get('provider') or '未知来源'} "
                f"{judgment.get('trade_date') or '日期未知'}）为{mode}，只用于本地复盘。"
            )
        strategy_health = stock_monitor.get("strategy_health") or {}
        if strategy_health.get("ok") and strategy_health.get("strategy_count"):
            notes.append(
                f"工作台策略健康度：{strategy_health.get('strategy_count')} 个策略、"
                f"{strategy_health.get('env_rows')} 条环境状态，正常 {strategy_health.get('normal_count')} 条、"
                f"失效 {strategy_health.get('invalid_count')} 条，滚动 10 日胜率均值 "
                f"{strategy_health.get('avg_rolling10_win')}%。"
            )
        news_feed = stock_monitor.get("news_feed") or {}
        if news_feed.get("ok"):
            notes.append(
                f"本地资讯与公告：展示缓存中最新 {news_feed.get('news_count')} 条快讯与 "
                f"{news_feed.get('announcement_count')} 条公告（共 {real_market.get('news', 0)} / "
                f"{real_market.get('announcements', 0)} 条），仅作信息参考，不构成投资建议。"
            )
    if regime.get("ok"):
        latest_regime = regime.get("latest") or {}
        notes.append(
            f"市场环境 {regime.get('start')} ~ {regime.get('end')} 共 {regime.get('days')} 天，"
            f"最新 {latest_regime.get('date')} 为{latest_regime.get('label')}"
            f"（评分 {latest_regime.get('score')}）；强势/偏强天数占比 {regime.get('strong_pct')}%。"
        )
    if backtest.get("featured"):
        bt = backtest["featured"]
        stats = bt.get("stats") or {}
        notes.append(
            f"代表回测 {bt.get('display_name')}（{bt.get('start')} ~ {bt.get('end')}）："
            f"总收益 {stats.get('total_return')}，最大回撤 {stats.get('max_drawdown')}，"
            f"{stats.get('n_trades')} 笔交易；这是本地历史数据回测结果，不是收益承诺。"
        )
    if len(backtest.get("comparison") or []) > 1:
        notes.append(
            f"全周期策略对比共 {len(backtest.get('comparison') or [])} 组，按总收益排序，"
            f"包含不同环境过滤；研究池 {research.get('symbols')} 只，存在选择偏差。"
        )
    rolling = backtest.get("rolling") or {}
    if rolling.get("windows"):
        notes.append(
            f"代表策略滚动半年验证：{rolling.get('positive')}/{rolling.get('valid')} 期正收益，"
            f"{rolling.get('beat_pool')}/{rolling.get('valid')} 期跑赢研究池等权，"
            f"半年收益中位数 {rolling.get('median_return')}；收益集中于少数窗口。"
        )
    walkforward = backtest.get("walkforward") or {}
    if walkforward.get("valid"):
        wf_return = walkforward.get("compounded_return")
        wf_bench = walkforward.get("benchmark_compounded")
        if wf_return is not None and wf_bench is not None:
            notes.append(
                f"参数重训 walk-forward：{walkforward.get('positive')}/{walkforward.get('valid')} 折正收益，"
                f"{walkforward.get('beat_pool')}/{walkforward.get('valid')} 折跑赢研究池等权；"
                f"测试段复利 {wf_return * 100:.2f}%，同期等权基准 {wf_bench * 100:.2f}%。"
                "全周期 +33.59% 是固定参数回测，不能当作可复现预期。"
            )
    expanded = backtest.get("expanded") or {}
    if expanded.get("ok"):
        ex_stats = expanded.get("stats") or {}
        ex_bench = expanded.get("benchmark") or {}
        ex_wf = expanded.get("walkforward") or {}
        note = (
            f"研究池扩展到 {expanded.get('symbols')} 只：全周期 {((ex_stats.get('total_return') or 0) * 100):.2f}%，"
            f"同期等权 {((ex_bench.get('avg_return') or 0) * 100):.2f}%，最大回撤 "
            f"{((ex_stats.get('max_drawdown') or 0) * 100):.2f}%。"
        )
        if ex_wf.get("valid"):
            note += (
                f"参数重训 walk-forward {ex_wf.get('positive')}/{ex_wf.get('valid')} 折正收益，"
                f"{ex_wf.get('beat_pool')}/{ex_wf.get('valid')} 折跑赢等权，测试段复利 "
                f"{((ex_wf.get('compounded_return') or 0) * 100):.2f}%，同期等权 "
                f"{((ex_wf.get('benchmark_compounded') or 0) * 100):.2f}%；仍无稳定样本外优势。"
            )
        notes.append(note)
        notes.append(
            "研究池为当前上市、按近月成交额筛选的候选，不含退市股，也不是每个历史时点的可交易池；"
            "固定参数与等权收益都可能被生存者偏差抬高。"
        )
    pit = backtest.get("pit") or {}
    if pit.get("ok"):
        pit_stats = pit.get("stats") or {}
        pit_bench = pit.get("benchmark") or {}
        pit_note = (
            f"点池复核（2021-01-04 沪深300，{pit.get('symbols')} 只，含区间内退市标的）："
            f"全周期 {((pit_stats.get('total_return') or 0) * 100):.2f}%，"
            f"同期等权 {((pit_bench.get('avg_return') or 0) * 100):.2f}%，"
            f"最大回撤 {((pit_stats.get('max_drawdown') or 0) * 100):.2f}%。"
        )
        split_map = {str(s.get("name")): s for s in (pit.get("splits") or [])}
        for key, label in (("2021_2023", "2021-2023"), ("2024_2026", "2024-2026")):
            row = split_map.get(key) or {}
            if row:
                row_stats = row.get("stats") or {}
                row_bench = row.get("benchmark") or {}
                pit_note += (
                    f"{label} {((row_stats.get('total_return') or 0) * 100):.2f}%"
                    f"（等权 {((row_bench.get('avg_return') or 0) * 100):.2f}%）；"
                )
        pit_wf = pit.get("walkforward") or {}
        if pit_wf.get("valid"):
            pit_note += (
                f"参数重训 walk-forward {pit_wf.get('positive')}/{pit_wf.get('valid')} 折正收益，"
                f"{pit_wf.get('beat_pool')}/{pit_wf.get('valid')} 折跑赢等权，测试段复利 "
                f"{((pit_wf.get('compounded_return') or 0) * 100):.2f}%，同期等权 "
                f"{((pit_wf.get('benchmark_compounded') or 0) * 100):.2f}%；"
            )
        pit_note += "点池消除了当前上市筛选的生存者偏差，但仍存在指数成分选择偏差。"
        notes.append(pit_note)
    pit_dynamic = backtest.get("pit_dynamic") or {}
    if pit_dynamic.get("ok"):
        dyn_stats = pit_dynamic.get("stats") or {}
        dyn_bench = pit_dynamic.get("benchmark") or {}
        dyn_note = (
            f"动态成员复核（沪深300 2021/2023/2026 三期并集，{pit_dynamic.get('symbols')} 只）："
            f"全周期 {((dyn_stats.get('total_return') or 0) * 100):.2f}%，"
            f"同期生效成员等权买入持有 {((dyn_bench.get('avg_return') or 0) * 100):.2f}%，"
            f"最大回撤 {((dyn_stats.get('max_drawdown') or 0) * 100):.2f}%。"
        )
        dyn_splits = {str(s.get("name")): s for s in (pit_dynamic.get("splits") or [])}
        dyn_2024 = dyn_splits.get("2024_2026") or {}
        if dyn_2024:
            row_stats = dyn_2024.get("stats") or {}
            row_bench = dyn_2024.get("benchmark") or {}
            dyn_note += (
                f"2024-2026 {((row_stats.get('total_return') or 0) * 100):.2f}%"
                f"（等权 {((row_bench.get('avg_return') or 0) * 100):.2f}%）。"
            )
        excluded = {str(s.get("name")) for s in (pit_dynamic.get("excluded_splits") or [])}
        if "2021_2023" in excluded:
            dyn_note += "2021-2023 分半因历史行情逐日覆盖不足（矩阵仅 46 只）未纳入。"
        dyn_note += "动态成员仍跑不赢 2024-2026 生效成员等权，未形成稳定超额。"
        notes.append(dyn_note)
    return {
        "generated_at": datetime.now(CN_TZ).isoformat(timespec="seconds"),
        "source": "TSP 本地统一数据库",
        "real_market": real_market,
        "research": research,
        "stock_monitor": stock_monitor,
        "regime": regime,
        "backtest": backtest,
        "notes": notes,
    }


def _research_symbols() -> list[str]:
    try:
        con = _connect("research_long.db")
        try:
            return [_sym(row[0]) for row in con.execute("select distinct stock_code from kline order by stock_code")]
        finally:
            con.close()
    except Exception:
        return []


class BackfillRequest(BaseModel):
    start: str = "2021-01-04"
    symbols: list[str] | None = None


def setup(registrar: BackendExtensionRegistrar) -> None:
    router = APIRouter(prefix="/api/custom/stock-monitor", tags=["custom-stock-monitor"])

    @router.get("/overview")
    def overview() -> dict:
        return _overview()

    @router.post("/backfill")
    async def backfill(req: BackfillRequest, request: Request) -> dict:
        """把 research_long 的长历史补进 TSP 日线管道（异步 job）。"""
        from datetime import date as _date

        try:
            start = _date.fromisoformat(req.start)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="start 必须是 YYYY-MM-DD") from exc
        today = datetime.now(CN_TZ).date()
        if start < _date(2010, 1, 1) or start > today:
            raise HTTPException(status_code=400, detail="start 超出允许范围")
        symbols = req.symbols or _research_symbols()
        if not symbols:
            raise HTTPException(status_code=400, detail="research_long.db 没有可用标的")
        if len(symbols) > 300:
            raise HTTPException(status_code=400, detail="单次最多补 300 只，避免全市场重拉")

        from app.api.pipeline import _submit_job
        from app.jobs import daily_pipeline

        repo = request.app.state.repo
        capset = request.app.state.capabilities
        quote_service = getattr(request.app.state, "quote_service", None)

        def make_run(progress):
            return lambda: daily_pipeline.run_now(
                repo,
                capset,
                on_progress=progress,
                override_start_date=start,
                override_symbols=symbols,
            )

        return await _submit_job(repo, quote_service, make_run)

    registrar.include_router(router)

    # 首屏冷启动预热：第一次读 712MB stock_monitor.db 可能被 WAL/缓存拖到十几秒，
    # 放到后台线程，避免用户打开 /fusion 时一直停在“正在读取融合数据…”。
    threading.Thread(target=_overview, name="fusion-warmup", daemon=True).start()

"""Stock Monitor × TSP 融合数据层测试。"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.custom import stock_monitor_fusion as fusion


def _create_db(path: Path, schema: str) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.executescript(schema)
    return con


def _seed(tmp_path: Path) -> None:
    data = tmp_path / "backend" / "data"
    data.mkdir(parents=True)
    con = _create_db(
        data / "research_long.db",
        """
        create table kline (stock_code text, trade_date text);
        create table index_kline (trade_date text);
        insert into kline values
          ('000001', '2026-12-03'),
          ('000001', '2026-12-04'),
          ('600519', '2026-12-04');
        insert into index_kline values ('2026-12-04'), ('2026-12-04');
        """,
    )
    con.close()

    con = _create_db(
        data / "real_market.db",
        """
        create table market_universe (stock_code text, stock_name text, is_index integer);
        create table market_kline (stock_code text, trade_date text, close real);
        create table market_valuation (stock_code text, trade_date text);
        create table market_announcement (stock_code text, announce_date text);
        create table market_news (title text);
        insert into market_universe values
          ('000001.SZ', '平安银行', 0),
          ('000002.SZ', '万科A', 0),
          ('000001.SH', '上证指数', 1);
        insert into market_kline values
          ('000001.SZ', '2026-12-03', 10.4),
          ('000001.SZ', '2026-12-04', 10.8),
          ('000002.SZ', '2026-12-04', 8.2);
        insert into market_valuation values ('000001.SZ', '2026-12-04');
        insert into market_announcement values ('000001.SZ', '2026-12-04');
        insert into market_news values ('测试新闻');
        """,
    )
    con.close()

    con = _create_db(
        data / "stock_monitor.db",
        """
        create table app_setting (
          id integer primary key, setting_key text, setting_value text,
          remark text, is_deleted integer default 0
        );
        create table equity_snapshot (
          id integer primary key, trade_date text, total_equity real,
          daily_pnl_pct real, max_drawdown_pct real, is_deleted integer default 0
        );
        create table stock_position (
          id integer primary key, stock_code text, stock_name text, shares real,
          cost_price real, stop_loss real, take_profit real, opened_date text,
          status text, is_deleted integer default 0
        );
        create table trade_plan (
          id integer primary key, stock_code text, buy_logic text, entry_price real,
          stop_loss real, take_profit real, position_pct real, rr_ratio real,
          executable integer, is_deleted integer default 0
        );
        create table risk_alert (
          id integer primary key, alert_type text, stock_code text, level text,
          reason text, is_deleted integer default 0
        );

        insert into app_setting values (1, 'cash', '600000', '演示账户现金', 0);
        insert into equity_snapshot values
          (1, '2026-12-03', 590000, 0.5, -58.0, 0),
          (2, '2026-12-04', 600000, 1.25, -59.91, 0);
        insert into stock_position values
          (1, '000001', '平安银行', 1000, 10.5, 9.8, 12.0, '2026-12-01', 'open', 0);
        insert into trade_plan values
          (1, '600519', '回踩均线', 1500, 1450, 1600, 10, 2.5, 1, 0);
        insert into risk_alert values
          (1, 'drawdown', '000001', 'warn', '回撤接近阈值', 0),
          (2, 'position', null, 'danger', '持仓集中度过高', 0);
        """,
    )
    con.close()


@pytest.fixture
def source_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    _seed(tmp_path)
    monkeypatch.setenv("STOCK_MONITOR_DIR", str(tmp_path))
    return tmp_path


def test_sym_normalizes_common_forms():
    assert fusion._sym("sh600519") == "600519.SH"
    assert fusion._sym("000001.SZ") == "000001.SZ"
    assert fusion._sym("600519") == "600519.SH"
    assert fusion._sym("000001") == "000001.SZ"
    assert fusion._sym("830799") == "830799.BJ"
    assert fusion._sym("") == ""
    assert fusion._raw_code("600519.SH") == "sh600519"
    assert fusion._raw_code("000001") == "sz000001"


def test_real_market_and_research_summaries(source_dir: Path):
    real = fusion._build_real_market()

    assert real["ok"] is True
    assert real["universe"] == 2
    assert real["index_count"] == 1
    assert real["combined_universe"] == 3
    assert real["kline_rows"] == 3
    assert real["valuation_rows"] == 1
    assert real["announcements"] == 1
    assert real["news"] == 1
    assert real["latest_date"] == "2026-12-04"

    research = fusion._build_research()
    assert research == {
        "ok": True,
        "symbols": 2,
        "kline_rows": 3,
        "index_rows": 2,
        "start": "2026-12-03",
        "end": "2026-12-04",
    }


def test_stock_monitor_marks_demo_account_and_escalates_risk(source_dir: Path):
    monitor = fusion._build_stock_monitor()

    assert monitor["ok"] is True
    assert monitor["demo_mode"] is True
    assert monitor["cash"] == 600000
    assert monitor["total_equity"] == 600000
    assert monitor["equity_reset_suspected"] is False
    assert monitor["risk_level"] == "danger"
    assert monitor["risk_alert_count"] == 2
    assert monitor["open_position_count"] == 1
    position = monitor["open_positions"][0]
    assert position["market_price"] == 10.8
    assert position["market_value"] == 10800
    assert position["market_date"] == "2026-12-04"
    assert position["unrealized_pnl"] == pytest.approx(300)
    assert round(position["unrealized_pnl_pct"], 2) == 2.86
    assert monitor["trade_plan_count"] == 1
    assert monitor["trade_plans"][0]["name"] == "600519.SH"
    assert "演示账户" in monitor["cash_note"]
    assert "不是真实持仓" in monitor["positions_note"]


def test_missing_databases_fail_soft_with_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("STOCK_MONITOR_DIR", str(tmp_path))

    real = fusion._build_real_market()
    research = fusion._build_research()
    monitor = fusion._build_stock_monitor()

    assert real["ok"] is False
    assert "real_market.db" in real["error"]
    assert research["ok"] is False
    assert "research_long.db" in research["error"]
    assert monitor["ok"] is False
    assert "stock_monitor.db" in monitor["error"]


def test_overview_route_keeps_custom_api_prefix(monkeypatch: pytest.MonkeyPatch):
    # 只验证扩展路由前缀与 JSON 出口，不读真实库；同理屏蔽 setup 的首屏预热线程。
    monkeypatch.setattr(fusion, "_overview", lambda: {"ok": True, "source": "test"})
    app = FastAPI()

    class _Registrar:
        def include_router(self, router) -> None:
            app.include_router(router)

    fusion.setup(_Registrar())
    with TestClient(app) as client:
        response = client.get("/api/custom/stock-monitor/overview")

    assert response.status_code == 200
    assert response.json() == {"ok": True, "source": "test"}


def test_backfill_rejects_out_of_range_start(monkeypatch: pytest.MonkeyPatch):
    # setup() 会启动首屏预热线程；测试里替换为轻量返回，避免触碰真实数据目录。
    monkeypatch.setattr(fusion, "_overview", lambda: {"ok": True})
    app = FastAPI()

    class _Registrar:
        def include_router(self, router) -> None:
            app.include_router(router)

    fusion.setup(_Registrar())
    with TestClient(app) as client:
        response = client.post(
            "/api/custom/stock-monitor/backfill", json={"start": "2009-12-31"}
        )

    assert response.status_code == 400
    assert "允许范围" in response.json()["detail"]

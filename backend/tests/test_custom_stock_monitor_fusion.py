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
        create table market_announcement (
          id integer primary key, stock_code text, title text, url text,
          published_at text, source text
        );
        create table market_news (
          id integer primary key, title text, summary text, source text,
          url text, published_at text, symbols text
        );
        insert into market_universe values
          ('000001.SZ', '平安银行', 0),
          ('000002.SZ', '万科A', 0),
          ('000001.SH', '上证指数', 1);
        insert into market_kline values
          ('sz000001', '2026-12-03', 10.4),
          ('sz000001', '2026-12-04', 10.8),
          ('sz000002', '2026-12-04', 8.2);
        insert into market_valuation values ('000001.SZ', '2026-12-04');
        insert into market_announcement values
          (1, 'sz000001', '平安银行:关于2026年中期分红的公告', 'https://example.com/a1',
           '2026-12-04', 'eastmoney');
        insert into market_news values
          (1, '银行板块午后走强', '本地缓存快讯摘要', 'sina_7x24',
           'https://example.com/n1', '2026-12-04 15:10:00', ' sh600519 sz000001 ');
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
        create table pick_daily_batch (
          id integer primary key, engine text, trade_date text, env_state text,
          status text, candidate_cnt integer, empty_reason text, is_deleted integer default 0
        );
        create table pick_candidate (
          id integer primary key, batch_id integer, stock_code text, stock_name text,
          quality_score real, advice text, horizon text, buy_zone text, stop_loss real,
          industry text, is_deleted integer default 0
        );
        create table pick_evidence (
          id integer primary key, candidate_id integer, signal_score real,
          resonance_star integer, confidence real, rr_ratio real, bt_win_rate real,
          bt_samples integer, detail_json text, is_deleted integer default 0
        );
        create table market_forecast (
          id integer primary key, base_date text, target_date text, benchmark_code text,
          benchmark_name text, base_close real, prob_up real, prob_flat real, prob_down real,
          expected_return real, return_p10 real, return_p90 real, confidence text,
          sample_size integer, model_version text, analysis_json text,
          is_reference_only integer, predicted_label text, actual_return real,
          actual_label text, direction_hit integer, reviewed_at text, generated_at text,
          is_deleted integer default 0
        );
        create table model_judgment (
          id integer primary key, trade_date text, provider text, pick_target text,
          pick_logic text, risk_tips text, is_reference_only integer,
          is_simulated integer, update_time text, is_deleted integer default 0
        );
        create table strategy_health (
          id integer primary key, strategy text, env_state text, rolling10_win real,
          gap_vs_all real, status text, check_date text, is_deleted integer default 0
        );
        create table strategy_skill (
          id integer primary key, skill_key text, samples integer, win_rate_3d real,
          state text, weight real, enabled integer, is_deleted integer default 0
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
        insert into pick_daily_batch values
          (1, 'screener', '2026-12-04', 'bull', 'locked', 2, null, 0),
          (2, 'morning', '2026-12-04', 'bull', 'locked', 2, null, 0),
          (3, 'screener', '2026-12-03', 'range', 'locked', 1, null, 0);
        insert into pick_candidate values
          (1, 1, 'sz000001', '平安银行', 82.5, '建议建仓', 'swing', '10.20-10.50', 9.80, '银行', 0),
          (2, 1, 'sh600519', '贵州茅台', 78.0, '轻仓试探', 'long', '1500-1520', 1450, '白酒', 0),
          (3, 2, 'sz000001', '平安银行', 80.0, '建议建仓', 'short', '10.20-10.50', 9.80, '银行', 0),
          (4, 2, 'sz300750', '宁德时代', 71.0, '观察', 'short', '180-185', 170, '电池', 0);
        insert into pick_evidence values
          (1, 1, 79.5, 5, 0.91, 1.3, 52.0, 120, '{}', 0),
          (2, 2, 70.0, 3, 0.72, 0.9, 45.0, 60, '{}', 0);
        insert into market_forecast values
          (1, '2026-12-04', '2026-12-07', 'sh000001', '上证指数', 3295.39,
           38.4, 15.5, 46.1, -0.15, -1.55, 1.24, 'low', 60, 'analog_v4_blend50',
           '{"summary":"次日震荡观望","evidence":["指数：收盘 3295.39","情绪：回暖"]}',
           1, 'down', null, null, null, null, '2026-12-04 15:35:00', 0),
          (2, '2026-12-03', '2026-12-04', 'sh000001', '上证指数', 3027.59,
           37.0, 20.9, 42.1, -0.18, -1.44, 0.9, 'low', 60, 'analog_v4_blend50',
           '{"summary":"旧记录"}', 1, 'down', 1.19, 'up', 0, '2026-12-06 02:21:30',
           '2026-12-03 18:21:26', 0);
        insert into model_judgment values
          (1, '2026-12-04', 'gpt', '关注银行与消费方向', '回踩企稳再介入', '控制仓位', 1, 1,
           '2026-12-04 18:56:11', 0);
        insert into strategy_health values
          (1, 'screener', 'bull', 50, -0.62, 'normal', '2026-12-04', 0),
          (2, 'screener', 'range', 40, -10.62, 'normal', '2026-12-04', 0),
          (3, 'tail', 'bull', 50, 1.2, 'normal', '2026-12-04', 0),
          (4, 'tail', 'range', 30, -2.0, 'invalid', '2026-12-04', 0);
        insert into strategy_skill values
          (1, 'screener|bull', 40, 62.5, '强化', 1.2, 1, 0),
          (2, 'screener|range', 80, 50, '稳定', 1.0, 1, 0),
          (3, 'tail|bear', 40, 37.5, '淘汰', 0.5, 1, 0);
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

    feed = monitor["news_feed"]
    assert feed["ok"] is True
    assert feed["news_count"] == 1
    assert feed["announcement_count"] == 1
    assert feed["news"][0]["title"] == "银行板块午后走强"
    assert feed["news"][0]["url"] == "https://example.com/n1"
    assert feed["news"][0]["tags"] == ["600519.SH", "平安银行"]
    assert feed["announcements"][0]["stock_name"] == "平安银行"
    assert feed["announcements"][0]["published_at"] == "2026-12-04"


def test_stock_monitor_builds_picks_forecast_judgment_and_health(source_dir: Path):
    monitor = fusion._build_stock_monitor()

    picks = monitor["picks"]
    assert picks["ok"] is True
    assert picks["latest_date"] == "2026-12-04"
    assert picks["engine_count"] == 2
    assert picks["raw_candidate_count"] == 4
    assert picks["candidate_count"] == 3
    assert [item["symbol"] for item in picks["candidates"]] == ["000001.SZ", "600519.SH", "300750.SZ"]
    top = picks["candidates"][0]
    assert top["name"] == "平安银行"
    assert top["quality_score"] == pytest.approx(82.5)
    assert sorted(top["engines"]) == ["morning", "screener"]
    assert top["signal_score"] == pytest.approx(79.5)
    assert top["resonance_star"] == 5
    assert top["stop_loss"] == pytest.approx(9.8)
    assert "2026-12-03" not in {item["trade_date"] for item in picks["candidates"]}

    forecast = monitor["forecast"]
    assert forecast["ok"] is True and forecast["available"] is True
    assert forecast["base_date"] == "2026-12-04"
    assert forecast["target_date"] == "2026-12-07"
    assert forecast["benchmark_name"] == "上证指数"
    assert forecast["prob_up"] == pytest.approx(38.4)
    assert forecast["analysis_summary"] == "次日震荡观望"
    assert len(forecast["evidence"]) == 2
    assert forecast["is_reference_only"] is True

    judgment = monitor["judgment"]
    assert judgment["ok"] is True and judgment["available"] is True
    assert judgment["provider"] == "gpt"
    assert judgment["is_simulated"] is True
    assert "控制仓位" in judgment["risk_tips"]

    health = monitor["strategy_health"]
    assert health["ok"] is True
    assert health["strategy_count"] == 2
    assert health["env_rows"] == 4
    assert health["normal_count"] == 3
    assert health["invalid_count"] == 1
    assert health["avg_rolling10_win"] == pytest.approx(42.5)
    assert health["items"][0]["strategy"] == "screener"
    assert health["items"][0]["avg_win"] == pytest.approx(45.0)
    assert health["items"][1]["worst_gap"] == pytest.approx(-2.0)
    assert health["skill"]["available"] is True
    assert health["skill"]["state_counts"] == {"稳定": 1, "强化": 1, "淘汰": 1}
    assert health["skill"]["avg_win_rate_3d"] == pytest.approx(50.0)


def test_missing_signal_tables_keep_stock_monitor_usable(source_dir: Path):
    path = source_dir / "backend" / "data" / "stock_monitor.db"
    con = sqlite3.connect(path)
    for table in (
        "pick_evidence", "pick_candidate", "pick_daily_batch",
        "market_forecast", "model_judgment", "strategy_health", "strategy_skill",
    ):
        con.execute(f"drop table {table}")
    con.commit()
    con.close()

    monitor = fusion._build_stock_monitor()

    assert monitor["ok"] is True
    assert monitor["open_position_count"] == 1
    assert monitor["picks"]["ok"] is False
    assert monitor["picks"]["candidates"] == []
    assert monitor["forecast"]["available"] is False
    assert monitor["judgment"]["available"] is False
    assert monitor["strategy_health"]["ok"] is False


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

"""stock-monitor 数据源路径解析测试（与盘符无关的定位规则）。"""
from __future__ import annotations

from pathlib import Path

from app.custom import stock_monitor_fusion as fusion
from app.plugins.stock_monitor import provider


def _fake_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "tick-stock-panel"
    (repo / "backend" / "app" / "plugins" / "stock_monitor").mkdir(parents=True)
    (repo / "backend" / "app" / "custom").mkdir(parents=True)
    (tmp_path / "stock-monitor" / "backend" / "data").mkdir(parents=True)
    return repo


def test_provider_root_prefers_env(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("STOCK_MONITOR_DIR", str(tmp_path / "custom-monitor"))
    assert provider._root() == tmp_path / "custom-monitor"


def test_provider_root_falls_back_to_sibling_directory(tmp_path, monkeypatch) -> None:
    repo = _fake_repo(tmp_path)
    monkeypatch.delenv("STOCK_MONITOR_DIR", raising=False)
    monkeypatch.setattr(
        provider,
        "__file__",
        str(repo / "backend" / "app" / "plugins" / "stock_monitor" / "provider.py"),
    )
    assert provider._root() == tmp_path / "stock-monitor"


def test_fusion_root_prefers_env_and_sibling(tmp_path, monkeypatch) -> None:
    repo = _fake_repo(tmp_path)
    monkeypatch.setattr(
        fusion,
        "__file__",
        str(repo / "backend" / "app" / "custom" / "stock_monitor_fusion.py"),
    )
    monkeypatch.delenv("STOCK_MONITOR_DIR", raising=False)
    assert fusion._root() == tmp_path / "stock-monitor"

    monkeypatch.setenv("STOCK_MONITOR_DIR", str(tmp_path / "other"))
    assert fusion._root() == tmp_path / "other"


def test_provider_and_fusion_agree_on_default_root(tmp_path, monkeypatch) -> None:
    repo = _fake_repo(tmp_path)
    monkeypatch.delenv("STOCK_MONITOR_DIR", raising=False)
    monkeypatch.setattr(
        provider,
        "__file__",
        str(repo / "backend" / "app" / "plugins" / "stock_monitor" / "provider.py"),
    )
    monkeypatch.setattr(
        fusion,
        "__file__",
        str(repo / "backend" / "app" / "custom" / "stock_monitor_fusion.py"),
    )
    assert provider._root() == fusion._root()
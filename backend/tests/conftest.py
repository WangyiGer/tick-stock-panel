"""pytest 会话级公共夹具。

单机 Windows 环境（尤其同时开着 3011/3018 开发服务时）可用内存经常低于
1 GiB，`heavy_job_limiter` 的重任务内存准入会让依赖真实后台线程的用例
随机超时（如 test_mining_manager / test_minute_gap_repair / test_multi_client_http）。
测试并不需要真实内存准入，因此每个用例期间把阈值置 0（等于关闭准入）；
需要验证真实阈值的用例（test_memory_budget.py / test_memory_guards.py）
自己会用 monkeypatch 改回期望值。
"""

from __future__ import annotations

import pytest

from app.services import heavy_job_limiter


@pytest.fixture(autouse=True)
def _disable_heavy_job_memory_admission(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(heavy_job_limiter, "_HEAVY_MIN_AVAILABLE_BYTES", 0)
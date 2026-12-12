"""低波动龙头 — HS300 三期点池动态成员。

在基础低波动信号上增加 as-of 成员过滤：股票只在最近一次 membership 快照
覆盖它的日期之后才允许开仓；已被调出指数的股票不会被重新买入，但已有持仓
仍可按 MA20 退出。价格矩阵可以包含全部历史成员，避免用未来成分回填。
"""
from __future__ import annotations

import numpy as np

from app.backtest.matrix import (
    MarketDataMatrix,
    SignalMatrix,
    make_signal_matrix,
    matrix_feature,
)
from app.backtest.matrix import valid_shift as shift

META = {
    "id": "low_vol_leader_pit_research",
    "name": "低波动龙头（HS300三期点池）",
    "description": "正动量 + 低波动 + MA20上方；按 2021/2023/2026 成员快照动态过滤",
    "tags": ["低波动", "龙头", "点池", "研究"],
    "asset_types": ["stock"],
    "timeframes": ["1d"],
    "research_only": True,
    "params": [
        {
            "id": "require_positive_momentum",
            "label": "要求20日动量为正",
            "type": "bool",
            "default": True,
        },
        {"id": "use_volatility_filter", "label": "启用波动率过滤", "type": "bool", "default": True},
        {
            "id": "vol_max",
            "label": "最大年化波动",
            "type": "float",
            "default": 0.30,
            "min": 0.05,
            "max": 1.0,
            "step": 0.01,
        },
        {
            "id": "require_above_ma20",
            "label": "要求收盘价在MA20上方",
            "type": "bool",
            "default": True,
        },
    ],
    "scoring": {"momentum_60d": 0.5, "momentum_20d": 0.5},
    "order_by": "score",
    "descending": True,
    "limit": 500,
}

EXECUTION_BACKEND = "matrix_native"
ENTRY_SIGNALS = ["signal_ma20_breakout"]
EXIT_SIGNALS = ["signal_ma20_breakdown"]
STOP_LOSS = -0.05
MAX_HOLD_DAYS = 30

# Research isolation: the default basic filter uses current total_shares for
# market cap, which leaves only 46 names with historical market-cap values in
# early 2021.  Set every bound to None (not 0) so dependency resolution does
# not request total_shares/float_shares; the membership mask is the only
# universe filter.
BASIC_FILTER = {
    "price_min": None,
    "price_max": None,
    "market_cap_min": None,
    "market_cap_max": None,
    "float_cap_min": None,
    "float_cap_max": None,
    "amount_min": None,
    "amount_max": None,
    "turnover_min": None,
    "turnover_max": None,
    "exclude_st": False,
    "exclude_new_days": 0,
    "boards": ["沪主板", "深主板", "创业板", "科创板", "北交所"],
}

SNAPSHOTS = [('2021-01-04',
  ('sh600000', 'sh600004', 'sh600009', 'sh600010', 'sh600011', 'sh600015', 'sh600016', 'sh600018', 'sh600019',
   'sh600025', 'sh600027', 'sh600028', 'sh600029', 'sh600030', 'sh600031', 'sh600036', 'sh600048', 'sh600050',
   'sh600061', 'sh600066', 'sh600068', 'sh600085', 'sh600104', 'sh600109', 'sh600111', 'sh600115', 'sh600118',
   'sh600150', 'sh600161', 'sh600176', 'sh600177', 'sh600183', 'sh600196', 'sh600208', 'sh600233', 'sh600271',
   'sh600276', 'sh600297', 'sh600299', 'sh600309', 'sh600332', 'sh600340', 'sh600346', 'sh600352', 'sh600362',
   'sh600369', 'sh600383', 'sh600390', 'sh600406', 'sh600436', 'sh600438', 'sh600482', 'sh600487', 'sh600489',
   'sh600498', 'sh600519', 'sh600522', 'sh600547', 'sh600570', 'sh600584', 'sh600585', 'sh600588', 'sh600600',
   'sh600606', 'sh600637', 'sh600655', 'sh600660', 'sh600690', 'sh600703', 'sh600705', 'sh600741', 'sh600745',
   'sh600760', 'sh600763', 'sh600795', 'sh600809', 'sh600837', 'sh600845', 'sh600848', 'sh600872', 'sh600886',
   'sh600887', 'sh600893', 'sh600900', 'sh600918', 'sh600919', 'sh600926', 'sh600958', 'sh600989', 'sh600998',
   'sh600999', 'sh601006', 'sh601009', 'sh601012', 'sh601021', 'sh601066', 'sh601077', 'sh601088', 'sh601100',
   'sh601108', 'sh601111', 'sh601117', 'sh601138', 'sh601155', 'sh601162', 'sh601166', 'sh601169', 'sh601186',
   'sh601198', 'sh601211', 'sh601216', 'sh601225', 'sh601229', 'sh601231', 'sh601236', 'sh601238', 'sh601288',
   'sh601318', 'sh601319', 'sh601328', 'sh601336', 'sh601360', 'sh601377', 'sh601390', 'sh601398', 'sh601555',
   'sh601577', 'sh601600', 'sh601601', 'sh601607', 'sh601618', 'sh601628', 'sh601633', 'sh601658', 'sh601668',
   'sh601669', 'sh601688', 'sh601696', 'sh601698', 'sh601727', 'sh601766', 'sh601788', 'sh601800', 'sh601808',
   'sh601816', 'sh601818', 'sh601838', 'sh601857', 'sh601872', 'sh601877', 'sh601878', 'sh601881', 'sh601888',
   'sh601899', 'sh601901', 'sh601916', 'sh601919', 'sh601933', 'sh601939', 'sh601985', 'sh601988', 'sh601989',
   'sh601990', 'sh601998', 'sh603019', 'sh603087', 'sh603156', 'sh603160', 'sh603195', 'sh603259', 'sh603288',
   'sh603369', 'sh603392', 'sh603501', 'sh603658', 'sh603799', 'sh603833', 'sh603899', 'sh603986', 'sh603993',
   'sh688008', 'sh688009', 'sh688012', 'sh688036', 'sz000001', 'sz000002', 'sz000063', 'sz000066', 'sz000069',
   'sz000100', 'sz000157', 'sz000166', 'sz000333', 'sz000338', 'sz000425', 'sz000538', 'sz000568', 'sz000596',
   'sz000625', 'sz000627', 'sz000651', 'sz000656', 'sz000661', 'sz000671', 'sz000703', 'sz000708', 'sz000723',
   'sz000725', 'sz000728', 'sz000768', 'sz000776', 'sz000783', 'sz000786', 'sz000858', 'sz000860', 'sz000876',
   'sz000895', 'sz000938', 'sz000961', 'sz000963', 'sz000977', 'sz001979', 'sz002001', 'sz002007', 'sz002008',
   'sz002024', 'sz002027', 'sz002032', 'sz002044', 'sz002049', 'sz002050', 'sz002120', 'sz002129', 'sz002142',
   'sz002146', 'sz002153', 'sz002157', 'sz002179', 'sz002202', 'sz002230', 'sz002236', 'sz002241', 'sz002252',
   'sz002271', 'sz002304', 'sz002311', 'sz002352', 'sz002371', 'sz002384', 'sz002410', 'sz002414', 'sz002415',
   'sz002422', 'sz002456', 'sz002460', 'sz002463', 'sz002475', 'sz002493', 'sz002508', 'sz002555', 'sz002558',
   'sz002594', 'sz002600', 'sz002601', 'sz002602', 'sz002607', 'sz002624', 'sz002673', 'sz002714', 'sz002736',
   'sz002739', 'sz002773', 'sz002812', 'sz002821', 'sz002841', 'sz002916', 'sz002938', 'sz002939', 'sz002945',
   'sz002958', 'sz003816', 'sz300003', 'sz300014', 'sz300015', 'sz300033', 'sz300059', 'sz300122', 'sz300124',
   'sz300136', 'sz300142', 'sz300144', 'sz300347', 'sz300408', 'sz300413', 'sz300433', 'sz300498', 'sz300529',
   'sz300601', 'sz300628', 'sz300676')),
 ('2023-06-30',
  ('sh600000', 'sh600009', 'sh600010', 'sh600011', 'sh600015', 'sh600016', 'sh600018', 'sh600019', 'sh600025',
   'sh600028', 'sh600029', 'sh600030', 'sh600031', 'sh600036', 'sh600039', 'sh600048', 'sh600050', 'sh600061',
   'sh600085', 'sh600089', 'sh600104', 'sh600111', 'sh600115', 'sh600132', 'sh600150', 'sh600176', 'sh600183',
   'sh600188', 'sh600196', 'sh600219', 'sh600233', 'sh600276', 'sh600309', 'sh600332', 'sh600346', 'sh600362',
   'sh600383', 'sh600406', 'sh600426', 'sh600436', 'sh600438', 'sh600460', 'sh600519', 'sh600547', 'sh600570',
   'sh600584', 'sh600585', 'sh600588', 'sh600600', 'sh600606', 'sh600660', 'sh600674', 'sh600690', 'sh600732',
   'sh600741', 'sh600745', 'sh600754', 'sh600760', 'sh600763', 'sh600795', 'sh600803', 'sh600809', 'sh600837',
   'sh600845', 'sh600875', 'sh600884', 'sh600886', 'sh600887', 'sh600893', 'sh600900', 'sh600905', 'sh600918',
   'sh600919', 'sh600926', 'sh600941', 'sh600958', 'sh600989', 'sh600999', 'sh601006', 'sh601009', 'sh601012',
   'sh601021', 'sh601066', 'sh601088', 'sh601100', 'sh601111', 'sh601117', 'sh601138', 'sh601155', 'sh601166',
   'sh601169', 'sh601186', 'sh601211', 'sh601216', 'sh601225', 'sh601229', 'sh601236', 'sh601238', 'sh601288',
   'sh601318', 'sh601319', 'sh601328', 'sh601336', 'sh601360', 'sh601377', 'sh601390', 'sh601398', 'sh601600',
   'sh601601', 'sh601607', 'sh601615', 'sh601618', 'sh601628', 'sh601633', 'sh601658', 'sh601668', 'sh601669',
   'sh601688', 'sh601689', 'sh601698', 'sh601699', 'sh601728', 'sh601766', 'sh601788', 'sh601799', 'sh601800',
   'sh601808', 'sh601816', 'sh601818', 'sh601838', 'sh601857', 'sh601865', 'sh601868', 'sh601872', 'sh601877',
   'sh601878', 'sh601881', 'sh601888', 'sh601898', 'sh601899', 'sh601901', 'sh601919', 'sh601939', 'sh601985',
   'sh601988', 'sh601989', 'sh601995', 'sh601998', 'sh603019', 'sh603185', 'sh603195', 'sh603259', 'sh603260',
   'sh603288', 'sh603290', 'sh603369', 'sh603392', 'sh603486', 'sh603501', 'sh603659', 'sh603799', 'sh603806',
   'sh603833', 'sh603899', 'sh603986', 'sh603993', 'sh605117', 'sh605499', 'sh688005', 'sh688008', 'sh688012',
   'sh688036', 'sh688065', 'sh688111', 'sh688126', 'sh688187', 'sh688223', 'sh688303', 'sh688363', 'sh688396',
   'sh688561', 'sh688599', 'sh688981', 'sz000001', 'sz000002', 'sz000063', 'sz000069', 'sz000100', 'sz000157',
   'sz000166', 'sz000301', 'sz000333', 'sz000338', 'sz000408', 'sz000425', 'sz000538', 'sz000568', 'sz000596',
   'sz000617', 'sz000625', 'sz000651', 'sz000661', 'sz000708', 'sz000723', 'sz000725', 'sz000733', 'sz000768',
   'sz000776', 'sz000786', 'sz000792', 'sz000800', 'sz000858', 'sz000876', 'sz000877', 'sz000895', 'sz000938',
   'sz000963', 'sz000977', 'sz000983', 'sz001289', 'sz001979', 'sz002001', 'sz002007', 'sz002027', 'sz002049',
   'sz002050', 'sz002064', 'sz002074', 'sz002120', 'sz002129', 'sz002142', 'sz002179', 'sz002180', 'sz002202',
   'sz002230', 'sz002236', 'sz002241', 'sz002252', 'sz002271', 'sz002304', 'sz002311', 'sz002352', 'sz002371',
   'sz002410', 'sz002414', 'sz002415', 'sz002459', 'sz002460', 'sz002466', 'sz002475', 'sz002493', 'sz002555',
   'sz002594', 'sz002601', 'sz002648', 'sz002709', 'sz002714', 'sz002736', 'sz002756', 'sz002812', 'sz002821',
   'sz002841', 'sz002916', 'sz002920', 'sz002938', 'sz003816', 'sz300014', 'sz300015', 'sz300033', 'sz300059',
   'sz300122', 'sz300124', 'sz300142', 'sz300207', 'sz300223', 'sz300274', 'sz300316', 'sz300347', 'sz300408',
   'sz300413', 'sz300433', 'sz300450', 'sz300454', 'sz300496', 'sz300498', 'sz300601', 'sz300628', 'sz300661',
   'sz300750', 'sz300751', 'sz300759', 'sz300760', 'sz300763', 'sz300769', 'sz300782', 'sz300896', 'sz300919',
   'sz300957', 'sz300979', 'sz300999')),
 ('2026-12-04',
  ('sh600000', 'sh600009', 'sh600010', 'sh600011', 'sh600015', 'sh600016', 'sh600018', 'sh600019', 'sh600023',
   'sh600025', 'sh600026', 'sh600027', 'sh600028', 'sh600029', 'sh600030', 'sh600031', 'sh600036', 'sh600039',
   'sh600048', 'sh600050', 'sh600061', 'sh600066', 'sh600085', 'sh600089', 'sh600104', 'sh600111', 'sh600115',
   'sh600118', 'sh600150', 'sh600160', 'sh600176', 'sh600183', 'sh600188', 'sh600196', 'sh600219', 'sh600221',
   'sh600233', 'sh600276', 'sh600309', 'sh600346', 'sh600362', 'sh600372', 'sh600406', 'sh600415', 'sh600426',
   'sh600436', 'sh600438', 'sh600460', 'sh600482', 'sh600489', 'sh600515', 'sh600519', 'sh600522', 'sh600547',
   'sh600549', 'sh600570', 'sh600584', 'sh600585', 'sh600588', 'sh600600', 'sh600660', 'sh600674', 'sh600690',
   'sh600741', 'sh600760', 'sh600795', 'sh600803', 'sh600809', 'sh600845', 'sh600875', 'sh600886', 'sh600887',
   'sh600893', 'sh600900', 'sh600905', 'sh600918', 'sh600919', 'sh600926', 'sh600930', 'sh600938', 'sh600941',
   'sh600958', 'sh600989', 'sh600999', 'sh601006', 'sh601009', 'sh601012', 'sh601018', 'sh601021', 'sh601058',
   'sh601066', 'sh601077', 'sh601088', 'sh601100', 'sh601111', 'sh601117', 'sh601127', 'sh601136', 'sh601138',
   'sh601166', 'sh601169', 'sh601186', 'sh601211', 'sh601225', 'sh601229', 'sh601238', 'sh601288', 'sh601318',
   'sh601319', 'sh601328', 'sh601336', 'sh601360', 'sh601377', 'sh601390', 'sh601398', 'sh601456', 'sh601600',
   'sh601601', 'sh601607', 'sh601618', 'sh601628', 'sh601633', 'sh601658', 'sh601668', 'sh601669', 'sh601688',
   'sh601689', 'sh601698', 'sh601727', 'sh601728', 'sh601766', 'sh601788', 'sh601800', 'sh601816', 'sh601818',
   'sh601825', 'sh601838', 'sh601857', 'sh601868', 'sh601872', 'sh601877', 'sh601878', 'sh601881', 'sh601888',
   'sh601898', 'sh601899', 'sh601901', 'sh601916', 'sh601919', 'sh601939', 'sh601985', 'sh601988', 'sh601995',
   'sh601998', 'sh603019', 'sh603259', 'sh603260', 'sh603288', 'sh603296', 'sh603369', 'sh603392', 'sh603501',
   'sh603799', 'sh603893', 'sh603986', 'sh603993', 'sh605117', 'sh605499', 'sh688008', 'sh688009', 'sh688012',
   'sh688036', 'sh688041', 'sh688047', 'sh688072', 'sh688082', 'sh688111', 'sh688126', 'sh688183', 'sh688223',
   'sh688256', 'sh688271', 'sh688303', 'sh688396', 'sh688472', 'sh688506', 'sh688521', 'sh688981', 'sz000001',
   'sz000002', 'sz000063', 'sz000100', 'sz000157', 'sz000166', 'sz000301', 'sz000333', 'sz000338', 'sz000408',
   'sz000425', 'sz000538', 'sz000568', 'sz000596', 'sz000617', 'sz000625', 'sz000630', 'sz000651', 'sz000657',
   'sz000708', 'sz000725', 'sz000768', 'sz000776', 'sz000792', 'sz000807', 'sz000858', 'sz000895', 'sz000938',
   'sz000963', 'sz000975', 'sz000977', 'sz000988', 'sz000999', 'sz001280', 'sz001391', 'sz001965', 'sz001979',
   'sz002001', 'sz002027', 'sz002028', 'sz002049', 'sz002050', 'sz002074', 'sz002142', 'sz002179', 'sz002202',
   'sz002230', 'sz002236', 'sz002241', 'sz002294', 'sz002304', 'sz002311', 'sz002352', 'sz002353', 'sz002371',
   'sz002384', 'sz002415', 'sz002422', 'sz002460', 'sz002463', 'sz002466', 'sz002475', 'sz002493', 'sz002532',
   'sz002558', 'sz002594', 'sz002600', 'sz002602', 'sz002625', 'sz002648', 'sz002709', 'sz002714', 'sz002736',
   'sz002837', 'sz002916', 'sz002920', 'sz002938', 'sz003816', 'sz300014', 'sz300015', 'sz300033', 'sz300059',
   'sz300122', 'sz300124', 'sz300251', 'sz300274', 'sz300308', 'sz300316', 'sz300394', 'sz300408', 'sz300413',
   'sz300418', 'sz300433', 'sz300442', 'sz300450', 'sz300476', 'sz300498', 'sz300502', 'sz300628', 'sz300661',
   'sz300750', 'sz300760', 'sz300803', 'sz300832', 'sz300866', 'sz300896', 'sz300999', 'sz301165', 'sz301236',
   'sz301269', 'sz301308', 'sz302132'))]
_SNAPSHOTS = tuple((date, frozenset(codes)) for date, codes in SNAPSHOTS)


def _plain_symbol(symbol: str) -> str:
    text = str(symbol).strip()
    if "." in text:
        left, right = text.split(".", 1)
        if right.upper() in {"SH", "SZ", "BJ"}:
            return right.lower() + left
    return text.lower()


class LowVolatilityLeaderPitMatrixStrategy:
    def required_fields(self) -> frozenset[str]:
        return frozenset({"close"})

    def required_warmup_bars(self, params: dict) -> int:
        del params
        return 60

    def _membership_mask(self, market: MarketDataMatrix) -> np.ndarray:
        symbols = tuple(_plain_symbol(symbol) for symbol in market.symbols)
        mask = np.zeros(market.shape, dtype=bool)
        snap_idx = -1
        active: frozenset[str] = frozenset()
        for t, label in enumerate(market.timestamp_labels):
            day = str(label)[:10]
            while snap_idx + 1 < len(_SNAPSHOTS) and _SNAPSHOTS[snap_idx + 1][0] <= day:
                snap_idx += 1
                active = _SNAPSHOTS[snap_idx][1]
            if not active:
                continue
            row = mask[t]
            for j, symbol in enumerate(symbols):
                if symbol in active:
                    row[j] = True
        return mask

    def compute_signals(self, market: MarketDataMatrix, params: dict) -> SignalMatrix:
        ma20 = matrix_feature(market, "ma20")
        entry = np.ones(market.shape, dtype=bool)
        if params.get("require_positive_momentum", True):
            entry &= matrix_feature(market, "momentum_20d") > 0
        if params.get("use_volatility_filter", True):
            entry &= matrix_feature(market, "annual_vol_20d") < float(params.get("vol_max", 0.30))
        if params.get("require_above_ma20", True):
            entry &= market.close > ma20
        entry &= self._membership_mask(market)
        entry &= np.isfinite(market.close)
        exit_ = (market.close < ma20) & (shift(market.close, 1) >= shift(ma20, 1))
        return make_signal_matrix(
            market.shape,
            entry=entry.astype(np.uint8),
            exit=exit_.astype(np.uint8),
            entry_signal_code=np.where(entry, 0, -1).astype(np.int16),
            exit_signal_code=np.where(exit_, 0, -1).astype(np.int16),
            entry_signal_ids=("signal_ma20_breakout",),
            exit_signal_ids=("signal_ma20_breakdown",),
        )


MATRIX_STRATEGY = LowVolatilityLeaderPitMatrixStrategy()

# -*- coding: utf-8 -*-
"""screen_duotou 判定逻辑最小自检：python3 test_screen_duotou.py"""

import datetime

import pandas as pd

import screen_duotou as s


def _hist(closes, last_date="2026-11-02"):
    return pd.DataFrame({
        "日期": [pd.Timestamp(last_date) - pd.Timedelta(days=len(closes) - 1 - i)
                 for i in range(len(closes))],
        "收盘": closes,
    })


def _trend(n):
    return [100 + i for i in range(n)]


def test_ma_conds():
    closes = pd.Series(range(1, 131))
    ma, conds = s._ma_conds(closes, 129)
    assert abs(ma[5] - 128.0) < 1e-9, "MA5 应为 128.0"
    assert ma[5] > ma[10] > ma[20] > ma[60] > ma[120], "均线应短长递减"
    assert all(conds), "单调上升应全部满足"


def test_duotou_ok():
    closes = _trend(130)
    hist = _hist(closes)
    ok, ma, keep, reason = s.is_duotou(hist, datetime.date(2026, 11, 2))
    assert ok and reason is None, "趋势向上应通过"
    assert keep >= 1, "保持天数至少1"
    assert ma[5] > ma[120], "MA5>MA120"


def test_insufficient():
    hist = _hist(_trend(10))
    ok, _, _, reason = s.is_duotou(hist, datetime.date(2026, 11, 2))
    assert not ok and reason == "均线数据不足"


def test_offday():
    hist = _hist(_trend(130), last_date="2026-11-01")
    ok, _, _, reason = s.is_duotou(hist, datetime.date(2026, 11, 2))
    assert not ok and reason == "最新K线非运行日"


def test_not_duotou():
    closes = [100 - i for i in range(130)]
    ok, _, _, reason = s.is_duotou(_hist(closes), datetime.date(2026, 11, 2))
    assert not ok, "下降趋势不应通过"


def test_keep_cap():
    n = 200
    ok, _, keep, _ = s.is_duotou(_hist(_trend(n)), datetime.date(2026, 11, 2))
    assert ok and keep == s.MAX_DUOTOU_LOOKBACK, "全涨应达到回溯上限"


if __name__ == "__main__":
    for fn in (test_ma_conds, test_duotou_ok, test_insufficient,
               test_offday, test_not_duotou, test_keep_cap):
        fn()
        print(f"PASS {fn.__name__}")
    print("全部自检通过")

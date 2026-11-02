# -*- coding: utf-8 -*-
"""A股盘后 Top300 多头排列筛选脚本。

按需求文档 v1.3 与设计文档 v0.4 实现：
FR1 全市场快照 / FR2 成交额Top300 / FR3 日线获取 / FR4 多头排列判定
FR5 数据不足与停牌 / FR6 结果输出 / FR7 日志 / FR8 交易日历预检 / FR9 保持天数
"""

import datetime
import logging
import os
import sys
import time

import akshare as ak
import pandas as pd

# ---- CONFIG 配置区（全部可调参数） ----
TOP_N = 300
MA_WINDOWS = [5, 10, 20, 60, 120]
REQUIRE_CLOSE_ABOVE_MA5 = True
LOG_ENABLED = False
MARKET_PREFIXES = ("60", "68", "00", "30")
ADJUST = "qfq"
HIST_BARS = 200
MAX_DUOTOU_LOOKBACK = 60
REQUEST_INTERVAL = 0.3
RETRY_TIMES = 3
EXCLUDE_ST = True
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
LOG_DIR = os.path.join(BASE_DIR, "log")

REQUIRED_SPOT_COLS = ("代码", "名称", "最新价", "涨跌幅", "成交额", "换手率", "流通市值")
REQUIRED_HIST_COLS = ("日期", "收盘")
MIN_HIST_BARS = max(MA_WINDOWS) + 5
START_OFFSET_DAYS = 340

logger = logging.getLogger("mystock")


def init_dirs_and_logger(run_date):
    """创建 output/ 目录；LOG_ENABLED=True 时另建 log/ 并配置双通道 logging。"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if LOG_ENABLED:
        os.makedirs(LOG_DIR, exist_ok=True)
        logger.setLevel(logging.INFO)
        fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
        console = logging.StreamHandler()
        console.setLevel(logging.INFO)
        console.setFormatter(fmt)
        fh = logging.FileHandler(os.path.join(LOG_DIR, f"{run_date}.log"), encoding="utf-8")
        fh.setLevel(logging.WARNING)
        fh.setFormatter(fmt)
        logger.addHandler(console)
        logger.addHandler(fh)
    else:
        logger.addHandler(logging.NullHandler())
        logger.setLevel(logging.CRITICAL)


def check_trading_day(run_date):
    """交易日历预检（FR8）。非交易日退出码2；日历接口失败不阻断。"""
    try:
        df = ak.tool_trade_date_hist_sina()
        trade_dates = set(pd.to_datetime(df["trade_date"]).dt.date)
    except Exception as e:  # noqa: BLE001
        logger.warning("交易日历不可用(%s)，按交易日继续", e)
        return True
    if not trade_dates:
        logger.warning("交易日历返回为空，按交易日继续")
        return True
    if run_date not in trade_dates:
        logger.info("非交易日 %s，退出", run_date)
        return False
    return True


def fetch_all_spot():
    """封装 ak.stock_zh_a_spot_em()，字段校验（FR1）。"""
    try:
        spot = ak.stock_zh_a_spot_em()
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"快照接口调用失败: {e}") from e
    missing = [c for c in REQUIRED_SPOT_COLS if c not in spot.columns]
    if missing:
        raise ValueError(f"快照必需字段缺失 {missing}，请检查 akshare 版本")
    spot["代码"] = spot["代码"].astype(str).str.zfill(6)
    return spot


def pick_top300(spot):
    """沪深过滤 + 剔ST/停牌 + 成交额降序前N（FR2）。"""
    df = spot.copy()
    df = df[df["代码"].str.startswith(MARKET_PREFIXES)].copy()
    if EXCLUDE_ST:
        df = df[~df["名称"].str.contains("ST|退", na=False)].copy()
    df = df[df["成交额"].notna() & (df["成交额"] > 0)].copy()
    df = df.sort_values("成交额", ascending=False).head(TOP_N).copy()
    df["成交额(亿)"] = (df["成交额"] / 1e8).round(2)
    df["流通市值(亿)"] = (df["流通市值"] / 1e8).round(2)
    return df


def fetch_daily_hist(code, run_date):
    """封装 ak.stock_zh_a_hist()，重试与退避（FR3）。失败返回 None。"""
    start = (run_date - datetime.timedelta(days=START_OFFSET_DAYS)).strftime("%Y%m%d")
    end = run_date.strftime("%Y%m%d")
    for attempt in range(RETRY_TIMES):
        time.sleep(REQUEST_INTERVAL)
        try:
            hist = ak.stock_zh_a_hist(
                symbol=code, period="daily",
                start_date=start, end_date=end, adjust=ADJUST,
            )
            if hist is None or hist.empty:
                return None
            missing = [c for c in REQUIRED_HIST_COLS if c not in hist.columns]
            if missing:
                logger.warning("%s 日线字段缺失 %s", code, missing)
                return None
            return hist
        except Exception as e:  # noqa: BLE001
            backoff = 0.5 * (2 ** attempt)
            logger.warning("%s 第%d次请求失败: %s", code, attempt + 1, e)
            time.sleep(backoff)
    return None


def _ma_conds(closes, idx):
    """截至 idx（含）的尾窗口均线，判定多头排列各条件。"""
    window = closes.iloc[: idx + 1]
    ma = {w: window.tail(w).mean() for w in MA_WINDOWS}
    conds = [ma[a] > ma[b] for a, b in zip(MA_WINDOWS, MA_WINDOWS[1:])]
    if REQUIRE_CLOSE_ABOVE_MA5:
        conds.append(closes.iloc[idx] > ma[MA_WINDOWS[0]])
    return ma, conds


def is_duotou(hist, run_date):
    """多头排列判定 + FR9 保持天数回溯（FR4/FR5/FR9）。

    返回 (是否通过, ma字典, 保持天数, 跳过原因)。不通过时保持天数=0。
    """
    if len(hist) < MIN_HIST_BARS:
        return False, None, 0, "均线数据不足"
    last = hist.iloc[-1]
    last_date = pd.to_datetime(last["日期"]).date()
    if last_date != run_date:
        return False, None, 0, "最新K线非运行日"

    closes = hist["收盘"].astype(float)
    ma, conds = _ma_conds(closes, len(closes) - 1)
    if not all(conds):
        return False, ma, 0, None

    cap = min(MAX_DUOTOU_LOOKBACK, len(hist) - max(MA_WINDOWS))
    keep = 1
    for i in range(1, cap):
        idx = len(closes) - 1 - i
        _, day_conds = _ma_conds(closes, idx)
        if all(day_conds):
            keep = i + 1
        else:
            break
    return True, ma, keep, None


def export_csv(df, path):
    """统一导出格式：utf-8-sig，无索引列（FR6）。"""
    df.to_csv(path, index=False, encoding="utf-8-sig")


def main():
    run_date = datetime.date.today()
    date_str = run_date.strftime("%Y%m%d")
    init_dirs_and_logger(date_str)

    if not check_trading_day(run_date):
        print(f"非交易日 {run_date}，退出码2，不生成输出文件")
        return 2

    try:
        spot = fetch_all_spot()
    except ValueError as e:
        logger.error("快照失败: %s", e)
        print(f"快照失败: {e}")
        return 1

    top300 = pick_top300(spot)
    top300_path = os.path.join(OUTPUT_DIR, f"{date_str}_top300.csv")
    export_csv(top300[["代码", "名称", "最新价", "涨跌幅", "成交额(亿)", "换手率", "流通市值(亿)"]], top300_path)
    logger.info("top300 落盘: %s 共%d只", top300_path, len(top300))

    results = []
    n_ok = n_non_duotou = n_insufficient = n_offday = n_fail = 0
    for i, (_, row) in enumerate(top300.iterrows(), 1):
        code = row["代码"]
        hist = fetch_daily_hist(code, run_date)
        if hist is None:
            n_fail += 1
            logger.warning("%s 日线请求最终失败，跳过", code)
            continue
        ok, ma, keep, reason = is_duotou(hist, run_date)
        if not ok:
            if reason == "均线数据不足":
                n_insufficient += 1
            elif reason == "最新K线非运行日":
                n_offday += 1
            else:
                n_non_duotou += 1
            logger.info("%s 未通过(%s)", code, reason or "非多头排列")
            continue
        n_ok += 1
        rec = row.to_dict()
        for w in MA_WINDOWS:
            rec[f"MA{w}"] = round(ma[w], 2)
        rec["最新交易日"] = pd.to_datetime(hist.iloc[-1]["日期"]).strftime("%Y-%m-%d")
        rec["多头天数(日)"] = keep
        results.append(rec)
        if LOG_ENABLED and i % 50 == 0:
            logger.info("进度 %d/%d", i, len(top300))

    cols = ["代码", "名称", "最新价", "涨跌幅", "成交额(亿)", "换手率", "流通市值(亿)"]
    cols += [f"MA{w}" for w in MA_WINDOWS]
    cols += ["最新交易日", "多头天数(日)"]
    result_df = pd.DataFrame(results, columns=cols)
    duotou_path = os.path.join(OUTPUT_DIR, f"{date_str}_duotou.csv")
    export_csv(result_df, duotou_path)

    sample = len(top300)
    print(f"样本 {sample} / 通过 {n_ok} / 非多头 {n_non_duotou} / 不足 {n_insufficient} / 非运行日 {n_offday}")
    print(top300_path)
    print(duotou_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())

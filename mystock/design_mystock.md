# 设计文档：mystock/screen_duotou.py

| 项目 | 内容 |
| --- | --- |
| 文档版本 | v0.5（统计分类变更：非多头独立类，失败仅记日志，待评审） |
| 日期 | 2026-11-02 |
| 依据 | `mystock/req_mystock.md`（v1.0 已确认） |
| 计划产出 | `mystock/screen_duotou.py`（单文件脚本） |

---

## 1. 设计目标

1. 实现需求文档 v1.0 的全部功能需求 FR1~FR7。
2. 单文件脚本，参数集中在脚本顶部，无需额外配置文件。
3. akshare 接口调用集中封装，版本变动时只改一处。
4. 两份 CSV；日志文件可选（LOG_ENABLED），产物可留存多日。

---

## 2. 总体数据流

```
main()
 ├─ 初始化：创建 output/ 目录（log/ 仅 LOG_ENABLED=True 时创建），配置 logging
 ├─ 步骤0  check_trading_day()           # 交易日历预检（FR8）
 ├─ 步骤1  fetch_all_spot()              # 全市场快照，1 次请求
 ├─ 步骤2  pick_top300(spot)             # 沪深过滤 + 剔ST/停牌 + 成交额降序前300
 │           └─ 导出 {date}_top300.csv
 ├─ 步骤3  遍历 top300：fetch_daily_hist() # 限速 0.3s，失败重试 3 次
 ├─ 步骤4  is_duotou(hist)               # 多头排列判定 + FR9 保持天数回溯
 │           └─ 导出 {date}_duotou.csv
 └─ 步骤5  汇总统计（样本/通过/非多头/不足/非运行日，失败仅记日志），退出码返回
```

约束：

- top300 文件在日线遍历之前落盘。日线阶段部分失败时，top300 产物仍在。
- 全程 1 次日历请求、1 次快照请求和约 300 次日线请求，总耗时 2~5 分钟。

---

## 3. 脚本结构与函数划分

| 函数 | 职责 | 对应需求 |
| --- | --- | --- |
| 模块顶部 CONFIG 常量 | 全部可调参数 | 第 5 节配置项 |
| init_dirs_and_logger() | 创建 output/ 目录；LOG_ENABLED=True 时另建 log/ 并配置双通道 logging，默认 False 只建 output/ | FR7 |
| check_trading_day() | 交易日历预检，非交易日退出码 2 | FR8 |
| fetch_all_spot() | 封装 `ak.stock_zh_a_spot_em()`，字段校验 | FR1 |
| pick_top300(spot) | 沪深过滤、剔 ST/停牌、排序取前 N | FR2 |
| fetch_daily_hist(code) | 封装 `ak.stock_zh_a_hist()`，重试与退避 | FR3 |
| calc_ma(closes) | 按窗口计算各均线值 | FR4 |
| is_duotou(hist) | 多头排列判定、边界校验、FR9 保持天数回溯 | FR4、FR5、FR9 |
| export_csv(df, path) | 统一导出格式 | FR6 |
| main() | 流程编排、计数汇总、退出码 | 全部 |

---

## 4. 详细设计

### 4.1 配置区（脚本顶部常量）

| 常量 | 默认值 | 说明 |
| --- | --- | --- |
| TOP_N | 300 | 成交额取前 N 名 |
| MA_WINDOWS | [5, 10, 20, 60, 120] | 均线组合，判定要求从短到长严格递减（决策 8.1 变更） |
| REQUIRE_CLOSE_ABOVE_MA5 | True | 收盘价 > 最短均线（决策 8.5） |
| LOG_ENABLED | False | 日志开关，默认关闭（决策 8.8），控制台始终保留结束摘要 |
| MARKET_PREFIXES | ("60", "68", "00", "30") | 仅保留沪深 A 股（决策 8.3） |
| ADJUST | "qfq" | 前复权 |
| HIST_BARS | 200 | 日线取数根数，≥ max(MA_WINDOWS) + MAX_DUOTOU_LOOKBACK + 20 余量 |
| MAX_DUOTOU_LOOKBACK | 60 | FR9 保持天数回溯上限（交易日） |
| REQUEST_INTERVAL | 0.3 | 日线请求间隔（秒） |
| RETRY_TIMES | 3 | 单只重试次数 |
| OUTPUT_DIR / LOG_DIR | mystock/output、mystock/log | 产物目录 |

均线组合做成参数后，MA 判定不写死条数，按 `MA_WINDOWS` 从短到长逐相邻对比较；5 条均线时生成 4 个比较条件，改为其他组合无需改逻辑。

### 4.2 数据源封装

**check_trading_day()**（FR8、决策 8.7）

- 调用 `ak.tool_trade_date_hist_sina()` 取全量交易日历，仅 1 次。
- 运行日不在日历内：日志明示"非交易日"，退出码 2，不写任何输出。
- 日历接口失败或返回为空：记录 WARNING"交易日历不可用，按交易日继续"，不阻断。
  - 理由：日历偶发滞后时误退出会漏跑一个真实交易日，宁可多跑一次靠 FR5 兜底。

**fetch_all_spot()**

- 调用 `ak.stock_zh_a_spot_em()` 一次。
- 校验必需列：`代码`、`名称`、`最新价`、`涨跌幅`、`成交额`、`换手率`、`流通市值`。缺失时抛 `ValueError`，提示"请检查 akshare 版本"。
- `代码` 列 `astype(str)`，保全前导零。

**fetch_daily_hist(code)**

- 参数：`period="daily"`、`adjust=ADJUST`、`end_date=运行日`、`start_date=运行日 - 340 自然日`。
  - 200 根 K 线约对应 292 自然日，取 340 留余量（节假日、长假）。
- 重试：循环 RETRY_TIMES 次，失败后退避 sleep `0.5 * 2^i` 秒；全部失败返回 `None`。
- 每次请求（含重试前）sleep `REQUEST_INTERVAL`。
- 校验必需列：`日期`、`收盘`。缺失时该股按请求失败处理。

### 4.3 Top300 筛选 pick_top300()

```
keep = 代码前缀 ∈ MARKET_PREFIXES      # 仅沪深A股（决策 8.3）
drop = 名称含 ST / *ST / 退            # 决策 8.2
drop = 成交额缺失 或 成交额 <= 0        # 停牌 / 当日未上市
sort by 成交额 desc → head(TOP_N)
```

- 各类剔除数量计入结束统计（明细见日志开启时）。
- 过滤后不足 TOP_N 时有多少取多少，结束摘要明示实际数量。
- 衍生列 `成交额(亿元)` = 原值 / 1e8，四舍五入 2 位。

### 4.4 多头排列判定 is_duotou()

```
if len(hist) < max(MA_WINDOWS) + 5:
    skip("均线数据不足")            # FR5
    return None
last = hist.iloc[-1]
if last["日期"] != 运行日:
    skip("最新K线非运行日")          # FR5：停牌或数据异常，不用旧K线误判
    return None

ma = {w: closes.tail(w).mean() for w in MA_WINDOWS}   # 数据已在内存，直接取尾窗口均值
conds = [ma[w_short] > ma[w_long] for 相邻窗口对]      # MA5>MA10>MA20>MA60>MA120
if REQUIRE_CLOSE_ABOVE_MA5:
    conds.append(last["收盘"] > min(MA_WINDOWS)对应的MA)
if not conds 全真:     # 非多头排列（数据与日期均正常，仅条件不满足）
    return False, ma, 0

# FR9 保持天数回溯：同一套条件对历史逐日判定
# 逐日均线 = 该日为止的尾窗口均值（截断视图 tail(i+1) 重新计算），与 FR4 同口径
L = 1
cap = min(MAX_DUOTOU_LOOKBACK, len(hist) - max(MA_WINDOWS))   # 回溯深度受取数窗口约束
for i in range(1, cap):
    day = hist.iloc[len(hist) - 1 - i]
    if 按当日收盘、截至该日均线重复 conds 判定 全真:
        L = i + 1
    else:
        break
return True, ma, L
```

要点：

- 数据在内存中，用 `tail(w).mean()` 计算尾窗口均值，不引入 rolling 链式表达式。
- 回溯重算成本低：每只股票最多 60 天 × 4~5 条均线求均值，300 只累计为内存内毫秒级操作，网络与本请求次数不变。

### 4.5 输出 export_csv()

- `df.to_csv(path, index=False, encoding="utf-8-sig")`，Excel 直接打开不乱码。
- `代码` 列保持字符串，避免 `000001` 被读成数字。

| 文件 | 列 |
| --- | --- |
| `{date}_top300.csv` | 代码、名称、最新价、涨跌幅、成交额(亿)、换手率、流通市值(亿)，共 7 列：前三列行情、金额换算亿元、市值换算亿元 |
| `{date}_duotou.csv` | 上表 7 列全部保留，再追加 MA5、MA10、MA20、MA60、MA120、最新交易日、多头天数(日)（均线列按 MA_WINDOWS 动态生成，MA 值为前复权口径、快照价格为实际收盘口径；保持天数整数 ≥1，受 MAX_DUOTOU_LOOKBACK 截断） |

- 当日无多头结果：仍生成仅表头的 `{date}_duotou.csv`。
- 同日重复运行覆盖旧文件。

### 4.6 日志（决策 8.8：默认关闭）

- 配置 `LOG_ENABLED`，默认 `False`。
- 关闭时（默认）：不建 `log/`、不写日志文件；控制台只输出一行结束摘要（四类计数与文件路径），ETA/WARNING/堆栈均不打印。
- 开启时：logging 双通道，WARNING 级以上进 `log/{date}.log`（含异常堆栈），INFO 进度（每 50 只）同步进控制台。
- 结束统计无条件打印（关闭时也生效），保证 `样本 = 通过 + 非多头 + 不足 + 非运行日 + 失败` 可核账；其中失败仅记日志，不打印于控制台摘要。

### 4.7 main 流程与退出码

| 退出码 | 场景 |
| --- | --- |
| 0 | 正常结束（无论通过多少只，只要流程走完） |
| 1 | 快照请求失败或必需字段校验失败（FR1） |
| 2 | 非交易日退出（FR8，正常行为） |

top300 文件在步骤 3 之前落盘；日线遍历失败不影响已落盘产物。

---

## 5. 异常与容错矩阵

| 异常 | 处理 | 对应 |
| --- | --- | --- |
| 快照请求失败 | 退出码 1，控制台明示原因（日志开启时写入） | FR1 |
| 交易日历接口失败 | WARNING 不阻断，继续筛选流程 | FR8 |
| 快照必需字段缺失 | 提示"请检查 akshare 版本"，退出码 1 | 第 6 节 |
| 日线重试 3 次仍失败 | 跳过该股，WARNING，计入失败（仅日志） | FR3 |
| 日线字段缺失 | 同请求失败处理，计入 D | FR5 |
| K 线不足 / 非运行日 | 跳过，计入 B / C | FR5 |
| 过滤后不足 TOP_N | 有多少取多少，日志明示 | FR2 |
| 非交易日运行 | 正常由 FR8 预检退出码 2；若日历接口同时不可用则兜底进入筛选，大量计入 C 并在结束摘要明示 | FR8、第 5 节 |
| 目录不存在 | 自动创建 | 第 6 节 |

---

## 6. 运行期产物

```
mystock/
├── screen_duotou.py
├── output/{YYYYMMDD}_top300.csv
├── output/{YYYYMMDD}_duotou.csv
└── log/{YYYYMMDD}.log
```

---

## 7. 调度设计（决策 8.6）

Linux cron 无内建交易日历，缩水方案为周一至周五固定触发：

```
30 15 * * 1-5 cd /home/newbbu/myspace/myapp && /usr/bin/python3 mystock/screen_duotou.py >> mystock/log/cron.log 2>&1
```

非交易日正常由 FR8 直接退出（退出码 2）；日历接口不可用时兜底进入筛选并大量跳过，不报错。

---

## 8. 与需求文档对照与增强项（首版不做）

| # | 增强项 | 说明 |
| --- | --- | --- |
| 1 | xlsx 输出 | 复用导出函数追加 |
| 2 | 多周期空头/多头扩展 | 周线、60 分钟级别 |

---

## 9. 测试要点（对照验收标准）

| # | 用例 | 期望 | 验收对照 |
| --- | --- | --- | --- |
| 1 | 收盘后手动运行 | 两份 CSV 生成，字段齐全，代码保留前导零 | 验收 1 |
| 2 | 统计核对 | 控制台结束摘要中 通过+非多头+不足+非运行日 = 样本数（失败计入日志） | 验收 2 |
| 3 | 断网运行 | 退出码 1，不产生半截文件 | 验收 3 |
| 4 | 部分日线失败 | 流程继续，两份文件仍生成，失败计入 D | 验收 4 |
| 5 | 同日二次运行 | 覆盖两份文件，不报错 | 验收 5 |
| 6 | 决策 8.2/8.3 核对 | 结果无 ST 名称、无 60/68/00/30 以外前缀 | 验收 1 |
| 7 | 非交易日运行（测试时可临时注入日历数据模拟） | 退出码 2，控制台明示，无输出文件 | FR8、验收 6 |
| 8 | LOG_ENABLED 开关核对 | 默认 False：无 log/ 目录与日志文件，控制台仅结束摘要；改 True 后有完整日志 | FR7、决策 8.8 |
| 9 | 保持天数抽验 | 随机抽 2 只结果股，人工核对连续多头天数与 CSV 一致；临界股（恰在 MA 交叉附近）优先抽 | FR9、验收 7 |

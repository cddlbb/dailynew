# AGENTS.md

## 项目结构

```
myapp/
├── AGENTS.md                  # 本文件：项目地图
├── mystock/
│   ├── req_mystock.md         # 需求文档（v1.3 已确认）
│   ├── design_mystock.md      # 设计文档（v0.4 待评审）
│   ├── screen_duotou.py       # 主脚本（已实现）
│   ├── test_screen_duotou.py  # 判定逻辑自检
│   └── (output/, log/ 运行期生成)
```

## 目录说明

- `mystock/`：A股盘后选股。用 AkShare 取沪深 A 股快照，筛成交额 Top 300，再筛日线多头排列。技术方案见对应设计文档。

## 文档索引

| 文档 | 路径 | 说明 |
| --- | --- | --- |
| 需求文档 | `mystock/req_mystock.md` | Top300 + 多头排列筛选，v1.3 已确认（2026-11-02，含 FR8 日历预检、FR9 保持天数、CSV 列定义） |
| 设计文档 | `mystock/design_mystock.md` | 函数划分、数据流、判定算法、容错矩阵、调度示例，v0.4 待评审 |

## 入口命令

- `python mystock/screen_duotou.py`（交易日收盘后运行，非交易日退出码 2）
- 自检：`python mystock/test_screen_duotou.py`（无网络依赖）

## 运行环境需求

- Python 3.9+
- 依赖：akshare、pandas

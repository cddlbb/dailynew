# AGENTS.md

## 项目结构

```
myapp/
├── AGENTS.md                  # 本文件：项目地图
├── mystock/                   # A股盘后选股脚本
│   ├── req_mystock.md         # 需求文档
│   └── (output/, log/ 运行期生成)
```

## 目录说明

- `mystock/`：A股盘后选股。用 AkShare 取全市场快照，筛成交额 Top 300，再筛日线多头排列。技术方案见对应需求文档。

## 文档索引

| 文档 | 路径 | 说明 |
| --- | --- | --- |
| 需求文档 | `mystock/req_mystock.md` | Top300 + 多头排列筛选，触发方式、判定规则、输出与验收标准 |

## 入口命令

- 待实现：`python mystock/screen_duotou.py`（需求确认后实现）

## 运行环境需求

- Python 3.9+
- 依赖：akshare、pandas

# Trading Knowledge Base · 五书投研与量化知识库

一个融合 **量价关系 × 箱体波动 × 缠论 108 课 × 期权策略 × 海龟法则** 的离线投研知识库与量化实战工具集，包含交互式 Web 知识库、五本经典交易著作的结构化总结、Python 量化分析引擎以及可直接加载到 TradingView 的 Pine Script v5 指标脚本。

---

## 核心内容

### 1. 五书结构化知识库与完整总结
| 体系 | 原著 | 完整总结文档 | 原始提取目录 |
| --- | --- | --- | --- |
| **量价关系** | 《量价关系操作要诀》（黄韦中） | [全书完整总结.md](全书完整总结.md) | `chunks/`、`extracted/` |
| **箱体理论** | 《股价波动原理与箱体理论》（黄韦中） | [股价波动原理与箱体理论完整总结.md](股价波动原理与箱体理论完整总结.md) | `box_book/` |
| **缠论 108 课** | 《缠中说禅教你炒股票 108 课》 | [缠中说禅教你炒股票108课完整总结.md](缠中说禅教你炒股票108课完整总结.md) | `chanlun_book/` |
| **期权策略** | 《期权投资策略（第 4 版）》（麦克米伦） | [期权投资策略完整总结.md](期权投资策略完整总结.md) | `options_book/` |
| **海龟法则** | 《海龟交易法则（珍藏版）》（柯蒂斯·费思） | [海龟交易法则完整总结.md](海龟交易法则完整总结.md) | `turtle_book/` |

### 2. 交互式离线 Web 知识库
- 入口文件：`index.html`（依赖同目录下的 `kb_data.js`、`chanlun_lessons_data.js`）
- 无需后端服务，直接双击或在浏览器中打开即可检索五书核心章节、指标公式、经典案例、术语表与缠论 108 课原文精要，支持浅色 / 深色主题切换。

### 3. Python 量化分析引擎
配套示例数据：`aapl_sample.csv`、`msft_sample.csv`、`amd_sample.csv`（支持任意包含 `Date/Open/High/Low/Close/Volume` 中英文列名的日线 CSV）。

- **`volume_price_indicators.py`**：量价关系指标计算库，包含黄金螺旋测幅、N 型杠杆测量、黄金分割回档与完整量价分析流水线。
- **`box_theory_analytics.py`**：自动股票箱体识别、五大停损停利防守位、N 型/堆箱/叠箱双测幅系统、哈兹法则 10% 惯性买卖通道、制式取箱法与风险报酬比校验（`RR >= 200%`）。
- **`chanlun_analytics.py`**：零第三方依赖的纯标准库缠论结构引擎，覆盖 K 线包含处理、顶底分型强弱分级、老笔/新笔、特征序列线段、笔中枢 `[ZD, ZG]`、MACD(12,26,9) 面积/峰值背驰及一/二/三类买卖点判定。
- **`options_analytics.py`**：历史波动率（HV10/20/60/100）、Black-Scholes-Merton 定价与五大希腊字母（Delta/Gamma/Theta/Vega/Rho）、IV 牛顿迭代反推、多腿期权策略盈亏测算与量价状态匹配建议。
- **`turtle_analytics.py`**：真实波幅 TR 与海龟 20 日 N 值（ATR）、Unit 头寸规模计算、回撤 10% 缩容 20% 风控法则、系统 1/2 突破信号、0.5N 金字塔加仓、2N/0.5N 止损与绩效指标（E-Ratio / CAGR / MAR / R-Cubed）。

### 4. TradingView Pine Script v5 实战指标
- **`tradingview_chanlun_indicator.pine`**：缠中说禅 108 课分型/笔/中枢与三类买卖点系统
  - 自动绘制合并 K 线后的严格笔/新笔、实时未完成延伸虚线笔及 `[ZD, ZG]` 中枢阴影框；
  - 结合 MACD 面积与峰值背驰自动识别 1/2/3 类买卖点，支持在图上直接标注 **`CALL` / `PUT`**；
  - 右下角内置实时缠论结构诊断看板（走势结构、最新笔、分型、当前中枢、现价相对中枢位置与信号状态）。
- **`tradingview_box_indicator.pine`**：黄韦中量价 × 箱体实战系统
  - 自动切分动态股票箱体并标注堆箱/N 型目标与 C/D 防守线；
  - 集成 `10 / 21 / 65` 均线与次日扣抵标记、哈兹 10% 惯性通道、八级量比及右上角实时诊断看板。

---

## 目录结构

```text
Trading-Knowledge-Base/
├── index.html                           # 五书交互式 Web 知识库主页面
├── kb_data.js / kb_data.json            # 五书合并结构化知识库数据
├── chanlun_lessons_data.js              # 缠论 108 课前端数据
├── volume_price_indicators.py           # 量价关系指标引擎
├── box_theory_analytics.py              # 箱体理论量化分析引擎
├── chanlun_analytics.py                 # 缠论纯标准库量化结构引擎
├── options_analytics.py                 # 期权定价/希腊字母/策略匹配引擎
├── turtle_analytics.py                  # 海龟交易法则仓位与回测引擎
├── tradingview_chanlun_indicator.pine   # TradingView 缠论 CALL/PUT 指标 (Pine v5)
├── tradingview_box_indicator.pine       # TradingView 量价×箱体指标 (Pine v5)
├── build_kb_data.py                     # 单书知识库构建脚本
├── merge_multibook_kb.py                # 五书知识库合并与汇总脚本
├── export_summary_md.py                 # Markdown 总结导出脚本
├── aapl_sample.csv / msft_sample.csv / amd_sample.csv  # 示例行情数据
├── 全书完整总结.md                       # 《量价关系操作要诀》完整总结
├── 股价波动原理与箱体理论完整总结.md     # 《股价波动原理与箱体理论》完整总结
├── 缠中说禅教你炒股票108课完整总结.md    # 《缠中说禅教你炒股票108课》完整总结
├── 期权投资策略完整总结.md               # 《期权投资策略》完整总结
├── 海龟交易法则完整总结.md               # 《海龟交易法则》完整总结
├── chunks/ & extracted/                 # 量价书分块与结构化提取数据
├── box_book/                            # 箱体理论 OCR 与提取数据
├── chanlun_book/                        # 缠论 108 课语料、图示与提取数据
├── options_book/                        # 期权投资策略 OCR 与提取数据
└── turtle_book/                         # 海龟交易法则章节、图示与提取数据
```

---

## 快速开始

### 1. 打开 Web 知识库
直接用浏览器打开项目根目录下的 `index.html`，或启动一个本地静态服务器：

```bash
python -m http.server 8000
# 浏览器访问 http://localhost:8000
```

### 2. 运行 Python 量化分析脚本
`chanlun_analytics.py` 与 `turtle_analytics.py` 仅使用 Python 标准库；其余脚本依赖 `numpy` 与 `pandas`：

```bash
pip install numpy pandas

# 量价分析示例
python volume_price_indicators.py aapl_sample.csv

# 箱体理论分析示例
python box_theory_analytics.py aapl_sample.csv

# 期权波动率与策略匹配示例
python options_analytics.py aapl_sample.csv
```

### 3. 在 TradingView 中加载 Pine Script 指标
1. 登录 [TradingView](https://www.tradingview.com/chart/) 并打开任意标的行情图；
2. 点击底部面板的 **Pine Editor**；
3. 复制 `tradingview_chanlun_indicator.pine` 或 `tradingview_box_indicator.pine` 的全部代码粘贴到编辑器中；
4. 点击 **Save（保存）** → **Add to chart（添加到图表）** 即可实时查看缠论笔、中枢、`CALL` / `PUT` 买卖点或量价箱体结构。

---

## 免责声明

本仓库所有资料、量化脚本与 TradingView 指标仅用于交易理论学习、投研复盘与技术分析研究，**不构成任何投资建议**。市场有风险，交易需谨慎。

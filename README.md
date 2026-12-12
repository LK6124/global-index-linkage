# 全球六大指数联动看板 · 20 年归一化走势

伦敦金、布伦特原油、美元指数、美债、道琼斯、纳斯达克 —— 六个指数统一归一化到同一天同一根起点线（=100），
放在同一张图上直接比较谁强谁弱，并给出滚动 60 日相关性与相关性矩阵，观察它们之间的联动结构如何随市场环境变化。

![preview](https://raw.githubusercontent.com/LK6124/global-index-linkage/main/docs/preview.png)

## 在线查看

- 电脑 / 手机浏览器打开：**https://lk6124.github.io/global-index-linkage/**
- 手机可以「添加到主屏幕」，当成一个 App 用。

## 图上能看到什么

| 模块 | 说明 |
| --- | --- |
| 六大指数归一化走势 | 六条曲线同为起点的相对涨幅，同图比较强弱；支持 20 年 / 10 年 / 5 年 / 1 年 / 今年 切换与对数轴 |
| 滚动 60 日相关性 | 6 组关键配对的日收益率相关系数随时间的漂移，看「抱团」与「避险」切换 |
| 相关性矩阵 | 全区间与近一年两张热力图对照，一眼看出关系是否变了 |
| 区间统计 | 基期值、最新值、累计涨幅、年化收益、年化波动、历史最大回撤 |

## 数据口径

| 指数 | 数据源 | 代理 |
| --- | --- | --- |
| 伦敦金 | 新浪财经 · 全球期货日线 XAU | 伦敦金现货 |
| 布伦特原油 | EIA 官方 Europe Brent Spot (RBRTE) 日报 | 布伦特现货，近期以期货接续 |
| 美元指数 | 新浪财经 · 外汇日线 DINIW | ICE 美元指数 |
| 美债指数 | 新浪财经 · 美股日线 TLH | iShares 10–20 年期美国国债 ETF 价格 |
| 道琼斯 | 新浪财经 · 美股日线 .DJI | 道琼斯工业平均 |
| 纳斯达克 | 新浪财经 · 美股日线 .IXIC | 纳斯达克综合 |

- 归一化基期取「六条序列都有数据的第一个共同交易日」，保证所有曲线从同一天、同一点位（=100）出发。
- 美债用 TLH 价格而非票息再投资总回报，因此长期收益会被低估（票息未计入）；仅用于比较**走势与联动**，不宜当作债券总回报。
- 布伦特为现货价，与期货存在期现价差，接续处已做比例对齐。

> 数据仅供研究与观察，不构成任何投资建议。

## 自动更新

`.github/workflows/update.yml` 每天 UTC 23:10（美东收盘后）自动运行：

```
python fetch_data.py          # 抓取六条指数 → 生成 docs/data.json
git commit & push            # 有变化才提交，GitHub Pages 随之刷新
```

也可以在仓库 Actions 页面点 **Run workflow** 手动立即更新一次。只依赖 Python 标准库，无需任何 API Key。

## 本地运行

```bash
python fetch_data.py                                   # 重新抓数据，生成 docs/data.json
python -m http.server 8765 --directory docs            # 本地预览 http://127.0.0.1:8765
```

## 结构

```
fetch_data.py                 抓取 + 归一化 + 统计 + 写 data.json
docs/index.html               单文件看板（无构建、无框架）
docs/data.json                生成的数据（每日由 Actions 刷新）
docs/vendor/echarts.min.js    图表库本地化，离线可用
.github/workflows/update.yml  每日自动更新
```

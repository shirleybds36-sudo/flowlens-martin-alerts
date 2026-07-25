# FlowLens 美股资金雷达

一个每天美股收盘后自动更新的研究型 dashboard。它把 Martin 的低风险回调框架量化为市场环境、平台突破、第一次回调、触发参考价和结构止损提醒。

## Martin 提醒系统

- 根据 SPY / QQQ 的 21、50 EMA、股票池结构宽度和 VIX 划分进攻、谨慎、防守。
- 将候选分为接近突破、等待第一次回调、回调形成中和临近触发。
- 要求日均成交额至少 5,000 万美元、ADR 至少 3.5%，结构止损距离不超过 5%。
- 突破回调确认 K 线高点作为触发参考；近期结构低点与 21 EMA 作为止损参考。
- 系统不连接券商、不自动交易。

## 重要说明

“资金流”是公开 OHLCV 行情推导出的量价代理指标，不是交易所逐笔主动买卖资金，也不代表确定的未来收益。评分只用于安排研究优先级，不构成买卖建议。

## 本地运行

```bash
python -m pip install -r requirements.txt
python scripts/update_data.py
npm install
npm run dev
```

## GitHub Pages

推送到 `main` 后，在仓库 **Settings → Pages → Build and deployment** 中把 Source 设为 **GitHub Actions**。工作流会在每个美股交易日的 22:30 UTC 运行，也可以在 Actions 页面手动运行。

如需扩大股票池，编辑 `scripts/update_data.py` 中的 `UNIVERSE`。关注列表保存在当前浏览器，不会上传。

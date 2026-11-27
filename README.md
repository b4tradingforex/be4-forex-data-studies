# Be4TradingForex: forex data studies (code + results)

Open code and aggregate results behind the data studies published on
[be4tradingforex.com](https://www.be4tradingforex.com), a free forex education site.
We test popular trading ideas on historical data and publish the numbers, including the ones that don't look good.

Each folder holds the script we ran and the summary results it produced.
Raw price data is **not** included (third-party licenses); the download scripts show where it comes from.

| # | Study | Data | Headline result | Article |
|---|---|---|---|---|
| 01 | How much does forex move on NFP day? | HistData 1-minute bars, 55 releases 2022-2026 | EUR/USD range in the first 5 minutes: 42.7 pips vs 6.4 on a normal day (6.7x) | [NFP data study](https://www.be4tradingforex.com/nfp-forex-data-study/) |
| 02 | Spreads around the 5 PM ET rollover | HistData tick bid/ask, Oct 2026 | EUR/USD spread about 0.2 pips in normal hours vs 4.6 pips at the 5 PM ET rollover (23x) | [5 PM spread study](https://www.be4tradingforex.com/forex-spreads-5pm-et-study/) |
| 03 | Indicator signals on EUR/USD 4-hour bars | 1-minute bars 2022-2026 | RSI divergence right 61.4% of the time after 24 h (101 signals); SuperTrend (10, 3) won 36.7% of 207 trades | [RSI divergence](https://www.be4tradingforex.com/rsi-divergence-forex/), [stochastic](https://www.be4tradingforex.com/stochastic-oscillator-forex/), [ADX](https://www.be4tradingforex.com/adx-indicator-forex/), [MA crossover](https://www.be4tradingforex.com/moving-average-crossover-strategy/), [SuperTrend](https://www.be4tradingforex.com/supertrend-indicator-forex/) |
| 04 | Strategy backtests | Daily bars 2005-2026, 1-minute bars 2022-2026 | Turtle System 1 on EUR/USD: 133 trades, 29.3% winners, -8.2R; RSI(2) mean reversion: 63.2% winners but about 0 pips per trade | [Turtle rules](https://www.be4tradingforex.com/turtle-trading-rules-forex/), [mean reversion](https://www.be4tradingforex.com/mean-reversion-strategy-forex/), [pin bar](https://www.be4tradingforex.com/pin-bar-strategy-forex/), [grid trading](https://www.be4tradingforex.com/grid-trading-forex/) |
| 05 | Kelly sizing, supply and demand zones | Simulation (10,000 paths); 4-hour bars | Full Kelly: 99.9% of paths hit a 50% drawdown; first retests of zones reached target first 55.8% vs 46.4% for random levels | [Kelly criterion](https://www.be4tradingforex.com/kelly-criterion-forex/), [supply and demand](https://www.be4tradingforex.com/supply-and-demand-zones-forex/) |
| 06 | Safe-haven currencies in stock sell-offs | Daily closes, six S&P 500 sell-offs 2016-2025 | USD and JPY gained in 4 of 6; CHF and gold in 2 of 6; AUD in none | [Safe havens](https://www.be4tradingforex.com/safe-haven-currencies/) |
| 07 | Does crowded positioning reverse? | CFTC Traders in Financial Futures, 2015-2026 | After crowded shorts, the euro rose over 12 weeks 37% of the time vs 48% normally | [Market sentiment](https://www.be4tradingforex.com/forex-market-sentiment/) |

## Method rules used in every study
- Time stamps in New York time; daily bars start at 5 PM ET.
- Signals are taken at the close of the bar where they are known (no look-ahead).
- Costs and slippage are stated in each article; results are not trading advice.

## Run it
```
pip install -r requirements.txt
python 01-nfp-day-moves/download_m1.py     # downloads HistData 1-minute files into raw_m1/
python 01-nfp-day-moves/analyse_nfp.py
```
Studies 03-05 read the same 1-minute files (set `RAW_M1` to another folder if needed).

## License
- Code: MIT.
- Results (`*.json`) and tables: CC BY 4.0. Cite as "Be4TradingForex data study" with a link to the article.

Forex trading carries a high risk of loss. Nothing here is investment advice.

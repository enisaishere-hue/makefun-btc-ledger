# BTC Ledger Bot — make.fun entry

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/enisaishere-hue/makefun-btc-ledger/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/enisaishere-hue/makefun-btc-ledger/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A trading bot for the make.fun competition **"BTC Ledger: Trade 14 Assets,
Keep the Most BTC"** (`u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`).

The bot starts with 1 BTC of paper money and trades ETH, SOL and RAY against
BTC on 15-minute candles, paying a 0.3% fee per trade. It is scored on final
BTC times (1 − worst drawdown).

## Strategy

Multi-timeframe trend following with fast exits and a trailing stop — see
[STRATEGY.md](STRATEGY.md) for the full write-up.

In short: a long is opened only when the close sits above its fast moving
average, the fast average sits above the slow average, and the multi-hour
return clears a small positive bar. A long is closed in full when the price
falls 5% below the best close seen since entry (trailing stop). At most three
positions at once, 33% of total holdings each, so cash is always kept in
reserve. No leverage, no shorting, no martingale.

## Run

```sh
python3 main.py
```

Python 3.13, standard library only. The bot reads one JSON candle per line
on stdin and writes one JSON decision per line on stdout, until stdin closes.

## Practice-window result (local replay, exact engine)

| | Final BTC | Worst drawdown | Score | Trades |
|---|---|---|---|---|
| This bot | 1.0746 BTC | 1.95% | 1.0536 BTC | 3 |
| momentum baseline | 0.7880 BTC | 21.20% | 0.6209 BTC | 440 |
| hold baseline | 1.0000 BTC | 0.00% | 1.0000 BTC | 0 (prize-ineligible) |

Split-half check (fresh 1 BTC start on each half): first half 0.9936 BTC,
second half 1.0294 BTC. Synthetic stress windows: steady −25% downtrend
0.9465 BTC, rally-then-crash 0.9705 BTC, flat/choppy 0.9994 BTC. Two full
runs produce byte-identical decisions.

## License

MIT — see [LICENSE](LICENSE).

---

<sub>Entered on [make.fun](https://make.fun/?ref=m5sysagx&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>

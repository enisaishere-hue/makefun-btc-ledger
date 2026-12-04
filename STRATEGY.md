# Strategy — BTC Ledger bot

## The game

The bot starts with 1 BTC of paper money and trades ETH, SOL and RAY against
BTC on 15-minute candles. Every trade pays a 0.3% fee and fills at the next
candle's open. Score = final BTC × (1 − worst drawdown), computed from exact
integers. The final window (11–14 Dec 2026) is recorded *after* entries close,
so the bot is graded on data that does not exist yet: the strategy must be
general, not fitted to the practice window.

Two facts from the practice window (1–4 Dec 2026) shaped the design:

1. **The one-candle momentum baseline destroys itself.** It trades 440 times
   in 288 steps, finishes at 0.788 BTC with a 21.2% drawdown, score 0.621.
   Per-candle noise (~0.3–0.45%) is the same size as the fee, so fast signals
   just churn. Any strategy that trades often loses to fees alone.
2. **All three assets drift up together.** ETH +9.5%, SOL +7.1%, RAY +9.9%
   against BTC over the practice window, mostly in the second half, and their
   returns correlate 0.49–0.78. There is no diversification to harvest here —
   the three assets are one bet on "alts vs BTC" — so the edge is *when* to
   be in, *how much*, and *when to get out*.

## How the bot decides

Per asset, independently, on each 15-minute candle close:

**Enter a long** (buy 33% of total holdings) only when all three hold:

- the close is above its 8-candle (2 h) moving average;
- the 8-candle average is above its 96-candle (24 h) average;
- the close is at least 1.00% above the close 16 candles (4 h) ago.

The 24-hour slow average is the main filter: the bot does nothing for the
first day while it builds history, and it only buys into a trend that has
already lasted a day. The 4-hour momentum bar keeps it out of flat chop.

**Exit a long** (sell 100% of the position) when the close falls 5.00% below
the best close seen since entry — a trailing stop. There is deliberately no
average-cross exit: in testing, average-cross exits whipsawed in downtrends
(exit, re-enter, exit again) and scored worse than the trailing stop alone.

**Position limits:** at most three positions at once (one per asset), 33% of
total holdings each, so at most 99% is ever invested and cash is kept in
reserve. No pyramiding into an asset already held. After an exit, the same
asset cannot be re-entered for 4 candles. No new entries in the last 8 steps
of the window (an order decided on the last step never fills, and a
one-candle gamble at the end is pure noise).

**What the bot does not do:** no shorting (the rules do not allow it), no
leverage, no martingale, no prediction of the next candle, no fitted
thresholds per asset. All five parameters are round numbers, identical for
all three assets, and the strategy was checked on both halves of the practice
window separately and on synthetic downtrend / rally-then-crash / flat
windows before being chosen.

## Bookkeeping

The bot keeps its own ledger (BTC balance, quantities, pending orders)
mirroring the replay engine exactly, so it never asks for a buy it cannot
afford and always knows what it holds. A pending order is observed as filled
when the asset's next line arrives exactly one step later, at that line's
open; a later line means the order was rejected. All comparisons are exact
integer arithmetic (cross-multiplied); there is no floating point anywhere,
no randomness, and no wall-clock or network use — two runs decide identically
on every line.

## Practice-window result (local replay, exact engine)

| | Final BTC | Worst drawdown | Score | Trades |
|---|---|---|---|---|
| **This bot** | **1.0746 BTC** | **1.95%** | **1.0536 BTC** | **3** |
| momentum baseline | 0.7880 BTC | 21.20% | 0.6209 BTC | 440 |
| hold baseline | 1.0000 BTC | 0.00% | 1.0000 BTC | 0 (prize-ineligible) |

Split-half check (fresh 1 BTC start on each half): first half 0.9936 BTC,
second half 1.0294 BTC — the strategy loses almost nothing in the flat half
and captures the rally in the second. Synthetic stress windows: steady −25%
downtrend 0.9465 BTC, rally-then-crash 0.9705 BTC, flat/choppy 0.9994 BTC.

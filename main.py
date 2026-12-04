# BTC Ledger bot: multi-timeframe trend following with fast exits and a trailing stop.
#
# Protocol (agent-fun/btc-ledger/v1): one JSON candle line in per asset per
# 15-minute step (ETH, SOL, RAY, prices in pBTC per unit), one JSON decision
# out per line: {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N},
# N a whole number 20..100. A decision fills at the asset's next candle open
# with a 0.3% fee. Score = final BTC x (1 - worst drawdown), exact integers.
#
# Strategy (see STRATEGY.md for the full write-up):
#   * Per asset, keep the history of closes. A long is opened only when the
#     trend is up on two timeframes at once: the close sits above its fast
#     moving average, the fast average sits above the slow average, and the
#     multi-hour return clears a small positive bar.
#   * A long is closed in full as soon as the price falls a fixed trailing
#     distance (5%) below the best close seen since entry. No average-cross
#     exit: in testing, average-cross exits whipsawed in downtrends (exit,
#     re-enter, exit again) and scored worse than the trailing stop alone.
#   * At most MAX_POS positions at once, each BUY_PCT percent of total
#     holdings, so cash (BTC) is always kept in reserve and a single bad
#     asset cannot sink the run. No pyramiding, no re-entry for a short
#     cooldown after an exit, no new entries in the last few steps.
#   * All comparisons are exact integer arithmetic (cross-multiplied), so
#     there is no floating point anywhere and two runs decide identically.
#
# The bot also keeps its own ledger (BTC balance, quantities, pending
# orders) mirroring the replay engine exactly, so it never asks for a buy
# it cannot afford and always knows what it holds. A pending order is
# observed as filled when the asset's next line arrives exactly one step
# later, at that line's open; a later line means the order was rejected.
#
# Laid out like an entrant's repository: the grader runs
# `python3 -P -s /bot/main.py` with this directory mounted at /bot.
# Python 3.13, standard library only, no imports beyond json/sys.

import json
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
FEE_BPS = 30
BPS = 10_000

# --- Strategy parameters (tuned on the practice window, few and round) ---
FAST_N = 8        # fast average length, candles (2 h)
SLOW_N = 96       # slow average length, candles (24 h)
MOM_N = 16        # momentum lookback, candles (4 h)
MOM_BPS = 100     # entry needs close above close[MOM_N] by this much (1.00%)
TRAIL_BPS = 500   # exit when close falls this far below the entry peak (5.00%)
BUY_PCT = 33      # percent of total holdings per new position
MAX_POS = 3       # at most this many assets held at once
COOLDOWN = 4      # candles to wait before re-entering an asset after an exit
STOP_ENTRY_STEP = 280  # no new entries from this step index on (288 steps total)
EXIT_MODE = 2     # 0: fast-average break or trailing stop; 1: slow-average
                  # break or trailing stop; 2: trailing stop only

HOLD = {"action": "hold"}


class AssetState:
    __slots__ = ("closes", "qty", "pending", "peak", "cool_until")

    def __init__(self):
        self.closes = []      # closes, oldest first, ints (pBTC)
        self.qty = 0          # units held, in 10^-12 units (0 until a buy fills)
        self.pending = None   # (side, t, amount) amount: spend pBTC for buy, qty for sell
        self.peak = 0         # best close since entry, pBTC (0 when flat)
        self.cool_until = -1  # step index before which no re-entry


def after_fee(x):
    return (x * (BPS - FEE_BPS)) // BPS


class Bot:
    def __init__(self):
        self.btc = PBTC            # BTC balance, pBTC
        self.assets = {}           # asset -> AssetState
        self.step = -1             # index of the current step
        self.last_t = None         # close time of the current step

    def state(self, asset):
        s = self.assets.get(asset)
        if s is None:
            s = AssetState()
            self.assets[asset] = s
        return s

    def equity(self):
        """Total holdings E: BTC balance plus every position at its latest
        close. A pending buy's spend is still inside self.btc, exactly as
        the engine counts it, so it is not added twice."""
        e = self.btc
        for s in self.assets.values():
            if s.qty > 0:
                e += (s.qty * s.closes[-1]) // PBTC
        return e

    def open_positions(self):
        return sum(1 for s in self.assets.values() if s.qty > 0 or
                   (s.pending is not None and s.pending[0] == "buy"))

    def observe_fill(self, s, asset, t, open_):
        """Apply the pending order for this asset, if its fill is due on
        this line (its candle is exactly one step after the decision)."""
        p = s.pending
        if p is None:
            return
        s.pending = None
        if t != p[1] + STEP_MS:
            return  # no candle at the next step: rejected, nothing changed
        if p[0] == "buy":
            q = (after_fee(p[2]) * PBTC) // open_
            if q > 0:
                self.btc -= p[2]
                s.qty += q
                s.peak = s.closes[-1]
        else:
            gross = (p[2] * open_) // PBTC
            self.btc += after_fee(gross)
            s.qty -= p[2]
            if s.qty <= 0:
                s.qty = 0
                s.peak = 0

    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
        if not isinstance(asset, str) or type(t) is not int:
            return HOLD
        if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
                and isinstance(close, str) and close.isascii() and close.isdigit()):
            return HOLD
        if len(open_) > 20 or len(close) > 20:
            return HOLD
        if self.last_t is None or t != self.last_t:
            self.step += 1
            self.last_t = t
        o, k = int(open_), int(close)
        s = self.state(asset)
        self.observe_fill(s, asset, t, o)
        s.closes.append(k)
        if s.qty > 0 and k > s.peak:
            s.peak = k

        closes = s.closes
        n = len(closes)
        if n < max(SLOW_N, MOM_N + 1):
            return HOLD

        sum_fast = sum(closes[-FAST_N:])
        sum_slow = sum(closes[-SLOW_N:])
        # close above fast average  <=>  k * FAST_N > sum_fast
        above_fast = k * FAST_N > sum_fast
        # fast average above slow average  <=>  sum_fast * SLOW_N > sum_slow * FAST_N
        fast_above_slow = sum_fast * SLOW_N > sum_slow * FAST_N
        # momentum: close above the close MOM_N candles ago by MOM_BPS
        mom_up = k * BPS > closes[-MOM_N - 1] * (BPS + MOM_BPS)

        if s.qty > 0:
            # Exit in full on a trend break (fast or slow average, per
            # EXIT_MODE) or a trailing-stop hit.
            trail_hit = k * BPS < s.peak * (BPS - TRAIL_BPS)
            above_slow = k * SLOW_N > sum_slow
            if EXIT_MODE == 0:
                trend_broken = not above_fast
            elif EXIT_MODE == 1:
                trend_broken = not above_slow
            else:
                trend_broken = False
            if trend_broken or trail_hit:
                e = self.equity()
                want = (e * 100) // 100
                q = (want * PBTC) // k
                if q <= 0:
                    return HOLD
                sell_q = s.qty if q >= s.qty else q
                s.pending = ("sell", t, sell_q)
                s.cool_until = self.step + COOLDOWN
                return {"action": "sell", "pct": 100}
            return HOLD

        if s.pending is not None:
            return HOLD
        if self.step >= STOP_ENTRY_STEP:
            return HOLD
        if self.step < s.cool_until:
            return HOLD
        if self.open_positions() >= MAX_POS:
            return HOLD
        if above_fast and fast_above_slow and mom_up:
            e = self.equity()
            spend = (e * BUY_PCT) // 100
            waiting = 0
            for a in self.assets.values():
                if a.pending is not None and a.pending[0] == "buy":
                    waiting += a.pending[2]
            if spend > self.btc - waiting:
                return HOLD
            s.pending = ("buy", t, spend)
            return {"action": "buy", "pct": BUY_PCT}
        return HOLD


def main():
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()

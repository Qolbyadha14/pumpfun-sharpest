"""Selective Pump.fun paper-trading bot (agent-fun/replay/v2).

Protocol shape: the harness sends one hello line, then one batch per slot;
this bot answers every batch with its orders for that slot.  Orders decided
on a slot fill two slots later, so every rule below is written for a stale
price, not the price on screen.

Strategy, in one paragraph: most new Pump.fun coins are losers, so selection
is the whole game.  The main sleeve only buys a coin in its first 40 slots
when it already looks like a crowd rather than a trap -- at least six
distinct buyers, no sells yet, the creator's own buy at most 1.5 SOL and
never sold, no single buyer above 45% of buy flow, real reserves at least
2.5 SOL, and the price still within 1.3x of launch (early, not chasing).
Stake is small (0.04 SOL, further capped by the 1%-of-real-reserve order
cap).  Exits are mechanical: stop -9%, take profit +18%, a 5% trailing stop
once up 15%, out immediately if the creator sells, a 60-slot stale exit
when flat, and a 250-slot hard time stop.  A second, tiny-stake filler
sleeve exists only to keep pace toward the 20-coin round-trip guardrail:
if the traded-coin count falls behind a 27-coin pace over an assumed
100k-slot window, progressively looser filters may spend 0.011-0.012 SOL
(the guardrail minimum is 0.01) so the entry never ranks below every
guardrail-meeting bot for want of a few coins.

Deterministic, standard library only, no network, no clock, no randomness.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402  (after the sys.path line: -P leaves the script dir off sys.path)

SOL = makefun_bot.LAMPORTS_PER_SOL

# --- main sleeve entry filters -------------------------------------------
MAX_AGE_SLOTS = 40            # only buy in a coin's first 40 slots
MIN_TRADES = 6                # at least this many TradeEvents seen
MIN_REAL_SOL = 2.5            # real quote reserves, SOL
MAX_REAL_SOL = 25.0           # above this the easy move is gone
MIN_BUYERS = 6                # distinct buyer wallets
MAX_CREATOR_BUY_SOL = 1.5     # creator's own buy flow cap
MAX_BUYER_SHARE = 0.45        # largest single buy / total buy flow
MAX_PRICE_MULT = 1.30         # spot price vs launch price
STAKE_LAMPORTS = 40_000_000   # 0.04 SOL, before the reserve cap

# --- exits ----------------------------------------------------------------
STOP_LOSS = 0.09
TAKE_PROFIT = 0.18
TRAIL_ARM = 0.15              # trailing stop arms after +15%
TRAIL_GIVEBACK = 0.05         # sell 5% below the peak once armed
MAX_HOLD_SLOTS = 250
STALE_SLOTS = 60              # no trades for this long and roughly flat

# --- guardrail pace filler -------------------------------------------------
PACE_TARGET_COINS = 27        # aim above the 20-coin guardrail
PACE_WINDOW_SLOTS = 100_000   # assumed 6h window in slots
PACE_BUFFER = 2               # filler only when this far behind pace
FILLER_STAKE_LAMPORTS = 12_000_000
DESPERATE_STAKE_LAMPORTS = 11_000_000
MIN_BUY_LAMPORTS = 11_000_000  # guardrail round trip needs >= 0.01 SOL

BUY_SLIPPAGE_BPS = 2_500
SELL_SLIPPAGE_BPS = 10_000    # exit certainty beats price on a rug

LAUNCH_PRICE = 30_000_000_000 / 1_073_000_000_000_000  # vq/vt at create


class Coin:
    """Per-mint flow facts gathered from the batch event stream."""

    __slots__ = ("created_slot", "creator", "buyers", "buy_sol", "sell_sol",
                 "trades", "creator_buy", "creator_sold", "max_buy",
                 "last_trade_slot")

    def __init__(self, slot, creator):
        self.created_slot = slot
        self.creator = creator
        self.buyers = set()
        self.buy_sol = 0
        self.sell_sol = 0
        self.trades = 0
        self.creator_buy = 0
        self.creator_sold = False
        self.max_buy = 0
        self.last_trade_slot = slot


coins = {}        # mint -> Coin, first-seen order
traded = set()    # mints we have sent a buy order for (never re-buy)
held_since = {}   # mint -> (entry_slot, entry_spot_price, peak_price)
first_slot = None


def spot_price(curve):
    if curve is None or curve.virtual_token_reserves <= 0:
        return 0.0
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


def observe(batch):
    """Fold this batch's events into per-coin flow facts; return touched mints."""
    touched = []
    seen = set()
    for event in batch["events"]:
        mint = event["mint"]
        if mint not in seen:
            seen.add(mint)
            touched.append(mint)
        kind = event["event"]
        coin = coins.get(mint)
        if coin is None:
            coin = Coin(event["slot"], event.get("creator"))
            coins[mint] = coin
        if kind == "CreateEvent":
            coin.created_slot = event["slot"]
            coin.creator = event.get("creator")
        elif kind == "TradeEvent":
            coin.trades += 1
            coin.last_trade_slot = event["slot"]
            amount = int(event.get("sol_amount") or 0)
            user = event.get("user")
            if event.get("is_buy"):
                coin.buyers.add(user)
                coin.buy_sol += amount
                if amount > coin.max_buy:
                    coin.max_buy = amount
                if user is not None and user == coin.creator:
                    coin.creator_buy += amount
            else:
                coin.sell_sol += amount
                if user is not None and user == coin.creator:
                    coin.creator_sold = True
    return touched


def pace_behind(slot):
    """How many coins behind the guardrail pace we are at this slot."""
    if first_slot is None:
        return 0.0
    elapsed = max(0, slot - first_slot)
    expected = PACE_TARGET_COINS * min(1.0, elapsed / PACE_WINDOW_SLOTS)
    return expected - len(traded)


def entry_stake(coin, curve, slot, behind):
    """Return the stake for this coin, or 0 to skip it.

    Tier A is the selective sleeve.  Tiers B and C are pace fillers that
    only unlock when the guardrail pace is behind, at minimum stake.
    """
    if curve is None or curve.complete or coin.creator_sold:
        return 0
    age = slot - coin.created_slot
    real_sol = curve.real_quote_reserves / SOL
    mult = spot_price(curve) / LAUNCH_PRICE if LAUNCH_PRICE else 0.0
    sell_ratio = coin.sell_sol / max(1, coin.buy_sol)
    share = coin.max_buy / max(1, coin.buy_sol)
    creator_sol = coin.creator_buy / SOL

    if (age <= MAX_AGE_SLOTS and coin.trades >= MIN_TRADES
            and MIN_REAL_SOL <= real_sol <= MAX_REAL_SOL
            and len(coin.buyers) >= MIN_BUYERS and sell_ratio == 0.0
            and creator_sol <= MAX_CREATOR_BUY_SOL
            and share <= MAX_BUYER_SHARE and mult <= MAX_PRICE_MULT):
        return STAKE_LAMPORTS
    if (behind > PACE_BUFFER and age <= 60 and coin.trades >= 4
            and real_sol >= 1.3 and len(coin.buyers) >= 4
            and sell_ratio <= 0.10 and creator_sol <= 1.5
            and share <= 0.50 and mult <= 1.6):
        return FILLER_STAKE_LAMPORTS
    if (behind > PACE_BUFFER + 4 and age <= 90 and coin.trades >= 3
            and real_sol >= 1.2 and len(coin.buyers) >= 3
            and sell_ratio <= 0.20 and share <= 0.65 and mult <= 2.0):
        return DESPERATE_STAKE_LAMPORTS
    return 0


def exit_orders(state, slot, order_budget):
    """Mechanical exits for held positions; returns sell orders."""
    orders = []
    pending_sells = {p.order["mint"] for p in state.pending.values()
                     if p.order["side"] == "sell"}
    for mint, holding in list(state.positions.items()):
        if len(orders) >= order_budget:
            break
        curve = state.curves.get(mint)
        price = spot_price(curve)
        record = held_since.get(mint)
        if record is None:
            # First batch we see the fill: anchor entry price here.  It is
            # a couple of slots stale, which the wide stops absorb.
            held_since[mint] = (slot, price, price)
            continue
        entry_slot, entry_price, peak = record
        if price > peak:
            peak = price
            held_since[mint] = (entry_slot, entry_price, peak)
        if mint in pending_sells or entry_price <= 0 or price <= 0:
            continue
        coin = coins.get(mint)
        gain = price / entry_price - 1.0
        peak_gain = peak / entry_price - 1.0
        age = slot - entry_slot
        sell = (
            (curve is not None and curve.complete)
            or (coin is not None and coin.creator_sold)
            or gain <= -STOP_LOSS
            or gain >= TAKE_PROFIT
            or (peak_gain >= TRAIL_ARM and price <= peak * (1.0 - TRAIL_GIVEBACK))
            or age >= MAX_HOLD_SLOTS
            or (coin is not None and slot - coin.last_trade_slot >= STALE_SLOTS
                and gain < 0.02)
        )
        if sell:
            orders.append({"side": "sell", "mint": mint,
                           "token_amount": holding.token_amount,
                           "max_slippage_bps": SELL_SLIPPAGE_BPS})
    # Forget anchors for positions that have closed.
    for mint in list(held_since):
        if mint not in state.positions:
            del held_since[mint]
    return orders


def on_batch(state, batch):
    """Decide this slot's orders: exits first, then selective entries."""
    global first_slot
    slot = batch["slot"]
    if first_slot is None:
        first_slot = slot
    # A rejected buy never traded: let the coin be considered again.
    for fill in batch["fills"]:
        if fill.get("side") == "buy" and fill.get("status") == "rejected":
            traded.discard(fill["mint"])
    touched = observe(batch)

    caps = state.hello["caps"]
    orders = exit_orders(state, slot, caps["max_orders_per_batch"])

    committed = state.committed_position_count()
    free = state.free_cash_lamports()
    tx_fee = state.tx_fee_lamports()
    behind = pace_behind(slot)
    for mint in touched:
        if len(orders) >= caps["max_orders_per_batch"]:
            break
        if committed >= caps["max_open_positions"]:
            break
        if mint in traded or mint in state.positions:
            continue
        coin = coins.get(mint)
        if coin is None:
            continue
        stake = entry_stake(coin, state.curves.get(mint), slot, behind)
        if stake <= 0:
            continue
        # Respect the 1%-of-real-reserve order cap with headroom for the
        # two-slot latency move, and never send a sub-guardrail buy.
        amount = min(stake, state.max_buy_lamports(mint) * 95 // 100)
        if amount < MIN_BUY_LAMPORTS or free < amount + tx_fee:
            continue
        orders.append({"side": "buy", "mint": mint,
                       "quote_lamports": amount,
                       "max_slippage_bps": BUY_SLIPPAGE_BPS})
        traded.add(mint)
        committed += 1
        free -= amount + tx_fee
        behind -= 1
    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)

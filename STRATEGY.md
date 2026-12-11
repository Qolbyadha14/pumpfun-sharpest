# Strategy notes

## Why selection first

In the kit's dev window (24h, 1-in-16 mint sample, 1,222 coins, 126,801
trades), the median coin's peak price is only ~1.24x launch and most coins
decay; a naive early-buy bot bleeds fees (1.25% protocol+creator each way
plus ~0.000105 SOL tx fee per order) on a majority of losers. Local
simulation of a broad early-buy rule lost about −0.47 SOL over the dev
window; tightening selection (crowd confirmation, no sells yet, small
creator buy, no dominant buyer, price still near launch) brought the same
simulator to roughly break-even-to-positive with far fewer trades.

## The guardrail problem

A paid place needs net PnL above holding cash, and ranking below every
guardrail-meeting entry is the penalty for fewer than 20 coins with a
≥0.01 SOL round trip. The final window is 6 hours of the same 1-in-16
sample (~300 coins), so a purely selective bot (~8 trades per 6h in
simulation) would fail the guardrail. Hence the pace-aware filler sleeve:
minimum-stake trades under looser filters, only when behind a 27-coin
pace, bounding the insurance cost to roughly a thousandth of a SOL per
filler coin while keeping the selective sleeve's stake 3–4x larger.

## Local simulation (approximate harness: 2-slot latency, 1.25% fees, tx fees, 1% reserve cap, 5 positions)

Four disjoint 6-hour slices of the dev window, final parameters:

| slice | net PnL (SOL) | coins traded |
|-------|---------------|--------------|
| 0%    | −0.016        | 24           |
| 25%   | −0.032        | 25           |
| 50%   | +0.031        | 25           |
| 75%   | −0.010        | 24           |

Full 24h dev window, replaying the shipped `main.py` itself: +0.042 SOL
over 34 coins. Guardrail (≥20 coins) met in every slice. This is a
small-sample estimate, not a promise: three of four 6h slices are
slightly negative, and the final window is unseen data. The design goal
is a small, bounded downside with guardrail compliance and upside when
the selective sleeve catches a crowd coin, rather than a hero bet.

## Iteration 2 ideas

- Grade on the dev kit with the official harness and compare against the
  simulator; adjust for any fill-model mismatch.
- Test partial profit-taking (sell half at +12%, trail the rest).
- Add a recent-inflow velocity feature to tier A; re-check pace buffer.

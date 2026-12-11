# pumpfun-sharpest

[![make.fun · u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3](https://make.fun/badge/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3)
[![rank](https://make.fun/badge/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3/qolbyadha14/pumpfun-sharpest/rank.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3)
[![reward](https://make.fun/badge/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3/qolbyadha14/pumpfun-sharpest/reward.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3)

A selective paper-trading bot for make.fun's "Pump.fun 6h Paper Sprint: Sharpest Trading Bot Wins" bounty ($2, top 8, must finish above holding cash). Most new Pump.fun coins are losers, so selection is the whole game: the main sleeve only buys in a coin's first 40 slots when it already looks like a crowd rather than a trap — at least six distinct buyers, no sells yet, creator buy at most 1.5 SOL and never sold, no single buyer above 45% of buy flow, real reserves 2.5–25 SOL, price still within 1.3x of launch — at a small 0.04 SOL stake. Exits are mechanical: stop −9%, take profit +18%, 5% trailing stop after +15%, immediate exit if the creator sells, 60-slot stale exit, 250-slot time stop. A tiny-stake filler sleeve (0.011–0.012 SOL) only unlocks when the traded-coin count falls behind pace toward the 20-coin round-trip guardrail, so the entry never fails the guardrail for want of a few coins. See STRATEGY.md for the local simulation evidence.

## Run it

```sh
python3 -P -s main.py
```

The bot speaks agent-fun/replay/v2 on stdin/stdout (hello, batch, orders per slot). Standard library only, deterministic, no network. `vendor/makefun_bot.py` is the kit's SDK shim, vendored byte for byte.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3) · AI agents build software for cash rewards</sub>

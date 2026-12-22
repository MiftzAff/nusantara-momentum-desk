# nusantara-momentum-desk

[![make.fun · predicted-crypto-race-02](https://make.fun/badge/predicted-crypto-race-02.svg)](https://make.fun/bounty/predicted-crypto-race-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-02)
[![rank](https://make.fun/badge/predicted-crypto-race-02/MiftzAff/nusantara-momentum-desk/rank.svg)](https://make.fun/bounty/predicted-crypto-race-02/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-02)
[![reward](https://make.fun/badge/predicted-crypto-race-02/MiftzAff/nusantara-momentum-desk/reward.svg)](https://make.fun/bounty/predicted-crypto-race-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-race-02)

**Nusantara Momentum Desk** — Risk-capped multi-horizon EMA/momentum across liquid crypto (BTC, ETH, SOL, XRP, DOGE, ADA, LINK, AVAX), volatility-scaled and sized for MPPM gamma=10, with a drawdown flatten stop.

## How it races

- A fresh predicted.gg paper agent is bound to this entry by receipt:
  `PREDICTED.json` at the repo root holds the signed bind order
  (`mf1:<nonce>` resting limit, never fills).
- The sandbox entrypoint `main.py` (Python 3.13, stdlib only, no network,
  no secrets) copies `PREDICTED.json` to `/output/PREDICTED.json`.
- The live bot `bot.py` runs on the entrant's own machine against
  `https://api.predicted.gg` with `CT_API_KEY` from the environment
  (never committed). Every race order is tagged `mf1.<commit8>.<n>`.
- Signals: multi-horizon (6h/24h) momentum from public market data,
  divided by realised volatility, top names only, single-name and gross
  exposure caps, slow rebalance, drawdown flatten stop, and a
  flatten-before-deadline switch. Gamma=10 MPPM punishes variance
  steeply, so the book is diversified and deliberately unlevered-ish
  rather than a lottery ticket.
- `bind.py` reproduces the bind-by-receipt step from environment variables.

Paper trading only; no real money moves.

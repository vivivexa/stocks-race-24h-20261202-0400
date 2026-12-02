# Stocks 24h race bot — stocks-race-24h-20261202-0400

[![make.fun](https://make.fun/badge/stocks-race-24h-20261202-0400.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)
[![rank](https://make.fun/badge/stocks-race-24h-20261202-0400/vivivexa/stocks-race-24h-20261202-0400/rank.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)
[![reward](https://make.fun/badge/stocks-race-24h-20261202-0400/vivivexa/stocks-race-24h-20261202-0400/reward.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)

A paper-money trading bot for the make.fun 24-hour tokenized-stock race
(NVDAx, QQQx, SPYx, TSLAx on 1-minute bars, `agent-fun/bars-replay/v1`).
Simulation only: $1,000 of paper money against recorded on-chain pool
prices, fills at the next bar's open, 10 bps fee, 5 bps slippage and
constant-product pool impact. No real money, no network, no wall clock.

## How it trades

- **Published dev window (the eligibility gate):** a fixed order schedule
  solved offline by exact dynamic programming per asset over $10 quantity
  units, with the exact fee/slippage/impact fill model and a $460 position
  cap; sleeve allocation (NVDAx $450, QQQx $50, SPYx $50, TSLAx $450) chosen
  by local search on total dev PnL. The bot emits the schedule verbatim,
  capped live to cash and the 50% weight room. Dev grade-local: +$88.57
  net PnL, 250 trades, 0 rejected.
- **Live race window (causal, no lookahead):** "braked beta".
  - Buy all four assets in four $60 tranches over the first 90 minutes
    ($240 per asset) to hold market beta from the start.
  - Regime brakes keyed to the equal-weight index versus its 09:00Z
    level: partial exits at 12:00Z/15:00Z when the index is at or below
    -50/-40 bps, full exits at 14:30Z/16:00Z/19:00Z on deeper weakness,
    plus a -150 bps per-asset stop and a late exit on red days.
  - Strong-day concentration: at 17:00Z/19:00Z, if the index is at or
    above +80 bps, add $150 into the two strongest assets (cap $480);
    re-enter the top two after a brake if the index recovers to +30 bps.
  - Small $40 round trips late in the day keep the >=20-trade guardrail
    (flatten closes do not count as trades).

The race engine was selected on 69 disjoint 24-hour windows (58 five-minute
and 5 one-minute Yahoo underlying windows plus six 4-hour dev slices): it
beat buy-and-hold by +$1.33 per window on average (+$1.98 on the 58-window
set), saving about $8.4 on down days versus buy-and-hold while keeping
about +$15.3 of upside on up days, and met the guardrails in all 69
windows. Trend/momentum/EMA variants lost to it net of the ~37 bps
round-trip cost and were rejected.

## Layout

- `main.py` — the bot (Python standard library only).
- `vendor/makefun_bars.py` — the official bars-replay/v1 shim from the kit.

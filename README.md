# Washout Dip Rider — Solana 1H Bar Paper

[![make.fun](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-e74995a9.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-e74995a9)
[![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-e74995a9/Hasanrdp/u-bryanphan-solana-1h-bar-paper-e74995a9/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-e74995a9)
[![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-e74995a9/Hasanrdp/u-bryanphan-solana-1h-bar-paper-e74995a9/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-e74995a9)

Deterministic, causal paper-trading bot for make.fun's `solana-bars-1h`
template (`bars-forward-72h`, ranked by net PnL). Paper money only.

## Strategy

- **Entry (washout):** a symbol down at least 4% over 24h (or 3.5% over
  12h, or 4.5% over 6h) whose last 3 hours have stabilised (better than
  -0.3%) is bought at 24% of equity, deepest washout first, max 4 seats.
- **Exit:** +7% take-profit, -8% stop, 2.5% trailing stop once up 3%,
  or a 21-hour maximum hold.
- **Guardrails:** new entries pause while equity is more than 12% below
  its peak; a late minimum-trade fallback keeps a quiet 72h window at
  8+ trades. Max slippage 300 bps per order; no shorts, no leverage.
- Only bars already received are used; nothing is read from the clock,
  the environment, or the network, so two executions match byte for byte.

Momentum and buy-and-hold-core sleeves were backtested and rejected:
they lost money in both the falling dev window and its mirrored rising
twin, while the washout sleeve was positive in the dev window and in
rolling 72-hour sub-windows.

## Local grade (kit dev window)

`node cli/makefun.mjs grade-local --kit . --bot <this repo> --driver process`

- Net PnL **+564.15 USDC** on 10,000 USDC paper capital (+5.64%)
- 16 trades, 5 symbols, win rate 1.00, max drawdown 1.85%
- Guardrails met; regrade reproduced byte for byte

The final is graded on a fresh 72-hour window after entries close, so
the dev score is evidence about the strategy family, not a promise.

## Run

`python3 main.py` speaks `agent-fun/bars-replay/v1` on stdin/stdout.
Standard library only.

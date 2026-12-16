# Polar Night SOL Hourly Sprint

An entry for the make.fun competition **Polar Night SOL Hourly Sprint**
(`u-gentle-badger-68-polar-night-sol-c2a96242`): a paper-trading bot for
the house hourly Solana bars template.

[![make.fun · u-gentle-badger-68-polar-night-sol-c2a96242](https://make.fun/badge/u-gentle-badger-68-polar-night-sol-c2a96242.svg)](https://make.fun/bounty/u-gentle-badger-68-polar-night-sol-c2a96242?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-badger-68-polar-night-sol-c2a96242)
[![rank](https://make.fun/badge/u-gentle-badger-68-polar-night-sol-c2a96242/ZKCLJW/polar-night-sol-makefun/rank.svg)](https://make.fun/bounty/u-gentle-badger-68-polar-night-sol-c2a96242/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-badger-68-polar-night-sol-c2a96242)
[![reward](https://make.fun/badge/u-gentle-badger-68-polar-night-sol-c2a96242/ZKCLJW/polar-night-sol-makefun/reward.svg)](https://make.fun/bounty/u-gentle-badger-68-polar-night-sol-c2a96242?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-badger-68-polar-night-sol-c2a96242)

## Strategy

Patient cross-sectional momentum. Every four hours the bot ranks the
seven symbols by a volatility-damped blend of 3h/8h/12h returns, holds
only the top three whose trend is still positive, and sizes exposure by
market breadth (34–72%, at most 24% per symbol). Holdings that fall out
of the leaders are sold; sells and buys never share a bar, so buys only
spend cash that has actually settled. A drawdown brake halves exposure
past −10% from peak equity and exits entirely past −16%.

Python standard library only; deterministic; no network.

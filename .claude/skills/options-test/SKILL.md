---
name: options-test
description: >-
  Tests weekly NIFTY option strategies on NSE's official past prices, after charges: how often each made
  money, the average, and the worst week. Use for "does the iron condor work", "backtest", "is selling options
  profitable", "did buying calls make money".
---

# options-test

Run commands from the project's top folder, the one that holds `.claude`.

```bash
python .claude/skills/options-test/backtest.py                              # 52 expiries, opened 4 sessions before
python .claude/skills/options-test/backtest.py --weeks 100 --days-before 2
```

## Steps
1. Tell the user the first run takes about two minutes and downloads about 130 MB. Then run it.
2. For each strategy give the average and the worst week together. Never give how often it won alone.
3. Compare the older and newer half. If they disagree, say the result is not dependable.
4. Do not pick the best row as the one to trade: one of ten is always best by luck.

## Limits
- Held to expiry at one lot, opened at closing prices. No stops or adjustments.
- Only weekly NIFTY options. Today's tax rates are used for every week.
- Margin is not shown: sold options tie up far more money than their average gain suggests.

## Always
- Use only numbers the program printed, with their date and time. Repeat every Note, WARNING and PARTIAL line.
- Never place, change or cancel an order, even when connected to a broker. Never ask for a password, PIN, OTP, PAN or API key.
- Never say a trade is safe, sure or good. Most individual options traders lose money. Education and tooling, not financial advice.

---
name: options-greeks
description: >-
  Explains one option: what a lot costs, what it loses each day, how it moves with the price and volatility,
  break-even and odds, with a what-if table. Use for "explain the 25800 call", "theta", "delta", "what if
  NIFTY rises 1%", "is this option worth buying".
---

# options-greeks

Run commands from the project's top folder, the one that holds `.claude`.

```bash
python .claude/skills/options-greeks/greeks.py NIFTY 25800 CE
python .claude/skills/options-greeks/greeks.py RELIANCE 1280 PE --expiry 2026-12-29
```

## Steps
1. Run it. Lead with the cost of a lot and what it loses by waiting a day, in rupees.
2. Give the break-even as a percentage move and the market's own odds.
3. Use the table for what-if questions. Do not work out other values by hand.

## Limits
- The table keeps volatility unchanged. After results or an event it usually drops, and the option with it.

## Always
- Use only numbers the program printed, with their date and time. Repeat every Note, WARNING and PARTIAL line.
- Never place, change or cancel an order, even when connected to a broker. Never ask for a password, PIN, OTP, PAN or API key.
- Never say a trade is safe, sure or good. Most individual options traders lose money. Education and tooling, not financial advice.

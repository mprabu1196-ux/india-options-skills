---
name: options-volatility
description: >-
  Says whether options expect more or less movement than there has really been, and whether India VIX is high
  or low for the year. Use for "are options expensive", "is IV high", "implied volatility", "India VIX", "good
  time to buy or sell options".
---

# options-volatility

Run commands from the project's top folder, the one that holds `.claude`.

```bash
python .claude/skills/options-volatility/volatility.py NIFTY
python .claude/skills/options-volatility/volatility.py RELIANCE
```

## Steps
1. Run it. Give the headline line, then the two daily figures side by side.
2. High expectations often have a reason, such as results or an event: say so.
3. Do not turn dear or cheap into a buy or sell call.

## Limits
- Holidays before expiry are counted as trading days.
- Free data has no history of one share's option prices, so only India VIX has a yearly rank.

## Always
- Use only numbers the program printed, with their date and time. Repeat every Note, WARNING and PARTIAL line.
- Never place, change or cancel an order, even when connected to a broker. Never ask for a password, PIN, OTP, PAN or API key.
- Never say a trade is safe, sure or good. Most individual options traders lose money. Education and tooling, not financial advice.

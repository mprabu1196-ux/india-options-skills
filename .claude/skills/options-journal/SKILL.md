---
name: options-journal
description: >-
  Records practice and real options trades, shows open ones at today's prices, and gives results after
  charges. Feeds the daily limits. Use for "I took the trade", "close my trade", "how is my position", "my
  options results", "undo that".
---

# options-journal

Run commands from the project's top folder, the one that holds `.claude`.

```bash
python .claude/skills/options-journal/journal.py open                         # the saved plan
python .claude/skills/options-journal/journal.py open --prices 94.10,23.80
python .claude/skills/options-journal/journal.py show
python .claude/skills/options-journal/journal.py close 1 --prices 120.5,31
python .claude/skills/options-journal/journal.py expire 1 --at 25850
python .claude/skills/options-journal/journal.py stats
python .claude/skills/options-journal/journal.py undo
```

## Steps
1. Record the prices really got. In practice, the plan's prices are used.
2. `show` gives what closing now would bring, after charges.
3. At expiry, use the final index or share price from NSE.
4. Under 30 finished trades, say it is too few to judge.

## Limits
- A whole trade is closed at once, not part of it.
- `options-data/` is private: never upload or share it.
- Delivery costs of share options are not included.

## Always
- Use only numbers the program printed, with their date and time. Repeat every Note, WARNING and PARTIAL line.
- Never place, change or cancel an order, even when connected to a broker. Never ask for a password, PIN, OTP, PAN or API key.
- Never say a trade is safe, sure or good. Most individual options traders lose money. Education and tooling, not financial advice.

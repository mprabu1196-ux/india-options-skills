---
name: options-strategy
description: >-
  Works out an options strategy before any money is used: cost, worst loss, best gain, break-even and odds,
  after charges. Compares ten limited-loss strategies. Use for "bull call spread", "iron condor", "straddle",
  "which strategy", "payoff", "max loss", "compare strategies".
---

# options-strategy

Run commands from the project's top folder, the one that holds `.claude`.

```bash
python .claude/skills/options-strategy/strategy.py list
python .claude/skills/options-strategy/strategy.py NIFTY compare --width 200
python .claude/skills/options-strategy/strategy.py NIFTY bull-call --width 200 --write
python .claude/skills/options-strategy/strategy.py NIFTY --leg buy:CE:25800 --leg sell:CE:26000 --write
```

## Steps
1. Ask what the user expects: up, down, quiet or a big move, and by when. Do not supply the view.
2. Run `compare`, or the strategy they named. Give the WORST LOSS first, then the best gain, break-even and odds.
3. High odds always come with a bigger loss when wrong: say both together.
4. When the user chooses one, run it with `--write`, then `options-risk`.

## Limits
- One expiry at a time: no calendar spreads.
- Margin for sold options is not worked out. The broker's margin calculator has it.
- Figures are for holding to expiry. Closing earlier gives a different result.

## Always
- Use only numbers the program printed, with their date and time. Repeat every Note, WARNING and PARTIAL line.
- Never place, change or cancel an order, even when connected to a broker. Never ask for a password, PIN, OTP, PAN or API key.
- Never say a trade is safe, sure or good. Most individual options traders lose money. Education and tooling, not financial advice.

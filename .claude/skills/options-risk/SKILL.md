---
name: options-risk
description: >-
  Sets the user's limits and checks an options plan against them before any order: worst loss, daily loss,
  budget, margin, days to expiry, wide prices, ban list. PASS or BLOCKED. Use for "set my options budget", "I
  use Groww", "check this trade", "am I within my limits".
---

# options-risk

Run commands from the project's top folder, the one that holds `.claude`.

```bash
python .claude/skills/options-risk/risk.py set --broker groww --budget 50000 --max-loss 2500 --max-day-loss 5000
python .claude/skills/options-risk/risk.py limits
python .claude/skills/options-risk/risk.py check
python .claude/skills/options-risk/risk.py check --margin 42000     # when the plan sells options
```

## Steps
1. First time: ask for the broker, the budget and the most they accept to lose on one trade, then `set`.
2. `check` needs a plan made in the last 15 minutes by `options-strategy --write`.
3. Give PASS or BLOCKED with every reason.
4. BLOCKED is final for that plan. Never loosen a limit to let it through.
5. After a PASS: `options-ticket`.

## Limits
- It counts only trades recorded in `options-journal`.
- Another broker: `set --broker custom --order-fee 15`.
- Real-money mode (`"paper": false` in `options-data/settings.json`) and trades without a loss limit are the user's own edits. Do not suggest them.

## Always
- Use only numbers the program printed, with their date and time. Repeat every Note, WARNING and PARTIAL line.
- Never place, change or cancel an order, even when connected to a broker. Never ask for a password, PIN, OTP, PAN or API key.
- Never say a trade is safe, sure or good. Most individual options traders lose money. Education and tooling, not financial advice.

---
name: options-ticket
description: >-
  Writes a checked options plan out in plain words, in the safe order, to enter in any broker's app by hand.
  Places nothing. Use for "write my order", "give me the ticket", "what do I enter in Groww".
---

# options-ticket

Run commands from the project's top folder, the one that holds `.claude`.

```bash
python .claude/skills/options-ticket/ticket.py
```

## Steps
1. Run it within 15 minutes of a PASS from `options-risk`. Otherwise it refuses.
2. Show it as printed. The user decides, and enters it.
3. After the fills, record the real prices with `options-journal`.

## Limits
- Broker apps name things differently: match the index or share, expiry date, strike, CE or PE, buy or sell, and lots.

## Always
- Use only numbers the program printed, with their date and time. Repeat every Note, WARNING and PARTIAL line.
- Never place, change or cancel an order, even when connected to a broker. Never ask for a password, PIN, OTP, PAN or API key.
- Never say a trade is safe, sure or good. Most individual options traders lose money. Education and tooling, not financial advice.

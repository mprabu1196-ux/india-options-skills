---
name: options-chain
description: >-
  Shows the live NSE option chain of an index or share in plain words: prices, expected move, cost of one lot,
  open contracts, put-call ratio and max pain. Use for "NIFTY option chain", "how much is one lot", "expected
  move", "PCR", "max pain", "where is open interest".
---

# options-chain

Run commands from the project's top folder, the one that holds `.claude`.

```bash
python .claude/skills/options-chain/chain.py NIFTY
python .claude/skills/options-chain/chain.py RELIANCE --expiry 2026-12-29 --strikes 8
```

## Steps
1. Run it. Give the price, the expiry, the time of the prices and the expected move.
2. Say what one lot costs and that all of it can be lost.
3. If asked about open interest, put-call ratio or max pain, say where positions are and that this does not predict the price.

## Limits
- NSE only. SENSEX options trade on BSE and are not covered.
- NSE sometimes refuses to answer for a minute, and blocks some VPNs. Do not fill the gap from memory.

## Always
- Use only numbers the program printed, with their date and time. Repeat every Note, WARNING and PARTIAL line.
- Never place, change or cancel an order, even when connected to a broker. Never ask for a password, PIN, OTP, PAN or API key.
- Never say a trade is safe, sure or good. Most individual options traders lose money. Education and tooling, not financial advice.

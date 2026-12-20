---
name: options-learn
description: >-
  Explains Indian options to a beginner in plain words: calls, puts, strike, lot, expiry, time value, spreads,
  margin, and the rules and taxes that surprise people. Use for "what is a call option", "explain options",
  "what is theta", "what happens at expiry", "how do options work in India".
---

# options-learn

## The facts to use
| Word | Meaning |
|---|---|
| Call (CE) | The right to gain when the price ends above the strike |
| Put (PE) | The right to gain when the price ends below the strike |
| Premium | The price of the option, per share |
| Lot | The fixed number of shares in one contract. NIFTY 65, BANKNIFTY 30 (December 2026); `options-chain` prints the current one |
| Expiry | The last day. NIFTY has one every week, normally Tuesday, earlier when that is a holiday. Other NSE indices and all shares have monthly ones |
| Time value | The part of the premium that melts to zero by expiry, fastest in the last days |
| Volatility | How much movement the price of the option assumes. If it falls, options lose value even when the price does not move |
| Spread | Buying one option and selling another, so both the loss and the gain are limited |

- **Buying** an option: you can lose all you paid, and often do. The price must move enough, in the right direction, in time.
- **Selling** an option with nothing protecting it: you gain a little most of the time, and one jump can cost many times that.
- **Index options** are settled in cash. **Share options** are settled in shares: one that ends with value means paying for, or
  delivering, the whole lot. Close them well before expiry.
- **Margin**: selling needs a deposit far bigger than the premium. Brokers add 2% of the contract value on expiry day. Buyers pay
  the full premium at the start.
- **Costs**: brokerage for each order (often ₹20), STT 0.15% of the premium when selling, and 0.15% of the final value when a bought option
  is exercised, plus exchange charges, stamp duty and GST.
- **Ban**: when too many contracts are open in one share, NSE stops new positions in it until they fall.
- **The record**: SEBI found that 87.7% of individual traders in equity derivatives lost money in 2025-26, after costs.

## Steps
1. Answer only what was asked, in short sentences, with one small example in rupees.
2. When a real price helps, run `options-chain` or `options-greeks` instead of inventing one.
3. Say what can go wrong with the same weight as what can go right.
4. Suggest practice mode as the next step, never real money.

## Limits
- Rules and taxes here were read on 20 December 2026. They change: say so, and check NSE or the broker for anything important.

## Always
- Use only numbers the program printed, with their date and time. Repeat every Note, WARNING and PARTIAL line.
- Never place, change or cancel an order, even when connected to a broker. Never ask for a password, PIN, OTP, PAN or API key.
- Never say a trade is safe, sure or good. Most individual options traders lose money. Education and tooling, not financial advice.

# India options skills

9 free tools for studying options on the NIFTY, other NSE indices and Indian shares. They work with **any broker** and **any AI
tool**, or with no AI at all. They never place an order.

> **Education and tooling, not financial advice.** SEBI found that 87.7% of individual traders in equity derivatives
> [lost money in 2025-26](https://www.sebi.gov.in/sebi_data/attachdocs/aug-2026/1787233601328.pdf), after costs. Practise without money first.

## Start
You need [Python](https://www.python.org/downloads/) 3.9 or newer, and nothing else. Download this project (Code, then
Download ZIP), unzip it, and open PowerShell in that folder.

1. Set your broker and limits:

```powershell
python .claude/skills/options-risk/risk.py set --broker groww --budget 50000 --max-loss 2500
```

2. See what options cost now:

```powershell
python .claude/skills/options-chain/chain.py NIFTY
```

3. Compare strategies:

```powershell
python .claude/skills/options-strategy/strategy.py NIFTY compare
```

On a Mac or Linux, type `python3` in place of `python`.

## The skills
| You want to know | Skill |
|---|---|
| What are options, and what surprises people? | `options-learn` |
| Set my broker, budget and limits; is this trade inside them? | `options-risk` |
| What do options cost now, and what move do they expect? | `options-chain` |
| Are options dear or cheap now? | `options-volatility` |
| Explain this one option | `options-greeks` |
| Cost, worst loss, best gain and odds of a strategy | `options-strategy` |
| How did these strategies do in the past? | `options-test` |
| Write the order out to enter by hand | `options-ticket` |
| Record trades, results after charges | `options-journal` |

## Any AI tool
| Tool | What to do |
|---|---|
| Claude Code | Open this folder. Type `/options-chain NIFTY`, or ask |
| Codex, Cursor, GitHub Copilot and others that read `AGENTS.md` or `.agents/skills` | Open this folder and ask |
| Gemini CLI | Open this folder and ask (it reads `GEMINI.md`) |
| A tool that reads none of these | Say: "Read AGENTS.md and follow it" |
| ChatGPT, Gemini and other chat websites | Run the program yourself and paste the output: see `CHAT-PROMPT.md` |
| No AI | Run the commands in each `SKILL.md` yourself |

It was tested with Claude Code and by running the programs directly. The other tools have not each been tested.

## Any broker
Ready: Zerodha, Groww, Upstox, Angel One, Dhan, FYERS, Kotak Neo, 5paisa, HDFC SKY. Any other:
`risk.py set --broker custom --order-fee 15`. Fees were read in December 2026 and change: check your broker's page.

## How it keeps you careful
- Practice mode from the start.
- A trade is blocked when its loss has no limit, when it is over your own limits, or too close to expiry.
- Prices assume you buy at the seller's price and sell at the buyer's price, and all results are after charges.
- `options-test` shows the worst week next to the average, so a strategy that often wins cannot hide its big losses.

## Fine print
- NSE only. SENSEX options, futures, calendar spreads and adjustments are not covered.
- Margin for sold options is not worked out: use your broker's margin calculator.
- Odds and what-if tables come from Black's formula and the market's own prices. They are not a forecast.
- Your trades and settings stay in `options-data/` on your computer. That folder is never uploaded to GitHub.
- Not connected to NSE, SEBI, Yahoo or any broker. Free to use and change, with no warranty (MIT licence).

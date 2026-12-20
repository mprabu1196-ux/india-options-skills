# For chat websites (ChatGPT, Gemini, Copilot, Perplexity and others)

These websites cannot run programs on your computer. Run the command yourself, then paste what it prints.

1. In PowerShell, from this folder, so that the rupee sign shows correctly:

```powershell
[Console]::OutputEncoding = [Text.Encoding]::UTF8; $env:PYTHONIOENCODING = "utf-8"
```

2. Run the program you need, for example:

```powershell
python .claude/skills/options-strategy/strategy.py NIFTY compare
```

3. Paste this into the chat, with the output under it:

```text
Explain this options report to a beginner in plain words. Use only the numbers in it and do not add prices or news of your own.
Always give the worst loss together with the gain or the odds. Repeat every Note, WARNING and PARTIAL line.
Do not tell me to buy or sell, and do not forecast the price. Say what could go wrong.

REPORT:
```

Do not paste your journal or settings unless you are happy to share them with that company.

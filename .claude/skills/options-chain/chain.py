#!/usr/bin/env python3
"""What the options of one index or share look like now: prices, expected move, where the open contracts are, cost of one lot.

  chain.py NIFTY
  chain.py RELIANCE --expiry 2026-12-29 --strikes 8
Prices from NSE's option chain, seconds to minutes old during the session.
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import optlib as o


def max_pain(rows):
    """The end price at which all open options together would be worth least."""
    worth = lambda s: sum(r[t]["oi"] * max(0, s - k if t == "CE" else k - s) for k, r in rows.items() for t in r)
    return min(sorted(rows), key=worth)


def report(c, n, today):
    s = o.state(c)
    L = ["%s  %.2f   options to %s (%d days)   lot %d" % (c["symbol"], c["spot"], c["expiry"], (c["expiry"] - today).days, c["lot"]),
         "NSE prices of %s" % c["as_of"].strftime("%Y-%m-%d %H:%M"), ""]
    if c["as_of"].date() != today:
        L += ["Note: these are not today's prices. The market may be closed.", ""]
    L.append("%9s %9s %9s %6s | %9s | %9s %9s %9s %6s" % ("open int.", "bid", "ask", "IV%", "STRIKE", "bid", "ask", "open int.", "IV%"))
    ks = sorted(c["rows"])
    i = ks.index(s["atm"])
    for k in ks[max(0, i - n):i + n + 1]:
        cells = []
        for t in ("CE", "PE"):
            q = c["rows"][k].get(t)
            v = o.implied(o.mid(q), s["fwd"], k, s["t"], t) if q else None
            cells.append(("%9.0f" % q["oi"], "%9.2f" % q["bid"], "%9.2f" % q["ask"], "%6.1f" % (v * 100) if v else "     -") if q else ("        -",) * 3 + ("     -",))
        a, b = cells
        L.append("%s %s %s %s |%s%9g | %s %s %s %s" % (a[0], a[1], a[2], a[3], "*" if k == s["atm"] else " ", k, b[1], b[2], b[0], b[3]))
    L.append("%s calls %s puts   (* nearest to the price)" % (" " * 14, " " * 23))
    move = s["vol"] * math.sqrt(s["t"])
    L += ["", "  Expected move by expiry   about ±%.1f%% (%.0f to %.0f). Prices say roughly 2 chances in 3 of ending inside."
          % (move * 100, s["fwd"] * math.exp(-move), s["fwd"] * math.exp(move))]
    q = c["rows"][s["atm"]]
    for t, name in (("CE", "call"), ("PE", "put")):
        if t in q and q[t]["ask"] > 0:
            L.append("  One lot, %g %-4s         %s (%d x %.2f), all of which can be lost" % (s["atm"], name, o.rupees(q[t]["ask"] * c["lot"]), c["lot"], q[t]["ask"]))
    tot = {t: sum(r[t]["oi"] for r in c["rows"].values() if t in r) for t in ("CE", "PE")}
    top = {t: max((r[t]["oi"], k) for k, r in c["rows"].items() if t in r)[1] for t in ("CE", "PE")}
    L += ["  Most open contracts       calls %g, puts %g" % (top["CE"], top["PE"]),
          "  Puts to calls (open)      %.2f" % (tot["PE"] / tot["CE"]) if tot["CE"] else "  Puts to calls (open)      not known",
          "  Max pain                  %g" % max_pain(c["rows"]),
          "", "Open contracts, put-call ratio and max pain show where positions are. They do not predict the price."]
    if not c["index"]:
        L.append("Note: share options are settled in shares. Holding one to expiry can mean paying for, or delivering, %s of shares." % o.rupees(c["lot"] * c["spot"]))
    L.append("Most individual options traders lose money. Education, not advice.")
    return "\n".join(L)


def main(argv=None):
    p = argparse.ArgumentParser(description="Option chain in plain words.")
    p.add_argument("symbol")
    p.add_argument("--expiry", type=o.day_of, help="YYYY-MM-DD; default the nearest")
    p.add_argument("--strikes", type=int, default=6, help="rows on each side")
    a = p.parse_args(argv)

    def go():
        print(report(o.load(a.symbol, a.expiry), max(1, a.strikes), o.now_ist().date()))
        return 0
    return o.run("chain.py", go)


if __name__ == "__main__":
    sys.exit(main())

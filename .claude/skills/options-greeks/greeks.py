#!/usr/bin/env python3
"""One option explained: what it loses each day, how it moves with the price, and what it might be worth later.

  greeks.py NIFTY 25800 CE
  greeks.py RELIANCE 1280 PE --expiry 2026-12-29
"""
import argparse
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "options-chain"))
import optlib as o


def report(c, strike, kind, fee):
    s = o.state(c)
    q = (c["rows"].get(strike) or {}).get(kind)
    if not q:
        near = sorted(c["rows"], key=lambda k: abs(k - strike))[:5]
        raise o.OptError("no %g %s. Nearest strikes: %s" % (strike, kind, ", ".join("%g" % k for k in sorted(near))))
    m = o.mid(q)
    vol = o.implied(m, s["fwd"], strike, s["t"], kind)
    if not vol:
        raise o.OptError("this option has no usable price (bid %.2f, ask %.2f)" % (q["bid"], q["ask"]))
    g, lot, up = o.greeks(s["fwd"], strike, s["t"], vol, kind), c["lot"], kind == "CE"
    cost = q["ask"] * lot
    pay = o.payoff([dict(side="buy", type=kind, strike=strike, price=q["ask"])], lot, fee, c["spot"], s["fwd"], s["t"], s["vol"])
    inner = o.intrinsic(dict(type=kind, strike=strike), c["spot"])
    L = ["%s %g %s  to %s   price now %.2f" % (c["symbol"], strike, "call" if up else "put", c["expiry"], c["spot"]),
         "NSE prices of %s: bid %.2f, ask %.2f\n" % (c["as_of"].strftime("%Y-%m-%d %H:%M"), q["bid"], q["ask"]),
         "  One lot costs             %s (%d x %.2f). You can lose all of it." % (o.rupees(cost), lot, q["ask"]),
         "  Worth if it ended now     %.2f a share; the other %.2f is paid for time" % (inner, max(0, m - inner)),
         "  Loses by waiting a day    about %s a lot, if nothing else changes (theta)" % o.rupees(-g["theta"] * lot),
         "  Price moves 1%%            about %s a lot (delta %.2f)" % (o.rupees(abs(g["delta"]) * c["spot"] * .01 * lot), g["delta"]),
         "  Volatility falls 1 point  about -%s a lot (vega), now %.1f%%" % (o.rupees(g["vega"] * lot), vol * 100)]
    if pay["break_even"]:
        be = pay["break_even"][0]
        L.append("  Breaks even at expiry     %.0f, a move of %+.1f%%, charges included" % (be, (be / c["spot"] - 1) * 100))
    L += ["  Market's own odds         about %.0f%% of any profit at expiry" % (pay["chance"] * 100), "",
          "What one lot might make or lose, before charges, bought at %.2f (volatility unchanged):" % q["ask"]]
    left = (c["expiry"] - c["as_of"].date()).days
    marks = sorted({0, left // 2, left})
    L.append("  %-12s" % "Price moves" + "".join("%16s" % ("now" if d == 0 else "at expiry" if d == left else "in %d days" % d) for d in marks))
    for mv in (-3, -2, -1, 0, 1, 2, 3):
        row = "  %+3d%%        " % mv
        for d in marks:
            f, t = s["fwd"] * (1 + mv / 100), s["t"] - d / 365.0
            v = o.price(f, strike, max(t, 1e-9), vol, kind) if d < left or left == 0 and d != left else o.intrinsic(dict(type=kind, strike=strike), c["spot"] * (1 + mv / 100))
            row += "%16s" % o.rupees((v - q["ask"]) * lot, True)
        L.append(row)
    sp = o.spread_pct(q)
    if sp > 3:
        L.append("\nNote: the gap between buyers and sellers is %.0f%%. Getting in and out would cost that much." % sp)
    L.append("\nThese are model sums (Black's formula). Real prices also jump, and volatility rarely stays the same. Not advice.")
    return "\n".join(L)


def main(argv=None):
    p = argparse.ArgumentParser(description="One option explained.")
    p.add_argument("symbol")
    p.add_argument("strike", type=float)
    p.add_argument("type", type=lambda s: {"CALL": "CE", "PUT": "PE"}.get(s.upper(), s.upper()), choices=["CE", "PE"])
    p.add_argument("--expiry", type=o.day_of)
    a = p.parse_args(argv)

    def go():
        cfg = o.settings()
        print(report(o.load(a.symbol, a.expiry), a.strike, a.type, o.broker(cfg)[1]))
        return 0
    return o.run("greeks.py", go)


if __name__ == "__main__":
    sys.exit(main())

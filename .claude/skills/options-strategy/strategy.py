#!/usr/bin/env python3
"""Works out an options strategy before any money is used: cost, worst loss, best gain, break-even and odds, after charges.

  strategy.py list
  strategy.py NIFTY compare --width 200              # the limited-loss strategies side by side
  strategy.py NIFTY bull-call --width 200 --write    # one of them, saved for options-risk
  strategy.py NIFTY --leg buy:CE:25800 --leg sell:CE:26000
Buying is priced at the seller's price and selling at the buyer's price.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "options-chain"))
import optlib as o

# name: (view, how it works, legs as (side, type, steps from the middle in widths))
KINDS = {
    "long-call": ("Up, strongly and soon", "Buy a call. Loses a little every day.", [("buy", "CE", 0)]),
    "long-put": ("Down, strongly and soon", "Buy a put. Loses a little every day.", [("buy", "PE", 0)]),
    "bull-call": ("Up, a bit", "Buy a call, sell a higher one to pay part of it.", [("buy", "CE", 0), ("sell", "CE", 1)]),
    "bear-put": ("Down, a bit", "Buy a put, sell a lower one to pay part of it.", [("buy", "PE", 0), ("sell", "PE", -1)]),
    "bull-put": ("Not down", "Sell a put, buy a lower one as protection.", [("sell", "PE", -1), ("buy", "PE", -2)]),
    "bear-call": ("Not up", "Sell a call, buy a higher one as protection.", [("sell", "CE", 1), ("buy", "CE", 2)]),
    "long-straddle": ("A big move, either way", "Buy a call and a put at the same strike.", [("buy", "CE", 0), ("buy", "PE", 0)]),
    "long-strangle": ("A very big move, either way", "Buy a higher call and a lower put.", [("buy", "CE", 1), ("buy", "PE", -1)]),
    "iron-condor": ("Quiet, stays in a range", "Sell a call and a put, buy further ones as protection.",
                    [("buy", "PE", -2), ("sell", "PE", -1), ("sell", "CE", 1), ("buy", "CE", 2)]),
    "iron-fly": ("Very quiet", "Sell a call and a put at the middle, buy protection.", [("buy", "PE", -1), ("sell", "PE", 0), ("sell", "CE", 0), ("buy", "CE", 1)]),
}


def nearest(rows, want, kind):
    """The closest strike to `want` that has both a buyer and a seller."""
    ok = [k for k, r in rows.items() if o.mid(r.get(kind))]
    if not ok:
        raise o.OptError("no %s has both a buyer and a seller" % kind)
    return min(ok, key=lambda k: (abs(k - want), k))


def build(c, atm, kind, width):
    out = []
    for side, t, n in KINDS[kind][2]:
        k = nearest(c["rows"], atm + n * width, t)
        if abs(k - (atm + n * width)) > width / 2:
            raise o.OptError("no usable strike near %g. Try another --width" % (atm + n * width))
        out.append(quote(c, side, t, k))
    if len({(g["type"], g["strike"]) for g in out}) < len(out):
        raise o.OptError("two legs landed on the same strike. Use a bigger --width")
    return out


def quote(c, side, kind, strike):
    q = (c["rows"].get(strike) or {}).get(kind)
    if not o.mid(q):
        raise o.OptError("%g %s has no buyer or no seller now" % (strike, kind))
    return {"side": side, "type": kind, "strike": strike, "price": q["ask"] if side == "buy" else q["bid"], "spread_pct": round(o.spread_pct(q), 2)}


def parse_leg(text):
    try:
        side, t, k = text.lower().split(":")
        t = {"call": "CE", "put": "PE"}.get(t, t.upper())
        if side in ("buy", "sell") and t in ("CE", "PE"):
            return side, t, float(k)
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("a leg looks like buy:CE:25800")


def default_width(c, s):
    """About one expected move, on a strike step."""
    ks = sorted(k for k in c["rows"] if abs(k / c["spot"] - 1) < .05)
    step = min(b - a for a, b in zip(ks, ks[1:])) if len(ks) > 1 else c["spot"] * .01
    return max(step, round(c["spot"] * s["vol"] * s["t"] ** .5 / step) * step)


def plan_of(c, s, name, legs, lots, fee):
    qty = lots * c["lot"]
    p = o.payoff(legs, qty, fee, c["spot"], s["fwd"], s["t"], s["vol"])
    return {"symbol": c["symbol"], "index": c["index"], "expiry": str(c["expiry"]), "spot": c["spot"], "as_of": c["as_of"].isoformat(), "name": name,
            "lot": c["lot"], "lots": lots, "qty": qty, "legs": legs, "credit": round(p["credit"], 2), "max_loss": None if p["open_loss"] else round(-min(p["worst"], 0), 2),
            "max_gain": None if p["open_gain"] else round(p["best"], 2), "break_even": [round(x, 2) for x in p["break_even"]],
            "chance": round(p["chance"], 3), "sells": any(g["side"] == "sell" for g in legs)}


def loss(p):
    return "NO LIMIT" if p["max_loss"] is None else o.rupees(p["max_loss"])


def gain(p):
    return "open-ended" if p["max_gain"] is None else o.rupees(p["max_gain"])


def report(p, c, fee, broker):
    L = ["%s %s  to %s   price now %.2f" % (p["symbol"], p["name"], p["expiry"], p["spot"]), "NSE prices of %s\n" % p["as_of"][:16].replace("T", " ")]
    for g in p["legs"]:
        L.append("  %-20s at %8.2f" % (o.leg_text(g), g["price"]))
    L.append("  %d lot%s = %d shares a leg\n" % (p["lots"], "" if p["lots"] == 1 else "s", p["qty"]))
    L.append("  You %-22s %s" % ("receive" if p["credit"] > 0 else "pay", o.rupees(abs(p["credit"]))))
    L.append("  WORST LOSS                 %s" % loss(p))
    L.append("  Best gain                  %s" % gain(p))
    L.append("  Break-even at expiry       %s" % (" and ".join("%.0f (%+.1f%%)" % (b, (b / p["spot"] - 1) * 100) for b in p["break_even"]) or "never, after charges"))
    L.append("  Market's own odds          about %.0f%% of any profit at expiry" % (p["chance"] * 100))
    if p["max_loss"] and p["max_gain"] and p["max_gain"] > 0:
        L.append("  Risk for each ₹1 of gain   ₹%.2f" % (p["max_loss"] / p["max_gain"]))
    L.append("\nAt expiry, after charges:")
    for mv in (-4, -2, -1, 0, 1, 2, 4):
        s = p["spot"] * (1 + mv / 100.0)
        g, cost = o.pnl_at(p["legs"], p["qty"], fee, s)
        L.append("  %+3d%%  %9.0f  %12s" % (mv, s, o.rupees(g - cost, True)))
    L.append("")
    if p["max_loss"] is None:
        L.append("WARNING: a sold option here has nothing protecting it. One jump can cost many times your budget.")
    if p["max_gain"] is not None and p["max_gain"] <= 0:
        L.append("Note: charges are bigger than the best gain. This cannot make money at these prices.")
    if p["sells"]:
        L.append("Note: selling options needs margin. It is not worked out here: read it from your broker's margin calculator.")
    if not p["index"]:
        L.append("Note: share options are settled in shares. Close every leg well before expiry.")
    if any(g["spread_pct"] > 3 for g in p["legs"]):
        L.append("Note: at least one option has a wide gap between buyers and sellers, so closing early would cost more.")
    L.append("Worst and best are for a move of up to 20%%, with %s's ₹%g an order and taxes. Not advice." % (broker, fee))
    return "\n".join(L)


def main(argv=None):
    p = argparse.ArgumentParser(description="Work out an options strategy.")
    p.add_argument("symbol", help="NIFTY, BANKNIFTY, RELIANCE ... or: list")
    p.add_argument("kind", nargs="?", choices=sorted(KINDS) + ["compare"])
    p.add_argument("--leg", action="append", type=parse_leg, default=[], metavar="buy:CE:25800")
    p.add_argument("--expiry", type=o.day_of)
    p.add_argument("--width", type=float, help="points between strikes; default about one expected move")
    p.add_argument("--lots", type=int, default=1)
    p.add_argument("--write", action="store_true", help="save it for options-risk")
    a = p.parse_args(argv)

    def go():
        if a.symbol.lower() == "list":
            for k, (view, how, _) in KINDS.items():
                print("%-14s %-28s %s" % (k, view, how))
            print("\nAll of these have a limited loss. Any other mix: use --leg.")
            return 0
        if bool(a.kind) == bool(a.leg):
            raise o.OptError("give a strategy name (see: strategy.py list) or --leg, not both")
        if a.lots < 1 or a.width is not None and a.width <= 0:
            raise o.OptError("--lots and --width must be above zero")
        cfg = o.settings()
        name, fee = o.broker(cfg)
        c = o.load(a.symbol, a.expiry, cfg["min_days_to_expiry"])
        s = o.state(c)
        width = a.width or default_width(c, s)
        if a.kind == "compare":
            print("%s %.2f, to %s, %d lot%s, width %g. NSE prices of %s\n" % (c["symbol"], c["spot"], c["expiry"], a.lots, "" if a.lots == 1 else "s", width, c["as_of"].strftime("%Y-%m-%d %H:%M")))
            print("%-14s %-28s %11s %11s %7s" % ("", "If you expect", "Worst loss", "Best gain", "Odds"))
            fits = []
            for k in KINDS:
                try:
                    x = plan_of(c, s, k, build(c, s["atm"], k, width), a.lots, fee)
                    print("%-14s %-28s %11s %11s %6.0f%%" % (k, KINDS[k][0], loss(x), gain(x), x["chance"] * 100))
                    if x["max_loss"] <= cfg["max_loss_per_trade"]:
                        fits.append(k)
                except o.OptError as e:
                    print("%-14s not possible: %s" % (k, e))
            print("\nWithin your %s a trade: %s" % (o.rupees(cfg["max_loss_per_trade"]), ", ".join(fits) or "none. A smaller --width lowers the loss of a spread; one lot may simply be too big"))
            print("Odds are the market's own, of any profit at expiry, after charges. High odds come with a bigger loss when wrong.")
            print("The strategy does not make the view right. Not advice.")
            return 0
        legs = [quote(c, *x) for x in a.leg] if a.leg else build(c, s["atm"], a.kind, width)
        if len({(g["type"], g["strike"]) for g in legs}) < len(legs):
            raise o.OptError("the same option is there twice: use --lots")
        x = plan_of(c, s, a.kind or "own mix", legs, a.lots, fee)
        print(report(x, c, fee, name))
        if a.write:
            o.write(o.PLAN, dict(x, made_at=o.now_ist().isoformat()))
            print("\nSaved in %s. Next: options-risk." % o.PLAN)
        return 0
    return o.run("strategy.py", go)


if __name__ == "__main__":
    sys.exit(main())

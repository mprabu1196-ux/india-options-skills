#!/usr/bin/env python3
"""Your options trades, practice or real, with results after charges.

  journal.py open                            # the saved plan, at its prices (practice)
  journal.py open --prices 94.10,23.80       # the prices you really got, in the plan's order
  journal.py show                            # open trades at today's prices
  journal.py close 1 --prices 120.5,31       # or: close 1 (practice: at prices you could trade at now)
  journal.py expire 1 --at 25850             # held to expiry: the final index or share price
  journal.py stats
  journal.py undo
Places nothing. options-risk counts only what is recorded here.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "options-chain"))
import optlib as o

ENOUGH = 30


def load():
    return o.read(o.BOOK, {"trades": []})["trades"]


def save(trades):
    o.write(o.BOOK, {"trades": trades})


def prices_of(text, n):
    try:
        out = [float(x) for x in text.split(",")]
    except ValueError:
        out = []
    if len(out) != n or not all(0 <= x < 1e6 for x in out):
        raise o.OptError("give %d price%s, with commas between them" % (n, "" if n == 1 else "s"))
    return out


def find(trades, number):
    for t in trades:
        if t["id"] == number:
            if t.get("closed"):
                raise o.OptError("trade %d is already closed" % number)
            return t
    raise o.OptError("no trade %d" % number)


def live(t):
    """Prices at which every leg could be closed now: sell at the buyer's price, buy back at the seller's."""
    c = o.load(t["symbol"], o.day_of(t["expiry"]))
    out = []
    for g in t["legs"]:
        q = (c["rows"].get(g["strike"]) or {}).get(g["type"]) or {}
        p = q.get("bid" if g["side"] == "buy" else "ask")
        if p is None or (p <= 0 and g["side"] == "sell"):
            raise o.OptError("no price now for %s" % o.leg_text(g))
        out.append(p)
    return out, c["as_of"]


def line(t):
    return "#%d %-8s %s %s, %d lot%s, to %s" % (t["id"], "PRACTICE" if t["paper"] else "REAL", t["symbol"], t["name"], t["lots"], "" if t["lots"] == 1 else "s", t["expiry"])


def cmd_open(a, trades, cfg):
    plan = o.read(o.PLAN)
    if not plan:
        raise o.OptError("no plan yet: run options-strategy with --write")
    paper = cfg["paper"] and not a.real
    if not paper and not a.prices:
        raise o.OptError("a real trade needs the prices you got: --prices")
    legs = [dict(g) for g in plan["legs"]]
    if a.prices:
        for g, p in zip(legs, prices_of(a.prices, len(legs))):
            g["price"] = p
    if o.day_of(plan["expiry"]) < o.now_ist().date():
        raise o.OptError("the plan's expiry has passed")
    fee = o.broker(cfg)[1]
    x = o.payoff(legs, plan["qty"], fee, plan["spot"])
    t = {"id": max([t["id"] for t in trades] or [0]) + 1, "paper": paper, "opened": o.now_ist().isoformat(timespec="seconds"), "fee": fee,
         "max_loss": None if x["open_loss"] else round(-min(0, x["worst"]), 2), "funds": round(max(0, -x["credit"], a.margin or 0), 2), "legs": legs}
    t.update({k: plan[k] for k in ("symbol", "index", "name", "expiry", "lots", "qty", "spot")})
    trades.append(t)
    save(trades)
    print("Recorded " + line(t))
    for g in legs:
        print("  %-20s at %.2f" % (o.leg_text(g), g["price"]))
    print("  Worst loss %s" % ("NO LIMIT" if t["max_loss"] is None else o.rupees(t["max_loss"])))
    if (o.read(o.CHECK) or {}).get("verdict") != "PASS":
        print("Note: options-risk has not passed this plan.")
    if a.real and cfg["paper"]:
        print("Note: your settings are in practice mode, so options-risk does not count this trade.")
    return 0


def finish(t, trades, how, gross, cost):
    t.update(closed=o.now_ist().isoformat(timespec="seconds"), how=how, gross=round(gross, 2), charges=round(cost, 2), net=round(gross - cost, 2))
    save(trades)
    print("Closed " + line(t))
    print("  %s before charges, %s charges, %s after" % (o.rupees(gross, True), o.rupees(cost), o.rupees(gross - cost, True)))
    return 0


def cmd_close(a, trades, cfg):
    t = find(trades, a.id)
    if a.prices:
        p = prices_of(a.prices, len(t["legs"]))
    elif t["paper"]:
        p, at = live(t)
        if at.date() != o.now_ist().date():
            raise o.OptError("the market is closed: prices are from %s" % at.date())
    else:
        raise o.OptError("a real trade needs the prices you got: --prices")
    t["exit"] = p
    return finish(t, trades, "closed", *o.exit_pnl(t["legs"], t["qty"], t["fee"], p))


def cmd_expire(a, trades, cfg):
    t = find(trades, a.id)
    if o.now_ist().date() < o.day_of(t["expiry"]):
        raise o.OptError("it has not expired yet: that is on %s" % t["expiry"])
    if a.at <= 0:
        raise o.OptError("--at is the final price, above zero")
    if not t["index"]:
        print("Note: share options are settled in shares. Check your broker's contract note: delivery costs are not in this result.")
    t["exit"] = a.at
    return finish(t, trades, "expired", *o.pnl_at(t["legs"], t["qty"], t["fee"], a.at))


def cmd_show(a, trades, cfg):
    left = [t for t in trades if not t.get("closed")]
    for t in left:
        print(line(t) + ", worst loss %s" % ("NO LIMIT" if t["max_loss"] is None else o.rupees(t["max_loss"])))
        if o.day_of(t["expiry"]) < o.now_ist().date():
            print("  Expired. Record it: journal.py expire %d --at FINAL_PRICE" % t["id"])
            continue
        try:
            p, at = live(t)
            g, cost = o.exit_pnl(t["legs"], t["qty"], t["fee"], p)
            print("  If closed now: %s after charges (prices of %s)" % (o.rupees(g - cost, True), at.strftime("%Y-%m-%d %H:%M")))
        except o.OptError as e:
            print("  Value now not known: %s" % e)
        days = (o.day_of(t["expiry"]) - o.now_ist().date()).days
        if days <= (1 if t["index"] else 7):
            print("  %d day%s to expiry: decide whether to close it%s" % (days, "" if days == 1 else "s", "" if t["index"] else ". Share options are settled in shares"))
    if not left:
        print("No open trades.")
    return 0


def cmd_stats(a, trades, cfg):
    done = [t for t in trades if t.get("closed")]
    for paper, title in ((False, "REAL MONEY"), (True, "PRACTICE")):
        n = [t["net"] for t in done if t["paper"] == paper]
        if not n:
            continue
        wins, losses = [x for x in n if x > 0], [x for x in n if x <= 0]
        print("%s  %d finished trade%s\n" % (title, len(n), "" if len(n) == 1 else "s"))
        print("  After charges       %s  (charges %s)" % (o.rupees(sum(n), True), o.rupees(sum(t["charges"] for t in done if t["paper"] == paper))))
        print("  Made money          %d of %d" % (len(wins), len(n)))
        print("  Average win / loss  %s / %s" % (o.rupees(sum(wins) / len(wins), True) if wins else "none", o.rupees(sum(losses) / len(losses), True) if losses else "none"))
        print("  Worst trade         %s" % o.rupees(min(n), True))
        for k in sorted({t["name"] for t in done if t["paper"] == paper}):
            x = [t["net"] for t in done if t["paper"] == paper and t["name"] == k]
            print("    %-16s %3d, %s" % (k, len(x), o.rupees(sum(x), True)))
        if len(n) < ENOUGH:
            print("  Under %d trades, luck can explain this. Sold options can look good for months and lose it all in one day." % ENOUGH)
        print()
    if not done:
        print("No finished trades yet.")
    return 0


def cmd_undo(a, trades, cfg):
    if not trades:
        raise o.OptError("the journal is empty")
    last = max(trades, key=lambda t: t.get("closed") or t["opened"])
    if last.get("closed"):
        for k in ("closed", "how", "gross", "charges", "net", "exit"):
            last.pop(k, None)
        print("Open again: " + line(last))
    else:
        trades.remove(last)
        print("Removed: " + line(last))
    save(trades)
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Options journal.")
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("open")
    q.add_argument("--prices")
    q.add_argument("--margin", type=float, help="margin your broker blocked")
    q.add_argument("--real", action="store_true")
    q.set_defaults(fn=cmd_open)
    q = sub.add_parser("close")
    q.add_argument("id", type=int)
    q.add_argument("--prices")
    q.set_defaults(fn=cmd_close)
    q = sub.add_parser("expire")
    q.add_argument("id", type=int)
    q.add_argument("--at", type=float, required=True)
    q.set_defaults(fn=cmd_expire)
    for n, f in (("show", cmd_show), ("stats", cmd_stats), ("undo", cmd_undo)):
        sub.add_parser(n).set_defaults(fn=f)
    a = p.parse_args(argv)
    return o.run("journal.py", lambda: a.fn(a, load(), o.settings()))


if __name__ == "__main__":
    sys.exit(main())

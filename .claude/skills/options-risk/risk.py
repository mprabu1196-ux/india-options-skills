#!/usr/bin/env python3
"""Checks the saved options plan against your own limits, before any order. PASS or BLOCKED.

  risk.py set --broker groww --budget 50000 --max-loss 2500 --max-day-loss 5000
  risk.py limits
  risk.py check                       # the plan saved by options-strategy
  risk.py check --margin 42000        # when the plan sells options: margin from your broker's calculator
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", d) for d in ("options-chain", "options-journal")]
import optlib as o
import journal

FRESH = 15             # minutes


def fingerprint(plan):
    keep = {k: plan.get(k) for k in ("symbol", "expiry", "lots", "qty")}
    keep["legs"] = [[g[k] for k in ("side", "type", "strike", "price")] for g in plan["legs"]]
    return hashlib.sha256(json.dumps(keep, sort_keys=True).encode()).hexdigest()[:16]


def check(plan, cfg, trades, now, ban, margin=None):
    """(reasons to block, warnings)"""
    no, warn, today = [], [], now.date()
    as_of, left = dt.datetime.fromisoformat(plan["as_of"]), (o.day_of(plan["expiry"]) - today).days
    if as_of.date() != today:
        no.append("the prices are from %s, not today: the market may be closed. Make the plan again when it is open" % as_of.date())
    elif (now - as_of).total_seconds() > FRESH * 60:
        no.append("the prices are over %d minutes old: make the plan again" % FRESH)
    if not (dt.time(9, 20) <= now.time() <= dt.time(15, 0)) or now.weekday() > 4:
        no.append("new trades are allowed from 9:20 to 15:00 on trading days only")
    worst = plan["max_loss"]
    if worst is None:
        if not cfg["allow_unlimited_loss"]:
            no.append("the loss has no limit: a sold option has nothing protecting it")
    elif worst > cfg["max_loss_per_trade"]:
        no.append("it can lose %s, over your %s a trade" % (o.rupees(worst), o.rupees(cfg["max_loss_per_trade"])))
    mine = [t for t in trades if t["paper"] == cfg["paper"]]
    started = [t for t in mine if t["opened"][:10] == str(today)]
    if len(started) >= cfg["max_trades_per_day"]:
        no.append("you already opened %d trades today, your limit" % len(started))
    used = day_loss(mine, str(today))
    if worst is not None and used + worst > cfg["max_loss_per_day"]:
        no.append("today's loss could reach %s, over your %s a day" % (o.rupees(used + worst), o.rupees(cfg["max_loss_per_day"])))
    tied = sum(t.get("funds") or 0 for t in mine if not t.get("closed"))
    need = max(0, -plan["credit"])
    if plan["sells"]:
        if margin is None:
            no.append("it sells options, so it needs margin: read the amount in your broker's margin calculator and add --margin AMOUNT")
        else:
            need = max(need, margin)
    if tied + need > cfg["budget"]:
        no.append("it needs %s%s, over your budget of %s" % (o.rupees(need), " with %s already in use" % o.rupees(tied) if tied else "", o.rupees(cfg["budget"])))
    if left < 0:
        no.append("the expiry has passed")
    elif left < cfg["min_days_to_expiry"]:
        no.append("only %d day%s to expiry, under your minimum of %d: time value falls fastest and prices jump most then" % (left, "" if left == 1 else "s", cfg["min_days_to_expiry"]))
    if not plan["index"]:
        if left < cfg["stock_days_to_expiry"]:
            no.append("%d days to expiry is too close for a share option (your minimum is %d): it is settled in shares" % (left, cfg["stock_days_to_expiry"]))
        warn.append("close every leg before expiry week: share options are settled in shares, about %s here" % o.rupees(plan["spot"] * plan["qty"]))
        if ban is None:
            no.append("NSE's ban list could not be read")
        elif plan["symbol"] in ban:
            no.append("%s is in NSE's F&O ban today: no new positions are allowed" % plan["symbol"])
    for g in plan["legs"]:
        if g["spread_pct"] > cfg["max_spread_pct"]:
            no.append("%s: the gap between buyers and sellers is %.1f%%, over your %.1f%%" % (o.leg_text(g), g["spread_pct"], cfg["max_spread_pct"]))
    if plan["max_gain"] is not None and plan["max_gain"] <= 0:
        no.append("charges are bigger than the best gain")
    if plan["sells"] and left <= cfg["min_days_to_expiry"] + 1:
        warn.append("on expiry day brokers ask 2% of the contract value more as margin on sold options")
    return no, warn


def day_loss(trades, today):
    """Rupees already lost today, plus what today's open trades could still lose."""
    total = 0.0
    for t in trades:
        if t.get("closed", "")[:10] == today:
            total -= min(0, t["net"])
        elif not t.get("closed") and t["opened"][:10] == today:
            total += t.get("max_loss") or 0
    return total


def cmd_set(a):
    cfg = o.read(o.SETTINGS, {}) or {}
    if a.broker:
        key = "custom" if a.broker.lower() == "custom" else o.find_broker(a.broker)
        if not key:
            raise o.OptError("broker %r is not in the list: %s, or custom with --order-fee" % (a.broker, ", ".join(o.BROKERS)))
        cfg["broker"] = key
    for k, v in (("budget", a.budget), ("max_loss_per_trade", a.max_loss), ("max_loss_per_day", a.max_day_loss), ("max_trades_per_day", a.max_trades)):
        if v is not None:
            if v <= 0:
                raise o.OptError("%s must be above zero" % k)
            cfg[k] = v
    if a.order_fee is not None:
        cfg["order_fee"] = a.order_fee
    o.broker(dict(o.DEFAULTS, **cfg))
    o.write(o.SETTINGS, cfg)
    return cmd_limits(a)


def cmd_limits(a):
    c = o.settings()
    name, fee = o.broker(c)
    print("%s MODE   %s, ₹%g an order" % ("PRACTICE" if c["paper"] else "REAL MONEY", name, fee))
    print("  Budget                    %s" % o.rupees(c["budget"]))
    print("  Most to lose on a trade   %s" % o.rupees(c["max_loss_per_trade"]))
    print("  Most to lose in a day     %s" % o.rupees(c["max_loss_per_day"]))
    print("  New trades a day          %d" % c["max_trades_per_day"])
    print("  Days left to expiry       %d or more (shares: %d)" % (c["min_days_to_expiry"], c["stock_days_to_expiry"]))
    print("  Trades without a limit    %s" % ("ALLOWED" if c["allow_unlimited_loss"] else "blocked"))
    return 0


def cmd_check(a):
    plan = o.read(o.PLAN)
    if not plan:
        raise o.OptError("no plan yet: run options-strategy with --write")
    cfg, now, ban = o.settings(), o.now_ist(), None
    if a.margin is not None and a.margin <= 0:
        raise o.OptError("--margin must be above zero")
    if not plan["index"]:
        try:
            ban = o.banned(o.Web().get(o.BAN).decode("utf-8", "replace"))
        except o.OptError:
            pass
    no, warn = check(plan, cfg, journal.load(), now, ban, a.margin)
    print("%s   %s %s, %d lot%s, to %s  (%s mode)" % ("BLOCKED" if no else "PASS", plan["symbol"], plan["name"], plan["lots"], "" if plan["lots"] == 1 else "s",
                                                     plan["expiry"], "practice" if cfg["paper"] else "real money"))
    for x in no:
        print("  X  " + x)
    for x in warn:
        print("  !  " + x)
    o.write(o.CHECK, {"verdict": "BLOCKED" if no else "PASS", "reasons": no, "fingerprint": fingerprint(plan), "at": now.isoformat(), "margin": a.margin})
    print("\nInside your limits is not the same as a good trade. Not advice." if not no else "\nDo not loosen a limit to let this through.")
    if not no:
        print("Next: options-ticket, within %d minutes." % FRESH)
    return 1 if no else 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Check an options plan against your limits.")
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("set")
    q.add_argument("--broker")
    q.add_argument("--order-fee", type=float, help="for --broker custom: rupees an order")
    q.add_argument("--budget", type=float)
    q.add_argument("--max-loss", type=float)
    q.add_argument("--max-day-loss", type=float)
    q.add_argument("--max-trades", type=int)
    q.set_defaults(fn=cmd_set)
    sub.add_parser("limits").set_defaults(fn=cmd_limits)
    q = sub.add_parser("check")
    q.add_argument("--margin", type=float, help="rupees, from your broker's margin calculator")
    q.set_defaults(fn=cmd_check)
    a = p.parse_args(argv)
    return o.run("risk.py", lambda: a.fn(a))


if __name__ == "__main__":
    sys.exit(main())

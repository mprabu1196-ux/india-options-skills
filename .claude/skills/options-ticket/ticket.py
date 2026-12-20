#!/usr/bin/env python3
"""Writes a checked options plan out in plain words, in the safe order, to enter in any broker's app by hand.

  ticket.py
Connects to no broker. It cannot place, change or cancel an order.
"""
import argparse
import datetime as dt
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", d) for d in ("options-chain", "options-risk")]
import optlib as o
import risk


def ready(plan, got, now):
    """'' when this exact plan passed within the last few minutes, else why not."""
    if not plan or not got:
        return "there is no checked plan: run options-strategy with --write, then options-risk"
    if got["fingerprint"] != risk.fingerprint(plan):
        return "the plan changed since the check: run options-risk again"
    if got["verdict"] != "PASS":
        return "options-risk blocked it: " + "; ".join(got["reasons"])
    if not 0 <= (now - dt.datetime.fromisoformat(got["at"])).total_seconds() <= risk.FRESH * 60:
        return "the check is over %d minutes old: make the plan and check it again" % risk.FRESH
    return ""


def words(plan, cfg, margin=None):
    name, _ = o.broker(cfg)
    legs = sorted(plan["legs"], key=lambda g: g["side"] != "buy")         # protection first
    L = ["%s  %s %s  (%s)\n" % ("PRACTICE TICKET" if cfg["paper"] else "ORDER TICKET", plan["symbol"], plan["name"], name)]
    for i, g in enumerate(legs, 1):
        L.append("%d. %s  %s %s %g %s   %d lot%s (%d)   LIMIT %.2f" % (i, g["side"].upper(), plan["symbol"], plan["expiry"], g["strike"], g["type"],
                 plan["lots"], "" if plan["lots"] == 1 else "s", plan["qty"], g["price"]))
    if len(legs) > 1:
        L.append("\nEnter them in this order. Buying first keeps the loss limited and the margin lower. If a later leg does not fill,\nyou do not have the planned strategy: fill it, or close what you have.")
    L.append("\n  Worst loss      %s" % ("NO LIMIT" if plan["max_loss"] is None else o.rupees(plan["max_loss"])))
    L.append("  Break-even      %s" % (" and ".join("%.0f" % b for b in plan["break_even"]) or "never"))
    L.append("  To get out      %sdo it before %s 15:00" % ("buy back the sold options first, then sell the others; " if plan["sells"] else "sell what you bought; ", plan["expiry"]))
    if margin:
        L.append("  Margin          %s by your broker's calculator" % o.rupees(margin))
    if not plan["index"]:
        L.append("  Share option    close it before expiry week, or it is settled in shares")
    L.append("\nNothing has been placed. Use limit orders, and check the expiry, strike, CE or PE, and lots on your broker's screen.")
    L.append("After it fills, record the real prices with options-journal, in the order the plan lists them:\n  %s" % ", ".join(map(o.leg_text, plan["legs"])))
    L.append("Education and tooling, not financial advice.")
    return "\n".join(L)


def main(argv=None):
    argparse.ArgumentParser(description="Write out a checked plan for hand entry.").parse_args(argv)

    def go():
        plan, got = o.read(o.PLAN), o.read(o.CHECK)
        why = ready(plan, got, o.now_ist())
        if why:
            raise o.OptError("NO TICKET: " + why)
        print(words(plan, o.settings(), got.get("margin")))
        return 0
    return o.run("ticket.py", go)


if __name__ == "__main__":
    sys.exit(main())

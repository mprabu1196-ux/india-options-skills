#!/usr/bin/env python3
"""Are options dear or cheap? Compares what they expect with how much the price has really been moving.

  volatility.py NIFTY
  volatility.py RELIANCE
"""
import argparse
import datetime as dt
import json
import math
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "options-chain"))
import optlib as o

YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/%s?range=1y&interval=1d"
NAMES = {"NIFTY": "^NSEI", "BANKNIFTY": "^NSEBANK"}


def closes(web, ysym):
    try:
        res = json.loads(web.get(YAHOO % urllib.parse.quote(ysym, safe="")).decode("utf-8"))["chart"]["result"][0]
        got = [c for c in res["indicators"]["quote"][0]["close"] if c]
    except (ValueError, KeyError, TypeError, IndexError):
        got = []
    if len(got) < 60:
        raise o.OptError("Yahoo has too little price history for %s" % ysym)
    return got


def realised(c, n):
    """Yearly volatility of the last n daily moves."""
    r = [math.log(b / a) for a, b in zip(c[-n - 1:], c[-n:])]
    return math.sqrt(sum(x * x for x in r) / len(r) * 252)


def trading_days(as_of, expiry):
    """Sessions left, counting weekdays and the unfinished part of today."""
    n, d = 0.0, as_of.date()
    while d <= expiry:
        if d.weekday() < 5:
            n += 1 if d > as_of.date() else min(1, max(0, (15.5 - as_of.hour - as_of.minute / 60.0) / 6.25))
        d += dt.timedelta(1)
    return n


def rank(values):
    """Share of the earlier values that were below the last one, 0 to 100."""
    return sum(v < values[-1] for v in values[:-1]) / (len(values) - 1) * 100


def main(argv=None):
    p = argparse.ArgumentParser(description="Are options dear or cheap?")
    p.add_argument("symbol")
    p.add_argument("--expiry", type=o.day_of)
    a = p.parse_args(argv)

    def go():
        web, cfg = o.Web(), o.settings()
        c = o.load(a.symbol, a.expiry, cfg["min_days_to_expiry"], web)
        s = o.state(c)
        left = trading_days(c["as_of"], c["expiry"])
        if left < .5:
            raise o.OptError("this expiry is nearly over: give a later one with --expiry")
        hope = s["vol"] * math.sqrt(s["t"] / left * 252)       # per trading day, so a weekend does not hide movement
        print("%s  %.2f   options to %s\nNSE prices of %s\n" % (c["symbol"], c["spot"], c["expiry"], c["as_of"].strftime("%Y-%m-%d %H:%M")))
        if not c["index"] or c["symbol"] in NAMES:
            past = closes(web, NAMES.get(c["symbol"], c["symbol"] + ".NS"))
            r20, r60 = realised(past, 20), realised(past, 60)
            gap = hope / r20
            print("OPTIONS EXPECT %s than the last month's movement\n" % ("MORE" if gap > 1.15 else "LESS" if gap < .87 else "ABOUT THE SAME"))
            print("  Options expect            %.1f%% a year, about %.1f%% a day" % (hope * 100, hope / math.sqrt(252) * 100))
            print("  Really moved, 20 days     %.1f%% a year, about %.1f%% a day" % (r20 * 100, r20 / math.sqrt(252) * 100))
            print("  Really moved, 60 days     %.1f%% a year" % (r60 * 100))
        else:
            print("  Options expect            %.1f%% a year, about %.1f%% a day" % (hope * 100, hope / math.sqrt(252) * 100))
            print("  Really moved              not known: no free price history for %s" % c["symbol"])
        vix = closes(web, "^INDIAVIX")
        k = rank(vix)
        print("  India VIX                 %.1f, higher than on %.0f%% of days in the past year (%s)" % (vix[-1], k, "high" if k >= 75 else "low" if k <= 25 else "middle"))
        if not c["index"]:
            print("\nNote: VIX is about the NIFTY, not this share. Free data has no history of this share's own option prices.")
            print("Results or other news before expiry often explain high expectations: check the dates.")
        print("\nDear options can still gain and cheap ones can still go to zero. This does not say which way the price will go. Not advice.")
        return 0
    return o.run("volatility.py", go)


if __name__ == "__main__":
    sys.exit(main())

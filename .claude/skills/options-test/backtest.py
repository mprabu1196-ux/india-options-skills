#!/usr/bin/env python3
"""How would a weekly NIFTY strategy have done, using NSE's official past option prices, after charges?

  backtest.py                        # every strategy, 52 expiries, opened 4 sessions before expiry
  backtest.py --weeks 100 --days-before 2 --width-pct 1
Opened at the day's closing prices, held to expiry. The first run downloads about 130 MB from NSE and keeps a small part of it.
"""
import argparse
import concurrent.futures
import csv
import datetime as dt
import gzip
import io
import json
import os
import statistics
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", d) for d in ("options-chain", "options-strategy")]
import optlib as o
import strategy

URL = "https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_%s_F_0000.csv.zip"
CACHE = os.path.join(o.DATA, "history-2")
EXTRA = {"short-straddle": [("sell", "CE", 0), ("sell", "PE", 0)]}         # shown for comparison; its loss has no limit


def shrink(text, symbol="NIFTY"):
    """One day's official file -> {spot, lot, settle, options: {expiry: {"25800CE": close}}}, only contracts that traded.
    settle: on an expiry day, the official price its options were settled at."""
    out = {"spot": None, "lot": None, "settle": None, "options": {}}
    for r in csv.DictReader(io.StringIO(text)):
        if r["TckrSymb"] != symbol or r["FinInstrmTp"] != "IDO":
            continue
        out["spot"], out["lot"] = float(r["UndrlygPric"]), int(r["NewBrdLotQty"])
        k = float(r["StrkPric"])
        if r["FininstrmActlXpryDt"] == r["TradDt"] and abs(float(r["SttlmPric"] or 0) / out["spot"] - 1) < .05:
            out["settle"] = float(r["SttlmPric"])
        if int(r["TtlTradgVol"] or 0) > 0 and float(r["ClsPric"]) > 0 and abs(k / out["spot"] - 1) < .1:
            out["options"].setdefault(r["FininstrmActlXpryDt"], {})["%g%s" % (k, r["OptnTp"])] = float(r["ClsPric"])
        else:
            out["options"].setdefault(r["FininstrmActlXpryDt"], {})
    return out if out["spot"] else None


def day_file(d):
    """The shrunk file of one day, or None when the market was closed."""
    path = os.path.join(CACHE, "%s.json.gz" % d)
    if os.path.exists(path):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            return json.load(fh)
    try:
        raw = o.Web().get(URL % d.strftime("%Y%m%d"), timeout=90)
    except o.OptError as e:
        if "not found" in str(e):
            return None
        raise
    z = zipfile.ZipFile(io.BytesIO(raw))
    doc = shrink(z.read(z.namelist()[0]).decode("utf-8"))
    if doc:
        os.makedirs(CACHE, exist_ok=True)
        with gzip.open(path + ".tmp", "wt", encoding="utf-8") as fh:
            json.dump(doc, fh)
        os.replace(path + ".tmp", path)
    return doc


def back(d, sessions, get=day_file):
    """The trading day `sessions` before d, with its file."""
    doc = None
    for _ in range(sessions * 2 + 12):
        d -= dt.timedelta(1)
        if d.weekday() < 5:
            doc = get(d)
            if doc:
                sessions -= 1
                if not sessions:
                    return d, doc
    return None, None


def legs_for(doc, expiry, shape, width, slip):
    """Legs at that day's closing prices, made worse by the slippage, or None when a strike did not trade."""
    chain = doc["options"].get(str(expiry)) or {}
    both = sorted(float(k[:-2]) for k in chain if k.endswith("CE") and k[:-2] + "PE" in chain)
    if not both:
        return None
    atm, out = min(both, key=lambda k: abs(k - doc["spot"])), []
    for side, kind, n in shape:
        want = atm + n * width
        ks = [float(k[:-2]) for k in chain if k.endswith(kind)]
        k = min(ks, key=lambda x: abs(x - want))
        if abs(k - want) > width * .3:
            return None
        p = chain["%g%s" % (k, kind)]
        cost = max(.05, p * slip)
        out.append({"side": side, "type": kind, "strike": k, "price": p + cost if side == "buy" else max(.05, p - cost)})
    return out if len({(g["type"], g["strike"]) for g in out}) == len(out) else None


def expiry_list(weeks, today, get=day_file):
    """Past NIFTY expiries, newest last, read from files spread over the period."""
    marks, d = [], today - dt.timedelta(1)
    stop = today - dt.timedelta(weeks * 7 + 21)
    while d > stop - dt.timedelta(21):
        marks.append(d)
        d -= dt.timedelta(21)

    def near(d):
        for _ in range(8):
            doc = get(d) if d.weekday() < 5 else None
            if doc:
                return d, doc
            d -= dt.timedelta(1)
        return d, None
    found = set()
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        for d, doc in pool.map(near, marks):
            for e in (doc or {}).get("options", {}):
                e = dt.date.fromisoformat(e)
                if d <= e <= d + dt.timedelta(31) and e < today:
                    found.add(e)
    return sorted(found)[-weeks:]


def main(argv=None):
    p = argparse.ArgumentParser(description="Test weekly NIFTY option strategies on official past prices.")
    p.add_argument("--weeks", type=int, default=52)
    p.add_argument("--days-before", type=int, default=4, help="sessions before expiry to open")
    p.add_argument("--width-pct", type=float, default=1.0, help="gap between strikes, percent of the index")
    p.add_argument("--slippage", type=float, default=1.0, help="percent of each price lost on opening")
    a = p.parse_args(argv)

    def go():
        if not 10 <= a.weeks <= 110 or not 1 <= a.days_before <= 4 or not .4 <= a.width_pct <= 3 or not 0 <= a.slippage <= 20:
            raise o.OptError("--weeks 10 to 110, --days-before 1 to 4, --width-pct 0.4 to 3, --slippage 0 to 20")
        name, fee = o.broker(o.settings())
        days = expiry_list(a.weeks, o.now_ist().date())
        if len(days) < 10:
            raise o.OptError("too few past expiries could be read")

        def fetch(e):
            try:
                end = day_file(e)
                d, doc = back(e, a.days_before)
                return e, end, doc
            except o.OptError:
                return e, None, None
        with concurrent.futures.ThreadPoolExecutor(5) as pool:
            got = list(pool.map(fetch, days))
        usable = [x for x in got if x[1] and x[2] and x[1]["settle"]]
        if len(usable) < 10:
            raise o.OptError("too few past expiries could be read. Try again later")
        print("WEEKLY NIFTY OPTIONS  %d expiries, %s to %s" % (len(usable), usable[0][0], usable[-1][0]))
        print("Opened %d session%s before expiry at closing prices, held to expiry, one lot, after charges\n" % (a.days_before, "" if a.days_before == 1 else "s"))
        print("%-15s %5s %8s %11s %12s %12s  %s" % ("", "Times", "Made money", "Average", "Worst", "Total", "Older / newer half"))
        shapes = dict({k: v[2] for k, v in strategy.KINDS.items()}, **EXTRA)
        skipped = 0
        for k, shape in shapes.items():
            res = []
            for e, end, doc in usable:
                legs = legs_for(doc, e, shape, doc["spot"] * a.width_pct / 100, a.slippage / 100)
                if not legs:
                    skipped += 1
                    continue
                g, c = o.pnl_at(legs, doc["lot"], fee, end["settle"])
                res.append(g - c)
            if len(res) < 10:
                print("%-15s too few usable weeks" % k)
                continue
            h = len(res) // 2
            print("%-15s %5d %9.0f%% %11s %12s %12s  %s / %s%s" % (k, len(res), sum(x > 0 for x in res) / len(res) * 100, o.rupees(statistics.mean(res), True), o.rupees(min(res), True),
                  o.rupees(sum(res), True), o.rupees(statistics.mean(res[:h]), True), o.rupees(statistics.mean(res[h:]), True), "   (loss has no limit)" if k in EXTRA else ""))
        if len(usable) < len(days):
            print("\nPARTIAL: %d of %d expiries had no usable file." % (len(days) - len(usable), len(days)))
        if skipped:
            print("\nLeft out %d cases where a strike had not traded." % skipped)
        print("\nCharges: %s at ₹%g an order, today's tax rates on every year. Slippage %g%% of each price." % (name, fee, a.slippage))
        print("Settled at NSE's official price. The closing prices used to open are not always prices you could get.")
        print("About %d weeks is one kind of market: a different year can turn this table upside down. With this many strategies," % len(usable))
        print("the best row is partly luck. Past results do not repeat on request. Not advice.")
        return 0
    return o.run("backtest.py", go)


if __name__ == "__main__":
    sys.exit(main())

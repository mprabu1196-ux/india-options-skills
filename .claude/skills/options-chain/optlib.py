"""Shared by every options-* program: NSE option prices, pricing sums, charges and settings. Python standard library only."""
import csv
import datetime as dt
import gzip
import http.cookiejar
import io
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DATA = "options-data"
SETTINGS, PLAN, CHECK, BOOK = (os.path.join(DATA, n) for n in ("settings.json", "plan.json", "check.json", "journal.json"))
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
INDICES = ("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50")
CHAIN = "https://www.nseindia.com/api/option-chain-v3?type=%s&symbol=%s&expiry=%s"
DATES = "https://www.nseindia.com/api/option-chain-contract-info?symbol=%s"
LOTS = "https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv"
BAN = "https://nsearchives.nseindia.com/content/fo/fo_secban.csv"
RATE = 0.06                       # yearly interest used in the pricing sums; matters little for short options

# Rupees per executed options order, from each broker's own price page, read 2026-12-20. They change: check yours.
BROKERS = {"zerodha": ("Zerodha", 20), "groww": ("Groww", 20), "upstox": ("Upstox", 20), "angelone": ("Angel One", 20),
           "dhan": ("Dhan", 20), "fyers": ("FYERS", 20), "kotakneo": ("Kotak Neo", 10), "5paisa": ("5paisa", 20),
           "hdfcsky": ("HDFC SKY", 20), "other": ("Other broker", 20)}
# NSE equity options, percent. STT from 2026-04-01 (NSE); the rest from Zerodha's charges page, read 2026-12-20.
STT_SELL, STT_EXERCISE, EXCHANGE, SEBI, STAMP_BUY, GST = .15, .15, .03553, .0001, .003, 18.0

DEFAULTS = {"paper": True, "broker": "other", "budget": 50000, "max_loss_per_trade": 2500, "max_loss_per_day": 5000, "max_trades_per_day": 2,
            "min_days_to_expiry": 2, "max_spread_pct": 3.0, "allow_unlimited_loss": False, "stock_days_to_expiry": 7}


class OptError(Exception):
    """A plain message for the user."""


# ------------------------------------------------------------------ files and settings
def read(path, default=None):
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except ValueError:
        raise OptError("%s is damaged: nothing was changed" % path)


def write(path, doc):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, ensure_ascii=False)
    os.replace(path + ".tmp", path)


def settings():
    """Saved settings over the defaults. A broker chosen for the india-* skills is used when none is chosen here."""
    mine = read(SETTINGS, {}) or {}
    out = dict(DEFAULTS, **mine)
    if "broker" not in mine:
        day = read(os.path.join("trader-in", "config.json"), {}) or {}
        if day.get("broker") in BROKERS:
            out["broker"] = day["broker"]
    return out


def find_broker(name):
    flat = lambda s: "".join(c for c in str(s).lower() if c.isalnum())
    for k, (label, _) in BROKERS.items():
        if flat(name) in (flat(k), flat(label)):
            return k
    return None


def broker(cfg):
    """(name, rupees an order)"""
    if cfg.get("broker") == "custom":
        fee = cfg.get("order_fee")
        if not isinstance(fee, (int, float)) or fee < 0:
            raise OptError('a custom broker needs "order_fee" in %s' % SETTINGS)
        return cfg.get("broker_name") or "Your broker", float(fee)
    key = find_broker(cfg.get("broker"))
    if not key:
        raise OptError("broker %r is not in the list: %s, or custom" % (cfg.get("broker"), ", ".join(BROKERS)))
    return BROKERS[key]


def now_ist():
    return dt.datetime.now(IST)


# ------------------------------------------------------------------ download
class Web:
    def __init__(self):
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.warm = False

    def get(self, url, api=False, timeout=45):
        head = {"User-Agent": UA, "Accept": "application/json,*/*", "Accept-Language": "en-US,en;q=0.9", "Accept-Encoding": "gzip",
                "Referer": "https://www.nseindia.com/option-chain"}
        last = None
        for n in range(3):
            try:
                if api and not self.warm:
                    with self.opener.open(urllib.request.Request(head["Referer"], headers=dict(head, Accept="text/html")), timeout=timeout) as r:
                        r.read()
                    self.warm = True
                with self.opener.open(urllib.request.Request(url, headers=head), timeout=timeout) as r:
                    data = r.read()
                    if r.headers.get("Content-Encoding") == "gzip":
                        data = gzip.decompress(data)
                if api and data[:1] not in (b"{", b"["):
                    raise OSError("NSE sent a web page, not data")
                return data
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    raise OptError("not found: %s" % url.split("/")[-1])
                last, self.warm = e, False
            except OSError as e:
                last, self.warm = e, False
            time.sleep(1 + 2 * n)
        raise OptError("NSE did not answer (%s). Try again in a minute; some VPNs and offices are blocked" % last)

    def json(self, url):
        try:
            return json.loads(self.get(url, api=True).decode("utf-8"))
        except ValueError:
            raise OptError("NSE sent something that could not be read")


def day_of(text):
    for f in ("%d-%b-%Y", "%d-%m-%Y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(str(text).strip().title() if "b" in f else str(text).strip(), f).date()
        except ValueError:
            pass
    raise OptError("%r is not a date like 2026-12-29" % text)


def clean_symbol(s):
    s = s.strip().upper()
    s = {"NIFTY50": "NIFTY", "NIFTY 50": "NIFTY", "BANK NIFTY": "BANKNIFTY", "NIFTYBANK": "BANKNIFTY"}.get(s, s)
    if s in ("SENSEX", "BANKEX"):
        raise OptError("%s options trade on BSE. These skills read NSE only" % s)
    if not re.match(r"^[A-Z0-9&-]{1,20}$", s):
        raise OptError("%r is not an NSE symbol" % s)
    return s


def expiries(web, symbol):
    got = sorted(day_of(d) for d in web.json(DATES % urllib.parse.quote(symbol, safe="")).get("expiryDates") or [])
    if not got:
        raise OptError("NSE lists no options for %s" % symbol)
    return got


def pick_expiry(days, today, at_least):
    left = [d for d in days if d >= today]
    good = [d for d in left if (d - today).days >= at_least]
    if not left:
        raise OptError("no expiry is left in the list")
    return (good or left)[0]


def parse_chain(doc, symbol):
    """NSE's reply -> {symbol, index, spot, as_of, expiry, rows: {strike: {"CE": quote, "PE": quote}}}"""
    rec = doc.get("records") or {}
    rows, exp = {}, None
    for r in rec.get("data") or []:
        for t in ("CE", "PE"):
            q = r.get(t) or {}
            if not q.get("identifier"):
                continue
            exp = exp or day_of(q["expiryDate"])
            f = lambda k: float(q.get(k) or 0)
            rows.setdefault(float(q["strikePrice"]), {})[t] = {
                "bid": f("buyPrice1"), "ask": f("sellPrice1"), "last": f("lastPrice"), "oi": f("openInterest"),
                "oi_change": f("changeinOpenInterest"), "volume": f("totalTradedVolume")}
    if not rows or not rec.get("underlyingValue"):
        raise OptError("NSE sent no option prices for %s: check the symbol and expiry" % symbol)
    try:
        as_of = dt.datetime.strptime(rec["timestamp"], "%d-%b-%Y %H:%M:%S").replace(tzinfo=IST)
    except (KeyError, TypeError, ValueError):
        raise OptError("NSE's reply has no time, so the prices cannot be trusted")
    return {"symbol": symbol, "index": symbol in INDICES, "spot": float(rec["underlyingValue"]), "as_of": as_of, "expiry": exp, "rows": rows}


def lot_size(text, symbol, expiry):
    table = [[c.strip() for c in r] for r in csv.reader(io.StringIO(text))]
    want = expiry.strftime("%b-%y").upper()
    if want not in table[0]:
        raise OptError("NSE's lot list has no %s" % want)
    for r in table[1:]:
        if len(r) > 1 and r[1] == symbol:
            v = r[table[0].index(want)]
            if v.isdigit():
                return int(v)
    raise OptError("NSE's lot list has no lot size for %s in %s" % (symbol, want))


def banned(text):
    return {r.split(",")[1].strip() for r in text.splitlines()[1:] if r.count(",") >= 1 and r.split(",")[0].strip().isdigit()}


def load(symbol, expiry=None, min_days=0, web=None):
    """The chain with its lot size. expiry: a date, or None for the nearest one at least min_days away."""
    web, symbol = web or Web(), clean_symbol(symbol)
    days = expiries(web, symbol)
    if expiry is None:
        expiry = pick_expiry(days, now_ist().date(), min_days)
    elif expiry not in days:
        raise OptError("%s has no %s expiry. Next ones: %s" % (symbol, expiry, ", ".join(map(str, days[:5]))))
    kind = "Indices" if symbol in INDICES else "Equity"
    c = parse_chain(web.json(CHAIN % (kind, urllib.parse.quote(symbol, safe=""), expiry.strftime("%d-%b-%Y"))), symbol)
    if c["expiry"] != expiry:
        raise OptError("NSE sent a different expiry")
    c["lot"] = lot_size(web.get(LOTS).decode("utf-8", "replace"), symbol, expiry)
    return c


# ------------------------------------------------------------------ pricing
def cdf(x):
    return .5 * math.erfc(-x / math.sqrt(2))


def pdf(x):
    return math.exp(-x * x / 2) / math.sqrt(2 * math.pi)


def years(as_of, expiry):
    end = dt.datetime.combine(expiry, dt.time(15, 30), IST)
    return max((end - as_of).total_seconds(), 60) / (365 * 86400.0)


def price(fwd, strike, t, vol, kind, rate=RATE):
    """Black's formula: the value of a European option from the forward price."""
    sd = vol * math.sqrt(t)
    if sd <= 0:
        return math.exp(-rate * t) * max(0, (fwd - strike) if kind == "CE" else (strike - fwd))
    d1 = math.log(fwd / strike) / sd + sd / 2
    s = 1 if kind == "CE" else -1
    return math.exp(-rate * t) * s * (fwd * cdf(s * d1) - strike * cdf(s * (d1 - sd)))


def implied(value, fwd, strike, t, kind, rate=RATE):
    """The yearly volatility that gives this price, or None when no volatility can."""
    lo, hi = 1e-4, 5.0
    if value is None or not price(fwd, strike, t, lo, kind, rate) + 1e-9 < value < price(fwd, strike, t, hi, kind, rate):
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if price(fwd, strike, t, mid, kind, rate) < value else (lo, mid)
    return (lo + hi) / 2


def greeks(fwd, strike, t, vol, kind, rate=RATE):
    """delta (a share, per 1 point of forward), gamma, theta (a day), vega (per 1 point of volatility)."""
    sd, disc = vol * math.sqrt(t), math.exp(-rate * t)
    d1 = math.log(fwd / strike) / sd + sd / 2
    later = price(fwd, strike, max(t - 1 / 365.0, 1e-9), vol, kind, rate)
    return {"delta": disc * (cdf(d1) if kind == "CE" else cdf(d1) - 1), "gamma": disc * pdf(d1) / (fwd * sd),
            "theta": later - price(fwd, strike, t, vol, kind, rate), "vega": disc * fwd * pdf(d1) * math.sqrt(t) / 100}


def mid(q):
    """Middle of bid and ask, or None when either side is missing."""
    return (q["bid"] + q["ask"]) / 2 if q and q["bid"] > 0 and q["ask"] >= q["bid"] else None


def spread_pct(q):
    m = mid(q)
    return None if not m else (q["ask"] - q["bid"]) / m * 100


def state(c):
    """Adds forward, time, at-the-money strike and volatility, from prices on both sides near the money."""
    t = years(c["as_of"], c["expiry"])
    both = [(abs(mid(r["CE"]) - mid(r["PE"])), k) for k, r in c["rows"].items()
            if abs(k / c["spot"] - 1) < .1 and mid(r.get("CE")) and mid(r.get("PE"))]
    if not both:
        raise OptError("no option near today's price has both a buyer and a seller, so nothing can be worked out")
    k = min(both)[1]
    r = c["rows"][k]
    fwd = k + (mid(r["CE"]) - mid(r["PE"])) * math.exp(RATE * t)
    vols = [v for v in (implied(mid(r[x]), fwd, k, t, x) for x in ("CE", "PE")) if v]
    if not vols:
        raise OptError("the at-the-money prices do not make sense together, so nothing can be worked out")
    return dict(c, t=t, fwd=fwd, atm=min(c["rows"], key=lambda s: (abs(s - c["spot"]), s)), vol=sum(vols) / len(vols))


def below(x, fwd, t, vol):
    """The market's own odds that the price ends below x."""
    if x <= 0:
        return 0.0
    sd = vol * math.sqrt(t)
    return cdf((math.log(x / fwd) + sd * sd / 2) / sd)


# ------------------------------------------------------------------ charges and payoff
def order_charges(value, side, fee):
    """Charges in rupees for one executed order worth `value` of premium."""
    exch, sebi = value * EXCHANGE / 100, value * SEBI / 100
    tax = value * (STT_SELL if side == "sell" else STAMP_BUY) / 100
    return fee + exch + sebi + tax + (fee + exch + sebi) * GST / 100


def intrinsic(leg, s):
    return max(0.0, s - leg["strike"] if leg["type"] == "CE" else leg["strike"] - s)


def pnl_at(legs, qty, fee, s):
    """(before charges, charges) in rupees when every leg is held to expiry and the price ends at s."""
    gross = cost = 0.0
    for g in legs:
        sign, value = (1 if g["side"] == "buy" else -1), intrinsic(g, s)
        gross += sign * (value - g["price"]) * qty
        cost += order_charges(g["price"] * qty, g["side"], fee) + fee * (1 + GST / 100)      # brokers also charge at expiry
        if sign > 0:
            cost += value * qty * STT_EXERCISE / 100
    return gross, cost


def exit_pnl(legs, qty, fee, prices):
    """(before charges, charges) when every leg is closed at these prices."""
    gross = cost = 0.0
    for g, p in zip(legs, prices):
        sign, back = (1, "sell") if g["side"] == "buy" else (-1, "buy")
        gross += sign * (p - g["price"]) * qty
        cost += order_charges(g["price"] * qty, g["side"], fee) + order_charges(p * qty, back, fee)
    return gross, cost


def payoff(legs, qty, fee, spot, fwd=None, t=None, vol=None):
    """Worst and best result after charges for an end price within 20% of today, break-evens, and the odds of a profit."""
    net = lambda s: (lambda g, c: g - c)(*pnl_at(legs, qty, fee, s))
    n = lambda kind: sum(1 if g["side"] == "buy" else -1 for g in legs if g["type"] == kind)
    lo, hi = spot * .8, spot * 1.2
    pts = sorted({lo, hi, *(g["strike"] for g in legs if lo < g["strike"] < hi)})
    val = [net(p) for p in pts]
    even = [a + (b - a) * va / (va - vb) for a, b, va, vb in zip(pts, pts[1:], val, val[1:]) if (va > 0) != (vb > 0)]
    out = {"worst": min(val), "best": max(val), "break_even": even, "open_loss": n("CE") < 0 or n("PE") < 0, "open_gain": n("CE") > 0 or n("PE") > 0,
           "credit": sum((1 if g["side"] == "sell" else -1) * g["price"] for g in legs) * qty}
    if vol:
        edges = [0.0] + even + [float("inf")]
        p = lambda x: 1.0 if x == float("inf") else below(x, fwd, t, vol)
        inside = lambda a, b: net((a + b) / 2 if b < float("inf") else max(a * 1.01, hi)) if a > 0 else net(min(b * .99, lo) if b < float("inf") else lo)
        out["chance"] = sum(p(b) - p(a) for a, b in zip(edges, edges[1:]) if inside(a, b) > 0)
    return out


def rupees(x, sign=False):
    s = "%.0f" % abs(x)
    head, tail = s[:-3], s[-3:]
    while head:
        tail, head = head[-2:] + "," + tail, head[:-2]
    return ("-" if x < 0 and s != "0" else "+" if sign else "") + "₹" + tail


def leg_text(g):
    return "%s %g %s" % (g["side"].upper(), g["strike"], "call" if g["type"] == "CE" else "put")


def start():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")


def run(name, fn):
    """Call fn(), turning expected problems into one plain line."""
    start()
    try:
        return fn()
    except (OptError, OSError) as e:
        print("%s: %s" % (name, e), file=sys.stderr)
        return 1

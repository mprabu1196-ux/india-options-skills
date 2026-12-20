import contextlib
import datetime as dt
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.join(TOP, ".claude", "skills")
NAMES = ["options-chain", "options-greeks", "options-journal", "options-learn", "options-risk", "options-strategy", "options-test", "options-ticket", "options-volatility"]
sys.path[:0] = [os.path.join(ROOT, n) for n in NAMES]
import backtest
import chain
import greeks
import journal
import optlib as o
import risk
import strategy
import ticket
import volatility

NOW = dt.datetime(2026, 12, 18, 11, 0, tzinfo=o.IST)
LOTS = "UNDERLYING   ,SYMBOL    ,DEC-26     ,JAN-27     \nNIFTY 50  ,NIFTY     ,65         ,65         \nX         ,RELIANCE  ,500        ,           \n"


def leg(side, kind, strike, price, spread=1.0):
    return {"side": side, "type": kind, "strike": float(strike), "price": price, "spread_pct": spread}


class Case(unittest.TestCase):
    def setUp(self):
        self.dir, self.was, self.real = tempfile.mkdtemp(), os.getcwd(), (o.now_ist, o.load)
        os.chdir(self.dir)
        with open(os.path.join(TOP, "tests", "fixtures", "nifty-2026-12-18.json"), encoding="utf-8") as fh:
            self.doc = json.load(fh)
        self.chain = dict(o.parse_chain(self.doc, "NIFTY"), lot=65)
        self.chain["as_of"] = NOW
        o.now_ist = lambda: NOW
        o.load = lambda *a, **k: self.chain

    def tearDown(self):
        os.chdir(self.was)
        o.now_ist, o.load = self.real
        shutil.rmtree(self.dir)

    def run_(self, mod, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = mod.main(list(argv))
        return code, out.getvalue()


class Pricing(Case):
    def test_textbook_value(self):
        # Hull: price 42, strike 40, 10% interest, 20% volatility, 6 months: call 4.76, put 0.81
        f = 42 * math.exp(.05)
        self.assertAlmostEqual(o.price(f, 40, .5, .2, "CE", .1), 4.76, 2)
        self.assertAlmostEqual(o.price(f, 40, .5, .2, "PE", .1), .81, 2)

    def test_volatility_comes_back(self):
        for kind in ("CE", "PE"):
            for k in (90, 100, 115):
                self.assertAlmostEqual(o.implied(o.price(100, k, .1, .3, kind), 100, k, .1, kind), .3, 4)
        self.assertIsNone(o.implied(0, 100, 100, .1, "CE"))
        self.assertIsNone(o.implied(5, 110, 100, .1, "CE"))
        self.assertIsNone(o.implied(None, 100, 100, .1, "CE"))

    def test_greeks_match_small_steps(self):
        for kind in ("CE", "PE"):
            g, p = o.greeks(100, 103, .1, .25, kind), lambda f=100, v=.25: o.price(f, 103, .1, v, kind)
            self.assertAlmostEqual(g["delta"], (p(100.01) - p(99.99)) / .02, 4)
            self.assertAlmostEqual(g["gamma"], (p(100.1) - 2 * p() + p(99.9)) / .01, 4)
            self.assertAlmostEqual(g["vega"], (p(v=.251) - p(v=.249)) / .2, 4)
            self.assertLess(g["theta"], 0)

    def test_odds_below(self):
        self.assertAlmostEqual(o.below(100 * math.exp(-.02), 100, 1, .2), .5, 6)
        self.assertEqual(o.below(0, 100, 1, .2), 0)


class Payoff(Case):
    def test_charges_by_hand(self):
        # sell 65 x 100 = 6500 at Rs 20: exchange 2.30945, SEBI 0.0065, STT 9.75, GST 18% of 22.31595
        self.assertAlmostEqual(o.order_charges(6500, "sell", 20), 20 + 2.30945 + .0065 + 9.75 + 4.016871, 5)
        self.assertAlmostEqual(o.order_charges(6500, "buy", 20), 20 + 2.30945 + .0065 + .195 + 4.016871, 5)

    def test_bull_call(self):
        legs = [leg("buy", "CE", 100, 5), leg("sell", "CE", 110, 2)]
        p = o.payoff(legs, 10, 0, 100)
        entry = o.order_charges(50, "buy", 0) + o.order_charges(20, "sell", 0)
        self.assertAlmostEqual(p["worst"], -30 - entry)
        self.assertAlmostEqual(p["best"], 70 - entry - 10 * 10 * .0015)
        self.assertAlmostEqual(p["credit"], -30)
        self.assertFalse(p["open_loss"] or p["open_gain"])
        self.assertAlmostEqual(p["break_even"][0], 103, 1)
        g, c = o.pnl_at(legs, 10, 0, p["break_even"][0])
        self.assertAlmostEqual(g, c, 6)

    def test_unprotected_sales_have_no_limit(self):
        for legs in ([leg("sell", "CE", 110, 2)], [leg("sell", "PE", 90, 2)], [leg("sell", "CE", 110, 2), leg("buy", "PE", 90, 2)],
                     [leg("buy", "CE", 100, 5), leg("sell", "CE", 105, 3), leg("sell", "CE", 110, 2)]):
            self.assertTrue(o.payoff(legs, 1, 20, 100)["open_loss"])

    def test_every_listed_strategy_has_a_limited_loss(self):
        s = o.state(self.chain)
        for k in strategy.KINDS:
            x = strategy.plan_of(self.chain, s, k, strategy.build(self.chain, s["atm"], k, 100), 1, 20)
            self.assertIsNotNone(x["max_loss"], k)
            self.assertTrue(0 < x["chance"] < 1, k)
            for move in range(80, 121):
                g, c = o.pnl_at(x["legs"], x["qty"], 20, x["spot"] * move / 100)
                self.assertGreaterEqual(g - c, -x["max_loss"] - .02, k)
                if x["max_gain"] is not None:
                    self.assertLessEqual(g - c, x["max_gain"] + .02, k)

    def test_chance_matches_a_direct_sum(self):
        s = o.state(self.chain)
        for k in ("bull-call", "iron-condor", "long-straddle", "long-put"):
            legs = strategy.build(self.chain, s["atm"], k, 100)
            want, n, sd = 0, 20000, s["vol"] * math.sqrt(s["t"])
            for i in range(n):
                z = -5 + 10 * (i + .5) / n
                g, c = o.pnl_at(legs, 65, 20, s["fwd"] * math.exp(sd * z - sd * sd / 2))
                want += o.pdf(z) * 10 / n * (g > c)
            self.assertAlmostEqual(o.payoff(legs, 65, 20, s["spot"], s["fwd"], s["t"], s["vol"])["chance"], want, 2, k)

    def test_closing(self):
        g, c = o.exit_pnl([leg("buy", "CE", 100, 5), leg("sell", "CE", 110, 2)], 10, 0, [8, 3])
        self.assertEqual(g, 20)
        self.assertAlmostEqual(c, sum(o.order_charges(v, s, 0) for v, s in ((50, "buy"), (20, "sell"), (80, "sell"), (30, "buy"))))


class Data(Case):
    def test_real_chain(self):
        c = o.parse_chain(self.doc, "NIFTY")
        self.assertEqual((c["spot"], str(c["expiry"]), c["as_of"].strftime("%H:%M")), (25728.55, "2026-12-22", "15:45"))
        self.assertEqual((c["rows"][25800]["CE"]["bid"], c["rows"][25800]["CE"]["ask"]), (92.85, 93.7))
        s = o.state(c)
        self.assertTrue(.09 < s["vol"] < .11)
        self.assertEqual(s["atm"], 25750)
        # calls and puts at one strike must agree on volatility
        r = c["rows"][25800]
        a, b = (o.implied(o.mid(r[t]), s["fwd"], 25800, s["t"], t) for t in ("CE", "PE"))
        self.assertAlmostEqual(a, b, 2)

    def test_bad_replies(self):
        for doc in ({}, {"records": {"data": []}}, dict(self.doc, records=dict(self.doc["records"], timestamp=None))):
            with self.assertRaises(o.OptError):
                o.parse_chain(doc, "NIFTY")

    def test_lots_bans_dates_symbols(self):
        self.assertEqual(o.lot_size(LOTS, "NIFTY", dt.date(2026, 12, 22)), 65)
        for sym, d in (("RELIANCE", dt.date(2027, 1, 25)), ("TCS", dt.date(2026, 12, 29)), ("NIFTY", dt.date(2028, 1, 1))):
            with self.assertRaises(o.OptError):
                o.lot_size(LOTS, sym, d)
        self.assertEqual(o.banned("Securities in Ban For Trade Date 21-DEC-2026:\n1,AMBUJACEM\n2,SAIL\n"), {"AMBUJACEM", "SAIL"})
        self.assertEqual(o.banned("Securities in Ban For Trade Date 21-DEC-2026:\nNIL\n"), set())
        self.assertEqual(o.clean_symbol("nifty 50"), "NIFTY")
        for bad in ("SENSEX", "A/B", ""):
            with self.assertRaises(o.OptError):
                o.clean_symbol(bad)
        days = [dt.date(2026, 12, 22), dt.date(2026, 12, 29)]
        self.assertEqual(o.pick_expiry(days, dt.date(2026, 12, 21), 2), days[1])
        self.assertEqual(o.pick_expiry(days, dt.date(2026, 12, 20), 2), days[0])

    def test_rupees(self):
        self.assertEqual([o.rupees(x) for x in (0, 999, 123456, -12345678)], ["₹0", "₹999", "₹1,23,456", "-₹1,23,45,678"])
        self.assertEqual(o.rupees(5, True), "+₹5")

    def test_max_pain(self):
        rows = {100.0: {"CE": {"oi": 10}, "PE": {"oi": 0}}, 110.0: {"CE": {"oi": 0}, "PE": {"oi": 1}}}
        self.assertEqual(chain.max_pain(rows), 100)


class Reports(Case):
    def test_they_run_and_say_the_loss(self):
        for mod, argv, must in ((chain, ("NIFTY",), "all of which can be lost"), (greeks, ("NIFTY", "25800", "call"), "You can lose all of it"),
                                (strategy, ("NIFTY", "compare", "--width", "100"), "iron-condor"), (strategy, ("NIFTY", "bull-call"), "WORST LOSS"),
                                (strategy, ("NIFTY", "--leg", "sell:CE:26000"), "NO LIMIT"), (strategy, ("list",), "limited loss")):
            code, text = self.run_(mod, *argv)
            self.assertEqual(code, 0, text)
            self.assertIn(must, text)

    def test_mistakes_are_one_line(self):
        for mod, argv in ((greeks, ("NIFTY", "25812", "CE")), (strategy, ("NIFTY",)), (strategy, ("NIFTY", "bull-call", "--lots", "0")),
                          (strategy, ("NIFTY", "--leg", "buy:CE:25800", "--leg", "sell:CE:25800")), (strategy, ("NIFTY", "iron-condor", "--width", "5000")),
                          (ticket, ()), (risk, ("check",)), (risk, ("set", "--broker", "nobody")), (journal, ("close", "4")), (journal, ("undo",))):
            code, text = self.run_(mod, *argv)
            self.assertEqual(code, 1, argv)
            self.assertEqual(len(text.strip().splitlines()), 1, text)

    def test_old_prices_are_pointed_out(self):
        o.now_ist = lambda: NOW + dt.timedelta(2)
        self.assertIn("not today's prices", self.run_(chain, "NIFTY")[1])

    def test_volatility_sums(self):
        self.assertAlmostEqual(volatility.realised([100, 101, 100, 101], 3), .01 * math.sqrt(252), 2)
        self.assertEqual(volatility.rank([1, 2, 3, 2.5]), 2 / 3 * 100)
        fri = dt.datetime(2026, 12, 18, 15, 45, tzinfo=o.IST)
        self.assertEqual(volatility.trading_days(fri, dt.date(2026, 12, 22)), 2)
        self.assertAlmostEqual(volatility.trading_days(fri.replace(hour=12, minute=22), dt.date(2026, 12, 18)), .5, 2)


class Limits(Case):
    def plan(self, **kw):
        p = dict(symbol="NIFTY", index=True, expiry="2026-12-22", spot=25700, as_of=NOW.isoformat(), name="long-call", lot=65, lots=1, qty=65,
                 legs=[leg("buy", "CE", 25800, 30)], credit=-1950, max_loss=2000, max_gain=None, break_even=[25831], chance=.3, sells=False)
        p.update(kw)
        return p

    def why(self, p, cfg=None, trades=(), now=NOW, ban=frozenset(), margin=None):
        return " | ".join(risk.check(p, dict(o.DEFAULTS, **(cfg or {})), list(trades), now, ban, margin)[0])

    def test_pass(self):
        self.assertEqual(self.why(self.plan()), "")

    def test_each_reason(self):
        open_ = dict(paper=True, opened=NOW.isoformat(), max_loss=2000, funds=49000)
        for want, kw in (("no limit", dict(p=self.plan(max_loss=None))), ("a trade", dict(p=self.plan(max_loss=2600))),
                         ("a day", dict(p=self.plan(), trades=[dict(open_, max_loss=3500, funds=0)])), ("over your budget", dict(p=self.plan(), trades=[open_])),
                         ("margin", dict(p=self.plan(sells=True))), ("over your budget", dict(p=self.plan(sells=True), margin=60000)),
                         ("to expiry", dict(p=self.plan(expiry="2026-12-19"))), ("has passed", dict(p=self.plan(expiry="2026-12-17"))),
                         ("gap between", dict(p=self.plan(legs=[leg("buy", "CE", 1, 1, 9)]))), ("bigger than the best", dict(p=self.plan(max_gain=-5))),
                         ("minutes old", dict(p=self.plan(), now=NOW + dt.timedelta(minutes=16))), ("market may be closed", dict(p=self.plan(), now=NOW + dt.timedelta(3))),
                         ("9:20 to 15:00", dict(p=self.plan(), now=NOW.replace(hour=15, minute=5))), ("already opened", dict(p=self.plan(), trades=[dict(open_, funds=0, max_loss=1)] * 2)),
                         ("settled in shares", dict(p=self.plan(index=False, symbol="TCS"))), ("F&O ban", dict(p=self.plan(index=False, symbol="SAIL", expiry="2026-12-29"), ban={"SAIL"})),
                         ("could not be read", dict(p=self.plan(index=False, symbol="TCS", expiry="2026-12-29"), ban=None))):
            self.assertIn(want, self.why(**kw))
        self.assertEqual(self.why(self.plan(sells=True), margin=40000), "")
        self.assertEqual(self.why(self.plan(), trades=[dict(open_, paper=False)]), "")

    def test_losses_today(self):
        t = [dict(opened="2026-12-18T10", closed="2026-12-18T11", net=-700), dict(opened="2026-12-18T10", closed="2026-12-18T11", net=900),
             dict(opened="2026-12-18T10", max_loss=500), dict(opened="2026-12-17T10", max_loss=800), dict(opened="2026-12-17", closed="2026-12-17", net=-50)]
        self.assertEqual(risk.day_loss(t, "2026-12-18"), 1200)

    def test_settings(self):
        os.makedirs("trader-in")
        with open("trader-in/config.json", "w") as fh:
            json.dump({"broker": "kotakneo", "paper": False}, fh)
        self.assertEqual((o.settings()["broker"], o.settings()["paper"], o.broker(o.settings())[1]), ("kotakneo", True, 10))
        self.run_(risk, "set", "--broker", "Angel One", "--budget", "20000")
        self.assertEqual((o.settings()["broker"], o.settings()["budget"]), ("angelone", 20000))
        self.assertEqual(self.run_(risk, "set", "--broker", "custom")[0], 1)
        self.assertEqual(o.settings()["broker"], "angelone")
        self.assertEqual(self.run_(risk, "set", "--broker", "custom", "--order-fee", "15")[0], 0)
        self.assertEqual(o.broker(o.settings())[1], 15)


class Flow(Case):
    def test_plan_check_ticket_journal(self):
        self.run_(risk, "set", "--broker", "groww", "--max-loss", "9000", "--max-day-loss", "9000")
        self.assertEqual(self.run_(strategy, "NIFTY", "bull-call", "--width", "100", "--write")[0], 0)
        self.assertIn("--margin", self.run_(risk, "check")[1])
        self.assertIn("blocked it", self.run_(ticket)[1])
        code, text = self.run_(risk, "check", "--margin", "30000")
        self.assertEqual(code, 0, text)
        code, text = self.run_(ticket)
        self.assertEqual(code, 0, text)
        self.assertLess(text.index("1. BUY"), text.index("2. SELL"))
        for part in ("PRACTICE", "Groww", "Nothing has been placed", "buy back the sold options first"):
            self.assertIn(part, text)
        code, text = self.run_(journal, "open", "--margin", "30000")
        self.assertNotIn("has not passed", text)
        self.assertIn("after charges", self.run_(journal, "show")[1])
        self.assertIn("already in use", self.run_(risk, "check", "--margin", "30000")[1])
        o.now_ist = lambda: NOW + dt.timedelta(minutes=5)
        self.assertIn("after", self.run_(journal, "close", "1")[1])
        t = journal.load()[0]
        self.assertLess(t["net"], 0)                                   # in and out at once costs the gap and the charges
        self.assertAlmostEqual(t["net"], t["gross"] - t["charges"], 2)
        self.assertIn("PRACTICE  1 finished trade", self.run_(journal, "stats")[1])
        self.run_(journal, "undo")
        self.assertNotIn("closed", journal.load()[0])
        self.run_(journal, "undo")
        self.assertEqual(journal.load(), [])

    def test_ticket_order_and_staleness(self):
        self.run_(strategy, "NIFTY", "bull-put", "--width", "100", "--write")
        plan, cfg = o.read(o.PLAN), o.settings()
        text = ticket.words(plan, cfg)
        self.assertLess(text.index("1. BUY"), text.index("2. SELL"))
        got = {"fingerprint": risk.fingerprint(plan), "verdict": "PASS", "at": NOW.isoformat(), "reasons": []}
        self.assertEqual(ticket.ready(plan, got, NOW), "")
        self.assertIn("old", ticket.ready(plan, got, NOW + dt.timedelta(minutes=16)))
        self.assertIn("changed", ticket.ready(dict(plan, lots=2), got, NOW))

    def test_expiry_and_prices(self):
        self.run_(strategy, "NIFTY", "long-call", "--write")
        self.assertEqual(self.run_(journal, "open", "--prices", "1,2")[0], 1)
        self.assertEqual(self.run_(journal, "open", "--real")[0], 1)
        self.assertIn("has not passed", self.run_(journal, "open", "--prices", "100")[1])
        self.assertEqual(self.run_(journal, "expire", "1", "--at", "26000")[0], 1)
        o.now_ist = lambda: NOW + dt.timedelta(5)
        self.assertIn("journal.py expire 1", self.run_(journal, "show")[1])
        self.assertEqual(self.run_(journal, "expire", "1", "--at", "26000")[0], 0)
        t = journal.load()[0]
        self.assertEqual(t["gross"], (26000 - t["legs"][0]["strike"] - 100) * 65)

    def test_damaged_journal_is_left_alone(self):
        os.makedirs(o.DATA)
        with open(o.BOOK, "w") as fh:
            fh.write("{oops")
        self.assertEqual(self.run_(journal, "stats")[0], 1)
        with open(o.BOOK) as fh:
            self.assertEqual(fh.read(), "{oops")


class History(Case):
    HEAD = "TradDt,SttlmPric,TckrSymb,FinInstrmTp,UndrlygPric,NewBrdLotQty,StrkPric,FininstrmActlXpryDt,TtlTradgVol,ClsPric,OptnTp\n"

    def test_shrink(self):
        for day, settle in (("2026-12-18,100,", None), ("2026-12-22,25010.5,", 25010.5)):
            text = "".join([self.HEAD] + [day + row + "\n" for row in ("NIFTY,IDO,25000,65,25000,2026-12-22,5,100,CE", "NIFTY,IDO,25000,65,25100,2026-12-22,0,60,CE", "NIFTY,IDF,25000,65,0,2026-12-22,5,1,", "TCS,STO,1,1,1,2026-12-22,5,1,CE")])
            self.assertEqual(backtest.shrink(text), {"spot": 25000.0, "lot": 65, "settle": settle, "options": {"2026-12-22": {"25000CE": 100.0}}})
        self.assertIsNone(backtest.shrink(self.HEAD))

    def test_back_skips_closed_days(self):
        closed = dt.date(2026, 12, 18)
        got = backtest.back(dt.date(2026, 12, 22), 2, lambda d: None if d == closed else {"day": str(d)})
        self.assertEqual(got[1]["day"], "2026-12-17")

    def test_legs(self):
        doc = {"spot": 25010, "options": {"2026-12-22": {"25000CE": 100, "25000PE": 90, "25250CE": 30}}}
        got = backtest.legs_for(doc, "2026-12-22", strategy.KINDS["bull-call"][2], 250, .01)
        self.assertEqual([(g["strike"], round(g["price"], 2)) for g in got], [(25000, 101), (25250, 29.7)])
        self.assertIsNone(backtest.legs_for(doc, "2026-12-22", strategy.KINDS["bear-put"][2], 250, .01))
        self.assertIsNone(backtest.legs_for(doc, "2026-12-29", strategy.KINDS["long-call"][2], 250, .01))

    def test_expiries(self):
        days = [dt.date(2026, 9, 1) + dt.timedelta(7 * i) for i in range(20)]
        get = lambda d: {"options": {str(e): {} for e in days if e >= d}}
        self.assertEqual(backtest.expiry_list(10, dt.date(2026, 12, 20), get), [d for d in days if d < dt.date(2026, 12, 20)][-10:])


class Project(unittest.TestCase):
    def text(self, *p):
        with open(os.path.join(TOP, *p), encoding="utf-8") as fh:
            return fh.read()

    def test_instructions(self):
        self.assertEqual(sorted(os.listdir(ROOT)), NAMES)
        for n in NAMES:
            t = self.text(".claude", "skills", n, "SKILL.md")
            self.assertTrue(t.startswith("---\nname: %s\ndescription: >-\n  " % n))
            self.assertLess(len(t.split("\n---\n")[0]), 1024, n)
            self.assertIn("not financial advice", t)
            for path in re.findall(r"python (\.claude/skills/\S+\.py)", t):
                self.assertTrue(os.path.isfile(os.path.join(TOP, path)), path)
            for guide in ("README.md", "AGENTS.md"):
                self.assertIn("`%s`" % n, self.text(guide))
        r = subprocess.run([sys.executable, os.path.join(TOP, ".agents", "sync.py"), "--check"], stdout=subprocess.PIPE)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_every_program_shows_help(self):
        for n in NAMES:
            for f in os.listdir(os.path.join(ROOT, n)):
                if f.endswith(".py") and f != "optlib.py":
                    r = subprocess.run([sys.executable, os.path.join(ROOT, n, f), "--help"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
                    self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()

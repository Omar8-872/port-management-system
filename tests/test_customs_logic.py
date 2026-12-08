import random
import unittest
from modules.customs.logic import *

B = Container("T", "S", "normal", "electronics", 1000, 1000, 1000, 0)
OK = Checks()
def c(**kw): return Container(**{**vars(B), **kw})
def k(**kw): return Checks(**{**vars(OK), **kw})
def raises(fn):
    try: fn()
    except CustomsError: return True
    return False

CASES = [
    ("all checks pass = cleared", lambda: evaluate(B, OK)[0], "cleared"),
    ("prohibited goods = rejected", lambda: evaluate(B, k(prohibited=True))[0], "rejected"),
    ("prohibited overrides other failures", lambda: evaluate(B, Checks(False, False, False, True))[0], "rejected"),
    ("document mismatch = hold", lambda: evaluate(B, k(docs=False))[0], "hold"),
    ("broken seal = hold", lambda: evaluate(B, k(seal=False))[0], "hold"),
    ("exactly 2% weight diff accepted", lambda: weight_ok(Container("", "", "", "", 0, 1000, 1020, 0)), True),
    ("over 2% weight diff rejected", lambda: weight_ok(Container("", "", "", "", 0, 1000, 1021, 0)), False),
    ("2% under accepted", lambda: weight_ok(Container("", "", "", "", 0, 1000, 980, 0)), True),
    ("declared zero invalid", lambda: weight_ok(Container("", "", "", "", 0, 0, 0, 0)), False),
    ("weight diff causes hold", lambda: evaluate(c(actual=1100), OK)[0], "hold"),
    ("hazard without label = hold", lambda: evaluate(c(type="hazard"), k(label=False))[0], "hold"),
    ("standard needs no label", lambda: evaluate(B, k(label=False))[0], "cleared"),
    ("two hold reasons", lambda: len(evaluate(B, k(docs=False, seal=False))[1]), 2),
    ("electronics duty 10%", lambda: calc_fees(B)["duty"], 100),
    ("clothes duty 20%", lambda: calc_fees(c(cat="clothes"))["duty"], 200),
    ("food duty 5%", lambda: calc_fees(c(cat="food"))["duty"], 50),
    ("standard inspection 200", lambda: calc_fees(B)["insp"], 200),
    ("reefer inspection 350", lambda: calc_fees(c(type="reefer"))["insp"], 350),
    ("hazard inspection 600", lambda: calc_fees(c(type="hazard"))["insp"], 600),
    ("5 free storage days", lambda: calc_fees(c(days=5))["store"], 0),
    ("day 6 starts storage fee", lambda: calc_fees(c(days=6))["store"], 50),
    ("12 days = 350", lambda: calc_fees(c(days=12))["store"], 350),
    ("VAT on inspection + storage only", lambda: calc_fees(c(days=6))["vat"], 35),
    ("total = 100+200+50+35", lambda: calc_fees(c(days=6))["total"], 385),
    ("zero value works", lambda: calc_fees(c(value=0))["duty"], 0),
    ("negative value raises", lambda: raises(lambda: calc_fees(c(value=-5))), True),
    ("negative days raises", lambda: raises(lambda: calc_fees(c(days=-1))), True),
    ("unknown category raises", lambda: raises(lambda: calc_fees(c(cat="x"))), True),
    ("unknown type raises", lambda: raises(lambda: calc_fees(c(type="x"))), True),
    ("no invoice for hold", lambda: raises(lambda: make_invoice(B, "hold")), True),
    ("no invoice for rejected", lambda: raises(lambda: make_invoice(B, "rejected")), True),
    ("invoice for cleared", lambda: make_invoice(B, "cleared")["fees"]["total"], calc_fees(B)["total"]),
    ("invoice numbers unique", lambda: make_invoice(B, "cleared")["no"] != make_invoice(B, "cleared")["no"], True),
    ("rounding to 2 decimals", lambda: calc_fees(c(value=333.333))["duty"], 33.33),
]


class CustomsTests(unittest.TestCase):
    def setUp(self):
        reset_defaults()

    def test_cases(self):
        for name, fn, expected in CASES:
            with self.subTest(name):
                self.assertEqual(fn(), expected)

    def test_stress_1000(self):
        rnd = random.Random(7)
        for i in range(1000):
            d = rnd.randint(1, 30000)
            x = Container(f"R{i}", "S", rnd.choice(list(INSPECTION_FEE)), rnd.choice(list(DUTY)),
                          rnd.randint(0, 500000), d, round(d * rnd.uniform(.9, 1.1)), rnd.randint(0, 60))
            status, why = evaluate(x, Checks(rnd.random() > .1, rnd.random() > .1, rnd.random() > .1, rnd.random() < .05))
            f = calc_fees(x)
            self.assertAlmostEqual(f["duty"] + f["insp"] + f["store"] + f["vat"], f["total"], places=1)
            self.assertEqual(status == "cleared", not why)
            if status != "cleared":
                self.assertTrue(raises(lambda: make_invoice(x, status)))


if __name__ == "__main__":
    unittest.main(verbosity=2)

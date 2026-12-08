"""Pure business rules for the Customs module (no UI, no database)."""
from dataclasses import dataclass
from itertools import count

_DEFAULT_DUTY = {"electronics": .10, "food": .05, "clothes": .20, "chemicals": .15, "machinery": .08}
_DEFAULT_INSPECTION = {"normal": 200, "reefer": 350, "hazard": 600}
_DEFAULT_CFG = {"free_days": 5, "day_fee": 50, "vat": .14, "tolerance": .02, "storage_limit": 14}

DUTY = dict(_DEFAULT_DUTY)
INSPECTION_FEE = dict(_DEFAULT_INSPECTION)
CFG = dict(_DEFAULT_CFG)
_invoice_no = count(1001)


def reset_defaults():
    """Restore the default fee table (mutates in place so imports stay valid)."""
    for target, default in ((DUTY, _DEFAULT_DUTY), (INSPECTION_FEE, _DEFAULT_INSPECTION), (CFG, _DEFAULT_CFG)):
        target.clear()
        target.update(default)


class CustomsError(Exception):
    pass


@dataclass
class Container:
    id: str
    ship: str
    type: str
    cat: str
    value: float
    declared: float
    actual: float
    days: int


@dataclass
class Checks:
    docs: bool = True
    seal: bool = True
    label: bool = True
    prohibited: bool = False


def r2(x):
    return round(x + 1e-9, 2)


def weight_ok(c):
    return c.declared > 0 and abs(c.actual - c.declared) / c.declared <= CFG["tolerance"] + 1e-12


def overdue(c):
    return c.days > CFG["storage_limit"]


def evaluate(c, k):
    """Return (status, reasons). status: cleared | hold | rejected."""
    if k.prohibited:
        return "rejected", ["Prohibited goods"]
    why = []
    if not k.docs: why.append("Documents do not match")
    if not k.seal: why.append("Seal is broken")
    if not weight_ok(c): why.append("Weight difference over tolerance")
    if c.type == "hazard" and not k.label: why.append("Hazard labels missing")
    return ("hold" if why else "cleared"), why


def calc_fees(c):
    if c.value < 0 or c.days < 0 or c.cat not in DUTY or c.type not in INSPECTION_FEE:
        raise CustomsError("Invalid data")
    duty = r2(c.value * DUTY[c.cat])
    insp = INSPECTION_FEE[c.type]
    store = max(0, c.days - CFG["free_days"]) * CFG["day_fee"]
    vat = r2((insp + store) * CFG["vat"])
    return {"duty": duty, "insp": insp, "store": store, "vat": vat,
            "total": r2(duty + insp + store + vat)}


def make_invoice(c, status, number=None):
    if status != "cleared":
        raise CustomsError("No invoice for a shipment that is not cleared")
    return {"no": number or f"INV-{next(_invoice_no)}", "id": c.id, "fees": calc_fees(c)}

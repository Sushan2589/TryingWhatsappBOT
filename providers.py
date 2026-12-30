import re
from dataclasses import dataclass

MENU = {
    "Chicken momo": (220, 170, r"chicken mo|चिकेन|चिकन"),
    "Veg momo": (150, 120, r"veg momo|भेज|वेज"),
    "Biryani": (350, 240, r"bir[y i]*ani|बिरयानी|बिर्यानी"),
    "Dal bhat": (260, 180, r"dal bhat|दाल भात"),
}


@dataclass(frozen=True)
class Region:
    currency: str
    zone: str
    index: int


REGIONS = {
    "NP": Region("NPR", "Asia/Kathmandu", 0),
    "IN": Region("INR", "Asia/Kolkata", 1),
}


def search(text):
    t = text.lower()
    if re.search("momo|mo mo|म[:ः]?म|मोमो", t):
        if re.search("chicken|चिकेन|चिकन", t):
            return "Chicken momo"
        if re.search("veg|भेज|वेज", t):
            return "Veg momo"
    for name, (_, _, pattern) in list(MENU.items())[2:]:
        if re.search(pattern, t):
            return name
    return None


class Simulation:
    capabilities = frozenset({"quote", "create", "status", "cancel"})

    def create(self, key, fail):
        if fail:
            return {"state": "failed"}
        return {"state": "accepted", "reference": "SIM-" + key}

    def status(self, age, eta):
        return (
            "completed" if age >= eta * 60 else "on_route" if age >= 60 else "accepted"
        )

    def cancel(self):
        return "cancelled"


class Kitchen(Simulation):
    capabilities = Simulation.capabilities | {"search"}

    def quote(self, d, r):
        fee = (65, 40)[r.index]
        return dict(
            provider="Mock Kitchen",
            total=MENU[d["item"]][r.index] * d["quantity"] + fee,
            eta=35,
            detail=f"{d['quantity']} × {d['item']} → {d['address']} (+{fee})",
        )


class Taxi(Simulation):
    def quote(self, d, r):
        km = (
            10
            if re.search("airport|विमान|हवाई", d["destination"], re.IGNORECASE)
            else 5
        )
        return dict(
            provider="Mock Taxi",
            total=(100, 70)[r.index] + km * (55, 24)[r.index],
            eta=8 + km * 2,
            detail=f"{d['pickup']} → {d['destination']} (~{km} km)",
        )


SERVICES = {"BOOK_RIDE": Taxi(), "ORDER_FOOD": Kitchen()}

import pytest
from basket_tr import best_match, compare, fold, parse_size, render, totals

MILK = {"name": "Milk", "query": "süt", "unit": "l", "qty": 6, "include": ["süt"], "exclude": ["kakao"]}


@pytest.mark.parametrize("name,expected", [
    ("Yağlı Süt 1 L", (1, "l")), ("Süt 4x200 ml", (0.8, "l")), ("Pirinç 2,5 kg", (2.5, "kg")),
    ("Mercimek 1000 G", (1, "kg")), ("Yumurta 30'lu", (30, "pc")), ("Yumurta 15’li", (15, "pc")),
    ("AYÇİÇEK YAĞI 5 LT", (5, "l")), ("Ekmek", None),
    ("Orta Boy Yumurta 30'lu ( 53 - 63 G)", (30, "pc")), ("Yumurta M 10'lu 53-62", (10, "pc")),
])
def test_parse_size(name, expected):
    got = parse_size(name)
    assert got == (pytest.approx(expected[0]), expected[1]) if expected else got is None


def test_turkish_lowercase():
    assert fold("KIRMIZI MERCİMEK") == "kırmızı mercimek"


def test_best_match_uses_unit_price_and_filters():
    products = [
        {"name": "Süt 200 ml", "price": 12}, {"name": "Süt 1 L", "price": 40},
        {"name": "Kakaolu Süt 1 L", "price": 5}, {"name": "Süt 1 L", "price": 1, "available": False},
        {"name": "Süt 1 L", "price": 2, "in_stock": False},
        {"name": "Süt Tozu 1 kg", "price": 1},
    ]
    assert best_match(products, MILK)["price"] == 40


class FakeClient:
    """Invented prices: tests never touch the network."""
    def __init__(self, sok_price): self.sok_price = sok_price
    def run(self, script, params):
        price = 40 if script == "migros_products" else self.sok_price
        return {"cost": 1, "result": {"products": [{"name": "Süt 1 L", "price": price}]}}


def test_report_totals_and_change():
    old, new = compare(FakeClient(30), [MILK]), compare(FakeClient(33), [MILK])
    assert totals(new) == {"migros": 240, "sok": 198}
    text = render(new, old)
    assert "+10% since last run" in text and "* sok" in text and "2 datafor.dev credits" in text


def test_missing_item_is_left_out_of_totals():
    report = compare(FakeClient(None), [MILK])
    assert totals(report) == {} and "no confident match" in render(report)

"""basket-tr: which Turkish supermarket is cheapest for *your* basket this week?

Reads a basket file, asks datafor.dev for live Migros and Şok search results,
picks the best unit price per item and store, and compares with your last run.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

STORES = {"migros": "migros_products", "sok": "sok_products"}
# unit in a product name -> (base unit, multiplier)
UNITS = {"kg": ("kg", 1), "g": ("kg", 0.001), "gr": ("kg", 0.001),
         "l": ("l", 1), "lt": ("l", 1), "ml": ("l", 0.001), "cl": ("l", 0.01)}
NUM = r"(\d+(?:[.,]\d+)?)"
MULTI = re.compile(rf"(\d+)\s*[x×*]\s*{NUM}\s*(kg|gr|g|lt|ml|cl|l)\b")
SINGLE = re.compile(rf"{NUM}\s*(kg|gr|g|lt|ml|cl|l)\b")
RANGE = re.compile(r"\d+\s*-\s*\d+\s*(?:gr|g)?\b")  # egg weight class, "(53-63 g)"
COUNT = re.compile(r"(\d+)\s*(?:'?\s*(?:li|lı|lu|lü)\b|adet\b)")


def fold(text: str) -> str:
    """Lowercase the Turkish way: plain .lower() turns 'I' into 'i', not 'ı'."""
    return text.replace("İ", "i").replace("I", "ı").replace("’", "'").lower()


def parse_size(name: str) -> tuple[float, str] | None:
    """'Süt 4x1 L' -> (4.0, 'l'), 'Pirinç 2,5 kg' -> (2.5, 'kg'), \"Yumurta 30'lu\" -> (30, 'pc')."""
    text = RANGE.sub(" ", fold(name))
    if m := MULTI.search(text):
        base, factor = UNITS[m[3]]
        return int(m[1]) * float(m[2].replace(",", ".")) * factor, base
    if m := SINGLE.search(text):
        base, factor = UNITS[m[2]]
        return float(m[1].replace(",", ".")) * factor, base
    if m := COUNT.search(text):
        return float(m[1]), "pc"
    return None


def in_stock(product: dict) -> bool:
    """Migros calls the field 'available', Şok calls it 'in_stock'."""
    return product.get("available", product.get("in_stock")) is not False


def best_match(products: list[dict], item: dict) -> dict | None:
    """Cheapest product per unit that really is the item, not just a search hit."""
    include = [fold(w) for w in item.get("include", [])]
    exclude = [fold(w) for w in item.get("exclude", [])]
    best = None
    for p in products:
        name, price = p.get("name") or "", p.get("price")
        folded, size = fold(name), parse_size(name)
        if not price or not in_stock(p) or not size or size[0] <= 0:
            continue
        if size[1] != item["unit"] or not all(w in folded for w in include) \
                or any(w in folded for w in exclude):
            continue
        unit_price = float(price) / size[0]
        if best is None or unit_price < best["unit_price"]:
            best = {"name": name, "price": float(price), "size": size[0],
                    "unit_price": round(unit_price, 2), "url": p.get("url")}
    return best


def fetch(client, script: str, query: str) -> tuple[list[dict], float]:
    run = client.run(script, {"query": query})
    products = run["result"].get("products")
    if not isinstance(products, list):
        raise SystemExit(f"{script}: no 'products' list, got keys {sorted(run['result'])}")
    return products, run["cost"]


def compare(client, basket: list[dict]) -> dict:
    rows, credits = [], 0.0
    for item in basket:
        row = {"item": item["name"], "qty": item["qty"], "unit": item["unit"], "stores": {}}
        for store, script in STORES.items():
            products, cost = fetch(client, script, item["query"])
            credits += cost
            row["stores"][store] = best_match(products, item)
        rows.append(row)
    return {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "credits": credits, "rows": rows}


def totals(report: dict) -> dict[str, float]:
    """Totals cover only items found in every store, so the comparison is fair."""
    shared = [r for r in report["rows"] if all(r["stores"].values())]
    return {s: round(sum(r["stores"][s]["unit_price"] * r["qty"] for r in shared), 2)
            for s in STORES} if shared else {}


def render(report: dict, previous: dict | None = None) -> str:
    before = {(r["item"], s): m["unit_price"] for r in (previous or {}).get("rows", [])
              for s, m in r["stores"].items() if m}
    lines = []
    for row in report["rows"]:
        lines.append(f"\n{row['item']}  ({row['qty']} {row['unit']})")
        found = {s: m for s, m in row["stores"].items() if m}
        low = min((m["unit_price"] for m in found.values()), default=None)
        for store in STORES:
            m = found.get(store)
            if not m:
                lines.append(f"    {store:<7} no confident match")
                continue
            old = before.get((row["item"], store))
            change = f"  {(m['unit_price'] - old) / old:+.0%} since last run" \
                if old and old != m["unit_price"] else ""
            mark = "*" if m["unit_price"] == low and len(found) > 1 else " "
            lines.append(f"  {mark} {store:<7} {m['unit_price']:>8.2f} TL/{row['unit']}"
                         f"  {m['name']}{change}")
    if total := totals(report):
        n = sum(all(r["stores"].values()) for r in report["rows"])
        lines.append(f"\nBasket at unit prices ({n} of {len(report['rows'])} items, found in every store)")
        lines += [f"    {s:<7} {t:>8.2f} TL" for s, t in sorted(total.items(), key=lambda x: x[1])]
    lines.append(f"\n{report['credits']:g} datafor.dev credits used")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("basket", nargs="?", default="basket.json", type=Path)
    ap.add_argument("--history", default="history", type=Path)
    args = ap.parse_args()

    from datafor import Datafor, DataforError
    try:
        report = compare(Datafor(), json.loads(args.basket.read_text(encoding="utf-8")))
    except DataforError as e:
        sys.exit(f"datafor.dev error: {e}")
    args.history.mkdir(exist_ok=True)
    past = sorted(args.history.glob("*.json"))
    previous = json.loads(past[-1].read_text(encoding="utf-8")) if past else None
    print(render(report, previous))
    out = args.history / f"{report['at'].replace(':', '')[:17]}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

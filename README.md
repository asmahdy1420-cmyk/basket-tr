# basket-tr

Which Turkish supermarket is cheapest for *your* basket this week?

`basket-tr` reads a small basket file, gets live search results from Migros and Şok
through [datafor.dev](https://datafor.dev), and compares **unit prices** (TL per litre,
kilo or piece), so a 5 L bottle and a 1 L bottle can be compared fairly.
Each run is saved, and the next run shows what went up or down.

## Run it

Needs Python 3.11+ and a datafor.dev API key ([get one here](https://app.datafor.dev/api-keys)).

```bash
pip install -r requirements.txt
export DATAFOR_API_KEY=...
python basket_tr.py
```

Real output from 26 December 2026 (shortened):

```
Whole milk  (6 l)
    migros     58.90 TL/l  Migros %3 Yağlı Uht Süt 1 L
  * sok        58.50 TL/l  Mis Uht Süt %3.1 Yağlı 1 L

Sunflower oil  (5 l)
  * migros     89.99 TL/l  Bizce Ayçiçek Yağı Pet 5 L
    sok        95.80 TL/l  Evin Ayçiçek Yağı Pet 5 L

Basket at unit prices (4 of 5 items, found in every store)
    migros   1153.21 TL
    sok      1160.90 TL
```

The sample basket has 5 items and 2 stores, so a run makes 10 searches.
My two runs cost 13 and 10 credits.

## Your own basket

Edit `basket.json`:

```json
{"name": "Rice", "query": "baldo pirinç", "unit": "kg", "qty": 2, "include": ["baldo", "pirinç"], "exclude": []}
```

- `unit`: `l`, `kg` or `pc`
- `include`: words the product name must contain
- `exclude`: words that rule a product out (chocolate milk is not milk)

## How it works

1. One search per item and store (`migros_products`, `sok_products`).
2. The pack size is read from the product name: `4x200 ml`, `2,5 kg`, `30'lu`.
3. Products out of stock, in the wrong unit or failing the word filters are dropped.
4. The lowest unit price wins. Totals only count items found in **both** stores.

## Limits

- Matching is by keywords, so check the product name in the output.
- Totals are unit price x quantity. Real packs may not divide evenly.
- Only the first page of results is read, to keep a run cheap.

## Tests

```bash
pip install pytest && pytest
```

Tests use invented prices and never touch the network.

Built by [Ahmed Mahdy](https://github.com/asmahdy1420-cmyk) with Claude Code.

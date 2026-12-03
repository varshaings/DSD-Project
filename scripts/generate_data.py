"""Synthetic invoice generator (stand-in until the Kaggle dataset is chosen).
Writes CSV with the same columns as the index mapping.
  python scripts/generate_data.py --rows 1000000 --out data/invoices.csv
~1M rows is roughly 150 MB; use ~20M rows to approach 3.2 GB."""
import argparse, csv, random, datetime as dt

p = argparse.ArgumentParser()
p.add_argument("--rows", type=int, default=100_000)
p.add_argument("--out", default="data/invoices.csv")
p.add_argument("--seed", type=int, default=6231)
a = p.parse_args()
random.seed(a.seed)

cities = ["Montreal","Toronto","Vancouver","Calgary","Ottawa","Halifax","Quebec","Winnipeg"]
outlets = [(f"O{i:03d}", f"Outlet-{i:03d}", random.choice(cities)) for i in range(1, 41)]
cats = {"Grocery":(1,20),"Electronics":(30,900),"Apparel":(10,150),"Home":(5,300),"Beauty":(4,80),"Toys":(5,100)}
products = [(f"P{i:05d}", f"{c} item {i}", c, round(random.uniform(*cats[c]),2))
            for i, c in ((i, random.choice(list(cats))) for i in range(1, 5001))]
pay = ["card","cash","mobile","gift_card"]
start = dt.datetime(2024,1,1)

with open(a.out, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["invoice_id","invoice_date","outlet_id","outlet_name","city","product_id",
                "product_name","category","quantity","unit_price","sales_price","discount","payment_method"])
    for n in range(a.rows):
        o = random.choice(outlets); pr = random.choice(products)
        q = random.randint(1, 8); disc = round(random.choice([0,0,0,.05,.1,.2]) * pr[3], 2)
        d = start + dt.timedelta(seconds=random.randint(0, 730*86400))
        w.writerow([f"INV{n:09d}", d.isoformat(), *o, pr[0], pr[1], pr[2], q,
                    pr[3], round(pr[3]-disc, 2), disc, random.choice(pay)])
print("wrote", a.rows, "rows to", a.out)

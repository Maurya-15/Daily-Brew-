# benchmark.py: would search still be fast with 1 lakh (100,000) orders?
# Builds a separate throwaway database (data/bench.db), never touches data/support.db.
# Run: python benchmark.py
#
#   orders_indexed: same table as support.py (order_id PRIMARY KEY, index on awb,
#                   index on (customer_phone, created_at))
#   orders_plain:   a copy of the same rows with NO primary key and NO indexes
# For each table it times 1,000 searches each by phone, order ID and AWB (the same SQL as
# support.py) and reports the median time per QUERY in milliseconds. Note: in support.py an order ID
# or AWB search is two queries (find the phone, then list its orders). The data is uniform
# (every row "delivered", same name and item): fine for timing lookups, not realistic content.

import os, platform, random, sqlite3, statistics, time
from datetime import datetime, timedelta

BENCH_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bench.db")   # works from any folder
N_ORDERS = 100_000
N_SEARCHES = 1_000
random.seed(7)

if os.path.exists(BENCH_DB):
    os.remove(BENCH_DB)
conn = sqlite3.connect(BENCH_DB)

COLUMNS = """customer_phone TEXT, customer_name TEXT, created_at TEXT, status TEXT,
             courier TEXT, awb TEXT, pincode TEXT, items TEXT, total INTEGER"""
conn.executescript(f"""
    CREATE TABLE orders_indexed (order_id TEXT PRIMARY KEY, {COLUMNS});
    CREATE INDEX idx_b_awb ON orders_indexed (awb);
    CREATE INDEX idx_b_phone_created ON orders_indexed (customer_phone, created_at);
    CREATE TABLE orders_plain (order_id TEXT, {COLUMNS});
""")

# ---------- generate 100,000 seeded orders (about 40,000 customers) ----------
t0 = time.perf_counter()
phones = random.sample(range(6_000_000_000, 9_999_999_999), 40_000)
awb_numbers = random.sample(range(1_000_000, 9_999_999), N_ORDERS)
start = datetime(2025, 12, 1)
rows = []
for i in range(N_ORDERS):
    created = start + timedelta(minutes=random.randint(0, 360 * 24 * 60))
    prefix = random.choice(["DL", "BD"])
    rows.append((f"DB{1_000_000 + i}", str(random.choice(phones)), "Test User",
                 created.strftime("%Y-%m-%dT%H:%M:00"), "delivered",
                 "Delhivery" if prefix == "DL" else "BlueDart", f"{prefix}{awb_numbers[i]}",
                 "560034", "Beans 250g x1", 399))
conn.executemany("INSERT INTO orders_indexed VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
conn.execute("INSERT INTO orders_plain SELECT * FROM orders_indexed")   # identical rows
conn.commit()
print(f"generated {N_ORDERS:,} orders in {time.perf_counter() - t0:.1f} s")

# Search targets: 1,000 random existing values of each kind (same targets for both tables).
order_ids = random.sample([r[0] for r in rows], N_SEARCHES)
awbs = random.sample([r[6] for r in rows], N_SEARCHES)
phone_targets = random.sample([r[1] for r in rows], N_SEARCHES)

SEARCHES = [
    ("order ID", "SELECT customer_phone FROM {t} WHERE order_id = ?", order_ids),
    ("AWB", "SELECT customer_phone FROM {t} WHERE awb = ?", awbs),
    ("phone (all orders, newest first)", "SELECT * FROM {t} WHERE customer_phone = ? ORDER BY created_at DESC", phone_targets),
]


def time_searches(table, sql, targets):
    times_ms = []
    for value in targets:
        t = time.perf_counter()
        conn.execute(sql.format(t=table), (value,)).fetchall()
        times_ms.append((time.perf_counter() - t) * 1000)
    return statistics.median(times_ms)


print(f"machine: {platform.system()} {platform.release()}, {platform.processor()}")
print(f"Python {platform.python_version()}, SQLite {sqlite3.sqlite_version}")
print(f"{N_SEARCHES:,} queries of each kind per table; median time per query\n")
print(f"{'search by':<34} {'with indexes':>14} {'without indexes':>17} {'speed-up':>10}")
for label, sql, targets in SEARCHES:
    fast = time_searches("orders_indexed", sql, targets)
    slow = time_searches("orders_plain", sql, targets)
    print(f"{label:<34} {fast:>11.4f} ms {slow:>14.4f} ms {slow / fast:>9.0f}x")

print("\nquery plans:")
for label, sql, targets in SEARCHES:
    for table in ("orders_indexed", "orders_plain"):
        plan = " | ".join(r[3] for r in conn.execute("EXPLAIN QUERY PLAN " + sql.format(t=table), (targets[0],)))
        print(f"  {label:<34} {table:<15} {plan}")

conn.close()
os.remove(BENCH_DB)                       # throwaway: remove it again
print("\ndata/bench.db deleted")

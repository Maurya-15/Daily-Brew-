# support.py: "Where is my order?" tool for the Daily Brew support team (Part C).
# Command line, SQLite, no AI/model calls.
#
#   python support.py build                     rebuild data/support.db from data/*.csv
#   python support.py search <phone | order ID | AWB>
#   python support.py explain                   show how SQLite runs the three searches

import csv, json, os, re, sqlite3, sys

CONFIG = json.load(open("config/support.json", encoding="utf-8"))
DB_PATH = CONFIG["db_path"]

# The three search queries. Kept here so 'explain' shows exactly what 'search' runs.
SQL_PHONE_BY_ORDER_ID = "SELECT customer_phone FROM orders WHERE order_id = ?"
SQL_PHONE_BY_AWB = "SELECT customer_phone FROM orders WHERE awb = ?"
SQL_ORDERS_BY_PHONE = "SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC"


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row          # lets us read columns by name: row["status"]
    return conn


# ---------- build ----------
def build():
    """Delete and recreate the database from data/orders.csv and data/tickets.csv."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    conn = connect()
    conn.executescript("""
        CREATE TABLE orders (
            order_id       TEXT PRIMARY KEY,   -- primary key = SQLite builds an index for it
            customer_phone TEXT NOT NULL,      -- text, not a number: keeps leading digits, no maths
            customer_name  TEXT,
            created_at     TEXT,               -- ISO format, so text order = time order
            status         TEXT,
            courier        TEXT,
            awb            TEXT,
            pincode        TEXT,
            items          TEXT,
            total          INTEGER
        );
        CREATE INDEX idx_orders_awb ON orders (awb);
        CREATE INDEX idx_orders_phone_created ON orders (customer_phone, created_at);

        CREATE TABLE tickets (
            ticket_id      TEXT PRIMARY KEY,
            customer_phone TEXT NOT NULL,
            created_at     TEXT,
            channel        TEXT,
            message        TEXT,
            status         TEXT
        );

        CREATE TABLE replies (                 -- what an agent "sent"; nothing is really sent
            reply_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id  TEXT,
            order_id   TEXT,
            text       TEXT,
            saved_at   TEXT
        );
    """)
    with open("data/orders.csv", encoding="utf-8") as f:
        rows = [(r["order_id"], r["customer_phone"], r["customer_name"], r["created_at"],
                 r["status"], r["courier"] or None, r["awb"] or None, r["pincode"],
                 r["items"], int(r["total"])) for r in csv.DictReader(f)]
    conn.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    with open("data/tickets.csv", encoding="utf-8") as f:
        trows = [(r["ticket_id"], r["customer_phone"], r["created_at"], r["channel"],
                  r["message"], r["status"]) for r in csv.DictReader(f)]
    conn.executemany("INSERT INTO tickets VALUES (?,?,?,?,?,?)", trows)
    conn.commit()
    conn.close()
    print(f"built {DB_PATH}: {len(rows)} orders, {len(trows)} tickets")


# ---------- search ----------
def normalize_phone(text):
    """'+91 98765 00011', '098765 00011' and '9876500011' all become '9876500011'."""
    digits = re.sub(r"\D", "", text)                  # keep digits only (drops spaces, +, -)
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]                           # remove country code 91
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]                           # remove leading 0
    return digits


def find_phone(conn, query):
    """Work out what the user typed and return that customer's phone, or None."""
    q = query.strip().upper().replace(" ", "")
    if re.fullmatch(r"DB\d+", q):                     # order ID, e.g. DB10231
        row = conn.execute(SQL_PHONE_BY_ORDER_ID, (q,)).fetchone()
    elif re.fullmatch(r"\+?[\d\-]+", q):              # looks like a phone number
        phone = normalize_phone(q)
        exists = conn.execute("SELECT 1 FROM orders WHERE customer_phone = ? LIMIT 1", (phone,)).fetchone()
        return phone if exists else None
    else:                                             # anything else: treat as an AWB
        row = conn.execute(SQL_PHONE_BY_AWB, (q,)).fetchone()
    return row["customer_phone"] if row else None


def customer_orders(conn, phone):
    """All orders for one phone, newest first."""
    return conn.execute(SQL_ORDERS_BY_PHONE, (phone,)).fetchall()


def print_orders(orders):
    print(f"{'order_id':<9} {'created_at':<19} {'status':<9} {'courier':<9} {'awb':<9} {'total':>5}  items")
    for o in orders:
        print(f"{o['order_id']:<9} {o['created_at']:<19} {o['status']:<9} {o['courier'] or '-':<9} "
              f"{o['awb'] or '-':<9} {o['total']:>5}  {o['items']}")


def search(query):
    conn = connect()
    phone = find_phone(conn, query)
    if phone is None:
        print(f"no match found for '{query}'")
        return
    orders = customer_orders(conn, phone)
    print(f"customer: {orders[0]['customer_name']} | phone {phone} | {len(orders)} order(s), newest first")
    print_orders(orders)


# ---------- explain ----------
def explain():
    """EXPLAIN QUERY PLAN asks SQLite HOW it will run a query, without running it."""
    conn = connect()
    for label, sql, example in [("order ID", SQL_PHONE_BY_ORDER_ID, "DB10231"),
                                ("AWB", SQL_PHONE_BY_AWB, "DL883201"),
                                ("phone (all orders, newest first)", SQL_ORDERS_BY_PHONE, "9876500011")]:
        print(f"--- search by {label}")
        print(f"    {sql}")
        for row in conn.execute("EXPLAIN QUERY PLAN " + sql, (example,)):
            print(f"    plan: {row['detail']}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        raise SystemExit("usage: python support.py build | search <phone|order ID|AWB> | explain")
    command = args[0]
    if command == "build":
        build()
    elif command == "search":
        if len(args) < 2:
            raise SystemExit("usage: python support.py search <phone | order ID | AWB>")
        search(" ".join(args[1:]))      # joins "+91 98765 00011" typed without quotes
    elif command == "explain":
        explain()
    else:
        raise SystemExit(f"unknown command '{command}'")

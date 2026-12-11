# support.py: "Where is my order?" tool for the Daily Brew support team (Part C).
# Command line, SQLite, no AI/model calls.
#
#   python support.py build                     rebuild data/support.db from data/*.csv
#   python support.py search <phone | order ID | AWB> [--today D]   stuck orders are marked STUCK
#   python support.py tickets [--today D]       go through open tickets: Enter = send, e = edit, s = skip
#   python support.py tickets --list [--today D] print every open ticket with its draft, no prompts
#   python support.py flags [--today D]         stuck shipped orders + customers with 2+ open tickets
#   python support.py explain                   show how SQLite runs the three searches and the flags query
# "today" defaults to "as_of" in config/support.json (2026-11-28); --today 2026-11-30 overrides it.
# It only moves the stuck-order cutoff; it does not hide orders or tickets dated after it.

import csv, json, os, re, sqlite3, sys, textwrap
from datetime import datetime, timedelta

# All paths are built from this script's own folder, so the tool runs from any folder.
BASE = os.path.dirname(os.path.abspath(__file__))
CONFIG = json.load(open(os.path.join(BASE, "config", "support.json"), encoding="utf-8"))
DB_PATH = os.path.join(BASE, CONFIG["db_path"])
ORDERS_CSV = os.path.join(BASE, "data", "orders.csv")
TICKETS_CSV = os.path.join(BASE, "data", "tickets.csv")

# The queries. Kept here so 'explain' shows exactly what 'search' and 'flags' run.
SQL_PHONE_BY_ORDER_ID = "SELECT customer_phone FROM orders WHERE order_id = ?"
SQL_PHONE_BY_AWB = "SELECT customer_phone FROM orders WHERE awb = ?"
SQL_ORDERS_BY_PHONE = "SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC"
SQL_STUCK = "SELECT * FROM orders WHERE status = 'shipped' AND created_at < ? ORDER BY created_at"


WRAP_WIDTH = 80   # long printed lines are wrapped at this width (printing only)


def print_wrapped(text, prefix, more_indent=""):
    """Print text wrapped at WRAP_WIDTH. Every line starts with prefix; continuation lines
    also get more_indent. Words are never cut in the middle."""
    lines = textwrap.wrap(text, width=WRAP_WIDTH, initial_indent=prefix,
                          subsequent_indent=prefix + more_indent,
                          break_long_words=False, break_on_hyphens=False)
    for line in lines or [prefix.rstrip()]:       # an empty text still prints its prefix
        print(line)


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
        CREATE INDEX idx_orders_status_created ON orders (status, created_at);   -- for flags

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
    with open(ORDERS_CSV, encoding="utf-8") as f:
        rows = [(r["order_id"], r["customer_phone"], r["customer_name"], r["created_at"],
                 r["status"], r["courier"] or None, r["awb"] or None, r["pincode"],
                 r["items"], int(r["total"])) for r in csv.DictReader(f)]
    conn.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    with open(TICKETS_CSV, encoding="utf-8") as f:
        trows = [(r["ticket_id"], r["customer_phone"], r["created_at"], r["channel"],
                  r["message"], r["status"]) for r in csv.DictReader(f)]
    conn.executemany("INSERT INTO tickets VALUES (?,?,?,?,?,?)", trows)
    conn.commit()
    conn.close()
    print(f"built {os.path.relpath(DB_PATH, BASE)}: {len(rows)} orders, {len(trows)} tickets")


# ---------- search ----------
def normalize_phone(text):
    """'(+91) 98765-00011', '098765 00011' and '9876500011' all become '9876500011'."""
    digits = re.sub(r"\D", "", text)                  # remove every non-digit: spaces, +, -, ( )
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]                           # drop the country code 91
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]                           # drop a leading 0
    return digits


def find_phone(conn, query):
    """Work out what the user typed and return that customer's phone, or None."""
    q = query.strip().upper().replace(" ", "")
    if re.fullmatch(r"DB\d+", q):                     # order ID, e.g. DB10231
        row = conn.execute(SQL_PHONE_BY_ORDER_ID, (q,)).fetchone()
    elif re.search(r"\d", q) and not re.search(r"[A-Z]", q):   # digits and no letters: a phone
        phone = normalize_phone(q)
        exists = conn.execute("SELECT 1 FROM orders WHERE customer_phone = ? LIMIT 1", (phone,)).fetchone()
        return phone if exists else None
    else:                                             # anything else: treat as an AWB
        row = conn.execute(SQL_PHONE_BY_AWB, (q,)).fetchone()
    return row["customer_phone"] if row else None


def customer_orders(conn, phone):
    """All orders for one phone, newest first."""
    return conn.execute(SQL_ORDERS_BY_PHONE, (phone,)).fetchall()


def print_orders(orders, today):
    print(f"{'order_id':<9} {'created_at':<19} {'status':<9} {'courier':<9} {'awb':<9} {'total':>5} {'flag':<5}  items")
    for o in orders:
        flag = "STUCK" if is_stuck(o, today) else ""
        print(f"{o['order_id']:<9} {o['created_at']:<19} {o['status']:<9} {o['courier'] or '-':<9} "
              f"{o['awb'] or '-':<9} {o['total']:>5} {flag:<5}  {o['items']}")


def search(query, today):
    conn = connect()
    phone = find_phone(conn, query)
    if phone is None:
        print(f"no match found for '{query}'")
        return
    orders = customer_orders(conn, phone)
    print(f"customer: {orders[0]['customer_name']} | phone {phone} | {len(orders)} order(s), newest first")
    print_orders(orders, today)
    if any(is_stuck(o, today) for o in orders):
        print(f"STUCK = {STUCK_TEXT} (today = {today.date()})")


# ---------- flags ----------
STUCK_TEXT = "created 7+ days ago, still shipped (no ship date in the data)"
ACTIVE = ("packed", "shipped")          # not delivered and not returned


def stuck_cutoff(today):
    """There is no shipped_at column, so created_at stands in for the ship date.
    An order is 'stuck' if it is shipped and was created more than 7 days before today."""
    return (today - timedelta(days=CONFIG["stuck_after_days"])).strftime("%Y-%m-%dT%H:%M:%S")


def is_stuck(order, today):
    return order["status"] == "shipped" and order["created_at"] < stuck_cutoff(today)


def stuck_orders(conn, today):
    return conn.execute(SQL_STUCK, (stuck_cutoff(today),)).fetchall()   # uses idx_orders_status_created


def multi_ticket_customers(conn):
    """Phones with more than 1 open ticket, and their ticket IDs."""
    return conn.execute("SELECT customer_phone, COUNT(*) AS n, GROUP_CONCAT(ticket_id, ', ') AS ids "
                        "FROM tickets WHERE status = 'open' GROUP BY customer_phone "
                        "HAVING COUNT(*) > 1 ORDER BY customer_phone").fetchall()


# ---------- reply templates ----------
# Fixed text: only data fields and KB facts (kb-004, kb-016, kb-017). No refund promises, no dates.
def status_sentence(order, today):
    oid, status = order["order_id"], order["status"]
    if status == "packed":
        return (f"Your order {oid} ({order['items']}) is packed. It ships in 1-2 business days, "
                f"and it can still be cancelled while it is packed.")
    if status == "shipped":
        text = (f"Your order {oid} has shipped with {order['courier']}, AWB {order['awb']}. "
                f"Delivery takes 3-7 business days depending on your pin code.")
        if is_stuck(order, today):
            text += " It is taking longer than usual."
        return text
    if status == "delivered":
        return (f"Your order {oid} is marked delivered. If something is wrong with it, for example "
                f"damaged or the wrong item, please reply and tell us what happened. Damaged items "
                f"must be reported within 48 hours of delivery with a photo.")
    if status == "returned":
        return (f"I can see your order {oid} is marked returned. "
                f"The support team will confirm what happens next.")
    return f"Your order {oid} has status '{status}'."


def draft_reply(name, chosen, active, today):
    """One order: describe it. 2+ active orders: describe each active order (plus the chosen
    one, if it is not active), instead of asking which one.
    The heading "You have N active orders:" is used only when the bullets are exactly those
    N active orders; otherwise the heading is "Here is where your orders stand:"."""
    first_name = name.split()[0] if name else "there"
    if len(active) >= 2:
        to_describe = list(active)
        if chosen["order_id"] not in [o["order_id"] for o in active]:
            to_describe.insert(0, chosen)               # e.g. a delivered latest order
            heading = "Here is where your orders stand:"
        else:
            heading = f"You have {len(active)} active orders:"
        body = heading + "\n" + "\n".join("- " + status_sentence(o, today) for o in to_describe)
    else:
        body = status_sentence(chosen, today)
    return f"Hi {first_name},\n{body}\nThanks, Daily Brew Support"


# ---------- tickets ----------
def ticket_view(conn, ticket, today, open_counts):
    """Everything the agent sees for one ticket, plus the draft reply."""
    orders = customer_orders(conn, ticket["customer_phone"])    # newest first
    view = {"ticket": ticket, "orders": orders, "notes": [], "draft": None, "order_id": None}
    if not orders:
        view["notes"].append("no orders found for this phone")
        view["draft"] = ("Hi,\nI couldn't find an order on this number. Could you share your order ID?\n"
                         "Thanks, Daily Brew Support")
        return view

    latest = orders[0]
    chosen, why = latest, "latest order"
    named = re.search(r"\bDB\d+\b", ticket["message"].upper())
    if named:
        named_id = named.group(0)
        match = [o for o in orders if o["order_id"] == named_id]     # only this customer's orders
        if match:
            chosen, why = match[0], f"{named_id} is named in the ticket message"
        elif conn.execute(SQL_PHONE_BY_ORDER_ID, (named_id,)).fetchone():
            view["notes"].append(f"WARNING: {named_id} belongs to another customer, ignored")
        else:
            view["notes"].append(f"WARNING: {named_id} does not exist, ignored")

    active = [o for o in orders if o["status"] in ACTIVE]
    if len(active) >= 2:
        listed = ", ".join(f"{o['order_id']} {o['status']}" for o in active)
        view["notes"].append(f"WARNING: {len(active)} active orders ({listed}); the draft lists each one")
    for o in orders:
        if is_stuck(o, today):
            view["notes"].append(f"FLAG: {o['order_id']} {STUCK_TEXT}")
    if open_counts.get(ticket["customer_phone"], 0) > 1:
        view["notes"].append(f"FLAG: this customer has {open_counts[ticket['customer_phone']]} open tickets")

    view["latest"], view["chosen"], view["why"] = latest, chosen, why
    view["order_id"] = chosen["order_id"]
    view["draft"] = draft_reply(latest["customer_name"], chosen, active, today)
    return view


def print_ticket(view):
    t = view["ticket"]
    print("=" * 78)
    print_wrapped(f"{t['ticket_id']} | {t['channel']} | {t['created_at']} | message: \"{t['message']}\"",
                  "", "  ")
    if view["orders"]:
        lo = view["latest"]
        print(f"customer: {lo['customer_name']} | phone {t['customer_phone']} | {len(view['orders'])} order(s)")
        print_wrapped(f"latest order: {lo['order_id']} | {lo['created_at']} | {lo['status']} | "
                      f"{lo['courier'] or '-'} | {lo['awb'] or '-'} | {lo['items']}", "", "  ")
        print(f"draft is about: {view['chosen']['order_id']} ({view['why']})")
    else:
        print(f"customer: unknown | phone {t['customer_phone']}")
    for note in view["notes"]:
        print_wrapped(note, "  ", "  ")
    print("draft reply:")
    for line in view["draft"].split("\n"):
        # a bullet's continuation lines line up under its text, after the "- "
        print_wrapped(line, "  | ", "  " if line.startswith("- ") else "")


def open_ticket_views(conn, today):
    tickets = conn.execute("SELECT * FROM tickets WHERE status = 'open' ORDER BY created_at").fetchall()
    open_counts = {r["customer_phone"]: r["n"] for r in multi_ticket_customers(conn)}
    return [ticket_view(conn, t, today, open_counts) for t in tickets]


def tickets(today, list_only):
    conn = connect()
    views = open_ticket_views(conn, today)
    replied = {r[0] for r in conn.execute("SELECT DISTINCT ticket_id FROM replies")}
    print(f"{len(views)} open ticket(s), {len(replied)} with a reply already saved, today = {today.date()}")
    try:
        for view in views:
            if view["ticket"]["ticket_id"] in replied:      # never draft a second reply
                if list_only:
                    t = view["ticket"]
                    print("=" * 78)
                    print(f"{t['ticket_id']} | {t['channel']} | {t['created_at']} | [reply already sent]")
                continue
            print_ticket(view)
            if list_only:
                continue
            choice = input("[Enter] send as is, [e] edit, [s] skip: ").strip().lower()
            if choice == "s":
                print("  skipped")
                continue
            text = view["draft"]
            if choice == "e":
                text = input("type the new reply (one line): ").strip() or view["draft"]
            conn.execute("INSERT INTO replies (ticket_id, order_id, text, saved_at) VALUES (?,?,?,?)",
                         (view["ticket"]["ticket_id"], view["order_id"], text,
                          datetime.now().isoformat(timespec="seconds")))
            conn.commit()                        # each reply is saved straight away
            print("  saved to the replies table (nothing was actually sent)")
    except (EOFError, KeyboardInterrupt):       # input ended (Ctrl+Z) or Ctrl+C: stop cleanly
        print("\n  stopped")                     # replies saved before this stay saved


def flags(today):
    conn = connect()
    stuck = stuck_orders(conn, today)
    print(f"today = {today.date()}")
    print()
    print_wrapped(f"Orders {STUCK_TEXT}: {len(stuck)}", "")
    print_wrapped(f"(rule: status = shipped and created_at before {stuck_cutoff(today)}; "
                  f"uses idx_orders_status_created)", "", " ")
    print(f"{'order_id':<9} {'created_at':<19} {'days':>5} {'courier':<9} {'awb':<9} {'phone':<10} customer")
    for o in stuck:
        days = (today - datetime.fromisoformat(o["created_at"])).total_seconds() / 86400
        print(f"{o['order_id']:<9} {o['created_at']:<19} {days:>5.1f} {o['courier']:<9} {o['awb']:<9} "
              f"{o['customer_phone']:<10} {o['customer_name']}")
    multi = multi_ticket_customers(conn)
    print(f"\nCustomers with more than 1 open ticket: {len(multi)}")
    for r in multi:
        name = conn.execute("SELECT customer_name FROM orders WHERE customer_phone = ? "
                            "ORDER BY created_at DESC LIMIT 1", (r["customer_phone"],)).fetchone()
        print(f"{r['customer_phone']:<10} {name['customer_name'] if name else 'unknown':<12} "
              f"{r['n']} open: {r['ids']}")


# ---------- explain ----------
def explain():
    """EXPLAIN QUERY PLAN asks SQLite HOW it will run a query, without running it."""
    conn = connect()
    for label, sql, example in [("search by order ID", SQL_PHONE_BY_ORDER_ID, "DB10231"),
                                ("search by AWB", SQL_PHONE_BY_AWB, "DL883201"),
                                ("search by phone (all orders, newest first)", SQL_ORDERS_BY_PHONE, "9876500011"),
                                ("flags: stuck shipped orders", SQL_STUCK, "2026-11-21T00:00:00")]:
        print(f"--- {label}")
        print(f"    {sql}")
        for row in conn.execute("EXPLAIN QUERY PLAN " + sql, (example,)):
            print(f"    plan: {row['detail']}")


def parse_today(args):
    """Read --today YYYY-MM-DD from the arguments, or use 'as_of' from config/support.json."""
    if "--today" in args:
        i = args.index("--today")
        if i + 1 >= len(args):
            raise SystemExit("--today needs a date, e.g. --today 2026-11-30")
        try:
            return datetime.fromisoformat(args[i + 1])
        except ValueError:
            raise SystemExit(f"'{args[i + 1]}' is not a valid date. Use YYYY-MM-DD, e.g. --today 2026-11-30")
    return datetime.fromisoformat(CONFIG["as_of"])


def without_today(args):
    """The arguments with '--today <date>' removed (so the date is not read as a search term)."""
    if "--today" in args:
        i = args.index("--today")
        return args[:i] + args[i + 2:]
    return args


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        raise SystemExit("usage: python support.py build | search <phone|order ID|AWB> [--today D] | "
                         "tickets [--list] [--today D] | flags [--today D] | explain")
    command = args[0]
    if command == "tickets":
        tickets(parse_today(args), list_only="--list" in args)
    elif command == "flags":
        flags(parse_today(args))
    elif command == "build":
        build()
    elif command == "search":
        terms = without_today(args)[1:]
        if not terms:
            raise SystemExit("usage: python support.py search <phone | order ID | AWB> [--today D]")
        search(" ".join(terms), parse_today(args))   # joins "+91 98765 00011" typed without quotes
    elif command == "explain":
        explain()
    else:
        raise SystemExit(f"unknown command '{command}'")

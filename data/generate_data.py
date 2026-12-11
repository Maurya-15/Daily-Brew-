# generate_data.py: grows data/orders.csv to about 1,000 rows and writes data/tickets.csv.
# Seeded, so every run produces exactly the same files.
# Run from the project folder: python data/generate_data.py
#
# The 4 sample orders and 2 sample tickets from the assignment are written first, exactly,
# using the intended values (the PDF wraps some lines, e.g. "Asha\nR" is "Asha R").

import os, random
from datetime import datetime, timedelta

random.seed(42)
HERE = os.path.dirname(os.path.abspath(__file__))   # the data/ folder; files are written here from any folder

AS_OF = datetime(2026, 11, 28)          # the tool's "today" (config/support.json)
START = datetime(2026, 9, 1)            # oldest generated order
N_ORDERS_TOTAL = 1000                   # including the 4 samples

SAMPLE_ORDERS = [
    'order_id,customer_phone,customer_name,created_at,status,courier,awb,pincode,items,total',
    'DB10231,9876500011,Asha R,2026-11-20T10:12:00,shipped,Delhivery,DL883201,560034,"Cold Brew 6-pack x1",540',
    'DB10232,9876500022,Rohit K,2026-11-21T14:40:00,delivered,BlueDart,BD772110,400050,"Beans 250g x2",798',
    'DB10233,9876500011,Asha R,2026-11-25T09:05:00,packed,,,560034,"Instant Coffee x3",747',
    'DB10234,9876500033,Meera S,2026-11-18T18:22:00,returned,Delhivery,DL883355,110017,"Cold Brew 6-pack x1",540',
]
SAMPLE_TICKETS = [
    'ticket_id,customer_phone,created_at,channel,message,status',
    'T501,9876500011,2026-11-26T11:00:00,whatsapp,"where is my order??",open',
    'T502,9876500033,2026-11-26T12:30:00,email,"I never got my coffee, refund please",open',
]
SAMPLE_PHONES = {"9876500011", "9876500022", "9876500033"}
SAMPLE_AWBS = {"DL883201", "BD772110", "DL883355"}

# Prices match the KB (kb-012): cold brew 540, beans 399, instant coffee 249.
PRODUCTS = [("Cold Brew 6-pack", 540), ("Beans 250g", 399), ("Instant Coffee", 249)]
COURIERS = [("Delhivery", "DL"), ("BlueDart", "BD")]
FIRST_NAMES = ["Aarav", "Priya", "Rahul", "Neha", "Vikram", "Ananya", "Karan", "Sneha", "Arjun",
               "Divya", "Rohan", "Pooja", "Aditya", "Kavya", "Siddharth", "Ishita", "Manish",
               "Ritu", "Nikhil", "Tanvi", "Harsh", "Simran", "Varun", "Meghna", "Amit", "Shruti"]
LAST_INITIALS = list("ABCDGJKMNPRSTV")
PINCODES = ["560034", "400050", "110017", "600040", "700019", "500081", "411001", "380009",
            "302017", "226010", "122002", "201301", "641004", "682016", "751024", "160017"]


def fmt(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:00")


def pick_status(age_days):
    """Older orders are mostly delivered; a few old ones stay 'shipped' (stuck)."""
    r = random.random()
    if age_days < 2:
        return "packed" if r < 0.7 else "shipped"
    if age_days < 7:
        return "packed" if r < 0.1 else ("shipped" if r < 0.7 else "delivered")
    if age_days < 20:
        return "shipped" if r < 0.06 else ("delivered" if r < 0.9 else "returned")
    return "shipped" if r < 0.02 else ("delivered" if r < 0.92 else "returned")


# ---------- customers ----------
customers = []                      # list of (phone, name, pincode)
used_phones = set(SAMPLE_PHONES)    # generated customers never reuse a sample phone
while len(customers) < 400:
    phone = random.choice("9876") + f"{random.randint(0, 999_999_999):09d}"
    if phone in used_phones:
        continue
    used_phones.add(phone)
    name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_INITIALS)}"
    customers.append((phone, name, random.choice(PINCODES)))

# ---------- orders ----------
orders = []                         # dicts, for building tickets later
order_lines = list(SAMPLE_ORDERS)
used_awbs = set(SAMPLE_AWBS)
span_minutes = int((AS_OF - timedelta(hours=4) - START).total_seconds() // 60)
for n in range(N_ORDERS_TOTAL - 4):
    order_id = f"DB{10235 + n}"
    phone, name, pincode = random.choice(customers)
    created = START + timedelta(minutes=random.randint(0, span_minutes))
    status = pick_status((AS_OF - created).total_seconds() / 86400)

    # 1 product most of the time, sometimes 2; total = quantity x price
    chosen = random.sample(PRODUCTS, 2 if random.random() < 0.2 else 1)
    parts, total = [], 0
    for product, price in chosen:
        qty = random.randint(1, 3)
        parts.append(f"{product} x{qty}")
        total += qty * price
    items = "; ".join(parts)

    courier, awb = "", ""
    if status != "packed":          # packed orders have no courier or AWB yet
        courier, prefix = random.choice(COURIERS)
        while True:
            awb = f"{prefix}{random.randint(100000, 999999)}"
            if awb not in used_awbs:
                used_awbs.add(awb)
                break

    order_lines.append(f'{order_id},{phone},{name},{fmt(created)},{status},{courier},{awb},{pincode},"{items}",{total}')
    orders.append({"order_id": order_id, "phone": phone, "created": created, "status": status})

# ---------- tickets ----------
orders_by_phone = {}
for o in orders:
    orders_by_phone.setdefault(o["phone"], []).append(o)
for lst in orders_by_phone.values():
    lst.sort(key=lambda o: o["created"])            # oldest first; last = latest

MESSAGES = {
    "packed": ["I want to cancel my order", "When will my order ship?", "Order kab aayega?"],
    "shipped": ["where is my order?", "Please share tracking details",
                "It's been more than a week and still not delivered", "Order kab aayega?"],
    "delivered": ["Bottle arrived leaking", "Received the wrong item", "Box was damaged"],
    "returned": ["Where is my refund?", "Return status?"],
}


def make_ticket(phone, status_open):
    """A ticket about the customer's latest order, sometimes naming an order ID.
    The ticket always comes after the customer's latest order, and open tickets are
    from the last 7 days before AS_OF (an open support queue is recent)."""
    latest = orders_by_phone[phone][-1]
    target = latest
    if random.random() < 0.3:                       # sometimes the customer names an order
        target = random.choice(orders_by_phone[phone])
        message = f"Any update on {target['order_id']}?"
    else:
        message = random.choice(MESSAGES[target["status"]])
    earliest = latest["created"] + timedelta(hours=1)
    if status_open:
        earliest = max(earliest, AS_OF - timedelta(days=7))
    latest_allowed = AS_OF - timedelta(minutes=30)
    window_minutes = int((latest_allowed - earliest).total_seconds() // 60)
    created = earliest + timedelta(minutes=random.randint(0, max(window_minutes, 0)))
    channel = random.choice(["whatsapp", "email", "phone"])
    return [phone, fmt(created), channel, message, "open" if status_open else "closed"]


ticket_rows = []
phones_with_orders = sorted(orders_by_phone)
stuck_phones = sorted({o["phone"] for o in orders
                       if o["status"] == "shipped" and (AS_OF - o["created"]).days >= 7})
random.shuffle(phones_with_orders)

# 6 customers with 2-3 open tickets each
multi_open = phones_with_orders[:6]
for phone in multi_open:
    for _ in range(random.randint(2, 3)):
        ticket_rows.append(make_ticket(phone, True))

# 20 customers with exactly 1 open ticket: 10 with a stuck order, 10 others
single_pool = [p for p in stuck_phones if p not in multi_open][:10]
single_pool += [p for p in phones_with_orders[6:] if p not in single_pool and p not in stuck_phones][:10]
for phone in single_pool:
    ticket_rows.append(make_ticket(phone, True))

# 25 closed tickets, any customer (closed tickets never count towards the flag)
for phone in random.sample(phones_with_orders, 25):
    ticket_rows.append(make_ticket(phone, False))

ticket_rows.sort(key=lambda t: t[1])                # by created_at
ticket_lines = list(SAMPLE_TICKETS)
for n, (phone, created, channel, message, status) in enumerate(ticket_rows):
    ticket_lines.append(f'T{503 + n},{phone},{created},{channel},"{message}",{status}')

with open(os.path.join(HERE, "orders.csv"), "w", encoding="utf-8", newline="") as f:
    f.write("\n".join(order_lines) + "\n")
with open(os.path.join(HERE, "tickets.csv"), "w", encoding="utf-8", newline="") as f:
    f.write("\n".join(ticket_lines) + "\n")

print(f"orders.csv: {len(order_lines) - 1} orders | tickets.csv: {len(ticket_lines) - 1} tickets")
print(f"customers given 2+ open tickets: {len(multi_open)}")

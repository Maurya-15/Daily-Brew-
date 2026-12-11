# test_support.py: tests for support.py, using plain assert (no extra library).
# Run: python test_support.py
# Builds its own throwaway database (data/test_support.db) from data/*.csv and deletes it
# afterwards, so data/support.db and any replies saved there are never touched.

import collections, contextlib, csv, gc, io, os, re
from datetime import datetime
import support

support.DB_PATH = os.path.join(support.BASE, "data", "test_support.db")   # support.connect() now opens the test database
CONN = None                                  # the shared test connection, opened in the runner below
AS_OF = datetime(2026, 11, 28)


def all_views():
    conn = CONN
    return support.open_ticket_views(conn, AS_OF)


def fake_order(order_id, status, created="2026-11-25T10:00:00"):
    return {"order_id": order_id, "status": status, "created_at": created,
            "items": "Beans 250g x1", "courier": "BlueDart", "awb": "BD000001"}


# ---------- tests ----------
def test_samples_match_intended_values():
    orders = open(support.ORDERS_CSV, encoding="utf-8").read().splitlines()
    tickets = open(support.TICKETS_CSV, encoding="utf-8").read().splitlines()
    assert orders[1] == 'DB10231,9876500011,Asha R,2026-11-20T10:12:00,shipped,Delhivery,DL883201,560034,"Cold Brew 6-pack x1",540'
    assert orders[2] == 'DB10232,9876500022,Rohit K,2026-11-21T14:40:00,delivered,BlueDart,BD772110,400050,"Beans 250g x2",798'
    assert orders[3] == 'DB10233,9876500011,Asha R,2026-11-25T09:05:00,packed,,,560034,"Instant Coffee x3",747'
    assert orders[4] == 'DB10234,9876500033,Meera S,2026-11-18T18:22:00,returned,Delhivery,DL883355,110017,"Cold Brew 6-pack x1",540'
    assert tickets[1] == 'T501,9876500011,2026-11-26T11:00:00,whatsapp,"where is my order??",open'
    assert tickets[2] == 'T502,9876500033,2026-11-26T12:30:00,email,"I never got my coffee, refund please",open'


def test_about_1000_orders_unique_ids_and_awbs():
    conn = CONN
    n = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    assert 950 <= n <= 1050, n
    assert conn.execute("SELECT COUNT(DISTINCT order_id) FROM orders").fetchone()[0] == n
    awbs = [r[0] for r in conn.execute("SELECT awb FROM orders WHERE awb IS NOT NULL")]
    assert len(awbs) == len(set(awbs)), "duplicate AWB"


def test_phones_stored_as_text():
    conn = CONN
    for table in ("orders", "tickets"):
        not_text = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE typeof(customer_phone) != 'text'").fetchone()[0]
        assert not_text == 0, f"{table}: {not_text} phones not stored as text"


def test_asha_same_orders_by_phone_order_id_and_awb():
    conn = CONN
    results = []
    for query in ["9876500011", "DB10231", "DL883201", "+91 98765 00011", "db10231"]:
        phone = support.find_phone(conn, query)
        results.append([o["order_id"] for o in support.customer_orders(conn, phone)])
    for r in results:
        assert r == ["DB10233", "DB10231"], r          # same 2 orders, newest first


def test_unknown_search_finds_nothing():
    conn = CONN
    assert support.find_phone(conn, "XYZ123") is None
    assert support.find_phone(conn, "5555555555") is None


def test_t501_warns_and_lists_both_active_orders():
    view = [v for v in all_views() if v["ticket"]["ticket_id"] == "T501"][0]
    assert any("WARNING: 2 active orders" in n for n in view["notes"]), view["notes"]
    assert "You have 2 active orders:" in view["draft"]
    assert "DB10233" in view["draft"] and "DB10231" in view["draft"]


def test_db10231_flagged_on_28_nov_not_27_nov():
    conn = CONN
    on_28 = [o["order_id"] for o in support.stuck_orders(conn, datetime(2026, 11, 28))]
    on_27 = [o["order_id"] for o in support.stuck_orders(conn, datetime(2026, 11, 27))]
    assert "DB10231" in on_28
    assert "DB10231" not in on_27


def test_multi_ticket_customers_match_generator():
    # Count open tickets per phone straight from the CSV (independent of the SQL query).
    counts = collections.Counter(r["customer_phone"] for r in csv.DictReader(open(support.TICKETS_CSV, encoding="utf-8"))
                                 if r["status"] == "open")
    expected = sorted(p for p, n in counts.items() if n > 1)
    got = sorted(r["customer_phone"] for r in support.multi_ticket_customers(CONN))
    assert got == expected, (got, expected)
    assert 5 <= len(got) <= 8, len(got)               # the generator gives 6 customers 2+ open tickets


def test_ticket_naming_another_customers_order_is_ignored():
    conn = CONN
    ticket = {"ticket_id": "TEST1", "customer_phone": "9876500011", "created_at": "2026-11-27T10:00:00",
              "channel": "email", "message": "Any update on DB10232?", "status": "open"}   # DB10232 is Rohit's
    view = support.ticket_view(conn, ticket, AS_OF, {})
    assert "WARNING: DB10232 belongs to another customer, ignored" in view["notes"], view["notes"]
    assert view["order_id"] == "DB10233"              # falls back to Asha's latest order
    assert "DB10232" not in view["draft"]


def check_heading_matches_bullets(draft):
    bullets = [line for line in draft.split("\n") if line.startswith("- ")]
    heading = re.search(r"You have (\d+) active orders:", draft)
    if heading:
        assert len(bullets) == int(heading.group(1)), draft
        assert all(re.search(r"is packed|has shipped", b) for b in bullets), draft   # only active orders


def test_draft_heading_always_matches_bullets():
    for view in all_views():                          # every real open ticket
        check_heading_matches_bullets(view["draft"])
    # A latest order that is delivered, plus 2 older active orders:
    active = [fake_order("DBA1", "packed"), fake_order("DBA2", "shipped")]
    draft = support.draft_reply("Test User", fake_order("DBD1", "delivered"), active, AS_OF)
    assert "Here is where your orders stand:" in draft and "active orders" not in draft, draft
    assert len([l for l in draft.split("\n") if l.startswith("- ")]) == 3, draft
    check_heading_matches_bullets(draft)


def test_no_promises_or_dates_in_templates():
    drafts = [v["draft"] for v in all_views()]
    for status in ("packed", "shipped", "delivered", "returned"):
        drafts.append(support.draft_reply("Test User", fake_order("DBX1", status), [], AS_OF))
    drafts.append(support.draft_reply("Test User", fake_order("DBX2", "shipped", "2026-11-01T10:00:00"), [], AS_OF))  # stuck
    forbidden = ["refund", "guarantee", "by tomorrow", "shipped on"]
    date_pattern = re.compile(r"\d{4}-\d{2}-\d{2}|\b\d{1,2} (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", re.I)
    for d in drafts:
        low = d.lower()
        for word in forbidden:
            assert word not in low, f"'{word}' in draft: {d}"
        assert not date_pattern.search(d), f"date in draft: {d}"


def printed_by(fn, *args):
    """Run fn and return what it printed (to check screen output)."""
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        fn(*args)
    return buffer.getvalue()


def test_ticket_naming_an_order_that_does_not_exist_is_ignored():
    ticket = {"ticket_id": "TEST2", "customer_phone": "9876500011", "created_at": "2026-11-27T10:00:00",
              "channel": "email", "message": "Any update on DB99999?", "status": "open"}
    view = support.ticket_view(CONN, ticket, AS_OF, {})
    assert "WARNING: DB99999 does not exist, ignored" in view["notes"], view["notes"]
    assert view["order_id"] == "DB10233"              # falls back to Asha's latest order


def test_phone_formats_all_find_asha():
    for query in ["9876500011", "+91 98765 00011", "(+91) 98765-00011", "+91-98765-00011",
                  "919876500011", "09876500011", "098765 00011"]:
        assert support.find_phone(CONN, query) == "9876500011", query


def test_search_marks_stuck_orders():
    out_28 = printed_by(support.search, "9876500011", datetime(2026, 11, 28)).splitlines()
    line_31 = [l for l in out_28 if l.startswith("DB10231")][0]
    line_33 = [l for l in out_28 if l.startswith("DB10233")][0]
    assert "STUCK" in line_31, line_31                # shipped, created 20 Nov: stuck on 28 Nov
    assert "STUCK" not in line_33, line_33            # packed: never stuck
    out_27 = printed_by(support.search, "9876500011", datetime(2026, 11, 27))
    assert "STUCK" not in out_27, out_27              # only 6.6 days old on 27 Nov


def test_ticket_with_saved_reply_is_not_drafted_again():
    CONN.execute("INSERT INTO replies (ticket_id, order_id, text, saved_at) "
                 "VALUES ('T501', 'DB10233', 'test reply', '2026-11-28T09:00:00')")
    CONN.commit()
    try:
        out = printed_by(support.tickets, AS_OF, True)
        t501 = [l for l in out.splitlines() if l.startswith("T501")]
        assert t501 and t501[0].endswith("[reply already sent]"), t501
        assert "Hi Asha" not in out, "a draft was shown for a ticket that already has a reply"
    finally:
        CONN.execute("DELETE FROM replies")
        CONN.commit()


def test_flags_query_uses_status_index():
    plan = " ".join(r["detail"] for r in CONN.execute("EXPLAIN QUERY PLAN " + support.SQL_STUCK,
                                                       ("2026-11-21T00:00:00",)))
    assert "idx_orders_status_created" in plan, plan


# ---------- runner ----------
if __name__ == "__main__":
    support.build()
    CONN = support.connect()      # one shared connection, closed before the file is deleted
    tests = [(name, fn) for name, fn in list(globals().items()) if name.startswith("test_")]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS  {name}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL  {name}: {str(e)[:300]}")
    CONN.close()                  # Windows will not delete a database file that is still open
    gc.collect()                  # also close connections opened inside support.search/tickets
    os.remove(support.DB_PATH)
    print(f"\n{len(tests) - failed}/{len(tests)} tests passed")
    raise SystemExit(1 if failed else 0)

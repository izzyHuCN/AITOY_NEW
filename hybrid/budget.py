"""Server-authoritative integer ledger. No process-memory balance is trusted."""
from __future__ import annotations
import calendar
from contextlib import contextmanager, closing
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import sqlite3

UTC = timezone.utc
MONTH_WEIGHTS = (4000,3300,2700,1800,1600,1400,1200,1000,900,800,700,600)

def anniversary(start: datetime, months: int) -> datetime:
    year, month0 = divmod(start.year * 12 + start.month - 1 + months, 12)
    return start.replace(year=year, month=month0+1,
                         day=min(start.day, calendar.monthrange(year, month0+1)[1]))

def unlocked(total: int, activated: datetime, now: datetime, weights=MONTH_WEIGHTS) -> int:
    if now < activated:
        return 0
    if now >= anniversary(activated, 12):
        return total
    month = max(k for k in range(12) if anniversary(activated, k) <= now)
    start, end = anniversary(activated, month), anniversary(activated, month+1)
    # Cumulative boundaries preserve every micro-yuan, including indivisible budgets.
    lower = total * sum(weights[:month]) // sum(weights)
    upper = total * sum(weights[:month+1]) // sum(weights)
    days = (end - start).days
    elapsed_days = min(days, (now - start).days + 1)
    return lower + (upper-lower) * elapsed_days // days

@dataclass(frozen=True)
class Reservation:
    ok: bool
    reason: str
    replay: bool = False
    state: str = ""

class Ledger:
    def __init__(self, path):
        self.path = str(path)
        with closing(self.connect()) as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript("""
                CREATE TABLE IF NOT EXISTS devices(
                    id TEXT PRIMARY KEY, role TEXT NOT NULL, locale TEXT NOT NULL,
                    activated REAL NOT NULL, total INTEGER NOT NULL CHECK(total>=0),
                    daily_limit INTEGER NOT NULL CHECK(daily_limit>0),
                    last_seen REAL NOT NULL, frozen INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS requests(
                    device TEXT NOT NULL REFERENCES devices(id), request_id TEXT NOT NULL,
                    fingerprint TEXT NOT NULL, day TEXT NOT NULL, created REAL NOT NULL,
                    reserved INTEGER NOT NULL, actual INTEGER,
                    state TEXT NOT NULL CHECK(state IN ('reserved','started','unknown','settled','cancelled')),
                    usage_json TEXT, PRIMARY KEY(device,request_id));
                CREATE INDEX IF NOT EXISTS request_day ON requests(device,day);
            """)

    def connect(self):
        c = sqlite3.connect(self.path, timeout=0.1, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA synchronous=FULL")
        return c

    @contextmanager
    def transaction(self):
        c = self.connect()
        try:
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def provision(self, device, role, locale, activated: datetime,
                  total_micro=20_000_000, daily_limit=30):
        if (activated.tzinfo is None or not device or type(total_micro) is not int
            or not 0 <= total_micro <= 1_000_000_000_000 or type(daily_limit) is not int or daily_limit <= 0):
            raise ValueError("invalid provision parameters")
        # Deliberately INSERT only: re-enrollment cannot reset an existing budget.
        with self.transaction() as c:
            c.execute("INSERT INTO devices(id,role,locale,activated,total,daily_limit,last_seen) VALUES(?,?,?,?,?,?,?)",
                      (device,role,locale,activated.timestamp(),total_micro,daily_limit,activated.timestamp()))

    def reserve(self, device, request_id, fingerprint, role, locale, ceiling_micro, now: datetime):
        if (now.tzinfo is None or type(ceiling_micro) is not int
            or not 0 < ceiling_micro <= 1_000_000_000_000):
            return Reservation(False, "invalid_reservation")
        try:
            with self.transaction() as c:
                d = c.execute("SELECT * FROM devices WHERE id=?", (device,)).fetchone()
                if d is None or (d['role'],d['locale']) != (role,locale):
                    return Reservation(False, "device_scope")
                old = c.execute("SELECT * FROM requests WHERE device=? AND request_id=?", (device,request_id)).fetchone()
                if old:
                    if old['fingerprint'] != fingerprint:
                        return Reservation(False, "idempotency_conflict")
                    return Reservation(False, "already_"+old['state'], True, old['state'])
                if d['frozen']:
                    return Reservation(False, "account_frozen")
                stamp = now.timestamp()
                if stamp < d['last_seen']:
                    return Reservation(False, "clock_rollback")
                c.execute("UPDATE devices SET last_seen=? WHERE id=?", (stamp,device))
                day = now.astimezone(UTC).date().isoformat()
                count = c.execute("SELECT COUNT(*) FROM requests WHERE device=? AND day=?", (device,day)).fetchone()[0]
                if count >= d['daily_limit']:
                    return Reservation(False, "daily_limit")
                debit = c.execute("""SELECT COALESCE(SUM(CASE WHEN state='settled' THEN actual
                        WHEN state IN ('reserved','started','unknown') THEN reserved ELSE 0 END),0)
                        FROM requests WHERE device=?""", (device,)).fetchone()[0]
                if debit + ceiling_micro > d['total']:
                    return Reservation(False, "total_budget")
                release = unlocked(d['total'], datetime.fromtimestamp(d['activated'],UTC), now.astimezone(UTC))
                if debit + ceiling_micro > release:
                    return Reservation(False, "release_limit")
                c.execute("INSERT INTO requests VALUES(?,?,?,?,?,?,NULL,'reserved',NULL)",
                          (device,request_id,fingerprint,day,stamp,ceiling_micro))
                return Reservation(True, "admitted", state="reserved")
        except sqlite3.OperationalError:
            return Reservation(False, "ledger_unavailable")

    def start(self, device, request_id):
        with self.transaction() as c:
            r = c.execute("UPDATE requests SET state='started' WHERE device=? AND request_id=? AND state='reserved'",
                          (device,request_id))
            if r.rowcount != 1:
                raise ValueError("request is not an unstarted reservation")

    def unknown(self, device, request_id):
        with self.transaction() as c:
            c.execute("UPDATE requests SET state='unknown' WHERE device=? AND request_id=? AND state='started'",
                      (device,request_id))

    def cancel_unstarted(self, device, request_id):
        with self.transaction() as c:
            c.execute("UPDATE requests SET state='cancelled' WHERE device=? AND request_id=? AND state='reserved'",
                      (device,request_id))

    def settle(self, device, request_id, actual_micro: int, usage: dict):
        if type(actual_micro) is not int or not 0 <= actual_micro < (1<<62):
            raise ValueError("invalid actual cost")
        with self.transaction() as c:
            r = c.execute("SELECT * FROM requests WHERE device=? AND request_id=?", (device,request_id)).fetchone()
            if r is None or r['state'] not in ('started','unknown','settled'):
                raise ValueError("invalid settlement state")
            if r['state']=='settled':
                if r['actual'] != actual_micro:
                    raise ValueError("conflicting settlement")
                return
            c.execute("UPDATE requests SET actual=?,state='settled',usage_json=? WHERE device=? AND request_id=?",
                      (actual_micro,json.dumps(usage,sort_keys=True),device,request_id))
            if actual_micro > r['reserved']:
                # Never hide a real provider overrun by clamping the accounting number.
                c.execute("UPDATE devices SET frozen=1 WHERE id=?", (device,))

    def snapshot(self, device):
        with closing(self.connect()) as c:
            d = c.execute("SELECT * FROM devices WHERE id=?", (device,)).fetchone()
            if not d:
                raise KeyError(device)
            rows = c.execute("SELECT state,reserved,actual FROM requests WHERE device=?", (device,)).fetchall()
            return {'total_micro':d['total'],'spent_micro':sum(r['actual'] for r in rows if r['state']=='settled'),
                    'held_micro':sum(r['reserved'] for r in rows if r['state'] in ('reserved','started','unknown')),
                    'requests':len(rows),'frozen':bool(d['frozen'])}

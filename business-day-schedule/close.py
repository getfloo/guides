"""A local reporting calendar and statement ledger. No scheduler or email calls."""
import sqlite3
import sys
from contextlib import closing
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

HOUSE = ZoneInfo('America/New_York')
CLOSED = {date(2026, 12, 1)}  # Synthetic company holiday.


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def plan(month):
    start = date.fromisoformat(month + '-01')
    end = (start + timedelta(days=32)).replace(day=1)
    due = end
    while due.weekday() >= 5 or due in CLOSED:
        due += timedelta(days=1)
    return tuple(datetime.combine(d, time(hour), HOUSE).astimezone(UTC)
                 for d, hour in [(start, 0), (end, 0), (due, 9)])


def periods():
    for month, hours, due in [('2026-03', 743, '2026-04-01T13:00:00+00:00'),
                              ('2026-11', 721, '2026-12-02T14:00:00+00:00')]:
        start, end, slot = plan(month)
        require(end - start == timedelta(hours=hours), 'wrong window')
        require(slot.isoformat() == due, 'wrong business day or clock')
        print(month, hours, 'hours. First eligible slot:', due)
    require(plan('2026-07')[2].date() == date(2026, 8, 3), 'weekend close')
    print('August 1 is Saturday. July closes Monday, August 3.')


def publish(db, now, period=None):
    # One report. A manual request must name a saved period. A scheduled wake
    # selects the oldest due, unpublished period, including one missed earlier.
    if now.utcoffset() is None:
        raise ValueError('provide a timezone-aware instant')
    db.execute('BEGIN IMMEDIATE')
    try:
        key = now.astimezone(UTC).isoformat()
        if period is None:
            period = db.execute("""
                SELECT p.month FROM plans p LEFT JOIN exports e USING(month)
                WHERE p.due <= ? AND e.month IS NULL ORDER BY p.due LIMIT 1
            """, (key,)).fetchone()
            if not period:
                db.commit()
                return None
            period = period[0]
        window = db.execute('SELECT start,stop,watermark FROM plans WHERE month=? AND due<=?',
                            (period, key)).fetchone()
        if not window:
            raise ValueError('unknown or not due')
        db.execute("""
            INSERT INTO exports
            SELECT ?, count(*), coalesce(sum(cents),0) FROM entries
            WHERE effective >= ? AND effective < ? AND seq <= ?
            ON CONFLICT(month) DO NOTHING
        """, (period, *window))
        row = db.execute('SELECT * FROM exports WHERE month=?', (period,)).fetchone()
        db.commit()
        return row
    except Exception:
        db.rollback()
        raise


def retry(path):
    start, stop, due = plan('2026-03')
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        db.executescript("""
            CREATE TABLE entries(seq INTEGER PRIMARY KEY, effective TEXT, cents INTEGER);
            CREATE TABLE plans(month TEXT PRIMARY KEY, start TEXT, stop TEXT, due TEXT, watermark INTEGER);
            CREATE TABLE exports(month TEXT PRIMARY KEY, rows INTEGER, cents INTEGER);
        """)
        for month in ('2026-03', '2026-04'):
            db.execute('INSERT INTO plans VALUES (?,?,?,?,?)',
                       (month, *[t.isoformat() for t in plan(month)], 3))
        db.executemany('INSERT INTO entries VALUES (?,?,?)', [
            (1, start.isoformat(), 400),
            (2, (stop-timedelta(seconds=1)).isoformat(), 600),
            (3, stop.isoformat(), 90),              # first instant of April
            (4, start.isoformat(), 80),             # backdated after cutoff
        ])
        early = due - timedelta(seconds=1)
        require(publish(db, early) is None, 'early scheduled run')
        for period, when in [('2026-03', early), ('unknown', due)]:
            try:
                publish(db, when, period)
            except ValueError:
                continue
            raise RuntimeError('accepted early or unknown manual request')
        require(publish(db, due) == ('2026-03', 2, 1000), 'wrong March statement')
        require(publish(db, due) is None, 'duplicate scheduled work')
    # The original response is lost. Reopen the file after April also becomes due.
    later = datetime(2026, 5, 4, 16, tzinfo=UTC)
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        require(publish(db, later, '2026-03') == ('2026-03', 2, 1000), 'retry drifted')
        require(db.execute('SELECT count(*) FROM exports').fetchone() == (1,), 'advanced April')
        require(publish(db, later) == ('2026-04', 1, 90), 'missed April')
        require(publish(db, later) is None, 'backlog did not drain')
    print('March replay: 2 rows, 1000 cents. April remained due: 1 row, 90 cents.')


if __name__ == '__main__':
    if sys.argv[1:] == ['periods']:
        periods()
    elif sys.argv[1:] == ['retry']:
        with TemporaryDirectory() as work:
            retry(Path(work) / 'statements.db')
    else:
        raise SystemExit('Choose periods or retry')

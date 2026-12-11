"""Employee records (CSV -> SQLite) and support tickets (CSV)."""
import csv, sqlite3, threading
from contextlib import closing
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
EMPLOYEES_CSV, DB, TICKETS = DATA / "employees.csv", DATA / "employees.db", DATA / "problems.csv"
FIELDS = ["employee_id", "employee_name", "department", "manager", "annual_leave_entitlement",
          "used_leave_days", "remaining_leave_days", "salary_deductions_egp", "bonus_egp"]
COLUMNS = ["ticket_id", "employee_id", "employee_name", "department", "problem_description",
           "category", "priority", "status", "submission_date"]
_lock = threading.Lock()


def init_db(db=None, source=None):
    """Rebuild the database from the CSV (the source of truth) at every start."""
    with open(source or EMPLOYEES_CSV, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or set(FIELDS) - set(rows[0]):
        raise ValueError(f"employees.csv must contain the columns: {', '.join(FIELDS)}")
    with closing(sqlite3.connect(db or DB)) as con, con:
        con.execute("DROP TABLE IF EXISTS employees")
        con.execute(f"CREATE TABLE employees ({', '.join(FIELDS)}, PRIMARY KEY (employee_id))")
        con.executemany(f"INSERT INTO employees VALUES ({','.join('?' * len(FIELDS))})",
                        [[r[c].strip() for c in FIELDS] for r in rows])


def get_employee(emp_id, db=None):
    """Read-only, parameterized query: at most the one row with this id."""
    uri = Path(db or DB).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as con:
        con.row_factory = sqlite3.Row
        row = con.execute("SELECT * FROM employees WHERE employee_id = ?",
                          (emp_id.strip().upper(),)).fetchone()
    return dict(row) if row else None


def verify(emp_id, name, db=None):
    row = get_employee(emp_id, db)
    norm = lambda s: " ".join(s.casefold().split())
    return row if row and norm(row["employee_name"]) == norm(name) else None


def _safe(value):
    """Block spreadsheet formula injection."""
    return "'" + value if value.startswith(("=", "+", "-", "@")) else value


def add_ticket(user, description, category, priority, path=None):
    """Returns (ticket_id, created). An identical open ticket is not duplicated."""
    path = Path(path or TICKETS)
    text = _safe(" ".join(description.split()))
    with _lock:
        rows = []
        if path.exists():
            with path.open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
        for r in rows:
            if (r["employee_id"], r["category"], r["status"]) == (user["employee_id"], category, "Open") \
                    and r["problem_description"].casefold() == text.casefold():
                return r["ticket_id"], False
        ticket_id = f"HZ-{len(rows) + 1:04d}"
        new = not path.exists()
        with path.open("a", encoding="utf-8-sig" if new else "utf-8", newline="") as f:
            writer = csv.writer(f)
            if new:
                writer.writerow(COLUMNS)
            writer.writerow([ticket_id, user["employee_id"], user["employee_name"], user["department"],
                             text, category, priority, "Open", datetime.now().isoformat(timespec="seconds")])
    return ticket_id, True


def my_tickets(emp_id, path=None):
    """The employee's own tickets, newest first."""
    path = Path(path or TICKETS)
    with _lock:
        if not path.exists():
            return []
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r["employee_id"] == emp_id]
    return rows[::-1]

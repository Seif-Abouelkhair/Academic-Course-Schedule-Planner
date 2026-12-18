"""Read-only Phase 5 performance evidence for the isolated seeded test DB.

Run from the repository root using its activated virtual environment:
    python path/to/phase5-nfr-verification.py --output phase5-nfr-results.json
This measures Flask test-client request handling, not browser/network latency.
It authenticates seeded accounts but does not create/update academic records.
"""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime, timezone
from getpass import getpass
from math import ceil
from pathlib import Path
import json
import os
import platform
import re
import statistics
import subprocess
import sys
from time import perf_counter
from urllib.parse import urlencode


def p95(values):
    sorted_values = sorted(values)
    return sorted_values[ceil(0.95 * len(sorted_values)) - 1]


def login(client, email):
    page = client.get("/auth/login")
    token = re.search(rb'name="csrf_token"\s+value="([^"]+)"', page.data)
    if page.status_code != 200 or not token:
        raise RuntimeError("Login page or CSRF token unavailable.")
    password = getpass(f"Test account password for {email} (input hidden): ")
    response = client.post("/auth/login", data={
        "email": email, "password": password, "csrf_token": token.group(1).decode()
    })
    if response.status_code != 302:
        raise RuntimeError(f"Test account login failed: HTTP {response.status_code}.")
    with client.session_transaction() as session:
        if session.get("email") != email:
            raise RuntimeError("Test account authentication did not create the expected identity.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=20)
    parser.add_argument("--output", type=Path, default=Path("phase5-nfr-results.json"))
    args = parser.parse_args()
    if not 1 <= args.iterations <= 100:
        parser.error("iterations must be 1–100")
    root = Path.cwd()
    if not (root / "src/app/__init__.py").exists() or not (root / ".env.test").exists():
        raise SystemExit("Run from the actual project root with its .env.test configured.")
    sys.path.insert(0, str(root))
    from dotenv import dotenv_values

    cfg = dotenv_values(root / ".env.test")
    if cfg.get("DB_NAME") != "academic_planner_test" or cfg.get("DB_USER") != "planner_test_user":
        raise SystemExit("Refusing to run: the configured database and user must be the isolated test DB.")
    for key in ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD"):
        if not cfg.get(key):
            raise SystemExit(f"Missing test configuration: {key}")
    for key, value in cfg.items():
        if value is not None:
            os.environ[key] = value
    os.environ["SECRET_KEY"] = "test-performance-only"
    from src.app import create_app
    from src.app.database import get_db

    app = create_app()
    app.config.update(TESTING=True)
    with app.app_context():
        db = get_db()
        cursor = db.cursor(dictionary=True)
        try:
            cursor.execute("SELECT DATABASE() AS db_name, VERSION() AS mysql_version")
            metadata = cursor.fetchone()
            if metadata["db_name"] != "academic_planner_test":
                raise RuntimeError("Server did not select academic_planner_test.")
            cursor.execute("""
                SELECT p.plan_id, p.term_id
                FROM SemesterPlans p
                JOIN Students s ON s.student_id=p.student_id
                JOIN Users u ON u.user_id=s.user_id
                JOIN PlannedSections ps ON ps.plan_id=p.plan_id
                WHERE u.email=%s
                ORDER BY p.plan_id LIMIT 1
            """, ("mohab@example.com",))
            plan = cursor.fetchone()
            if plan is None:
                raise RuntimeError("Seeded test student has no nonempty saved plan.")
            cursor.execute("""
                SELECT DISTINCT c.course_id,c.course_code
                FROM Courses c JOIN Sections s ON s.course_id=c.course_id
                WHERE c.is_active=1 AND s.is_active=1 AND s.term_id=%s
                ORDER BY c.course_id LIMIT 1
            """, (plan["term_id"],))
            course = cursor.fetchone()
            if course is None:
                raise RuntimeError("No active section found in the seeded plan term.")
        finally:
            cursor.close()

    student, admin = app.test_client(), app.test_client()
    login(student, "mohab@example.com")
    login(admin, "seif@example.com")
    plan_id, term_id = plan["plan_id"], plan["term_id"]
    plan_path = f"/student/semester-plans/{plan_id}"
    cases = [
        ("catalog", student, "/courses/"),
        ("catalog search", student, "/courses/?" + urlencode({"q": course["course_code"], "term_id": term_id})),
        ("course details and prerequisite check", student, f"/courses/{course['course_id']}?term_id={term_id}"),
        ("saved plan and conflict analysis", student, plan_path),
        ("weekly timetable", student, plan_path + "/timetable"),
        ("academic record and GPA", student, f"/student/completed-courses?term_id={term_id}"),
        ("student dashboard", student, "/student/dashboard"),
        ("graduation overview", student, "/student/graduation-progress"),
        ("admin offering report", admin, f"/admin/reports?report=offerings&term_id={term_id}"),
        ("admin demand report", admin, f"/admin/reports?report=demand&term_id={term_id}"),
    ]
    report = []
    all_times = []
    for name, client, path in cases:
        warmup = client.get(path)
        if warmup.status_code != 200:
            raise RuntimeError(f"Warm-up failed for {name}: HTTP {warmup.status_code}.")
        times = []
        statuses = Counter()
        for _ in range(args.iterations):
            start = perf_counter()
            response = client.get(path)
            elapsed = perf_counter() - start
            statuses[response.status_code] += 1
            if response.status_code != 200:
                raise RuntimeError(f"{name} failed: HTTP {response.status_code}. No pass result recorded.")
            times.append(elapsed)
        all_times.extend(times)
        entry = {
            "operation": name, "route": path, "requests": len(times),
            "http_status_counts": dict(statuses),
            "min_seconds": round(min(times), 6),
            "median_seconds": round(statistics.median(times), 6),
            "p95_seconds": round(p95(times), 6),
            "max_seconds": round(max(times), 6),
            "within_3_seconds": sum(t <= 3 for t in times),
            "samples_seconds": [round(t, 6) for t in times],
        }
        report.append(entry)
        print(f"{name}: p95={entry['p95_seconds']:.4f}s, max={entry['max_seconds']:.4f}s")
    within_3 = sum(t <= 3 for t in all_times)
    timetable_max = next(row["max_seconds"] for row in report if row["operation"] == "weekly timetable")
    analysis_max = next(row["max_seconds"] for row in report if row["operation"] == "saved plan and conflict analysis")
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        dirty = bool(subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=root, text=True).strip())
    except (OSError, subprocess.CalledProcessError):
        commit, dirty = None, None
    result = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": commit, "tracked_worktree_dirty": dirty,
        "runtime": platform.python_version(), "platform": platform.platform(),
        "database": metadata["db_name"], "mysql_version": metadata["mysql_version"],
        "method": "Sequential authenticated Flask test-client GET requests; one warm-up per operation; real local MySQL test DB. No browser/network/concurrent load.",
        "total_requests": len(all_times), "within_3_seconds": within_3,
        "percent_within_3_seconds": round(100 * within_3 / len(all_times), 3),
        "aggregate_p95_seconds": round(p95(all_times), 6),
        "performance_target_95_percent_within_3_seconds": within_3 / len(all_times) >= 0.95,
        "timetable_and_conflict_analysis_within_5_seconds": max(timetable_max, analysis_max) <= 5,
        "operations": report,
        "scope_limitations": "Only the seeded local dataset and selected sequential read operations were measured. Not a browser, networking, load, or production benchmark.",
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"{within_3}/{len(all_times)} requests within 3 seconds.")
    print(f"Results written: {args.output.resolve()}")
    if not all((result["performance_target_95_percent_within_3_seconds"], result["timetable_and_conflict_analysis_within_5_seconds"])):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

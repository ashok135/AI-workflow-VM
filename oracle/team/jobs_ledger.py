#!/usr/bin/env python3
"""Persistent SQLite job ledger + real FlowEvent log for Oracle workforce orchestration."""
import argparse
import json
import sqlite3
import time
from datetime import datetime
from pathlib import Path

DB_PATH = Path("/home/opc/team/jobs.db")
EVENTS_PATH = Path("/home/opc/team/events.jsonl")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            vm TEXT NOT NULL,
            job_id TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            deadline_at INTEGER NOT NULL,
            last_heartbeat INTEGER NOT NULL,
            state TEXT NOT NULL,
            business_status TEXT NOT NULL,
            verified INTEGER NOT NULL DEFAULT 0,
            deliverables TEXT NOT NULL DEFAULT '[]',
            notes TEXT NOT NULL DEFAULT '',
            unreachable_count INTEGER NOT NULL DEFAULT 0,
            tg_notified INTEGER NOT NULL DEFAULT 0,
            cleaned_at INTEGER
        )
        """
    )
    return conn


def append_event(target_id: str, direction: str, task: str) -> None:
    if target_id not in ("boss", "vm1", "vm2", "vm3", "vm4"):
        return
    if direction not in ("to_worker", "to_manager", "to_nila", "to_boss"):
        direction = "to_worker"
    existing = []
    max_seq = 0
    if EVENTS_PATH.exists():
        for line in EVENTS_PATH.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                max_seq = max(max_seq, int(obj.get("seq", 0)))
                existing.append(obj)
            except Exception:
                continue
    evt = {
        "id": target_id,
        "dir": direction,
        "seq": max_seq + 1,
        "task": (task or "")[:120],
        "time": datetime.now().strftime("%H:%M:%S"),
    }
    existing.append(evt)
    existing = existing[-60:]
    EVENTS_PATH.write_text(
        "\n".join(json.dumps(e) for e in existing) + "\n", encoding="utf-8"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("record-dispatch")
    d.add_argument("--vm", required=True)
    d.add_argument("--job-id", required=True)
    d.add_argument("--deadline-sec", type=int, default=1800)
    d.add_argument("--task", default="Dispatched job")

    u = sub.add_parser("update-status")
    u.add_argument("--vm", required=True)
    u.add_argument("--job-id", required=True)
    u.add_argument("--state", required=True)
    u.add_argument("--business-status", required=True)
    u.add_argument("--verified", type=int, default=0)
    u.add_argument("--deliverables", default="[]")
    u.add_argument("--notes", default="")
    u.add_argument("--unreachable-delta", type=int, default=0)

    n = sub.add_parser("mark-notified")
    n.add_argument("--vm", required=True)
    n.add_argument("--job-id", required=True)

    c = sub.add_parser("mark-cleaned")
    c.add_argument("--vm", required=True)
    c.add_argument("--job-id", required=True)
    c.add_argument("--mode", default="full")

    g = sub.add_parser("get-job")
    g.add_argument("--vm", required=True)
    g.add_argument("--job-id", required=True)

    e = sub.add_parser("record-event")
    e.add_argument("--id", required=True)
    e.add_argument("--dir", required=True)
    e.add_argument("--task", required=True)

    sub.add_parser("list-events")

    args = ap.parse_args()
    now = int(time.time())

    if args.cmd == "list-events":
        if not EVENTS_PATH.exists():
            print("[]")
            return
        out = []
        for line in EVENTS_PATH.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.strip():
                try:
                    out.append(json.loads(line))
                except Exception:
                    pass
        print(json.dumps(out[-25:]))
        return

    if args.cmd == "record-event":
        append_event(args.id, args.dir, args.task)
        return

    key = f"{args.vm}:{args.job_id}"
    with get_conn() as conn:
        if args.cmd == "record-dispatch":
            conn.execute(
                """
                INSERT INTO jobs (id, vm, job_id, created_at, deadline_at, last_heartbeat, state, business_status, verified, deliverables, notes, unreachable_count, tg_notified, cleaned_at)
                VALUES (?, ?, ?, ?, ?, ?, 'running', 'in_progress', 0, '[]', ?, 0, 0, NULL)
                ON CONFLICT(id) DO UPDATE SET
                    created_at=excluded.created_at,
                    deadline_at=excluded.deadline_at,
                    last_heartbeat=excluded.last_heartbeat,
                    state='running',
                    business_status='in_progress',
                    verified=0,
                    unreachable_count=0,
                    tg_notified=0,
                    cleaned_at=NULL
                """,
                (key, args.vm, args.job_id, now, now + args.deadline_sec, now, args.task[:300]),
            )
            append_event(args.vm, "to_worker", f"{args.job_id}: {args.task[:80]}")
        elif args.cmd == "update-status":
            row = conn.execute("SELECT unreachable_count FROM jobs WHERE id=?", (key,)).fetchone()
            prev_unreach = row[0] if row else 0
            new_unreach = (prev_unreach + 1) if args.unreachable_delta > 0 else 0
            conn.execute(
                """
                INSERT INTO jobs (id, vm, job_id, created_at, deadline_at, last_heartbeat, state, business_status, verified, deliverables, notes, unreachable_count, tg_notified)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                ON CONFLICT(id) DO UPDATE SET
                    last_heartbeat=excluded.last_heartbeat,
                    state=excluded.state,
                    business_status=excluded.business_status,
                    verified=excluded.verified,
                    deliverables=excluded.deliverables,
                    notes=excluded.notes,
                    unreachable_count=?
                """,
                (
                    key, args.vm, args.job_id, now, now + 1800, now,
                    args.state, args.business_status, args.verified, args.deliverables,
                    args.notes[:500], new_unreach, new_unreach,
                ),
            )
            if args.state in ("done", "failed", "blocked_agy_quota", "stale_timeout", "failed_no_status"):
                append_event(args.vm, "to_manager", f"{args.job_id} -> {args.business_status}")
        elif args.cmd == "mark-notified":
            conn.execute("UPDATE jobs SET tg_notified=1 WHERE id=?", (key,))
        elif args.cmd == "mark-cleaned":
            conn.execute("UPDATE jobs SET cleaned_at=? WHERE id=?", (now, key))
            append_event(args.vm, "to_nila", f"cleaned ({args.mode}): {args.job_id}")
        elif args.cmd == "get-job":
            row = conn.execute(
                "SELECT id, vm, job_id, created_at, deadline_at, last_heartbeat, state, business_status, verified, unreachable_count, tg_notified FROM jobs WHERE id=?",
                (key,),
            ).fetchone()
            if not row:
                print("{}")
            else:
                print(json.dumps({
                    "id": row[0], "vm": row[1], "job_id": row[2],
                    "created_at": row[3], "deadline_at": row[4], "last_heartbeat": row[5],
                    "state": row[6], "business_status": row[7], "verified": bool(row[8]),
                    "unreachable_count": row[9], "tg_notified": bool(row[10]),
                }))


if __name__ == "__main__":
    main()

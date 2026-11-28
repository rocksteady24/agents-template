"""Debug: inspect sandbox state and checkpointed messages.

Usage: uv run python scripts/inspect_state.py [thread_id]
       without args: lists threads, inspects the most recent one.
"""

import sqlite3
import sys

from langgraph.checkpoint.sqlite import SqliteSaver

from agents_template.fs_tools import ROOT, list_files, read_file


def show_fs() -> None:
    print("ROOT:", ROOT)
    print("files:", list_files.func(""))
    try:
        print("PLAN.md:", read_file.func("PLAN.md")[:400])
    except Exception as e:
        print(f"PLAN.md -> {type(e).__name__}: {e}")


def list_threads(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute("SELECT DISTINCT thread_id FROM checkpoints").fetchall()
    return [r[0] for r in rows]


def show_checkpoint(conn: sqlite3.Connection, thread_id: str) -> None:
    saver = SqliteSaver(conn)
    tup = saver.get_tuple({"configurable": {"thread_id": thread_id}})
    if tup is None:
        print(f"no checkpoint for thread {thread_id!r}")
        return
    msgs = tup.checkpoint["channel_values"]["messages"]
    print(f"\nthread={thread_id!r} messages={len(msgs)}; last 10:")
    for m in msgs[-10:]:
        kind = type(m).__name__
        tc = getattr(m, "tool_calls", None)
        if tc:
            for call in tc:
                print(f"- {kind} tool_call {call['name']} args={str(call['args'])[:200]}")
        else:
            status = getattr(m, "status", "")
            tag = f" [{status}]" if status else ""
            print(f"- {kind}{tag}: {str(m.content)[:260]}")


if __name__ == "__main__":
    show_fs()
    conn = sqlite3.connect(".checkpoints.sqlite", check_same_thread=False)
    threads = list_threads(conn)
    print("\nthreads:", threads)
    target = sys.argv[1] if len(sys.argv) > 1 else (threads[-1] if threads else None)
    if target:
        show_checkpoint(conn, target)

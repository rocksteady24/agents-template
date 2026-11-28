"""Debug: inspect sandbox state and the last checkpointed messages."""

import sqlite3

from agents_template.fs_tools import ROOT, list_files, read_file


def show_fs() -> None:
    print("ROOT:", ROOT)
    print("files:", list_files.func(""))
    for p in ("PLAN.md", "workspace/PLAN.md"):
        try:
            print(f"read({p!r}) ->", read_file.func(p)[:60].replace("\n", " | "))
        except Exception as e:
            print(f"read({p!r}) -> {type(e).__name__}: {e}")


def show_checkpoint(thread_id: str) -> None:
    conn = sqlite3.connect(".checkpoints.sqlite", check_same_thread=False)
    saver = SqliteSaver(conn)
    tup = saver.get_tuple({"configurable": {"thread_id": thread_id}})
    if tup is None:
        print(f"no checkpoint for thread {thread_id!r}")
        return
    msgs = tup.checkpoint["channel_values"]["messages"]
    print(f"thread={thread_id!r} messages={len(msgs)}; last 8:")
    for m in msgs[-8:]:
        kind = type(m).__name__
        tc = getattr(m, "tool_calls", None)
        if tc:
            for call in tc:
                print(f"- {kind} tool_call {call['name']} args={str(call['args'])[:160]}")
        else:
            print(f"- {kind}: {str(m.content)[:220]}")


from langgraph.checkpoint.sqlite import SqliteSaver  # noqa: E402

if __name__ == "__main__":
    show_fs()
    show_checkpoint("default")

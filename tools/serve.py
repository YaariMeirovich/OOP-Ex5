"""Starts the server in the container: the port comes from PORT, and the data folder belongs to the "app" user.

A hosting volume is mounted for root. So the container starts as root, hands over the data folder, and gives up
root before any code of the application runs.
"""
import os
import sys

USER = "app"


def give_up_root(folder: str):
    import pwd  # Linux only
    person = pwd.getpwnam(USER)
    os.makedirs(folder, exist_ok=True)
    os.chown(folder, person.pw_uid, person.pw_gid)
    for parent, folders, files in os.walk(folder):
        for name in folders + files:
            os.chown(os.path.join(parent, name), person.pw_uid, person.pw_gid, follow_symlinks=False)
    os.initgroups(USER, person.pw_gid)
    os.setgid(person.pw_gid)
    os.setuid(person.pw_uid)
    os.environ["HOME"] = person.pw_dir


def command() -> list[str]:
    port = os.getenv("PORT") or "8000"
    if not port.isdigit() or not 1 <= int(port) <= 65535:
        sys.exit("PORT must be a number from 1 to 65535")
    # One worker: live rooms are kept in memory.
    return [sys.executable, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", port, "--workers", "1"]


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        sys.exit(print("Starts the server as in the container, on 0.0.0.0. PORT: the port (8000 without it)."))
    start = command()
    if hasattr(os, "getuid") and os.getuid() == 0:
        give_up_root(os.getenv("SMARTCLASS_DATA_DIR") or "data")
    os.execv(start[0], start)

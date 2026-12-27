"""Keeps the accounts equal to institution/lecturers.csv and institution/students.csv.

    python manage.py members init                        create the two empty files
    python manage.py members preview                     show what would change on this computer
    python manage.py members apply                       change it, after a question
    python manage.py members preview --site https://...  the same for a server, over HTTPS
    python manage.py members apply --site https://...

A server needs MEMBERS_SYNC_KEY. The command asks for the same key, or reads it from MEMBERS_SYNC_KEY here.
A removed person is switched off and keeps all history. Adding the line again switches the person on."""
import argparse
import getpass
import os
import sys
from urllib.parse import urlsplit

import httpx

from backend.accounts import members

TITLES = {"add": "New accounts", "adopt": "Existing accounts that these files manage from now on",
          "rename": "New names", "activate": "Switched on again", "deactivate": "Switched off (history is kept)"}


def init():
    members.FOLDER.mkdir(exist_ok=True)
    for name in members.FILES.values():
        path = members.FOLDER / name
        if path.exists():
            print(f"Kept     {path}")
        else:
            path.write_text("email,name\n", encoding="utf-8-sig", newline="\n")  # the BOM: Excel shows Hebrew names
            print(f"Created  {path}")


def show(changes: dict):
    for kind, title in TITLES.items():
        if changes[kind]:
            print(f"\n{title}: {len(changes[kind])}")
            for email, name, role in changes[kind]:
                print(f"  {role:<9} {email}  {name}")
    if changes.get("portal"):
        print(f"\nLeft alone, because the admin portal manages them: {len(changes['portal'])}")
    if not any(changes[kind] for kind in TITLES):
        print(f"\nNothing to change. The files list {changes['people']} people.")


class Here:
    """The database on this computer."""
    def __init__(self):
        from backend.core import database
        database.create_tables()
        self.name, self.database = str(database.DB_PATH), database

    def preview(self, lists):
        with self.database.SessionLocal() as db:
            return members.compare(db, lists)

    def apply(self, lists, digest, allow_many):
        with self.database.SessionLocal() as db:
            return members.apply(db, lists, digest, allow_many)


class Site:
    """A server. The key and the names travel only over HTTPS, and never to another address."""
    def __init__(self, address: str):
        parts = urlsplit(address if "//" in address else "https://" + address)
        if parts.scheme != "https" and parts.hostname not in ("localhost", "127.0.0.1"):
            raise members.ListError("Use an https:// address")
        self.name = f"{parts.scheme}://{parts.netloc}"
        self.key = os.getenv("MEMBERS_SYNC_KEY", "").strip() or getpass.getpass("MEMBERS_SYNC_KEY: ").strip()

    def send(self, lists, **more):
        try:
            answer = httpx.post(self.name + "/api/institution/members", timeout=60, follow_redirects=False,
                                headers={"Authorization": f"Bearer {self.key}"},
                                json={"lecturers": lists["lecturer"], "students": lists["student"], **more})
        except (httpx.HTTPError, UnicodeEncodeError) as error:
            raise members.ListError(f"Could not reach {self.name} ({type(error).__name__})") from None
        if answer.status_code == 404:
            raise members.ListError("This server does not accept lists: set MEMBERS_SYNC_KEY there first")
        if answer.status_code != 200:
            try:
                reason = answer.json()["detail"]
            except (ValueError, KeyError, TypeError):
                reason = ""
            raise members.ListError(reason if isinstance(reason, str) and reason
                                    else f"The server answered {answer.status_code}")
        return answer.json()

    def preview(self, lists):
        return self.send(lists)

    def apply(self, lists, digest, allow_many):
        return self.send(lists, apply=True, digest=digest, allow_many=allow_many)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("init", "preview", "apply"))
    parser.add_argument("--site", help="the https:// address of a server")
    parser.add_argument("--yes", action="store_true", help="apply without the question")
    parser.add_argument("--allow-many", action="store_true", help="allow switching off a whole list or most of it")
    options = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")  # Hebrew names in an old Windows code page must not stop the command
    if options.action == "init":
        return init()
    lists = members.read_folder()
    target = Site(options.site) if options.site else Here()
    print(f"Accounts in {target.name}")
    changes = target.preview(lists)
    show(changes)
    if options.action == "preview":
        return None
    if not any(changes[kind] for kind in TITLES):
        return None
    if not options.yes and input("\nType yes to apply: ").strip().lower() != "yes":
        sys.exit("Nothing was changed.")
    target.apply(lists, changes["digest"], options.allow_many)
    print("\nDone.")


if __name__ == "__main__":
    try:
        main()
    except members.ListError as problem:
        sys.exit(f"\n{problem}\nNothing was changed.")
    except EOFError:
        sys.exit("\nNothing was changed. Add --yes to apply without the question.")

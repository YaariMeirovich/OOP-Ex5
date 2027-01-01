"""All commands of SmartClass Live, from the project folder:

    python manage.py demo                 a ready-made demo in a temporary folder (--language he: in Hebrew, --with-students: try
    it alone,
                                          --admin: with the admin portal)
    python manage.py theme classic        switch the look (without a name: show it)
    python manage.py members init         create the two empty lists in institution/
    python manage.py members preview      compare the accounts with institution/*.csv (then: apply)
    python manage.py roster FILE.csv      merge people, courses and enrollments from one file
    python manage.py load-test            100 students in one lecture
    python manage.py evaluate-counts      measure the photo count on labelled photos (needs a Gemini key)
    python manage.py serve                start as in the container (PORT, 0.0.0.0)

Every command explains itself with --help."""

import runpy
import sys
from pathlib import Path

COMMANDS = {
    "demo": "tools.demo",
    "theme": "backend.core.theme",
    "roster": "backend.accounts.roster",
    "members": "tools.members",
    "load-test": "tools.load_test",
    "evaluate-counts": "tools.evaluate_counts",
    "serve": "tools.serve",
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        asked_for_help = len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help", "help")
        print(__doc__)
        sys.exit(0 if asked_for_help else 2)
    name = sys.argv.pop(1)
    sys.argv[0] = f"manage.py {name}"
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    runpy.run_module(COMMANDS[name], run_name="__main__")


if __name__ == "__main__":
    main()

# People of the institution

> **The [admin portal](../docs/guides/admin-portal.md) is easier:** it adds and disables people in the browser. These files do not change people who were added or changed in the portal. With `ADMIN_MANAGED_ACCESS=1`, everybody also needs an institution in the portal.

Two files list the lecturers and the students: `lecturers.csv` and `students.csv`, with the columns `email,name`. [Example](students.example.csv).

Here `python` means `.venv/bin/python`, and on Windows `.venv\Scripts\python`.

```bash
python manage.py members init       # creates the two empty files
python manage.py members preview    # shows what would change
python manage.py members apply      # changes it, after a question
```

In Excel, save the files as **CSV UTF-8**.

- **Removing a line switches the account off.** The person cannot sign in, and all the history stays. Adding the line again switches it on.
- People who are not from these files stay as they are.
- One mistake in a file cancels everything.
- To switch off more than half of a list, add `--allow-many`.
- An account keeps its role. A person who teaches and also studies needs two email addresses.
- Git and Docker ignore your real files.

## The same for a server

1. Create a key: `python -c "import secrets; print(secrets.token_urlsafe(32))"`
2. Save it as `MEMBERS_SYNC_KEY` in the variables of the server.
3. Add the address to the command, which asks for the key:

```bash
python manage.py members preview --site https://your-app.up.railway.app
python manage.py members apply --site https://your-app.up.railway.app
```

**Whoever has this key can add a lecturer.** Keep it private, and remove the variable when you do not need it.

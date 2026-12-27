# People of the institution

> **There is an easier way now:** the [admin portal](../docs/admin-guide.md) adds and disables people in the browser, without files. The files below keep working. The portal is stronger: a person who was added or changed there is left alone by these files, and `preview` lists such people separately. With `ADMIN_MANAGED_ACCESS=1` a person from the files must also get an institution in the portal.

| File | Who |
|---|---|
| `lecturers.csv` | Everybody who may sign in as a lecturer |
| `students.csv` | Everybody who may sign in as a student |

Both files have two columns, `email,name`. The examples [lecturers.example.csv](lecturers.example.csv) and [students.example.csv](students.example.csv) show the format. The files say nothing about courses: a student still joins a course in the app.

```powershell
.venv\Scripts\python manage.py members init      # creates the two empty files
```

Write the people in the files (Excel: save as **CSV UTF-8**), then look and apply:

```powershell
.venv\Scripts\python manage.py members preview
```
```powershell
.venv\Scripts\python manage.py members apply
```

- **Removing a line switches the account off.** The person cannot sign in and is signed out. Courses, attendance, homework and grades stay. Adding the line again switches the account on.
- **Nobody else is touched:** test accounts, people from `manage.py roster` and people who signed up by themselves stay as they are, until their email appears in a file.
- One mistake in a file cancels everything. You need `--allow-many` to switch off a whole list, or more than half of a list that has more than 3 people.
- The invitation links of a lecturer who is switched off stop working too.
- An account keeps its role. A person who teaches and studies needs two emails.
- Your real files stay on this computer: git and Docker ignore them.

## The same for a server

1. Create a key: `python -c "import secrets; print(secrets.token_urlsafe(32))"`
2. Save it as `MEMBERS_SYNC_KEY` in the server's variables (Railway: **Variables**).
3. Run the commands with the address. They ask for the key, so it does not stay in the command history:

```powershell
.venv\Scripts\python manage.py members preview --site https://your-app.up.railway.app
```
```powershell
.venv\Scripts\python manage.py members apply --site https://your-app.up.railway.app
```

Whoever has this key can add a lecturer. Keep it private, and remove the variable when you do not need it: without it the server does not accept lists at all.

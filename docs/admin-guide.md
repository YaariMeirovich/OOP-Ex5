# Admin portal guide

One administrator manages the institutions, lecturers and students of a SmartClass site from the browser, on a computer or a phone. No commands and no files on a computer are needed. The Hebrew part is the short guide for daily work. The English part after it explains the settings and the rules.

[![The admin portal](screenshots/admin.png)](screenshots/admin.png)

<div dir="rtl">

## מדריך קצר בעברית

**1. כניסה כמנהל.** פותחים את דף הכניסה הרגיל של האתר, כותבים את כתובת הדוא"ל של המנהל ומקלידים את הקוד שהגיע. לוח הניהול נפתח מיד. הכתובת היא זו שהוגדרה בשרת, והיא לא מופיעה באתר.

**2. הוספת מוסד.** בעמוד הראשי לוחצים על **הוספת מוסד**, כותבים את השם ולוחצים על **שמירה**.

**3. הוספת מרצה.** פותחים את המוסד ולוחצים על **הוספת משתמש**. כותבים שם מלא וכתובת דוא"ל, בוחרים **מרצה** ושומרים.

**4. הוספת סטודנט.** אותו דבר, ובוחרים **סטודנט**. כדי להוסיף כמה אנשים ברצף לוחצים על **שמירה והוספת משתמש נוסף**. מרגע השמירה אפשר להיכנס לאתר. האתר לא שולח הודעה, לכן צריך לספר לאנשים.

**5. ייבוא קובץ CSV.** במוסד לוחצים על **ייבוא CSV**. בקובץ יש שלוש עמודות: `email`, `role`, `name`. בעמודה `role` כותבים `student` או `lecturer`. לוחצים על **בדיקת הקובץ**, רואים מי יתווסף ומה צריך תיקון, ורק אז מאשרים. הייבוא רק מוסיף, ולא משנה או מוחק אף אחד.

**6. השבתת משתמש.** לוחצים על **השבתה** ליד השם ומאשרים. המשתמש מנותק מיד ולא יכול להיכנס. הקורסים, הנוכחות והציונים נשמרים.

**7. הפעלה מחדש.** בלשונית **מושבתים** לוחצים על **הפעלה מחדש**.

**8. בדיקת הפעילות.** **יומן פעילות** מראה כל שינוי: מתי, מה ועל מי.

**9. מעבר בטוח לגישה מנוהלת.** במצב הזה רק מי ששייך למוסד פעיל יכול להיכנס, ולכן עושים את זה רק בסוף:
1. בעמוד הראשי בודקים אם כתוב **משתמשים ללא מוסד**. לוחצים על **לרשימה**, מסמנים את האנשים ולוחצים על **שיוך למוסד**.
2. כשאין יותר משתמשים כאלה, מוסיפים ב-Railway, תחת **Variables**, את המשתנה `ADMIN_MANAGED_ACCESS` עם הערך `1`.
3. בודקים שמרצה אחד וסטודנט אחד מצליחים להיכנס. אם משהו לא עובד, מוחקים את ההגדרה והכול חוזר לקדמותו.

</div>

## Settings

| Variable | Value | Meaning |
|---|---|---|
| `SUPER_ADMIN_EMAIL` | One email address | The only administrator. Empty or not a real address: the portal is closed, everything else works, and the log has a warning without the address |
| `SUPER_ADMIN_NAME` | Optional, for example a first name | Only for the greeting on the first page. `Hebrew name\|English name` greets in both languages |
| `ADMIN_MANAGED_ACCESS` | Empty or `1` | `1`: only accounts that belong to an active institution can sign in |

The administrator needs working email codes: `BREVO_API_KEY` (or another [mail service](running.md#environment-variables)) and `EMAIL_FROM`.

To look at the portal on your own computer, with invented people: `python manage.py demo --admin`. Sign in as `admin@example.com`; the code is on the page.

## Who can sign in

The first rule that fits decides.

| # | Who | Rule |
|---|---|---|
| 1 | The administrator | Always. Nobody can switch this address off, also not by mistake |
| 2 | The fictional test accounts | Only their own settings (`PUBLIC_TEST_LEARNERS`, `PUBLIC_TEST_INSTRUCTOR`, the invite codes). The portal never shows or counts them |
| 3 | An account that the portal added or changed | The account and its institution must be active. With `ADMIN_MANAGED_ACCESS=1` it must also have an institution |
| 4 | Everybody else | As before the portal: the [membership files](../institution/README.md), invitations and `OPEN_STUDENT_SIGNUP`. With `ADMIN_MANAGED_ACCESS=1`: nobody |

**The administrator is not a role.** The sign-in uses the ordinary email code, and gives a separate session that only the portal accepts. It lasts 8 hours. A lecturer or student session never opens the portal. If the administrator's address already was a lecturer or a student, that account stays as it is and opens with **My courses** in the menu of the portal.

## What the portal does

| Action | What happens | What never happens |
|---|---|---|
| Add a person | The person can sign in at once | No email is sent |
| Edit | The name can always change. The email and the role change only while the account has no courses or work, because the work is saved with the email | An account with work never loses it |
| Disable a person or an institution | Signed out at once, also from an open lecture | Nothing is deleted. People who were disabled one by one stay disabled when the institution comes back |
| Import CSV | A preview first, then all new people or nobody | Nobody who exists is changed, moved or disabled |
| Export CSV | The list as it is on the screen, with its search and filters | No codes and no session data. A cell that looks like a formula is made harmless |

**CSV.** Columns `email`, `role`, `name` in any order; other columns are ignored. `role` is `student` or `lecturer` (`סטודנט` and `מרצה` also work). At most 5,000 people and 900 KB. Files that Excel saves in Hebrew work too. The row of the administrator is refused with "Reserved for the administrator", and the other rows are not affected.

**Institutions do not mix.** People of two institutions cannot be in one course, whichever way they try to join. An account that has no institution yet keeps its courses and can still join. An institution cannot change while it would leave such a mix behind.

## Turning it on safely (Railway)

0. **Keep a copy** of the volume if your Railway plan offers **Backups** in the settings of the volume, as before every larger update.
1. **Deploy** with `SUPER_ADMIN_EMAIL` set and **without** `ADMIN_MANAGED_ACCESS`. For everybody else nothing changes.
2. **Sign in** as the administrator with the code from the email.
3. **Look at the existing accounts:** Users → Not assigned.
4. **Add the institutions,** assign the existing people, and add the new ones.
5. **Set `ADMIN_MANAGED_ACCESS=1`** when "Users without an institution" is gone from the first page.
6. **Check** that one real lecturer and one real student can sign in.

| Variable | Before step 5 | After step 5 |
|---|---|---|
| `SUPER_ADMIN_EMAIL`, `BREVO_API_KEY`, `EMAIL_FROM` | Keep | Keep |
| `OPEN_STUDENT_SIGNUP` | Your choice | No effect: only the administrator adds people. Remove it, so nobody is confused |
| `PUBLIC_TEST_LEARNERS`, `PUBLIC_TEST_INSTRUCTOR` | Keep | They still work. Keep them for the presentation. Without them the one-click visitors' accounts close, and real accounts do not change |
| `MEMBERS_SYNC_KEY` | Keep while you use the files | Not needed. Remove it: whoever has the key can change accounts. People from the files must be assigned in the portal |

## The database

The start of the server adds four new tables: `institutions`, `managed_accounts`, `admin_sessions` and `admin_actions`. No existing table or row changes, and there is no migration to run. An existing person has no institution until you assign one.

**Going back**
- *Only the strict mode:* remove `ADMIN_MANAGED_ACCESS`.
- *Only the portal:* remove `SUPER_ADMIN_EMAIL`. Institutions and disabled people stay as they were.
- *The whole version:* deploy the earlier commit. It ignores the four tables. **An earlier version does not know who was disabled in the portal, so these people can sign in again there,** except with the membership files.

## Check by hand after a deployment

Automated tests use invented people and a simulated mail service, so these steps still need a person:

- [ ] The administrator's code arrives and opens the portal
- [ ] A new student signs in with a real code
- [ ] After **Disable** the student is signed out, and gets no code
- [ ] After a restart of the service everything is still there
- [ ] The portal on a real phone

## Known limits

- **There is one administrator.** Whoever controls that mailbox controls the portal, so protect it with two-step verification.
- **A stranger who knows the administrator's address can ask for codes in its name.** After 30 codes in a day the site sends no more to it until the next day, and the daily limit of the whole site can also be used up. A session that is open keeps working. A restart of the service clears the first counter. Wrong guesses from another place do not cancel the administrator's code.
- An institution or a person cannot be deleted, only disabled.
- The portal does not show grades, submissions or lectures, and the administrator cannot act as somebody else.
- The activity log does not show who made the change, because there is one administrator (the database keeps the address). It has no search and is not deleted automatically.

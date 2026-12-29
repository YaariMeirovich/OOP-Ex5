# Admin portal guide

One administrator manages the institutions, lecturers and students of a site in the browser.

**[למדריך הקצר בעברית](#מדריך-קצר-בעברית)** · [Settings and rules in English](#settings)

[![The admin portal](../screenshots/admin.png)](../screenshots/admin.png)

<div dir="rtl">

## מדריך קצר בעברית

**1. כניסה כמנהל.** בדף הכניסה הרגיל כותבים את כתובת הדוא"ל של המנהל ומקלידים את הקוד שהגיע. לוח הניהול נפתח מיד.

**2. הוספת מוסד.** בעמוד **ראשי** לוחצים על **הוספת מוסד**, כותבים את השם ולוחצים על **שמירה**.

**3. הוספת מרצה או סטודנט.** פותחים את המוסד ולוחצים על **הוספת משתמש**. כותבים שם מלא וכתובת דוא"ל, בוחרים **מרצה** או **סטודנט** ולוחצים על **שמירה**. כדי להמשיך לאדם הבא לוחצים על **שמירה והוספת משתמש נוסף**. האתר לא שולח הודעה, ולכן צריך לעדכן את האנשים שאפשר להיכנס.

**4. ייבוא קובץ CSV.** בעמוד המוסד לוחצים על **ייבוא CSV** ובוחרים קובץ עם העמודות `email`, `role`, `name`. בעמודה `role` כותבים `student` או `lecturer`. לוחצים על **בדיקת הקובץ**, רואים מי יתווסף ומה צריך תיקון, ומאשרים. הייבוא רק מוסיף אנשים. הוא לא משנה ולא מוחק אף אחד.

**5. השבתת משתמש.** לוחצים על **השבתה** ליד השם ומאשרים. המשתמש מנותק מיד ולא יכול להיכנס, וכל הנתונים שלו נשמרים. כדי להחזיר אותו לוחצים על **הפעלה מחדש** בלשונית **מושבתים**.

**6. בדיקת הפעילות.** העמוד **יומן פעילות** מראה כל שינוי: מתי נעשה, מה השתנה ואצל מי.

**7. מעבר לגישה מנוהלת.** במצב הזה רק מי ששייך למוסד פעיל יכול להיכנס, ולכן מפעילים אותו בסוף:
1. אם בעמוד **ראשי** כתוב **משתמשים ללא מוסד**, לוחצים על **לרשימה**, מסמנים את האנשים ולוחצים על **שיוך למוסד**.
2. כשאין יותר משתמשים כאלה, מוסיפים בשרת את המשתנה `ADMIN_MANAGED_ACCESS` עם הערך `1`.
3. בודקים שמרצה אחד וסטודנט אחד מצליחים להיכנס. אם לא, מוחקים את המשתנה, והכניסה חוזרת לעבוד כמו קודם.

</div>

## Settings

| Variable | Meaning |
|---|---|
| `SUPER_ADMIN_EMAIL` | The address of the only administrator. Empty = the portal is closed |
| `SUPER_ADMIN_NAME` | Optional name for the greeting. `Hebrew name\|English name` gives one for each language |
| `ADMIN_MANAGED_ACCESS` | `1` = only people of an active institution can sign in |

The administrator also needs a working [mail service](running.md#environment-variables). To see the portal with invented people, run `python manage.py demo --admin` and sign in as `admin@example.com`.

## Who can sign in

The first rule that fits decides.

| # | Who | Rule |
|---|---|---|
| 1 | The administrator | Always |
| 2 | The test accounts | Only their own settings. The portal does not show them |
| 3 | An account that the portal added or changed | The account and its institution must be active. With `ADMIN_MANAGED_ACCESS=1` it must have an institution |
| 4 | Everybody else | The [membership files](../../institution/README.md), invitations and `OPEN_STUDENT_SIGNUP`. With `ADMIN_MANAGED_ACCESS=1`: nobody |

The administrator has a separate session of 8 hours. A lecturer or student session never opens the portal. If the administrator also has an ordinary account, **My courses** opens it.

## What the portal does

| Action | Rule |
|---|---|
| Add a person | The person can sign in at once. No email is sent |
| Edit a person | The email and the role can change only while the account has no courses or work |
| Disable a person or an institution | The people are signed out at once, and nothing is deleted |
| Import CSV | A preview comes first. Existing accounts do not change. At most 5,000 people and 900 KB |
| Export CSV | The list with the search and filters of the screen |

People of two institutions cannot be in the same course.

## Turning it on safely (Railway)

1. Make a **backup** of the volume, if your plan offers it.
2. Set `SUPER_ADMIN_EMAIL`, without `ADMIN_MANAGED_ACCESS`, and deploy.
3. Sign in, add the institutions, and assign everybody in **Users**, tab **Not assigned**.
4. When "Users without an institution" is gone from the first page, set `ADMIN_MANAGED_ACCESS=1`.
5. Check that one real lecturer and one real student can sign in.
6. Remove `OPEN_STUDENT_SIGNUP` and `MEMBERS_SYNC_KEY`, which are not needed any more.

To go back, remove `ADMIN_MANAGED_ACCESS`. Without `SUPER_ADMIN_EMAIL` the portal closes, and disabled people stay disabled. **If you deploy a version from before the portal, people who were disabled in the portal can sign in again.**

## Check by hand after a deployment

The automated tests use invented people and a simulated mail service, so a person still has to check:

- [ ] The administrator's code arrives and opens the portal
- [ ] A new student signs in with a real code
- [ ] After **Disable**, the student is signed out and gets no code
- [ ] After a restart of the service everything is still there
- [ ] The portal works on a real phone

## Known limits

- **There is one administrator.** Whoever controls that mailbox controls the portal, so protect it with two-step verification.
- A stranger who knows the administrator's address can use up its 30 codes a day, and delay the next sign-in. An open session keeps working.
- An institution or a person can only be disabled, not deleted.
- The portal does not show grades, submissions or lectures.
- The activity log has no search.

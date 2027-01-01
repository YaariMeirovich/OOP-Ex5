"""The Hebrew wording of the Excel and CSV files. The rows are built in English and translated once, just before the download."""
import re

HEBREW = {
    "Attendance Report": "דוח נוכחות", "Lecture": "הרצאה", "Course attendance": "נוכחות בקורס", "Lectures": "הרצאות",
    "How to read it": "איך לקרוא את הקובץ",
    "Student Name": "שם הסטודנט", "Institutional Email": "אימייל מוסדי", "Status": "מצב", "Where": "מקום",
    "Added by the lecturer": "נוספו על ידי המרצה", "Room": "בכיתה", "Present": "נכח", "Absent": "נעדר",
    "Present, home": "נכח, מהבית", "Present, late": "נכח, באיחור", "Home, declared": "מהבית, לפי הצהרה",
    "Not decided": "טרם הוחלט", "No check-in (class list not saved)": "אין רישום (רשימת הכיתה לא נשמרה)",
    "Not on record": "אין מידע", "Not enrolled": "לא היה בקורס",
    "Asked after approval": "הבקשה נשלחה אחרי האישור",
    "Detail": "פרט", "Value": "ערך", "Course": "קורס", "Headcount": "ספירה בכיתה", "Not counted": "לא נערכה ספירה",
    "Check-ins": "רישומי נוכחות", "Students in the course": "סטודנטים בקורס", "Class list": "רשימת הכיתה",
    "Not saved": "לא נשמר", "Saved when attendance was approved": "נשמרה עם אישור הנוכחות או בסיום ההרצאה",
    "Not saved: approved in an older version. The list shows the students of today, so a person without a check-in may have "
    "joined later":
        "לא נשמרה: ההרצאה אושרה בגרסה ישנה. מוצגים הסטודנטים של היום, ולכן מי שאין לו רישום אולי הצטרף מאוחר יותר",
    "Approved with a difference": "אושרה עם הפרש", "Yes": "כן", "No": "לא",
    "Without a phone, added by the lecturer": "בלי טלפון, נוספו על ידי המרצה",
    "Arrived late, added by the lecturer": "הגיעו באיחור, נוספו על ידי המרצה",
    "From home, declared": "מהבית, לפי הצהרה", "From home, not decided": "מהבית, טרם הוחלט",
    "Without a phone": "בלי טלפון", "Arrived late": "הגעה באיחור",
    "Compared with the headcount": "מה הושווה לספירה",
    "Check-ins and students without a phone, as they were at the approval. Late students may explain a higher count":
        "רישומי הנוכחות והסטודנטים בלי טלפון, כפי שהיו באישור. מאחרים יכולים להסביר ספירה גבוהה יותר",
    "In the course today": "בקורס היום", "Out of": "מתוך", "Word": "מונח", "Meaning": "משמעות",
    "Checked in, or was added by the lecturer without a working phone, and the lecturer approved the list":
        "נרשם בעצמו, או נוסף על ידי המרצה כי לא היה לו טלפון תקין, והמרצה אישר את הרשימה",
    "Arrived after the check-in and was added by the lecturer. Counted as present":
        "הגיע אחרי הרישום ונוסף על ידי המרצה. נספר כנוכח",
    "Said they followed from home, and the lecturer accepted. Not verified. Counted as present":
        "הצהיר שהשתתף מהבית, והמרצה אישר. ההצהרה לא נבדקה. נספר כנוכח",
    "Said they followed from home, and the lecturer has not answered. Not counted":
        "הצהיר שהשתתף מהבית, והמרצה עוד לא החליט. לא נספר",
    "Was in the course when the list was approved, and did not check in": "היה בקורס כשהרשימה אושרה, ולא נרשם",
    "Was not in the course when the list was approved. Not counted": "לא היה בקורס כשהרשימה אושרה. לא נספר",
    "The lecture was approved in an older version, which did not save who was in the course. Not counted":
        "ההרצאה אושרה בגרסה ישנה, שלא שמרה מי היה בקורס. לא נספר",
    "Same, for a student who is not in the course today. Not counted": "אותו דבר, לסטודנט שלא נמצא בקורס היום. לא נספר",
    "Present + Absent of this student": "מספר ההרצאות שבהן הסטודנט נכח או נעדר",
    "Lectures in this file": "ההרצאות שבקובץ",
    "Grades": "ציונים", "Assignment": "מטלה", "Submitted at": "מועד ההגשה", "Late": "באיחור", "Grade": "ציון",
    "Due date": "תאריך הגשה", "Not submitted": "לא הוגש", "Waiting for a grade": "מחכה לציון",
    "Grade approved": "הציון אושר", "Revision requested": "התבקש תיקון",
    "Only lectures with an approved attendance list": "רק הרצאות שרשימת הנוכחות שלהן אושרה",
}
REASONS = {"Arrived late": "הגעה באיחור", "No working phone": "אין טלפון תקין"}


def zone(name: str) -> str:
    return "שעון ישראל" if name == "Israel time" else name


PATTERNS = [
    (r"Check-in time \((.+)\)", lambda m: f"שעת הרישום ({zone(m[1])})"),
    (r"Due date \((.+)\)", lambda m: f"מועד הגשה ({zone(m[1])})"),
    (r"Date \((.+)\)", lambda m: f"תאריך ({zone(m[1])})"),
    (r"Approved at \((.+)\)", lambda m: f"מועד האישור ({zone(m[1])})"),
    (r"(\S+ )?Lecture #(\d+)", lambda m: f"{m[1] or ''}הרצאה {m[2]}"),
    (r"Asked from home at (.+), then checked in", lambda m: f"ביקש להירשם מהבית ב-{m[1]}, ואחר כך נרשם בכיתה"),
    (r"(Arrived late|No working phone), removed after approval", lambda m: f"{REASONS[m[1]]}, הוסר אחרי האישור"),
    (r"(Arrived late|No working phone), ([\d :-]+)(, after approval)?",
     lambda m: f"{REASONS[m[1]]}, {m[2]}{', אחרי האישור' if m[3] else ''}"),
]


class UserText(str):
    """A name or a title that a person wrote. It is never translated, even when it is also a word of the report."""


def hebrew(cell):
    if not isinstance(cell, str) or isinstance(cell, UserText):
        return cell
    if cell in HEBREW:
        return HEBREW[cell]
    for pattern, text in PATTERNS:
        if match := re.fullmatch(pattern, cell):
            return text(match)
    return cell


def in_language(rows: list[list], language: str) -> list[list]:
    return [[hebrew(cell) for cell in row] for row in rows] if language == "he" else rows

"""Every text of the invented example, in English and in Hebrew. One story: the code that builds it is the same.

classroom/example.py and homework/example.py read it. The people and the course name are in examples/demo*.csv."""
from types import SimpleNamespace

from backend.core import config

HARD_SLIDE = 3

STACK = """class Stack:
    def __init__(self):
        self.items = []

    def push(self, item):
        self.items.append(item)

    def pop(self):
        return self.items.pop()
"""
BETTER_STACK = STACK.replace("""        return self.items.pop()
""", """        if not self.items:
            raise IndexError("{empty}")
        return self.items.pop()

    def peek(self):
        return self.items[-1] if self.items else None
""")
LINKED_STACK = """class LinkedStack:
    def __init__(self):
        self.head = None

    def push(self, value):
        self.head = (value, self.head)

    def pop(self):
        if self.head is None:
            raise IndexError("{empty}")
        value, self.head = self.head
        return value
"""

EN = SimpleNamespace(
    slides=config.EXAMPLES / "demo.pdf",
    titles=("Live updates", "Recovery after a break"),
    hard_topic=f"Slide {HARD_SLIDE}: What if I go offline?",
    open_question="Does the phone get every missed slide?",
    answered="Does a question I write offline get lost?",
    answer="No. The text stays on your screen, and you can send it again when you are back.",
    prep_goal="Read the last slide again",
    first_poll="Who decides which slide the class sees?",
    first_options=["Each phone", "The lecturer's screen"],
    first_explanation="Every phone follows the lecturer's slide.",
    second_poll="A phone missed two slides. What does it show when it is back?",
    second_options=["The two missed slides, one by one", "The slide on the board now"],
    talk="What a phone does when it reconnects",
    pause="Break",
    pairs="In pairs: turn off the Wi-Fi of one phone for ten seconds. What does it show when it is back?",
    next_question="The phone was offline for three slides. What does it show first?",
    next_options=["The first slide it missed", "The slide on the board now", "Nothing until it is opened again"],
    homework_title="Example homework (invented): a stack",
    homework_text="Write a stack with push, pop and peek. An empty stack must not crash.\nInvented for the demo, with invented answers.",
    homework_files=(STACK, BETTER_STACK.format(empty="The stack is empty"), LINKED_STACK.format(empty="Nothing to pop")),
    feedback_first="push works. Look again at an empty stack.",
    feedback_better="Both points are fixed.",
    feedback_linked="A good idea to use a linked list.",
    checklist=("Handle an empty stack", "Add peek"))

# A topic about a slide is stored as "Slide 3: ..." in both languages, like the app does. The page shows "שקופית 3:".
HE = SimpleNamespace(
    slides=config.EXAMPLES / "demo-he.pdf",
    titles=("עדכונים בזמן אמת", "חזרה אחרי ניתוק"),
    hard_topic=f"Slide {HARD_SLIDE}: מה קורה כשאין אינטרנט?",
    open_question="האם הטלפון מקבל כל שקופית שפספסתי?",
    answered="אם כתבתי שאלה בלי אינטרנט, היא הולכת לאיבוד?",
    answer="לא. הטקסט נשאר על המסך, ואפשר לשלוח אותו שוב כשהחיבור חוזר.",
    prep_goal="לקרוא שוב את השקופית האחרונה",
    first_poll="מי קובע איזו שקופית הכיתה רואה?",
    first_options=["כל טלפון בנפרד", "המסך של המרצה"],
    first_explanation="כל הטלפונים עוקבים אחרי השקופית של המרצה.",
    second_poll="טלפון פספס שתי שקופיות. מה הוא מציג כשהחיבור חוזר?",
    second_options=["את שתי השקופיות שפספס, אחת אחרי השנייה", "את השקופית שמוצגת עכשיו על הלוח"],
    talk="מה הטלפון עושה כשהוא מתחבר מחדש",
    pause="הפסקה",
    pairs="בזוגות: כבו את ה-Wi-Fi בטלפון אחד לעשר שניות. מה הוא מציג כשהחיבור חוזר?",
    next_question="הטלפון היה מנותק במשך שלוש שקופיות. מה הוא מציג קודם?",
    next_options=["את השקופית הראשונה שפספס", "את השקופית שמוצגת עכשיו על הלוח", "כלום, עד שפותחים אותו מחדש"],
    homework_title="מטלה לדוגמה (מומצאת): מחסנית",
    homework_text="כתבו מחסנית עם הפעולות push ו-pop, וגם peek. מחסנית ריקה לא צריכה לגרום לקריסה.\nהמטלה והתשובות הומצאו לצורך ההדגמה.",
    homework_files=(STACK, BETTER_STACK.format(empty="המחסנית ריקה"), LINKED_STACK.format(empty="אין מה לשלוף")),
    feedback_first="הפעולה push עובדת. בדקו שוב מה קורה במחסנית ריקה.",
    feedback_better="שתי הנקודות תוקנו.",
    feedback_linked="רעיון טוב להשתמש ברשימה מקושרת.",
    checklist=("לטפל במחסנית ריקה", "להוסיף peek"))

TEXTS = {"en": EN, "he": HE}

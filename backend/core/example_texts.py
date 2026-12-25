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
    titles=("Stacks", "Working with a stack"),
    hard_topic=f"Slide {HARD_SLIDE}: What if the stack is empty?",
    open_question="When is a stack better than a list?",
    answered="Does peek take the item out of the stack?",
    answer="No. peek only looks at the top item. pop takes it out.",
    prep_goal="Read the last slide again",
    first_poll="push A, push B, pop. What is on top now?",
    first_options=["B", "A"],
    first_explanation="pop took B out, because it was the last one in. A is on top again.",
    second_poll="The stack is empty. What should pop do?",
    second_options=["Return 0 and go on", "Report an error"],
    talk="An empty stack in real code",
    pause="Break",
    pairs="In pairs: draw the stack after push 1, push 2, pop, push 3. What is on top?",
    next_question="push 5, push 7, pop, push 2, pop. What is on top now?",
    next_options=["2", "5", "Nothing, the stack is empty"],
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
    titles=("מחסנית", "עובדים עם מחסנית"),
    hard_topic=f"Slide {HARD_SLIDE}: מה קורה כשהמחסנית ריקה?",
    open_question="מתי מחסנית עדיפה על רשימה?",
    answered="הפעולה peek מוציאה את הפריט מהמחסנית?",
    answer="לא. הפעולה peek רק מסתכלת על הפריט העליון. הפעולה pop מוציאה אותו.",
    prep_goal="לקרוא שוב את השקופית האחרונה",
    first_poll="הכנסנו את A, אחר כך את B, וקראנו ל-pop. מה נמצא למעלה עכשיו?",
    first_options=["B", "A"],
    first_explanation="הפעולה pop הוציאה את B, כי הוא נכנס אחרון. עכשיו A שוב למעלה.",
    second_poll="המחסנית ריקה. מה הפעולה pop צריכה לעשות?",
    second_options=["להחזיר 0 ולהמשיך", "לדווח על שגיאה"],
    talk="מחסנית ריקה בקוד אמיתי",
    pause="הפסקה",
    pairs="בזוגות: ציירו את המחסנית אחרי push 1, push 2, pop, push 3. מה נמצא למעלה?",
    next_question="push 5, push 7, pop, push 2, pop. מה נמצא למעלה עכשיו?",
    next_options=["2", "5", "כלום, המחסנית ריקה"],
    homework_title="מטלה לדוגמה (מומצאת): מחסנית",
    homework_text="כתבו מחסנית עם הפעולות push ו-pop, וגם peek. אסור שמחסנית ריקה תגרום לקריסה.\nהמטלה והתשובות הומצאו לצורך ההדגמה.",
    homework_files=(STACK, BETTER_STACK.format(empty="המחסנית ריקה"), LINKED_STACK.format(empty="אין מה לשלוף")),
    feedback_first="הפעולה push עובדת. בדקו שוב מה קורה במחסנית ריקה.",
    feedback_better="שתי הנקודות תוקנו.",
    feedback_linked="רעיון טוב להשתמש ברשימה מקושרת.",
    checklist=("לטפל במחסנית ריקה", "להוסיף peek"))

TEXTS = {"en": EN, "he": HE}

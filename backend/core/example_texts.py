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
    open_question="When is a stack better than a list?",
    answered="Does peek take the item out of the stack?",
    answer="No. peek only looks at the top item. pop takes it out.",
    first_poll="push A, push B, pop. What is on top now?",
    first_options=["B", "A"],
    second_poll="The stack is empty. What should pop do?",
    second_options=["Return 0 and go on", "Report an error"],
    hard_notes=("What does pop return when nothing is left?", "I did not understand why this is an error"),
    other_note="Is it last in, first out, or the other way around?",
    summary=("A stack in one lecture\n\n- A stack works like a pile of plates: the last item in is the first one out.\n- push puts an item on top.\n"
             "- pop takes the top item out.\n- An empty stack has nothing to take out, so pop reports an error."),
    practice=(
        ("choice", 2, "An empty stack gets push 5, push 7, pop, push 2, pop. What is on top now?", ["2", "5", "7", "Nothing, the stack is empty"], 1,
         "7 was taken out first, then 2. Only 5 is left, so it is on top."),
        ("code", 3, "Write a function safe_pop(stack) for a stack that is a Python list. It returns the top item, or None when the stack is empty.",
         None, None, "def safe_pop(stack):\n    if not stack:\n        return None\n    return stack.pop()"),
        ("text", 1, "Explain in two sentences when a stack is a good choice. Give one example.", None, None,
         "A stack fits when the last thing that came in must be handled first. For example, Undo in a text editor cancels the newest action first."),
        ("math", 2, "Every push or pop takes 3 steps. How many steps do n pushes and then n pops take together? Show your way.", None, None,
         "There are n pushes and n pops, so 2n actions. Each takes 3 steps: 2n × 3 = 6n steps.")),
    page=(
        ("About the course", (("How data is kept in memory, and how to choose the right structure for a problem. An invented example course.", ""),)),
        ("Weekly plan", (("Week 1", "Stacks"), ("Week 2", "Working with a stack"), ("Week 3", "Queues"), ("Week 4", "Linked lists"), ("Week 5", "Trees"))),
        ("How the grade is made", (("Assignments", "40%"), ("Final exam", "60%"))),
        ("What you need to know", (("Basic Python: functions, lists and loops", ""), ("No earlier course in data structures is needed", "")))),
    homework_title="Example homework (invented): a stack",
    homework_text="Write a stack with push, pop and peek. An empty stack must not crash.\nInvented for the demo, with invented answers.",
    homework_files=(STACK, BETTER_STACK.format(empty="The stack is empty"), LINKED_STACK.format(empty="Nothing to pop")),
    feedback_first="push works. Look again at an empty stack.",
    feedback_better="Both points are fixed.",
    feedback_linked="A good idea to use a linked list.",
    checklist=("Handle an empty stack", "Add peek"))

HE = SimpleNamespace(
    slides=config.EXAMPLES / "demo-he.pdf",
    titles=("מחסנית", "עובדים עם מחסנית"),
    open_question="מתי מחסנית עדיפה על רשימה?",
    answered="הפעולה peek מוציאה את הפריט מהמחסנית?",
    answer="לא. הפעולה peek רק מסתכלת על הפריט העליון. הפעולה pop מוציאה אותו.",
    first_poll="הכנסנו את A, אחר כך את B, וקראנו ל-pop. מה נמצא למעלה עכשיו?",
    first_options=["B", "A"],
    second_poll="המחסנית ריקה. מה הפעולה pop צריכה לעשות?",
    second_options=["להחזיר 0 ולהמשיך", "לדווח על שגיאה"],
    hard_notes=("מה הפעולה pop מחזירה כשלא נשאר כלום?", "לא הבנתי למה זו שגיאה"),
    other_note="האחרון שנכנס יוצא ראשון, או להפך?",
    summary=("מחסנית בהרצאה אחת\n\n- מחסנית עובדת כמו ערימת צלחות: מה שנכנס אחרון יוצא ראשון.\n- הפעולה push מניחה פריט למעלה.\n"
             "- הפעולה pop מוציאה את הפריט העליון.\n- במחסנית ריקה אין מה להוציא, ולכן pop מדווחת על שגיאה."),
    practice=(
        ("choice", 2, "על מחסנית ריקה מבצעים push 5, push 7, pop, push 2, pop. מה נמצא למעלה עכשיו?", ["2", "5", "7", "כלום, המחסנית ריקה"], 1,
         "קודם יצא 7 ואחר כך 2. נשאר רק 5, ולכן הוא למעלה."),
        ("code", 3, "כתבו פונקציה safe_pop(stack) למחסנית שהיא רשימה בפייתון. הפונקציה מחזירה את הפריט העליון, או None כשהמחסנית ריקה.",
         None, None, "def safe_pop(stack):\n    if not stack:\n        return None\n    return stack.pop()"),
        ("text", 1, "הסבירו בשני משפטים מתי כדאי לבחור במחסנית, ותנו דוגמה אחת.", None, None,
         "מחסנית מתאימה כשצריך לטפל קודם במה שנכנס אחרון. לדוגמה, הפעולה ביטול בעורך טקסט מבטלת קודם את הפעולה האחרונה."),
        ("math", 2, "כל פעולת push או pop לוקחת 3 צעדים. כמה צעדים לוקחות יחד n פעולות push ואחריהן n פעולות pop? הראו את הדרך.", None, None,
         "יש n פעולות push ו-n פעולות pop, כלומר 2n פעולות. כל אחת לוקחת 3 צעדים: 2n × 3 = 6n צעדים.")),
    page=(
        ("על הקורס", (("איך שומרים נתונים בזיכרון, ואיך בוחרים את המבנה המתאים לכל בעיה. זהו קורס מומצא לדוגמה.", ""),)),
        ("תוכנית שבועית", (("שבוע 1", "מחסנית"), ("שבוע 2", "עובדים עם מחסנית"), ("שבוע 3", "תור"), ("שבוע 4", "רשימה מקושרת"), ("שבוע 5", "עצים"))),
        ("הרכב הציון", (("מטלות", "40%"), ("מבחן מסכם", "60%"))),
        ("מה צריך לדעת", (("פייתון בסיסי: פונקציות, רשימות ולולאות", ""), ("לא צריך קורס קודם במבני נתונים", "")))),
    homework_title="מטלה לדוגמה (מומצאת): מחסנית",
    homework_text="כתבו מחסנית עם הפעולות push, pop ו-peek. אסור שמחסנית ריקה תגרום לקריסה.\nהמטלה והתשובות הומצאו לצורך ההדגמה.",
    homework_files=(STACK, BETTER_STACK.format(empty="המחסנית ריקה"), LINKED_STACK.format(empty="אין מה לשלוף")),
    feedback_first="הפעולה push עובדת. בדקו שוב מה קורה במחסנית ריקה.",
    feedback_better="שתי הנקודות תוקנו.",
    feedback_linked="רעיון טוב להשתמש ברשימה מקושרת.",
    checklist=("לטפל במחסנית ריקה", "להוסיף peek"))

TEXTS = {"en": EN, "he": HE}

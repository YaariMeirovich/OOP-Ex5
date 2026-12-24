/* Hebrew for study.js and study.py. */
Object.assign((window.SC_HE = window.SC_HE || {}), {
  // ---- the note under the slide
  'My note': 'ההערה שלי', 'My note on the whole lecture': 'ההערה שלי על כל ההרצאה', 'Add a note': 'הוספת הערה',
  'Write what you want to remember': 'כתבו מה שתרצו לזכור', 'Only you can see this.': 'רק אתם רואים את זה.',
  'Note on the whole lecture': 'הערה על כל ההרצאה', 'Bookmark this slide': 'סימון השקופית', 'Bookmark this lecture': 'סימון ההרצאה',
  'Saved': 'נשמר',
  'Not saved yet. Kept on this device, trying again.': 'עוד לא נשמר. הטקסט שמור במכשיר הזה ומנסים שוב.',
  'Not saved yet. Keep this page open, trying again.': 'עוד לא נשמר. השאירו את הדף פתוח, מנסים שוב.',
  'Not saved. A note can have up to 4,000 characters.': 'לא נשמר. הערה יכולה להכיל עד 4,000 תווים.',
  'Could not load your notes. Trying again.': 'לא הצלחנו לטעון את ההערות. מנסים שוב.',
  'This note was also changed on another screen': 'ההערה הזאת השתנתה גם במסך אחר',
  'This note was changed on another screen': 'ההערה הזאת השתנתה במסך אחר',
  'Keep both texts': 'שמירת שני הטקסטים', 'Keep only my text above': 'שמירת הטקסט שלי למעלה בלבד',
  'Some of your notes are not saved yet. Sign out and lose them?': 'חלק מההערות שלכם עוד לא נשמרו. להתנתק ולאבד אותן?',
  'You came here from a practice question.': 'הגעתם לכאן משאלת תרגול.', 'Back to the question': 'חזרה לשאלה',
  // ---- my notes on the course page
  'My notes': 'ההערות שלי', 'No notes yet': 'אין עדיין הערות', '1 note': 'הערה אחת',
  'Search my notes': 'חיפוש בהערות שלי', 'Bookmarks only': 'רק מסומנות', 'Bookmarked': 'מסומנת',
  'Download as Markdown': 'הורדה כקובץ Markdown', 'No note matches.': 'אין הערה מתאימה.', 'Open the lecture': 'פתיחת ההרצאה',
  'Open a lecture and write under a slide. Your notes from every lecture are collected here.':
    'פתחו הרצאה וכתבו מתחת לשקופית. ההערות מכל ההרצאות נאספות כאן.',
  // ---- practice
  'Practice questions': 'שאלות תרגול', 'All solved': 'הכול נפתר', 'Answers': 'תשובות',
  'Check my answer': 'בדיקת התשובה', 'Try again': 'ניסיון נוסף', 'Correct': 'נכון', 'Not this one': 'לא זו', 'Not yet': 'עדיין לא',
  'Look at the slide it comes from, then try again.': 'הסתכלו בשקופית שממנה השאלה לקוחה ונסו שוב.',
  'Look at the lecture it comes from, then try again.': 'חזרו להרצאה שממנה השאלה לקוחה ונסו שוב.',
  'Show the explanation': 'הצגת ההסבר', 'Why': 'למה', 'Next question': 'לשאלה הבאה', 'Done': 'סיום',
  'You solved every question. You can read the explanations again below.': 'פתרתם את כל השאלות. אפשר לקרוא שוב את ההסברים למטה.',
  'There are no practice questions now.': 'אין כרגע שאלות תרגול.',
  'Students see these after class. You see class totals only, without names.':
    'הסטודנטים רואים את השאלות אחרי השיעור. אתם רואים רק סיכום כיתתי, בלי שמות.',
  'Fewer than 3 students have tried it': 'פחות מ-3 סטודנטים ניסו', 'Remove from practice': 'הסרה מהתרגול',
  // ---- server messages
  'Only a concept question can be used for practice': 'רק שאלת הבנה מתאימה לתרגול', 'Close the voting first': 'סגרו קודם את ההצבעה',
  'Choose the correct answer first': 'בחרו קודם את התשובה הנכונה', 'The class is still voting on this question': 'הכיתה עדיין מצביעה על השאלה הזאת',
  'This question is not in practice': 'השאלה הזאת לא נמצאת בתרגול', 'Try to answer first': 'נסו קודם לענות'
});

(window.SC_HE_PATTERNS = window.SC_HE_PATTERNS || []).push(
  [/^My note on slide (\d+)$/, 'ההערה שלי על שקופית $1'],
  [/^Note on slide (\d+)$/, 'הערה על שקופית $1'],
  [/^Open slide (\d+)$/, 'פתיחת שקופית $1'],
  [/^Look at slide (\d+)$/, 'לשקופית $1'],
  [/^Solved \((\d+)\)$/, 'נפתרו ($1)'],
  [/^Not saved: (.+)$/s, 'לא נשמר: $1']
);

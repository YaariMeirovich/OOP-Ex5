/* SmartClass · Hebrew interface (עב / EN)
   The app is written in English. In Hebrew mode this layer translates what is on screen:
   static text, text added later by the app (MutationObserver), placeholders/titles, and
   confirm()/prompt()/alert() messages. User content (course names, questions, AI reviews)
   is left as written. Layout mirrors through dir="rtl" + logical CSS properties. */
(function () {
  const HE = {
    // Used on more than one page
    'Try again': 'ניסיון נוסף',
    'This lecture has ended': 'ההרצאה הסתיימה',
    'You are checked in': 'הנוכחות שלכם נרשמה',
    'Remove from practice': 'הסרה מהתרגול',
    'Only a concept question can be used for practice': 'רק שאלת הבנה מתאימה לתרגול',
    'Close the voting first': 'סגרו קודם את ההצבעה',
    'Choose the correct answer first': 'בחרו קודם את התשובה הנכונה',
    'Practice questions': 'שאלות תרגול',
    '1 note': 'הערה אחת',
    'Open the lecture': 'פתיחת ההרצאה',
    // ---- sign in
    'Welcome to SmartClass': 'ברוכים הבאים ל-SmartClass',
    'Institutional email': 'מייל מוסדי', 'Sign in': 'כניסה',
    'Verification code expires in': 'הקוד בתוקף עוד', '↻ Request a new code': '↻ שליחת קוד חדש', 'Verification code, 8 digits': 'קוד אימות, 8 ספרות', '8 digits': '8 ספרות',
    'Secure classroom access · Student and lecturer accounts': 'כניסה מאובטחת · חשבונות סטודנט ומרצה',
    'Students show what is hard': 'הסטודנטים מראים מה קשה', 'One press on "I\'m lost", a question on the slide, or a vote.': 'לחיצה על "לא הבנתי", שאלה על השקופית או הצבעה.',
    'The topic comes back': 'הנושא חוזר', 'The lecturer picks it for the next class, and students say who needs help.': 'המרצה בוחר אותו לשיעור הבא, והסטודנטים מסמנים מי צריך עזרה.',
    'The class checks it again': 'בודקים שוב', 'A short question shows if it is clear now. Attendance and homework are here too.': 'שאלה קצרה מראה אם עכשיו זה ברור. יש כאן גם נוכחות ומטלות.',
    'SmartClass · Ariel University demo · 2026': 'SmartClass · הדגמה, אוניברסיטת אריאל · 2026',
    'Requesting your verification code…': 'שולחים את קוד האימות…', 'Please enter your institutional email.': 'נא להזין מייל מוסדי.',
    'Code expired. Request a fresh code.': 'פג תוקף הקוד. בקשו קוד חדש.',
    'Verification code expired. Request a new one.': 'פג תוקף קוד האימות. בקשו קוד חדש.',
    'Unable to sign in right now. Please try again.': 'אי אפשר להתחבר כרגע. נסו שוב.', 'Unable to reach SmartClass. Please try again.': 'אין חיבור ל-SmartClass. נסו שוב.',
    // ---- navigation / header
    'Learning workspace': 'סביבת למידה', 'Navigate': 'ניווט', 'My courses': 'הקורסים שלי', 'Notifications': 'התראות', 'Refresh': 'רענון', '↻ Refresh': '↻ רענון',
    'Sign out': 'יציאה', 'Lecturer': 'מרצה', 'Student': 'סטודנט', 'lecturer': 'מרצה', 'student': 'סטודנט',
    'Mark all read': 'סימון הכול כנקרא', 'Delete all messages': 'מחיקת כל ההתראות', 'No notifications yet.': 'אין התראות עדיין.',
    'Notifications panel': 'חלונית התראות', 'Refresh this view': 'רענון המסך', 'SmartClass home': 'דף הבית של SmartClass', 'Main': 'ראשי',
    '✓ Updated now': '✓ עודכן', 'Could not update. Check your connection.': 'העדכון נכשל. בדקו את החיבור.',
    'Open live lecture': 'כניסה להרצאה המתקיימת', 'This lecture is still live. End it before you start a new one.': 'ההרצאה הזאת עדיין מתקיימת. סיימו אותה לפני שתתחילו חדשה.', 'All notification messages deleted': 'כל ההתראות נמחקו',
    'New assignment published': 'פורסמה מטלה חדשה', 'New lecture started': 'התחילה הרצאה חדשה', 'A live lecture is now available in your course': 'יש עכשיו הרצאה בקורס שלכם',
    'New class poll': 'סקר חדש בכיתה', 'New lecture summary available': 'סיכום הרצאה חדש', 'A recording summary is ready to read': 'סיכום ההקלטה מוכן לקריאה',
    'New assignment submission': 'הגשה חדשה', 'Assignment grade approved': 'הציון במטלה אושר', 'Added to a course': 'נוספתם לקורס',
    'AI review ready': 'סקירת ה-AI מוכנה', 'Assignment updated': 'המטלה עודכנה', 'Assignment removed': 'המטלה הוסרה', 'New poll discussion reply': 'תגובה חדשה בדיון על סקר',
    'Course name updated': 'שם הקורס עודכן',
    // ---- dashboard
    'Your workspace': 'סביבת העבודה שלכם', 'Welcome back,': 'ברוכים השבים,', 'Your courses': 'הקורסים שלכם',
    'Manage your courses, start classroom sessions, and organize assignments.': 'נהלו את הקורסים, פתחו הרצאות וארגנו מטלות.',
    'Pick up where you left off and keep your learning moving forward.': 'ממשיכים מאיפה שעצרתם.', 'Your courses and classroom activities, all in one place.': 'הקורסים והפעילות בכיתה, במקום אחד.',
    'Create course': 'יצירת קורס', 'New course name': 'שם הקורס החדש', 'Course title': 'שם הקורס', 'account': 'חשבון', 'Lecturer account': 'חשבון מרצה', 'Student account': 'חשבון סטודנט',
    'Join a course': 'הצטרפות לקורס',
    'Course code': 'קוד קורס', 'Cancel': 'ביטול', 'Open course': 'כניסה לקורס', 'Course options': 'אפשרויות קורס',
    'Rename': 'שינוי שם', 'Delete course': 'מחיקת קורס', 'Untitled course': 'קורס ללא שם',
    'Add a student': 'הוספת סטודנט', 'Add student': 'הוספה לקורס',
    'This course was deleted or your access was removed.': 'הקורס נמחק או שהגישה אליו הוסרה.',
    'No courses yet': 'אין קורסים עדיין', '✓ Copied': '✓ הועתק',
    // ---- course page
    'Course': 'קורס', 'Course workspace': 'סביבת הקורס', 'Lecturer view': 'תצוגת מרצה', 'Student view': 'תצוגת סטודנט',
    'Course code · tap to copy': 'קוד הקורס · הקשה להעתקה', 'Copy the course code to share with students': 'העתקת קוד הקורס לשיתוף עם הסטודנטים',
    'Start new lecture': 'התחלת הרצאה חדשה', 'Lectures': 'הרצאות', 'Students': 'סטודנטים', 'Assignments': 'מטלות', 'Course activity': 'פעילות הקורס',
    'Live now': 'מתקיימת עכשיו', 'Lecture history': 'היסטוריית הרצאות', 'Finished lectures keep their questions, polls, attendance and summary.': 'הרצאות שהסתיימו שומרות את השאלות, הסקרים, הנוכחות והסיכום.',
    'Loading lectures…': 'טוענים הרצאות…', 'Loading lecture history…': 'טוענים היסטוריה…',
    'No summary yet': 'אין סיכום עדיין', 'Summary available': 'יש סיכום', 'Finished': 'הסתיימה', 'Live': 'עכשיו', 'live': 'עכשיו', 'Open it for attendance, polls and questions': 'כניסה לנוכחות, סקרים ושאלות',
    'Add': 'הוספה', 'New': 'חדשה', 'Remove from course': 'הסרה מהקורס',
    'Loading assignments…': 'טוענים מטלות…', 'No assignments have been posted yet.': 'עדיין לא פורסמו מטלות.',
    'Unable to load assignments.': 'לא ניתן לטעון מטלות.', 'Not submitted': 'לא הוגש', 'Submitted': 'הוגש', 'Submissions': 'הגשות',
    // ---- create / edit assignment
    'Assignment studio': 'יצירת מטלה', 'Publish a new assignment': 'פרסום מטלה חדשה', 'Upload the assignment brief and describe what students must deliver.':
      'העלו את קובץ המטלה ותארו מה הסטודנטים צריכים להגיש.', 'AI reviews will use these requirements.': 'סקירות ה-AI יתבססו על הדרישות האלה.',
    'Assignment title *': 'שם המטלה *', 'Due date *': 'תאריך הגשה *', 'Instructions and learning goals *': 'הנחיות ומטרות *',
    'Include clear evaluation conditions. Either readable document content or text instructions are required.': 'כללו תנאי הערכה ברורים. נדרש קובץ קריא או הנחיות כתובות.',
    'Official assignment file': 'קובץ המטלה', 'Choose your assignment document': 'בחירת קובץ המטלה', 'PDF, Word, ZIP or source file · up to 50 MB': 'PDF, Word, ZIP או קובץ קוד · עד 50MB',
    'Evaluation rubric (optional)': 'מחוון הערכה (לא חובה)', 'The rubric guides Gemini.': 'המחוון מנחה את Gemini.', 'The lecturer always approves the final grade.': 'הציון הסופי תמיד באישור המרצה.',
    'Students will receive a notification immediately after publication.': 'הסטודנטים יקבלו התראה מיד אחרי הפרסום.', 'Publish assignment': 'פרסום מטלה',
    '✕ Close': '✕ סגירה', 'Close': 'סגירה', 'e.g. Data structures · Exercise 3': 'לדוגמה: מבני נתונים · תרגיל 3',
    'Explain what students should build, submit, and demonstrate. You can also attach the brief below.': 'הסבירו מה הסטודנטים צריכים לבנות ולהגיש. אפשר גם לצרף קובץ למטה.',
    'Enter a title, due date, and either instructions or an assignment document.': 'הזינו שם, תאריך הגשה והנחיות או קובץ מטלה.',
    'Saving requirements and notifying students…': 'שומרים ומודיעים לסטודנטים…',
    '✓ Assignment published. Students notified.': '✓ המטלה פורסמה. הסטודנטים קיבלו התראה.', 'Create assignment': 'יצירת מטלה',
    'Edit assignment': 'עריכת מטלה', '✎ Edit': '✎ עריכה', 'Edit': 'עריכה', 'Delete': 'מחיקה', 'TITLE': 'שם', 'DUE DATE': 'תאריך הגשה', 'INSTRUCTIONS': 'הנחיות',
    'EVALUATION RUBRIC (OPTIONAL)': 'מחוון הערכה (לא חובה)', 'ASSIGNMENT FILE': 'קובץ המטלה', 'Remove the current file': 'הסרת הקובץ הנוכחי', 'Save changes': 'שמירת שינויים',
    'Students are notified about the change. Existing submissions and grades are kept — re-run AI reviews if the requirements changed.': 'הסטודנטים יקבלו התראה על השינוי. הגשות וציונים קיימים נשמרים. אם הדרישות השתנו, הריצו שוב את סקירות ה-AI.',
    'No file attached. You can add one below.': 'אין קובץ מצורף. אפשר להוסיף למטה.', 'The file is larger than 50 MB.': 'הקובץ גדול מ-50MB.',
    '✓ Assignment updated. Students were notified.': '✓ המטלה עודכנה. הסטודנטים קיבלו התראה.',
    'Assignment details are still loading. Try again in a moment.': 'פרטי המטלה עדיין נטענים. נסו שוב בעוד רגע.',
    // ---- assignment page
    'Back to course': 'חזרה לקורס', 'Assignment': 'מטלה', 'ASSIGNMENT DETAILS': 'פרטי המטלה', 'Loading assignment requirements…': 'טוענים את דרישות המטלה…',
    'Loading official assignment requirements…': 'טוענים את דרישות המטלה…', '↓ Download official assignment brief': '↓ הורדת קובץ המטלה',
    'Instructions are included in the attached official brief.': 'ההנחיות נמצאות בקובץ המצורף.',
    'Submit assignment': 'הגשת מטלה', 'Submit a new version': 'הגשת גרסה חדשה', 'You have not submitted this assignment yet.': 'עדיין לא הגשתם את המטלה.',
    'Add your files. The AI reviews your work right after you submit.': 'הוסיפו את הקבצים. ה-AI יבדוק את העבודה מיד אחרי ההגשה.',
    'Click to add files, or drop them here': 'לחצו להוספת קבצים, או גררו אותם לכאן', 'PDF, Word, ZIP or code files · up to 10 files, 50 MB in total': 'PDF, Word, ZIP או קובצי קוד · עד 10 קבצים, 50MB בסך הכול',
    'Submitting again replaces your previous files, review and grade.': 'הגשה נוספת מחליפה את הקבצים, הסקירה והציון הקודמים.', 'Submit': 'הגשה', 'Submitting…': 'מגישים…',
    'Add at least one file (click the box above).': 'הוסיפו לפחות קובץ אחד (לחצו על התיבה למעלה).',
    'Final grade, approved by your lecturer': 'ציון סופי, אושר על ידי המרצה',
    'AI review': 'סקירת AI', 'What works well': 'מה עובד טוב', 'What to improve': 'מה לשפר',
    'Criterion': 'קריטריון', 'Score': 'ציון', 'Notes': 'הערות', 'Your file could not be read. Submit it as PDF, DOCX, ZIP or source files.': 'לא ניתן לקרוא את הקובץ. הגישו PDF, DOCX, ZIP או קובצי קוד.',
    'Loading feedback…': 'טוענים משובים…',
    'Student submissions': 'הגשות הסטודנטים', 'Read the submitted files before approving a final grade. Comparisons are visible only to the lecturer.': 'קראו את הקבצים שהוגשו לפני אישור ציון סופי. ההשוואות גלויות למרצה בלבד.',
    'Final grade': 'ציון סופי', 'Approve grade': 'אישור ציון',
    'Enter a valid grade between 0 and 100.': 'הזינו ציון בין 0 ל-100.',
    '✓ Grade approved. Student notified.': '✓ הציון אושר. הסטודנט קיבל התראה.', '✓ Grade approved': '✓ הציון אושר',
    'No AI review yet.': 'אין עדיין סקירת AI.', 'No submissions yet.': 'אין הגשות עדיין.',
    '↻ Re-run AI review': '↻ הרצה חוזרת של סקירת AI', 'Gemini is reviewing': 'Gemini בודק', 'Review finished': 'הסקירה הסתיימה', 'Review still pending': 'הסקירה עדיין ממתינה',
    '✓ AI review completed': '✓ סקירת ה-AI הושלמה',
    '✧ Generate AI comparative report': '✧ יצירת דוח השוואה ב-AI', 'Comparing submissions with Gemini…': 'משווים הגשות עם Gemini…',
    '✓ AI comparison generated for the lecturer': '✓ דוח ההשוואה מוכן', 'AI report': 'דוח AI', 'Outdated AI report — regenerate after new submissions': 'הדוח לא עדכני. צרו אותו מחדש אחרי ההגשות החדשות',
    // ---- lecture page
    'Lecture': 'הרצאה', 'Lecture #': 'הרצאה\u00a0', 'Attendance': 'נוכחות',
    'Lecture ended · Questions and summary stay here': 'הרצאה שהסתיימה · השאלות והסיכום נשארים זמינים',
    'Step 1: Attendance QR': 'שלב 1: QR לנוכחות',
    'Check-ins locked': 'הרישום נעול', 'Paused': 'מושהה',
    'Next QR rotation': 'ה-QR הבא בעוד',
    'Live check-ins': 'נרשמו עכשיו', 'students checked in': 'סטודנטים נרשמו', 'student checked in': 'סטודנט נרשם',
    'The summary changed meanwhile and is shown above. Save again to replace it with your text': 'הסיכום השתנה בינתיים ומוצג למעלה. שמירה נוספת תחליף אותו בטקסט שלכם',
    'Waiting for the first student…': 'מחכים לסטודנט הראשון…',
    'Scan with your phone': 'סריקה בטלפון',
    'Copy phone link': 'העתקת קישור לטלפון',
    'Open upload page': 'פתיחת עמוד ההעלאה', 'Open upload page ↗': 'פתיחת עמוד ההעלאה ↗',
    'Preparing phone link…': 'מכינים קישור לטלפון…', 'Phone upload link copied': 'קישור ההעלאה הועתק', 'Phone link unavailable': 'הקישור לטלפון לא זמין',
    'End lecture': 'סיום ההרצאה',
    '✓ Attendance approved': '✓ הנוכחות אושרה',
    '(a) Cancel & open new attendance': '(א) ביטול ופתיחת נוכחות חדשה',
    'Restart attendance': 'התחלת נוכחות מחדש',
    'Discard all check-ins, the requests from home and the students you added, and open a new attendance QR? Students at home get a new number.': 'למחוק את כל הרישומים, את הבקשות מהבית ואת הסטודנטים שהוספתם, ולפתוח QR נוכחות חדש? לסטודנטים בבית יהיה מספר חדש.',
    '✓ Check-ins reset. A new attendance round is now open for this lecture.': '✓ הרישומים אופסו. נפתח סבב נוכחות חדש.',
    'Uploading photo': 'מעלים תמונה',
    'Enter a valid people count, 0–1000.': 'הזינו מספר אנשים בין 0 ל-1000.',
    'Lecture has ended. You can create time-limited polls.': 'ההרצאה הסתיימה. אפשר ליצור סקרים מוגבלים בזמן.',
    'The lecture has ended. Questions and the summary stay available.': 'ההרצאה הסתיימה. השאלות והסיכום נשארים זמינים.',
    'No lecture is live right now.': 'אין הרצאה פעילה כרגע.', 'When a lecturer starts one, it will appear here.': 'כשהמרצה יתחיל הרצאה, היא תופיע כאן.',
    'No previous lectures yet.': 'עדיין אין הרצאות קודמות.', 'Completed lectures are saved here automatically.': 'הרצאות שהסתיימו נשמרות כאן אוטומטית.',
    'Check in to this lecture': 'רישום נוכחות להרצאה', 'Scan the QR code': 'סריקת קוד ה-QR', 'Scan the QR code on the board, or type the code shown under it.': 'סרקו את ה-QR שעל הלוח, או הקלידו את הקוד שמתחתיו.',
    'or type the code': 'או הקלידו את הקוד', 'Check in': 'רישום', 'Close camera': 'סגירת המצלמה',
    'Attendance for this lecture is closed. You did not check in — contact your lecturer if this is a mistake.': 'הנוכחות להרצאה נסגרה ולא נרשמתם. אם זו טעות, פנו למרצה.',
    'Questions': 'שאלות', 'Polls': 'סקרים', 'Summary': 'סיכום', 'Lecture sections': 'חלקי ההרצאה',
    'Questions and answers stay available after the lecture.': 'השאלות והתשובות נשארות זמינות גם אחרי ההרצאה.',
    '↳ Reply': '↲ תגובה', 'Send reply': 'שליחת תגובה', 'Write a helpful reply…': 'כתבו תגובה…',
    'Unable to post question.': 'לא ניתן לפרסם את השאלה.', 'Unable to reply.': 'לא ניתן להגיב.',
    'Class polls': 'סקרים בכיתה', 'Live votes, result charts and class discussion update automatically.': 'ההצבעות, התוצאות והדיון מתעדכנים אוטומטית.', '＋ New poll': '＋ סקר חדש',
    'Poll question': 'שאלת הסקר', "What did you understand from today's lecture?": 'מה הבנתם מההרצאה היום?', 'Options': 'אפשרויות', '＋ Add option': '＋ הוספת אפשרות',
    'Allow multiple answers': 'אפשר כמה תשובות', 'Voting window for past lecture (minutes)': 'זמן הצבעה להרצאה שהסתיימה (דקות)', 'Publish poll': 'פרסום הסקר',
    'Enter a question and at least 2 options.': 'הזינו שאלה ולפחות 2 אפשרויות.', 'Each option must be different.': 'כל אפשרות צריכה להיות שונה.', 'Poll could not be published': 'לא ניתן לפרסם את הסקר',
    '✓ Poll published to students': '✓ הסקר פורסם', 'Add a comment to this poll…': 'הוסיפו תגובה לסקר…', 'Send': 'שליחה', 'Could not vote': 'לא ניתן להצביע', 'Could not vote.': 'לא ניתן להצביע.',
    'Comment failed': 'התגובה נכשלה', 'No polls yet. New polls will appear automatically.': 'אין סקרים עדיין. סקרים חדשים יופיעו כאן אוטומטית.',
    'Lecture summary': 'סיכום ההרצאה',
    'Loading summary…': 'טוענים סיכום…', 'No summary has been saved for this lecture yet.': 'עדיין לא נשמר סיכום להרצאה הזאת.',
    'Unable to load summary.': 'לא ניתן לטעון את הסיכום.', '✧ Generate a summary with Gemini': '✧ יצירת סיכום עם Gemini',
    '✧ Generate AI summary': '✧ יצירת סיכום AI', 'Write or paste lecture notes here…': 'כתבו או הדביקו כאן את הסיכום…', 'Save summary': 'שמירת הסיכום',
    'Choose a video or paste a public YouTube URL.': 'בחרו סרטון או הדביקו קישור YouTube ציבורי.',
    '✓ Summary saved. Students can read it now.': '✓ הסיכום נשמר. הסטודנטים יכולים לקרוא אותו.',
    '✓ Lecture summary saved. Students were notified.': '✓ סיכום ההרצאה נשמר. הסטודנטים קיבלו התראה.', '✓ Summary ready · 100%': '✓ הסיכום מוכן · 100%',
    'Delete lecture': 'מחיקת הרצאה',
    // ---- progress labels
    'Uploading': 'מעלים', 'Uploading video': 'מעלים את הסרטון', 'Gemini is working': 'Gemini עובד',
    'Starting': 'מתחילים', 'Sending the video to Gemini': 'שולחים את הסרטון ל-Gemini', 'Gemini is processing the video': 'Gemini מעבד את הסרטון', 'Gemini is writing the summary': 'Gemini כותב את הסיכום',
    'Done': 'הסתיים', 'Submitted ': 'הוגש', 'Summary ready': 'הסיכום מוכן',
    'Network error — check your connection and try again': 'שגיאת רשת. בדקו את החיבור ונסו שוב', 'The server took too long to answer. Try again': 'השרת לא ענה בזמן. נסו שוב',
    'The file is too large for the server': 'הקובץ גדול מדי לשרת',
    // ---- server messages
    'Gemini API key is not configured. Add GEMINI_API_KEY to the server\'s environment variables': 'מפתח Gemini לא מוגדר בשרת. הוסיפו את GEMINI_API_KEY למשתני הסביבה',
    'Attach at least one file': 'צרפו לפחות קובץ אחד', 'All files together must be under 50 MB': 'כל הקבצים יחד צריכים להיות פחות מ-50MB',
    'Course not found': 'הקורס לא נמצא', 'We found no course with this code. Check it with your lecturer and try again': 'לא מצאנו קורס עם הקוד הזה. בדקו את הקוד מול המרצה ונסו שוב', 'Correctness: 60%\nCode quality: 25%\nDocumentation: 15%': 'נכונות: 60%\nאיכות הקוד: 25%\nתיעוד: 15%', 'Lecture not found': 'ההרצאה לא נמצאה', 'Assignment not found': 'המטלה לא נמצאה',
    'Lecturers cannot submit as students': 'מרצה לא יכול להגיש כסטודנט', 'You are not enrolled in this course': 'אתם לא רשומים לקורס הזה',
    'Only this course\'s lecturer can do that': 'רק המרצה של הקורס יכול לעשות זאת', 'Student is not registered in the institution': 'הסטודנט לא רשום במוסד', 'Student is already enrolled': 'הסטודנט כבר רשום',
    'Student added successfully': 'הסטודנט נוסף', 'Student removed successfully': 'הסטודנט הוסר',
    'Each option must be different': 'כל אפשרות צריכה להיות שונה',
    'End the lecture before deleting it': 'סיימו את ההרצאה לפני מחיקתה',
    'The video is larger than 500 MB. Compress it or upload a shorter part': 'הסרטון גדול מ-500MB. דחסו אותו או העלו חלק קצר יותר',
    'Upload a video or provide a public YouTube link': 'העלו סרטון או קישור YouTube ציבורי', 'A summary for this lecture is already being generated': 'הסיכום להרצאה הזאת כבר בהכנה',
    'Only public YouTube links are supported directly. Download other recordings and upload the video file': 'רק קישורי YouTube ציבוריים נתמכים. הורידו הקלטות אחרות והעלו את הקובץ',
    // ---- rename, attendance stages, sidebar list
    'All courses': 'כל הקורסים', 'Rename course': 'שינוי שם הקורס', 'Rename lecture': 'שינוי שם ההרצאה', 'Course name': 'שם הקורס', 'Save': 'שמירה',
    '✓ Course renamed': '✓ שם הקורס עודכן', '✓ Lecture renamed': '✓ שם ההרצאה עודכן', '✓ Lecture name cleared': '✓ שם ההרצאה נמחק',
    'Reopen check-ins': 'פתיחת הרישום מחדש', 'Check-ins reopened': 'הרישום נפתח מחדש',
    // ---- round 2 pages
    "Students check in": "הסטודנטים נרשמים",
    "Classroom photo": "צילום הכיתה",
    "Cross-check and approve": "השוואה ואישור",
    "Take photo": "צילום",
    "Choose photo": "בחירת תמונה",
    "Show larger": "הגדלה",
    "Open the phone camera and point it at the code. The upload page opens on the phone.": "פתחו את המצלמה בטלפון וכוונו אותה אל הקוד. עמוד ההעלאה ייפתח בטלפון.",
    "Show the phone QR code larger": "הצגת קוד ה-QR לטלפון בגדול",
    "Large QR code for the phone upload page": "קוד QR גדול לעמוד ההעלאה בטלפון",
    "The phone link is still loading. Try again in a moment.": "הקישור לטלפון עדיין נטען. נסו שוב בעוד רגע.",
    "Take a photo of the class": "צילום הכיתה",
    "Point the camera at the room so everyone is in the picture.": "כוונו את המצלמה לחדר כך שכולם ייכנסו לתמונה.",
    "Starting the camera…": "מפעילים את המצלמה…",
    "Switch camera": "החלפת מצלמה",
    "Retake": "צילום מחדש",
    "Capture": "צילום",
    "Use this photo": "שימוש בתמונה הזאת",
    "Captured classroom photo": "תמונת הכיתה שצולמה",
    "Camera permission was blocked. Allow the camera in the browser, or choose a photo file instead.": "הגישה למצלמה נחסמה. אפשרו את המצלמה בדפדפן או בחרו קובץ תמונה.",
    "The camera needs HTTPS or localhost. Choose a photo file instead.": "המצלמה דורשת HTTPS או localhost. בחרו קובץ תמונה במקום.",
    "No camera was found on this computer. Choose a photo file instead.": "לא נמצאה מצלמה במחשב. בחרו קובץ תמונה במקום.",
    "Could not capture the photo. Try again.": "לא הצלחנו לצלם. נסו שוב.",
    "Scan this code to open the upload page on the phone.": "סרקו את הקוד כדי לפתוח את עמוד ההעלאה בטלפון.",
    "QR check-ins": "רישומי QR",
    "No questions yet": "עדיין אין שאלות",
    "Ask the first one above. Everyone in the course can answer.": "שאלו את הראשונה למעלה. כל מי שבקורס יכול לענות.",
    "The summary saved for this lecture.": "הסיכום השמור של ההרצאה.",
    "The lecturer can write it or generate it from the recording.": "המרצה יכול לכתוב אותו או ליצור אותו מההקלטה.",
    "Use the lecture recording, up to 500 MB (about 1–2 hours). Long videos take a few minutes; you can keep working and the summary appears here when it is ready.": "השתמשו בהקלטת ההרצאה, עד 500MB (בערך שעה-שעתיים). סרטון ארוך לוקח כמה דקות. אפשר להמשיך לעבוד, והסיכום יופיע כאן כשיהיה מוכן.",
    "Choose a video file": "בחירת קובץ וידאו",
    "MP4, WebM, MOV, MPEG, AVI or WMV": "MP4, WebM, MOV, MPEG, AVI או WMV",
    "or a public YouTube link": "או קישור YouTube ציבורי",
    "Private Zoom or Classroom recordings must be downloaded first.": "הקלטות פרטיות מ-Zoom או מ-Classroom צריך להוריד קודם.",
    "Edit the summary": "עריכת הסיכום",
    "Students see the text you save here. Lines that start with • become bullet points.": "הסטודנטים רואים את הטקסט שתשמרו כאן. שורות שמתחילות ב-• יוצגו כרשימה.",
    "Lecture summary text": "טקסט סיכום ההרצאה",
    "Public YouTube URL": "קישור YouTube ציבורי",

    "No shared feedback yet.": "עדיין אין משוב משותף.",
    "AI-reviewed": "נבדקו ב-AI",
    "Grades approved": "ציונים אושרו",
    "Average AI grade": "ציון AI ממוצע",
    "Most similar text": "הטקסטים הדומים ביותר",
    "Waiting for your approval": "ממתין לאישור שלכם",
    "File unreadable": "הקובץ לא נקרא",
    "AI review pending": "סקירת AI בהמתנה",
    "AI grade": "ציון AI",
    "Feedback": "משוב",
    "Your file could not be read": "לא הצלחנו לקרוא את הקובץ",
    "Waiting for your lecturer's grade": "ממתין לציון המרצה",
    "Your work was submitted. Your grade and feedback appear here after your lecturer approves them.": "העבודה הוגשה. הציון והמשוב יופיעו כאן אחרי שהמרצה יאשר אותם.",
    "Waiting for grade": "ממתין לציון",
    "✓ Submitted. Your last approved grade stays until your lecturer approves the new version.": "✓ הגרסה החדשה הוגשה. הציון האחרון נשאר עד שהמרצה יאשר ציון חדש.",
    "✓ Submitted. Your grade appears after your lecturer approves it.": "✓ הוגש. הציון יופיע אחרי שהמרצה יאשר אותו.",
    "Checking your files": "בודקים את הקבצים",
    "Attendance steps": "שלבי הנוכחות",
    // ---- sign-in by email, sessions, live connection
    'Close check-in': 'סגירת הרישום',
    'Students scan the QR. Then close check-in, count the room and approve the list.': 'הסטודנטים סורקים את ה-QR. אחר כך סוגרים את הרישום, סופרים את הסטודנטים בחדר ומאשרים את הרשימה.',
    'Reopen check-ins? Students will be able to scan again until you close check-in.': 'לפתוח את הרישום מחדש? הסטודנטים יוכלו לסרוק שוב עד שתסגרו את הרישום.',
    'Next: when nobody is scanning any more, close check-in and count the room.': 'השלב הבא: כשכולם סיימו לסרוק, סוגרים את הרישום וסופרים את הסטודנטים בחדר.',
    'Students in the room, without you': 'מספר הסטודנטים בחדר, לא כולל אתכם',
    'Check-in is closed. Count the students yourself. Your number is the one that is compared.': 'הרישום נסגר. ספרו את הסטודנטים בעצמכם. ההשוואה היא מול המספר שלכם.',
    'AI feedback shared with the class': 'משוב AI שמשותף עם הכיתה',
    'AI feedback on classmates\' submissions, without names or grades. Each one appears after the lecturer approves its grade.': 'משוב AI על הגשות של חברי הכיתה, בלי שמות ובלי ציונים. כל משוב מופיע אחרי שהמרצה מאשר את הציון.',
    'Students see the AI feedback on a submission here, without names or grades, only after you approve its grade. What you write to a student stays private.': 'הסטודנטים רואים כאן את משוב ה-AI על כל הגשה, בלי שמות ובלי ציונים, רק אחרי שאישרתם את הציון. מה שאתם כותבים לסטודנט נשאר פרטי.',
    'Write your question…': 'כתבו את השאלה…',
    'Send question': 'שליחת השאלה',
    'Ask a question': 'לשאול שאלה',
    'Ask about this slide': 'לשאול על השקופית',
    'Three steps to your first lecture': 'שלושה צעדים להרצאה הראשונה',
    'Share the course code': 'משתפים את קוד הקורס',
    'Students choose “Join a course” and type it. You approve each request here.': 'הסטודנטים בוחרים "הצטרפות לקורס" ומקלידים אותו. כאן מאשרים כל בקשה.',
    'Copy the course code': 'העתקת קוד הקורס',
    'Prepare the class, if you like': 'מכינים את השיעור, אם רוצים',
    'Students tell you before class what they find hard.': 'הסטודנטים מספרים לפני השיעור מה קשה להם.',
    'Start the lecture': 'מתחילים את ההרצאה',
    'Show the QR on the board. Attendance, slides, questions and polls are all on one page.': 'מציגים את ה-QR על הלוח. נוכחות, שקופיות, שאלות וסקרים נמצאים בעמוד אחד.',
    'No students yet. Share the course code, or add a student by email.': 'עדיין אין סטודנטים. שתפו את קוד הקורס, או הוסיפו סטודנט לפי מייל.',
    'Waiting for your lecturer’s approval:': 'מחכה לאישור המרצה:',
    'This due date has passed, so every submission will be late. Publish anyway?': 'מועד ההגשה כבר עבר, ולכן כל הגשה תיחשב באיחור. לפרסם בכל זאת?',
    'Email': 'מייל', 'Try it with a test account': 'לנסות עם חשבון בדיקה', 'Enter as a lecturer': 'כניסה כמרצה', 'Start a lecture and show the QR': 'פותחים הרצאה ומציגים את ה-QR',
    'Enter as a student': 'כניסה כסטודנט', 'Follow the lecture on a phone': 'עוקבים אחרי ההרצאה בטלפון', 'Choose another test account': 'בחירת חשבון בדיקה אחר',
    'or sign in with your email': 'או כניסה עם המייל שלכם', 'Lecturers and students: enter your email and we will send you a code. No password is needed.': 'מרצים וסטודנטים: הזינו מייל ונשלח אליכם קוד. אין צורך בסיסמה.', 'Send me a code': 'שלחו לי קוד',
    'The lecturer sees which topic is hard, while there is still time to explain it again.': 'המרצה רואה איזה נושא קשה, כשעוד יש זמן להסביר אותו שוב.', 'Fictional and shared by all visitors. Do not enter personal information.': 'חשבון בדוי שמשותף לכל המבקרים. אין להזין מידע אישי.', 'To try both roles together, open the second one in a private window.': 'כדי לנסות את שני התפקידים יחד, פתחו את השני בחלון פרטי.',
    'You signed in with another account': 'נכנסתם עם חשבון אחר', 'Continue with the new account': 'להמשיך עם החשבון החדש',
    'One browser can hold one account at a time. To be a lecturer and a student together, open the second one in a private window.': 'דפדפן אחד מחזיק חשבון אחד בכל פעם. כדי להיות גם מרצה וגם סטודנט, פתחו את השני בחלון פרטי.', 'Enter': 'כניסה',
    'Your full name (new students only)': 'שם מלא (לסטודנטים חדשים בלבד)', 'New student? Enter your email. Your account is created when you confirm the code.': 'סטודנטים חדשים? הזינו כתובת מייל. החשבון נוצר אחרי אימות הקוד.',
    'Check your inbox and spam folder for an 8-digit code.': 'חפשו קוד בן 8 ספרות בתיבת המייל ובתיקיית הספאם.',
    'Too many codes for this email today. Try again tomorrow': 'נשלחו יותר מדי קודים לכתובת הזאת היום. נסו שוב מחר', 'The daily email limit is reached. Try again tomorrow': 'הגענו למכסת המיילים היומית. נסו שוב מחר',
    'The test accounts are very busy. Try again in a few minutes': 'חשבונות הבדיקה עמוסים מאוד. נסו שוב בעוד כמה דקות', 'This is turned off for public test accounts': 'הפעולה הזאת חסומה בחשבונות הבדיקה הציבוריים', 'The public test course is full. Start a new lecture to continue': 'קורס הבדיקה הציבורי מלא. התחילו הרצאה חדשה כדי להמשיך', 'Shared test account. Other visitors see what you write here. Only the 10 newest courses are kept.': 'חשבון בדיקה משותף. מבקרים אחרים רואים את מה שכותבים כאן. נשמרים רק עשרת הקורסים החדשים ביותר.', 'The sample course stays the same for every visitor. Create your own course to try this': 'קורס הדוגמה נשאר זהה לכל המבקרים. צרו קורס משלכם כדי לנסות את זה', 'All test courses have a live lecture. Try again later': 'בכל קורסי הבדיקה מתקיימת הרצאה עכשיו. נסו שוב מאוחר יותר', 'This course has the most assignments a test course can have. Delete one to continue': 'קורס הבדיקה הגיע למספר המטלות המרבי. מחקו מטלה כדי להמשיך', 'Files are turned off for test accounts. You hand in a sample answer, the file stack.py.': 'אי אפשר להעלות קבצים מחשבונות בדיקה. במקום זה תוגש תשובה לדוגמה, הקובץ stack.py.', 'Test students': 'סטודנטים לבדיקה', 'You created many courses in a short time. Use one of them, or try again in an hour': 'יצרתם הרבה קורסים בזמן קצר. השתמשו באחד מהם, או נסו שוב בעוד שעה', 'Test accounts cannot use AI or Zoom': 'אי אפשר להשתמש ב-AI או ב-Zoom מחשבונות בדיקה',
    'Lecturer entry is not enabled on this site yet.': 'הכניסה כמרצה עוד לא מופעלת באתר הזה.', 'This email is not in the demo. Use one of the two buttons above.': 'המייל הזה לא קיים בהדגמה. היכנסו עם אחד משני הכפתורים למעלה.',
    'A lecture summary is not saved yet. Sign out and lose it?': 'יש סיכום הרצאה שעוד לא נשמר. להתנתק ולאבד אותו?',
    'Needs an invite code': 'צריך קוד הזמנה', 'Email sign-in is not connected on this site yet. Use a test account for now.': 'הכניסה עם מייל עוד לא מחוברת באתר הזה. בינתיים אפשר להיכנס עם חשבון בדיקה.',
    'I have an invite code': 'יש לי קוד הזמנה', 'Test account': 'חשבון בדיקה', 'Invite code': 'קוד הזמנה', 'Sign in with invite code': 'כניסה עם קוד הזמנה', 'Enter your invite code.': 'הזינו את קוד ההזמנה.',
    'Test accounts with fictional names. Do not enter real personal information.': 'חשבונות בדיקה עם שמות בדויים. אין להזין מידע אישי אמיתי.',
    'Test Instructor': 'מרצה לבדיקה', 'Test Learner 1': 'סטודנט לבדיקה 1', 'Test Learner 2': 'סטודנט לבדיקה 2', 'Test Learner 3': 'סטודנט לבדיקה 3', 'Test Learner 4': 'סטודנט לבדיקה 4', 'Test Learner 5': 'סטודנט לבדיקה 5',
    'This invite code does not open this account': 'קוד ההזמנה לא מתאים לחשבון הזה', 'Too many wrong codes. Try again in a few minutes': 'יותר מדי קודים שגויים. נסו שוב בעוד כמה דקות',
    'Demo mode.': 'מצב הדגמה.', 'Test accounts only. The verification code is shown on this screen instead of being sent by email.': 'חשבונות בדיקה בלבד. קוד האימות מוצג כאן על המסך במקום להישלח במייל.',
    'Check your inbox. If this email is registered, an 8-digit code is on its way.': 'בדקו את תיבת המייל. אם הכתובת רשומה, קוד בן 8 ספרות בדרך אליכם.',
    'Enter the 8-digit code to continue.': 'הזינו את הקוד בן 8 הספרות כדי להמשיך.', 'Your session ended. Sign in again to continue.': 'החיבור הסתיים. היכנסו שוב כדי להמשיך.',
    'Could not sign out. Check your connection and try again.': 'היציאה לא הצליחה. בדקו את החיבור ונסו שוב.',
    '● Live now': '● מתקיימת עכשיו', 'Live updates': 'מתעדכן בזמן אמת', 'Reconnecting…': 'מתחברים מחדש…',
    'This lecture has already ended.': 'ההרצאה הזאת כבר הסתיימה.', 'This lecture was deleted by the lecturer.': 'המרצה מחק את ההרצאה הזאת.', 'This assignment was deleted by the lecturer.': 'המרצה מחק את המטלה הזאת.',
    // ---- dashboard and course page
    'Could not load courses': 'לא ניתן לטעון את הקורסים', 'Please refresh the page and try again.': 'רעננו את העמוד ונסו שוב.', 'Your teaching space is ready': 'סביבת ההוראה שלכם מוכנה',
    'You have not joined a course yet': 'עדיין לא הצטרפתם לקורס', 'Create your first course using the form above.': 'צרו את הקורס הראשון בטופס שלמעלה.',
    'Use the “Join a course” button and enter the course code from your lecturer.': 'לחצו על "הצטרפות לקורס" והזינו את קוד הקורס שקיבלתם מהמרצה.',
    'Unread notifications': 'התראות שלא נקראו', 'Copy course code': 'העתקת קוד הקורס', 'Copy this course code:': 'העתיקו את קוד הקורס:', 'Copy course code:': 'העתיקו את קוד הקורס:', 'ID:': 'קוד:',
    'You are all caught up. New course activity will appear here.': 'אין התראות חדשות. פעילות חדשה בקורסים תופיע כאן.', 'All messages deleted.': 'כל ההתראות נמחקו.',
    'Unable to load students.': 'לא ניתן לטעון את הסטודנטים.',
    'Could not load lecture history.': 'לא ניתן לטעון את היסטוריית ההרצאות.', 'Loading active lectures…': 'טוענים הרצאות פעילות…', 'Your lectures, assignments and learning materials in one place.': 'ההרצאות, המטלות וחומרי הלימוד במקום אחד.',
    'Lecture name': 'שם ההרצאה', 'Publishing…': 'מפרסמים…', 'Saving…': 'שומרים…', 'Files to submit': 'קבצים להגשה', 'Progress': 'התקדמות', 'Add your files. Your lecturer reviews your work.': 'הוסיפו את הקבצים. המרצה יבדוק את העבודה.', 'e.g. CRS-729': 'לדוגמה: CRS-729',
    // ---- summary sources
    'From the Zoom transcript': 'מתוך תמלול ה-Zoom', 'Key sentences selected automatically from the transcript. Not written by AI.': 'משפטי מפתח שנבחרו אוטומטית מהתמלול. לא נכתב על ידי AI.',
    'Key sentences from the slides': 'משפטי מפתח מהשקופיות', 'Copied automatically from the text of each slide. Not written by AI.': 'הועתקו אוטומטית מהטקסט של כל שקופית. לא נכתבו על ידי AI.',
    'AI summaries are not set up on this server. You can still write the summary by hand.': 'סיכומי AI לא מוגדרים בשרת הזה. עדיין אפשר לכתוב את הסיכום ידנית.',
    // ---- requests to join a course
    'Enter the course code from your lecturer. The course opens after your lecturer approves the request.': 'הזינו את קוד הקורס שקיבלתם מהמרצה. הקורס ייפתח אחרי שהמרצה יאשר את הבקשה.',
    'Send request': 'שליחת בקשה', 'Request sent. You can open the course after your lecturer approves it.': 'הבקשה נשלחה. אפשר יהיה להיכנס לקורס אחרי שהמרצה יאשר אותה.',
    'You are already enrolled': 'כבר נרשמתם לקורס הזה', 'Your request was declined. Please speak to your lecturer': 'הבקשה נדחתה. פנו למרצה', 'This request was already answered': 'הבקשה כבר טופלה',
    'Approve': 'אישור', 'Decline': 'דחייה', 'Request declined': 'הבקשה נדחתה', 'Request approved': 'הבקשה אושרה', 'New request to join': 'בקשת הצטרפות חדשה',
    'Your request to join a course was declined. Please speak to your lecturer': 'הבקשה שלכם להצטרף לקורס נדחתה. אפשר לפנות למרצה',
    // ---- server messages: sign-in and permissions
    'Something went wrong on the server. Please try again.': 'משהו השתבש בשרת. נסו שוב.', 'Please check what you entered and try again.': 'בדקו את מה שהזנתם ונסו שוב.', 'Invalid or expired code': 'הקוד שגוי או שפג תוקפו', 'Wait one minute before requesting a new code': 'חכו דקה לפני בקשת קוד חדש',
    'Too many sign-in requests. Try again in a few minutes': 'יותר מדי בקשות כניסה. נסו שוב בעוד כמה דקות', 'Email delivery is not configured on the server': 'שליחת מיילים לא מוגדרת בשרת',
    'Sign in required': 'צריך להתחבר', 'Session ended. Sign in again': 'החיבור הסתיים. היכנסו שוב', 'Cross-site request blocked': 'הבקשה נחסמה כי הגיעה מאתר אחר',
    // ---- server messages: courses, assignments, summaries
    'Lecturer account required': 'נדרש חשבון מרצה', 'Student account required': 'נדרש חשבון סטודנט', 'Could not allocate a course ID': 'לא ניתן ליצור קוד קורס. נסו שוב',
    'Student is not enrolled in this course': 'הסטודנט לא רשום לקורס הזה', 'Notification not found': 'ההתראה לא נמצאה',
    'Submission not found': 'ההגשה לא נמצאה', 'Enter a title': 'הזינו שם', 'Due date must be YYYY-MM-DD': 'תאריך ההגשה לא תקין', 'The file is not available': 'הקובץ לא זמין',
    'Provide readable assignment instructions or enter them as text': 'צרפו קובץ הנחיות קריא או כתבו את ההנחיות', 'Not permitted to download this submission': 'אין הרשאה להוריד את ההגשה הזאת',
    'This submission has a new version or a new AI review. Check it before you approve': 'להגשה הזאת יש גרסה חדשה או סקירת AI חדשה. בדקו אותה לפני האישור',
    'This grade is already approved, so its review stays as it is': 'הציון כבר אושר, ולכן הסקירה נשארת כפי שהיא', 'At least two readable submissions are required': 'נדרשות לפחות שתי הגשות קריאות',
    'Set GEMINI_API_KEY to enable real AI comparison': 'כדי להשתמש בהשוואת AI צריך להגדיר GEMINI_API_KEY בשרת', 'A comparison is already being generated': 'ההשוואה כבר בהכנה',
    // Rare errors and picture texts
    'Connection lost.': 'החיבור נותק.',
    'Phone link unavailable on this network.': 'אי אפשר ליצור קישור לטלפון ברשת הזאת.',
    'Copy this phone link:': 'העתיקו את הקישור לטלפון:',
    'Submit it as PDF, DOCX, ZIP or source files.': 'הגישו אותו כקובץ PDF,‏ DOCX,‏ ZIP או קובצי קוד.',
    'Dynamic QR code for attendance': 'קוד QR מתחלף לנוכחות',
    'QR link to phone photo uploader': 'קוד QR להעלאת תמונה מהטלפון',
    'QR code for checking in': 'קוד QR לרישום נוכחות',
    'The second vote started. Vote again after the discussion': 'ההצבעה השנייה התחילה. הצביעו שוב אחרי הדיון',
    'The slides file is too large': 'קובץ המצגת גדול מדי',
    'Choose a PDF or PPTX file': 'בחרו קובץ PDF או PPTX',
    'The number is too large': 'המספר גדול מדי',
    'A question needs at least two different options': 'בשאלה צריכות להיות לפחות שתי אפשרויות שונות',
    'This is not a question of a student': 'זו לא שאלה של סטודנט',
    'There is no earlier version': 'אין גרסה קודמת',
    'Attendance was already restarted. Nothing was deleted': 'הנוכחות כבר הופעלה מחדש. שום דבר לא נמחק',
    'Your own topic has no source': 'לנושא שכתבתם בעצמכם אין מקור',
    'Invite codes are not in use on this server': 'אין שימוש בקודי הזמנה בשרת הזה',
    'Unknown checklist item': 'הסעיף הזה לא קיים ברשימה',
    'Approve the grade to ask for a revision': 'כדי לבקש תיקון צריך לאשר את הציון',
    'Gemini did not answer in time. Try again, or use a shorter file': 'Gemini לא ענה בזמן. נסו שוב, או השתמשו בקובץ קצר יותר',
    'Gemini returned an empty answer': 'Gemini החזיר תשובה ריקה',
    'Gemini returned an unreadable answer': 'Gemini החזיר תשובה שאי אפשר לקרוא',
    'Gemini could not process this video file. Try MP4 (H.264)': 'Gemini לא הצליח לעבד את הסרטון. נסו קובץ MP4 (H.264)',
    'Gemini took too long to process the video. Try a shorter or smaller file': 'העיבוד של הסרטון ב-Gemini נמשך יותר מדי זמן. נסו קובץ קצר או קטן יותר',
    'Visible only to you: the attached file could not be read automatically.': 'מוצג רק לכם: אי אפשר היה לקרוא את הקובץ המצורף באופן אוטומטי.',
    'The AI still receives a PDF itself when possible. If the reviews look wrong, attach the file again as PDF or Word.': 'כשאפשר, ה-AI מקבל את קובץ ה-PDF עצמו. אם המשובים נראים שגויים, צרפו את הקובץ שוב כ-PDF או Word.',
    'No machine-readable text found; scanned PDFs or binary files need conversion': 'לא נמצא טקסט קריא. צריך להמיר קובצי PDF סרוקים או קבצים בינאריים',
    'Gemini API key is not configured on the server': 'מפתח Gemini לא מוגדר בשרת', 'The submitted file has no readable text (try PDF, DOCX, ZIP or source files)': 'אין בקובץ טקסט קריא (נסו PDF, DOCX, ZIP או קובצי קוד)',
    'Gemini API key is not configured. Add GEMINI_API_KEY to the server\'s environment variables, or write the summary yourself': 'מפתח Gemini לא מוגדר בשרת. הוסיפו GEMINI_API_KEY למשתני הסביבה, או כתבו את הסיכום בעצמכם',
    'Please upload MP4, WebM, MOV, MPEG, AVI, WMV or 3GP video': 'העלו סרטון בפורמט MP4, WebM, MOV, MPEG, AVI, WMV או 3GP', 'The video file is empty': 'קובץ הווידאו ריק', 'The summary is not available yet': 'הסיכום עדיין לא זמין',
    'Not shared yet': 'עדיין לא שותף',
    'Text-token overlap is a limited lexical indicator, not proof of copying or plagiarism. Interpret manually alongside the assignment brief.': 'חפיפת מילים היא סימן חלקי בלבד, לא הוכחה להעתקה. בדקו ידנית מול הנחיות המטלה.',
    'New class forum question': 'שאלה חדשה מסטודנט', 'New forum reply': 'תגובה חדשה בפורום', 'An answer is still unclear': 'תשובה שעדיין לא ברורה',
    // ---- symbols that point in reading direction
    '→': '←', '←': '→',
  };
  const day = date => date.replace(/^(\d{4})-0?(\d+)-0?(\d+)$/, '$3.$2.$1');  // 2027-01-09 is 9.1.2027 in Hebrew
  const PATTERNS = [
    [/^(\d+) courses?$/, (m, n) => n === '1' ? 'קורס אחד' : `${n} קורסים`],
    [/^(\d+) live$/, (m, n) => n === '1' ? 'מתקיימת עכשיו' : `${n} מתקיימות עכשיו`],
    [/^(\d+) (past|ended)$/, (m, n) => n === '1' ? 'הרצאה אחת הסתיימה' : `${n} הסתיימו`],
    [/^Due: (.+)$/, (m, d) => `להגשה עד: ${day(d)}`],
    [/^Due · (.+)$/, (m, d) => `להגשה עד · ${day(d)}`],
    [/^Due (.+?)\. (.*)$/, (m, d, rest) => `להגשה עד ${day(d)}. ${t(rest)}`],
    [/^Lecture #(\d+)$/, (m, n) => `הרצאה ${n}`],
    [/^Lecture #(\d+) is live$/, (m, n) => `הרצאה ${n} מתקיימת עכשיו`],
    [/^Lecture #(\d+) · live$/, (m, n) => `הרצאה ${n} · עכשיו`],
    [/^Lecture #(\d+) deleted$/, (m, n) => `הרצאה ${n} נמחקה`],
    [/^The lecture "(.+)" was deleted$/, (m, title) => `ההרצאה "${title}" נמחקה`],
    [/^Delete lecture #(\d+)$/, (m, n) => `מחיקת הרצאה ${n}`],
    [/^Submit (\d+) files$/, (m, n) => `הגשת ${n} קבצים`],
    [/^↓ Download · (.+)$/, (m, f) => `↓ הורדה · ${f}`],
    [/^Evaluation rubric\n([\s\S]*)$/, (m, r) => `מחוון הערכה\n${r}`],
    [/^Submission (\d+)$/, (m, n) => `הגשה ${n}`],
    [/^Grade: (\d+)$/, (m, n) => `ציון: ${n}`],
    [/^Submitted file: (.+)$/, (m, f) => `קובץ שהוגש: ${f}`],
    [/^Current file: (.+)\. Choose a new file below to replace it\.$/, (m, f) => `הקובץ הנוכחי: ${f}. אפשר לבחור קובץ חדש למטה כדי להחליף אותו.`],
    [/^Remove (.+) from this course\?$/, (m, e) => `להסיר את ${e} מהקורס?`],
    [/^Remove (.+)$/, (m, f) => `הסרת ${f}`],
    [/^Up to (\d+) files per submission\.$/, (m, n) => `עד ${n} קבצים בהגשה.`],
    [/^Confirm (\d+) as the final grade$/, (m, n) => `אישור ${n} כציון הסופי`],
    [/^(●|○) Voting (open|closed) · (\d+) (votes|voters)(?: · Until (.+))?$/, (m, dot, st, n, kind, until) =>
      `${dot} ${st === 'open' ? 'ההצבעה פתוחה' : 'ההצבעה סגורה'} · ${n} ${kind === 'votes' ? 'קולות' : 'מצביעים'}${until ? ' · עד ' + until : ''}`],
    [/^(\d+) checked in$/, (m, n) => n === '1' ? 'אחד נרשם' : `${n} נרשמו`],
    [/^Lecture finished · Checked in: (\d+) · Headcount: (.+)$/, (m, a, b) => `ההרצאה הסתיימה · נרשמו: ${a} · ספירה בכיתה: ${b === 'not counted' ? 'לא נערכה' : b}`],
    [/^Demo mode: your verification code is (\d+)$/, (m, c) => `מצב הדגמה: קוד האימות שלכם הוא ${c}`],
    [/^You can request a new code in (\d+) seconds?\.$/, (m, n) => `אפשר לבקש קוד חדש בעוד ${n === '1' ? 'שנייה אחת' : `${n} שניות`}.`],
    [/^([\d.]+) sec$/, '$1 שנ׳'],
    [/^New code available in (\d+)s$/, (m, n) => `קוד חדש זמין בעוד ${n === '1' ? 'שנייה אחת' : `${n} שניות`}`],
    [/^(.+) is limited to (\d+) characters$/, (m, what, n) => `${{'The title': 'השם', 'The instructions': 'ההנחיות', 'The rubric': 'המחוון', 'The link': 'הקישור'}[what] || 'הטקסט'} יכול להכיל עד ${n} תווים`],
    [/^Unsupported file type: (.+)\. Use PDF, DOCX, ZIP, text or source code$/, (m, f) => `סוג קובץ לא נתמך: ${f}. השתמשו ב-PDF, DOCX, ZIP, טקסט או קוד`],
    [/^(.+) is empty$/, (m, f) => `הקובץ ${f} ריק`],
    [/^Video summary failed: (.+)$/, (m, why) => `יצירת הסיכום נכשלה: ${t(why)}`],
    [/^AI comparison failed: (.+)$/, (m, why) => `ההשוואה נכשלה: ${t(why)}`],
    [/^This video is (\d+) MB .*$/, (m, n) => `הסרטון בגודל ${n}MB. המגבלה היא 500MB. דחסו אותו או העלו חלק קצר יותר.`],
    [/^You have been enrolled in (.+)$/, (m, c) => `נרשמתם לקורס ${c}`],
    [/^You are now enrolled in (.+)$/, (m, c) => `נרשמתם לקורס ${c}`],
    [/^(.+) asks to join (.+)$/, (m, who, c) => `בקשה של ${who} להצטרף אל ${c}`],
    [/^Waiting for approval \((\d+)\)$/, (m, n) => `ממתינים לאישור (${n})`],
    [/^(.+)\. (Trying again automatically|Re-run the review)$/, (m, error, next) => `${t(error)}. ${next === 'Re-run the review' ? 'הריצו את הסקירה שוב' : 'ננסה שוב אוטומטית'}`],
    [/^Could not reach Gemini \((.+)\)$/, 'אין חיבור ל-Gemini ($1)'],
    [/^Gemini error (\d+)(.*)$/s, 'שגיאה $1 מ-Gemini$2'],
    [/^Gemini returned no answer \((.+)\)$/, 'Gemini לא החזיר תשובה ($1)'],
    [/^Gemini answered in an unexpected format \((.+)\)$/s, 'Gemini החזיר תשובה במבנה לא צפוי ($1)'],
    [/^Video summary failed \((.+)\)\. Please try again$/, 'יצירת הסיכום נכשלה ($1). נסו שוב'],
    [/^Could not extract document text: (.+)$/, 'לא הצלחנו לקרוא את הטקסט בקובץ: $1'],
    [/^(Approve|Decline) (.+)$/, (m, what, who) => `${what === 'Approve' ? 'אישור' : 'דחייה'}: ${who}`],
    [/^Decline the request of (.+)\?$/, (m, who) => `לדחות את הבקשה של ${who}?`],
    [/^(.+) submitted (.+)$/, (m, who, what) => `הגשה של ${who}: ${what}`],
    [/^Your grade for (.+) is available$/, (m, what) => `הציון שלכם במטלה ${what} זמין`],
    [/^Course is now called (.+)$/, (m, c) => `שם הקורס החדש: ${c}`],
    [/^(.+) was removed by the lecturer$/, (m, x) => `המרצה הסיר את ${x}`],
    [/^The AI review of (.+) for (.+) is ready$/, (m, who, what) => `סקירת ה-AI של ${who} למטלה ${what} מוכנה`],
    [/^(.+) · due (.+)$/, (m, x, d) => `${x} · להגשה עד ${day(d)}`],
    [/^Slide (\d+)$/, (m, n) => `שקופית ${n}`],
    [/^✓ Assignment deleted(.*)\.$/, (m, rest) => `✓ המטלה נמחקה${rest.replace(/ \(with (\d+) submissions?\)/, (all, n) => n === '1' ? ' (כולל הגשה אחת)' : ` (כולל ${n} הגשות)`)}.`],
    [/^(.+?)… (\d+)%( \(estimated\))?( · (\d+):(\d+) elapsed)?$/, (m, label, p, est, el, mm, ss) =>
      `${t(label)}… ${p}%${est ? ' (הערכה)' : ''}${el ? ` · ${mm}:${ss} עברו` : ''}`],
    [/^✓ (.+) · 100%$/, (m, label) => `✓ ${t(label)} · 100%`],
    [/^Delete "(.+)"\?\n\nAll student submissions, AI reviews and grades for this assignment will be deleted too\. This cannot be undone\.$/s,
      (m, x) => `למחוק את "${x}"?\n\nגם כל ההגשות, סקירות ה-AI והציונים של המטלה יימחקו. אי אפשר לבטל את זה.`],
    [/^Delete the lecture "(.+)"\?\n\nIts attendance, Excel report, questions, polls, summary and the students' own notes will be removed\. This cannot be undone\.$/s,
      (m, title) => `למחוק את ההרצאה "${title}"?\n\nהנוכחות, קובץ ה-Excel, השאלות, הסקרים, הסיכום וההערות האישיות של הסטודנטים יימחקו. אי אפשר לבטל את זה.`],
    [/^Delete lecture #(\d+)\?\n\nIts attendance, Excel report, questions, polls, summary and the students' own notes will be removed\. This cannot be undone\.$/s,
      (m, n) => `למחוק את הרצאה ${n}?\n\nהנוכחות, קובץ ה-Excel, השאלות, הסקרים, הסיכום וההערות האישיות של הסטודנטים יימחקו. אי אפשר לבטל את זה.`],
    [/^Delete "(.+)" \((.+)\)\?\nThis will also delete its lectures, assignments, and related course data\. This action cannot be undone\.$/s,
      (m, x, id) => `למחוק את "${x}" (${id})?\nגם ההרצאות, המטלות וכל נתוני הקורס יימחקו. אי אפשר לבטל את זה.`],
    [/^Your files are ([\d.]+) MB together\. (.+)$/, (m, n) => `הקבצים יחד בגודל ${n}MB. המגבלה היא 50MB, אז השאירו את קובצי הווידאו והנתונים בחוץ ושמרו רק את הקוד.`],
    [/^Server error \((\d+)\)$/, (m, c) => `שגיאת שרת (${c})`],
  ];

  const own = (table, key) => table && Object.prototype.hasOwnProperty.call(table, key) ? table[key] : undefined;
  // The attendance and live features keep their strings in i18n-attendance.js and i18n-live.js.
  function lookup(core) {
    const word = own(HE, core) ?? own(window.SC_HE, core);
    if (word !== undefined) return word;
    for (const [re, to] of [...PATTERNS, ...(window.SC_HE_PATTERNS || [])]) {
      const m = core.match(re);
      if (m) return typeof to === 'function' ? to(...m) : core.replace(re, to);
    }
  }

  function t(text) {
    if (text == null) return text;
    const raw = String(text);
    const lead = raw.match(/^\s*/)[0], trail = raw.match(/\s*$/)[0];
    const core = raw.trim();
    if (!core) return raw;
    const found = lookup(core);
    if (found !== undefined) return lead + found + trail;
    // "✓ Something", "✕ Something", "⚠ …": translate after the symbol
    const sym = core.match(/^((?:[✓✕⚠↓↻＋✧✎●○■▶×]|🔔)\s*)(.+)$/s);
    const rest = sym && lookup(sym[2]);
    if (rest !== undefined && rest !== null) return lead + sym[1] + rest + trail;
    // composite strings joined with " · "
    if (core.includes(' · ')) {
      const parts = core.split(' · '); const out = parts.map(p => t(p));
      if (out.some((p, i) => p !== parts[i])) return lead + out.join(' · ') + trail;
    }
    return raw;
  }

  const SKIP = new Set(['SCRIPT', 'STYLE', 'TEXTAREA', 'INPUT', 'CODE', 'PRE']);
  const ATTRS = ['placeholder', 'title', 'aria-label', 'alt'];
  let lang = 'en';
  const originals = new WeakMap();   // node → original English text (so switching back is exact)

  function translateTextNode(node) {
    const parent = node.parentElement;
    if (!parent || SKIP.has(parent.tagName) || parent.closest('[data-no-translate]')) return;
    const current = node.nodeValue;
    let orig = originals.get(node);
    // If the app changed the text since we translated it, the new text is the new original.
    if (orig === undefined || (current !== orig.en && current !== orig.he)) orig = {en: current, he: null};
    if (lang === 'he') { const he = t(orig.en); orig.he = he; originals.set(node, orig); if (current !== he) node.nodeValue = he; }
    else { originals.set(node, orig); if (current !== orig.en) node.nodeValue = orig.en; }
  }
  function translateAttrs(el) {
    if (el.closest('[data-no-translate]')) return;
    for (const a of ATTRS) {
      if (!el.hasAttribute(a)) continue;
      const key = 'i18n' + a.replace(/-./g, s => s[1].toUpperCase());
      const cur = el.getAttribute(a);
      if (el.dataset[key] === undefined || (cur !== el.dataset[key] && cur !== t(el.dataset[key]))) el.dataset[key] = cur;
      const want = lang === 'he' ? t(el.dataset[key]) : el.dataset[key];
      if (cur !== want) el.setAttribute(a, want);
    }
  }
  function walk(root) {
    if (root.nodeType === 3) return translateTextNode(root);
    if (root.nodeType !== 1 || SKIP.has(root.tagName) && root.tagName !== 'INPUT' && root.tagName !== 'TEXTAREA') return;
    translateAttrs(root);
    const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    let n; while ((n = tw.nextNode())) { if (n.nodeType === 3) translateTextNode(n); else translateAttrs(n); }
  }

  let busy = false;
  const observer = new MutationObserver(records => {
    if (busy) return; busy = true;
    try {
      for (const r of records) {
        if (r.type === 'characterData') translateTextNode(r.target);
        else if (r.type === 'attributes') translateAttrs(r.target);
        else r.addedNodes.forEach(walk);
      }
    } finally { busy = false; }
  });

  // Dialog messages
  const _confirm = window.confirm.bind(window), _prompt = window.prompt.bind(window), _alert = window.alert.bind(window);
  window.confirm = msg => _confirm(lang === 'he' ? t(msg) : msg);
  window.prompt = (msg, def) => _prompt(lang === 'he' ? t(msg) : msg, def);
  window.alert = msg => _alert(lang === 'he' ? t(msg) : msg);

  function apply(next) {
    lang = next;
    document.documentElement.lang = lang === 'he' ? 'he' : 'en';
    document.documentElement.dir = lang === 'he' ? 'rtl' : 'ltr';
    document.querySelectorAll('.lang-toggle').forEach(b => {
      b.querySelector('.lang-label').textContent = lang === 'he' ? 'English' : 'עברית';
      b.querySelector('.lang-icon').textContent = lang === 'he' ? 'EN' : 'עב';
      b.setAttribute('aria-label', lang === 'he' ? 'Switch to English' : 'מעבר לעברית');
    });
    busy = true;
    try { walk(document.body); } finally { busy = false; }
  }

  function choose(next) {
    try { localStorage.setItem('smartclass-lang', next); } catch (e) {}  // only a real choice is remembered
    apply(next);
  }

  // The visitor's choice, then the language of a demo that was started in Hebrew, then the browser.
  function initialLang() {
    try { const saved = localStorage.getItem('smartclass-lang'); if (saved === 'he' || saved === 'en') return saved; } catch (e) {}
    if (document.documentElement.dataset.firstLanguage === 'he') return 'he';
    return /^he\b/i.test(navigator.language || '') ? 'he' : 'en';
  }

  window.SC_I18N = { day, t: s => (lang === 'he' ? t(s) : s), toggle: () => choose(lang === 'he' ? 'en' : 'he'), get lang() { return lang; } };
  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.lang-toggle').forEach(b => b.setAttribute('data-no-translate', ''));
    apply(initialLang());
    observer.observe(document.body, {subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS});
  });
})();


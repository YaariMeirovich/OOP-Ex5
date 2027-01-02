/* SmartClass · Hebrew interface (עב / EN)
   The app is written in English. In Hebrew mode this layer translates what is on screen:
   static text, text added later by the app (MutationObserver), and placeholders/titles.
   User content (course names, questions, AI reviews)
   is left as written. Layout mirrors through dir="rtl" + logical CSS properties. */
(function () {
  const HE = {
    // Used on more than one page
    'Try again': 'נסו שוב',
    'This lecture has ended': 'ההרצאה הסתיימה',
    'You are checked in': 'הנוכחות נרשמה',
    'Practice questions': 'שאלות תרגול',
    // ---- sign in
    'Sign in': 'כניסה',
    'Verification code expires in': 'הקוד בתוקף עוד', '↻ Request a new code': '↻ שליחת קוד חדש', 'Verification code, 8 digits': 'קוד אימות, 8 ספרות', '8 digits': '8 ספרות',
    'SmartClass · Ariel University demo': 'SmartClass · הדגמה, אוניברסיטת אריאל',
    'Requesting your verification code…': 'שולחים את קוד האימות…', 'Please enter your institutional email.': 'נא להזין מייל מוסדי.',
    'Code expired. Request a fresh code.': 'פג תוקף הקוד. בקשו קוד חדש.',
    'Verification code expired. Request a new one.': 'פג תוקף קוד האימות. בקשו קוד חדש.',
    'The server has no space left, so this was not saved. Tell whoever runs the site.': 'נגמר המקום בשרת, ולכן זה לא נשמר. פנו למי שמפעיל את האתר.',
    'Unable to sign in right now. Please try again.': 'אי אפשר להיכנס כרגע. נסו שוב.', 'No connection to SmartClass. Trying again…': 'אין חיבור ל-SmartClass. מנסים שוב…', 'Unable to reach SmartClass. Please try again.': 'אין חיבור ל-SmartClass. נסו שוב.',
    // ---- navigation / header
    'Learning workspace': 'אזור הלמידה', 'Navigate': 'ניווט', 'My courses': 'הקורסים שלי', 'Notifications': 'התראות', 'Refresh': 'רענון', '↻ Refresh': '↻ רענון',
    'Sign out': 'יציאה', 'Lecturer': 'מרצה', 'Student': 'סטודנט', 'lecturer': 'מרצה', 'student': 'סטודנט',
    'Mark all read': 'סימון הכול כנקרא', 'Delete all messages': 'מחיקת כל ההתראות', 'No notifications yet.': 'אין התראות עדיין.',
    'Notifications panel': 'חלונית התראות', 'Refresh this view': 'רענון המסך', 'SmartClass Live, home': 'SmartClass Live, דף הבית', 'Main': 'ראשי',
    '✓ Updated now': '✓ עודכן', 'Could not update. Check your connection.': 'העדכון נכשל. בדקו את החיבור.',
    'This lecture is still live. End it before you start a new one.': 'ההרצאה הזאת עדיין מתקיימת. סיימו אותה קודם.', 'All notification messages deleted': 'כל ההתראות נמחקו',
    'New assignment published': 'פורסמה מטלה חדשה', 'New lecture started': 'התחילה הרצאה חדשה', 'A live lecture is now available in your course': 'מתקיימת עכשיו הרצאה בקורס שלכם',
    'New class poll': 'סקר חדש בכיתה', 'New lecture summary available': 'סיכום הרצאה חדש', 'A recording summary is ready to read': 'סיכום ההקלטה מוכן לקריאה',
    'New assignment submission': 'הגשה חדשה', 'Assignment grade approved': 'הציון במטלה אושר', 'Added to a course': 'נוספתם לקורס',
    'AI review ready': 'משוב ה-AI מוכן', 'Assignment updated': 'המטלה עודכנה', 'Assignment removed': 'המטלה הוסרה', 'New poll discussion reply': 'תגובה חדשה בדיון על סקר',
    'Course name updated': 'שם הקורס עודכן',
    // ---- dashboard
    'Your courses': 'הקורסים שלכם',
    'Create course': 'צרו קורס', 'Course title': 'שם הקורס', 'account': 'חשבון', 'Lecturer account': 'חשבון מרצה', 'Student account': 'חשבון סטודנט',
    'Join a course': 'הצטרפו לקורס', 'Join the course': 'הצטרפו',
    'Course code': 'קוד קורס', 'Cancel': 'ביטול', 'Open course': 'היכנסו לקורס', 'Course options': 'אפשרויות',
    'Rename': 'שינוי שם', 'Delete course': 'מחיקת קורס', 'Untitled course': 'קורס ללא שם',
    'Add student': 'הוספה לקורס',
    'This course was deleted or your access was removed.': 'הקורס נמחק או שהגישה אליו הוסרה.',
    'No courses yet': 'אין קורסים עדיין', '✓ Copied': '✓ הועתק',
    // ---- course page
    'Course': 'קורס',
    'Copy the course code to share with students': 'העתקת קוד הקורס לשיתוף עם הסטודנטים',
    'Lectures': 'הרצאות', 'Students': 'סטודנטים', 'Assignments': 'מטלות',
    'Live now': 'מתקיימת עכשיו',
    'Loading lecture history…': 'טוענים הרצאות קודמות…',
    'Finished': 'הסתיימה', 'Live': 'עכשיו', 'live': 'עכשיו',
    'Add': 'הוספה', 'New': 'חדשה',
    'Loading assignments…': 'טוענים מטלות…', 'Assignments will appear here after the lecturer publishes them.': 'מטלות יופיעו כאן אחרי שהמרצה יפרסם אותן.',
    'Press “New assignment” to publish an assignment to the students.': 'לחצו "מטלה חדשה" כדי לפרסם מטלה לסטודנטים.',
    'Unable to load assignments.': 'המטלות לא נטענו.', 'Not submitted': 'לא הוגש', 'Submitted': 'הוגש', 'Submissions': 'הגשות',
    // ---- create / edit assignment
    'Assignment title *': 'שם המטלה *', 'Due date *': 'תאריך הגשה *', 'Hour *': 'שעה *', 'Hour': 'שעה', 'HOUR': 'שעה',
    'Choose your assignment document': 'בחרו קובץ', 'PDF, Word, ZIP or source file · up to 50 MB': 'PDF, Word, ZIP או קובץ קוד · עד 50MB',
    'Publish assignment': 'פרסמו מטלה',
    '✕ Close': '✕ סגירה', 'Close': 'סגירה', 'e.g. Data structures · Exercise 3': 'לדוגמה: מבני נתונים · תרגיל 3',
    'Enter a title, due date, and either instructions or an assignment document.': 'הזינו שם, תאריך הגשה והנחיות או קובץ מטלה.',
    'Saving requirements and notifying students…': 'שומרים ומודיעים לסטודנטים…',
    '✓ Assignment published': '✓ המטלה פורסמה', '✓ Assignment updated': '✓ המטלה עודכנה', '✓ The summary was removed': '✓ הסיכום הוסר',
    '✓ Assignment published. Students notified.': '✓ המטלה פורסמה. הסטודנטים קיבלו התראה.', 'Create assignment': 'יצירת מטלה',
    'Edit assignment': 'עריכת מטלה', 'Edit': 'עריכה', 'Delete': 'מחיקה', 'TITLE': 'שם', 'DUE DATE': 'תאריך הגשה', 'INSTRUCTIONS': 'הנחיות',
    'EVALUATION RUBRIC (OPTIONAL)': 'איך נקבע הציון (לא חובה)', 'ASSIGNMENT FILE': 'קובץ המטלה', 'Remove the current file': 'הסרת הקובץ הנוכחי', 'Save changes': 'שמירת שינויים',
    'Students are notified about the change.': 'הסטודנטים יקבלו התראה.', 'Existing submissions and grades are kept. Re-run AI reviews if the requirements changed.': 'הגשות וציונים קיימים יישמרו. אם הדרישות השתנו, הריצו שוב את משוב ה-AI.',
    'This assignment was changed in another window. Press Save again to replace that change, or close and open Edit again to see it': 'המטלה השתנתה בחלון אחר. לחצו שוב על שמירה כדי להחליף את השינוי ההוא, או סגרו ופתחו שוב את העריכה כדי לראות אותו',
    'This page was changed in another window while the file was read, so nothing was replaced. Look at the page, and add the file again if you still want to': 'העמוד השתנה בחלון אחר בזמן קריאת הקובץ, ולכן שום דבר לא הוחלף. בדקו את העמוד, והוסיפו את הקובץ שוב אם עדיין צריך',
    'This page was changed in another window. Look at it, and press again if it is still needed': 'העמוד השתנה בחלון אחר. עברו עליו, ולחצו שוב אם עדיין צריך',
    'This page was changed in another window. Copy your text, press Cancel and edit the part again': 'העמוד השתנה בחלון אחר. העתיקו את הטקסט שלכם, לחצו על ביטול וערכו את החלק שוב',
    'Close without adding? The list that you wrote will be lost.': 'לסגור בלי להוסיף? הרשימה שכתבתם תאבד.',
    'No file attached. You can add one below.': 'אין קובץ מצורף. אפשר להוסיף למטה.', 'The file is larger than 50 MB.': 'הקובץ גדול מ-50MB.',
    '✓ Assignment updated. Students were notified.': '✓ המטלה עודכנה. הסטודנטים קיבלו התראה.',
    'Assignment details are still loading. Try again in a moment.': 'המטלה עדיין נטענת. נסו שוב בעוד רגע.',
    // ---- assignment page
    'Back to course': 'חזרה לקורס', 'Assignment': 'מטלה', 'ASSIGNMENT DETAILS': 'פרטי המטלה', 'Loading assignment requirements…': 'טוענים את המטלה…',
    'Loading official assignment requirements…': 'טוענים את המטלה…', '↓ Download official assignment brief': '↓ הורדת קובץ המטלה',
    'Instructions are included in the attached official brief.': 'ההנחיות נמצאות בקובץ המצורף.',
    'Submit assignment': 'הגשת מטלה', 'Submit a new version': 'הגשת גרסה חדשה', 'You have not submitted this assignment yet. Your grade will appear here after the lecturer approves it.': 'עדיין לא הגשתם את המטלה. הציון יופיע כאן אחרי שהמרצה יאשר אותו.',
    'Add your files. The AI reviews your work right after you submit.': 'ה-AI יבדוק את העבודה מיד אחרי ההגשה.',
    'Click to add files, or drop them here': 'לחצו להוספת קבצים או גררו אותם לכאן', 'PDF, Word, ZIP or code files · up to 10 files, 50 MB in total': 'PDF, Word, ZIP או קובצי קוד · עד 10 קבצים, 50MB בסך הכול',
    'Submitting again replaces your previous files, review and grade.': 'ההגשה החדשה תחליף את הקבצים, המשוב והציון הקודמים.', 'Submit': 'הגשה', 'Submitting…': 'מגישים…',
    'Add at least one file (click the box above).': 'הוסיפו לפחות קובץ אחד (לחצו על התיבה למעלה).',
    'Final grade, approved by your lecturer': 'ציון סופי, באישור המרצה',
    'AI review': 'משוב AI', 'What works well': 'מה עובד טוב', 'What to improve': 'מה לשפר',
    'Criterion': 'קריטריון', 'Score': 'ציון', 'Notes': 'הערות', 'Your file could not be read. Submit it as PDF, DOCX, ZIP, a picture or source files.': 'אי אפשר לקרוא את הקובץ. הגישו PDF, DOCX, ZIP, תמונה או קובצי קוד.',
    'Loading feedback…': 'טוענים משובים…',
    'Student submissions': 'הגשות הסטודנטים', 'Read the submitted files before approving a final grade. Comparisons are visible only to the lecturer.': 'קראו את ההגשה לפני אישור הציון. רק אתם רואים את ההשוואה.',
    'Final grade': 'ציון סופי', 'Approve grade': 'אישור ציון',
    'Enter a whole number between 0 and 100.': 'הזינו מספר שלם בין 0 ל-100.',
    '✓ Grade approved. Student notified.': '✓ הציון אושר. הסטודנט קיבל התראה.', '✓ Grade approved': '✓ הציון אושר',
    'No AI review yet.': 'אין עדיין משוב AI.', 'Submissions will appear here after students submit the assignment.': 'הגשות יופיעו כאן אחרי שהסטודנטים יגישו את המטלה.',
    '↻ Re-run AI review': '↻ משוב AI חדש', 'Gemini is reviewing': 'Gemini בודק', 'Review finished': 'המשוב מוכן', 'The review takes longer than usual. It will appear here by itself': 'המשוב לוקח יותר זמן מהרגיל. הוא יופיע כאן לבד',
    '✓ AI review completed': '✓ משוב ה-AI מוכן',
    '✧ Generate AI comparative report': '✧ השוו הגשות עם AI', 'Comparing submissions with Gemini…': 'Gemini משווה בין ההגשות…',
    '✓ AI comparison generated for the lecturer': '✓ דוח ההשוואה מוכן', 'AI report': 'דוח AI', 'Outdated AI report — regenerate after new submissions': 'הדוח לא עדכני. צרו דוח חדש',
    // ---- lecture page
    'Lecture': 'הרצאה', 'Lecture #': 'הרצאה\u00a0', 'Attendance': 'נוכחות',
    'Check-ins locked': 'הרישום סגור', 'Paused': 'מושהה',
    'Live check-ins': 'נוכחים', 'students checked in': 'סטודנטים רשמו נוכחות', 'student checked in': 'סטודנט רשם נוכחות',
    'The summary changed meanwhile and is shown above. Save again to replace it with your text': 'הסיכום השתנה בינתיים. שמירה נוספת תחליף אותו בטקסט שלכם',
    'Waiting for the first student…': 'מחכים לסטודנט הראשון…',
    'Scan with your phone': 'סרקו בטלפון',
    'Copy phone link': 'העתקת קישור לטלפון',
    'Open upload page': 'לעמוד ההעלאה', 'Open upload page ↗': 'לעמוד ההעלאה ↗',
    'Preparing phone link…': 'מכינים קישור לטלפון…', 'Phone upload link copied': 'קישור ההעלאה הועתק', 'Phone link unavailable': 'הקישור לטלפון לא זמין',
    'End lecture': 'סיום ההרצאה',
    '✓ Attendance approved': '✓ הנוכחות אושרה',
    'Restart attendance': 'התחילו נוכחות מחדש',
    'Discard all check-ins, the requests from home and the students you added, and open a new attendance QR? Students at home get a new number.': 'להתחיל נוכחות מחדש? כל רשימת הנוכחות תימחק, ולסטודנטים בבית יהיה מספר חדש.',
    '✓ Check-ins reset. A new attendance round is now open for this lecture.': '✓ הנוכחות התחילה מחדש.',
    'Uploading photo': 'מעלים תמונה',
    'Enter a valid people count, 0–1000.': 'הזינו מספר אנשים בין 0 ל-1000.',
    'Scan the QR code': 'סרקו את ה-QR',
    'or type the code': 'או הקלידו את הקוד', 'Check in': 'רשמו נוכחות', 'Close camera': 'סגירת המצלמה',
    'Attendance for this lecture is closed. You did not check in — contact your lecturer if this is a mistake.': 'רישום הנוכחות נסגר, והנוכחות שלכם לא נרשמה. אם זו טעות, פנו למרצה.',
    'Questions': 'שאלות', 'Polls': 'סקרים', 'Summary': 'סיכום',
    '↳ Reply': '↲ תגובה', 'Send reply': 'שליחת תגובה', 'Write a helpful reply…': 'כתבו תגובה…',
    'Unable to post question.': 'השאלה לא נשלחה. נסו שוב.', 'Unable to reply.': 'התגובה לא נשלחה. נסו שוב.',
    '＋ New poll': '＋ סקר חדש',
    'Poll question': 'שאלת הסקר', 'Options': 'אפשרויות', '＋ Add option': '＋ הוספת אפשרות',
    'Allow multiple answers': 'אפשר לבחור כמה תשובות', 'Publish poll': 'פרסמו סקר',
    'Enter a question and at least 2 options.': 'הזינו שאלה ולפחות 2 אפשרויות.', 'Each option must be different.': 'יש שתי אפשרויות זהות. שנו אחת מהן.', 'Poll could not be published': 'הסקר לא פורסם',
    '✓ Poll published to students': '✓ הסקר פורסם', 'Add a comment to this poll…': 'הוסיפו תגובה לסקר…', 'Send': 'שליחה', 'Could not vote': 'ההצבעה לא נקלטה', 'Could not vote.': 'ההצבעה לא נקלטה.',
    'Comment failed': 'התגובה לא נשלחה',
    'Lecture summary': 'סיכום ההרצאה',
    'Loading summary…': 'טוענים סיכום…',
    'Unable to load summary.': 'הסיכום לא נטען.',
    '✕ The site was updated in the middle of the summary. Start it again.': '✕ האתר התעדכן באמצע הסיכום. התחילו אותו שוב.',
    'Write or paste lecture notes here…': 'כתבו או הדביקו כאן את הסיכום…', 'Save summary': 'שמירת הסיכום',
    'Choose a video or paste a public YouTube URL.': 'בחרו סרטון או הדביקו קישור YouTube ציבורי.',
    '✓ Summary saved. Students can read it now.': '✓ הסיכום נשמר. הסטודנטים רואים אותו.',
    '✓ Lecture summary saved. Students were notified.': '✓ סיכום ההרצאה נשמר. הסטודנטים קיבלו התראה.', '✓ Summary ready · 100%': '✓ הסיכום מוכן · 100%',
    'Delete lecture': 'מחיקת הרצאה',
    // ---- progress labels
    'Uploading': 'מעלים', 'Uploading video': 'מעלים את הסרטון', 'Gemini is working': 'Gemini עובד',
    'Write the summary again from the transcript': 'לכתוב את הסיכום מחדש מהתמלול', 'This lecture has no transcript yet': 'עדיין אין תמלול להרצאה הזאת',
    'Gemini is busy. We try again in a minute': 'Gemini עמוס. ננסה שוב בעוד דקה', 'Gemini is writing the transcript': 'Gemini כותב את התמלול', 'Gemini is checking the summary': 'Gemini בודק את הסיכום מול התמלול',
    'Full transcript': 'התמלול המלא', 'Only you see it. Written by AI, so check a quote in the recording before you use it.': 'רק אתם רואים אותו. ה-AI כתב אותו, אז בדקו ציטוט בהקלטה לפני שמשתמשים בו.',
    'The end of the recording is missing here.': 'סוף ההקלטה חסר כאן.',
    'Starting': 'מתחילים', 'Sending the video to Gemini': 'שולחים את הסרטון ל-Gemini', 'Gemini is processing the video': 'Gemini מעבד את הסרטון', 'Gemini is writing the summary': 'Gemini כותב את הסיכום',
    'Done': 'הסתיים', 'Submitted ': 'הוגש', 'Summary ready': 'הסיכום מוכן',
    'Network error — check your connection and try again': 'שגיאת רשת. בדקו את החיבור ונסו שוב', 'The server took too long to answer. Try again': 'השרת לא ענה בזמן. נסו שוב',
    'The file is too large for the server': 'הקובץ גדול מדי לשרת',
    // ---- server messages
    'Gemini API key is not configured. Add GEMINI_API_KEY to the server\'s environment variables': 'ה-AI לא מוגדר בשרת. צריך להוסיף GEMINI_API_KEY למשתני הסביבה',
    'Attach at least one file': 'צרפו לפחות קובץ אחד', 'All files together must be under 50 MB': 'הגודל הכולל של הקבצים צריך להיות עד 50MB',
    'Course not found': 'הקורס לא נמצא', 'We found no course with this code. Check it with your lecturer and try again': 'לא מצאנו קורס עם הקוד הזה. בדקו את הקוד מול המרצה ונסו שוב', 'Correctness: 60%\nCode quality: 25%\nDocumentation: 15%': 'נכונות: 60%\nאיכות הקוד: 25%\nתיעוד: 15%', 'Lecture not found': 'ההרצאה לא נמצאה', 'Assignment not found': 'המטלה לא נמצאה',
    'Lecturers cannot submit as students': 'מרצה לא יכול להגיש כסטודנט', 'You are not enrolled in this course': 'לא הצטרפתם לקורס הזה',
    'Only this course\'s lecturer can do that': 'רק המרצה של הקורס יכול לעשות זאת', 'Student is not registered in the institution': 'אין סטודנט עם המייל הזה',
    'Student added successfully': 'הסטודנט נוסף', 'Student removed successfully': 'הסטודנט הוסר',
    'Each option must be different': 'יש שתי אפשרויות זהות. שנו אחת מהן',
    'End the lecture before deleting it': 'סיימו את ההרצאה לפני מחיקתה',
    'The video is larger than 500 MB. Compress it or upload a shorter part': 'הסרטון גדול מ-500MB. דחסו אותו או העלו חלק קצר יותר',
    'Upload a video or provide a public YouTube link': 'העלו סרטון או קישור YouTube ציבורי', 'A summary for this lecture is already being generated': 'הסיכום להרצאה הזאת כבר בהכנה',
    // ---- rename, attendance stages, sidebar list
    'All courses': 'כל הקורסים', 'Rename course': 'שינוי שם הקורס', 'Rename lecture': 'שינוי שם ההרצאה', 'Course name': 'שם הקורס', 'Save': 'שמירה',
    '✓ Course renamed': '✓ שם הקורס עודכן', '✓ Lecture renamed': '✓ שם ההרצאה עודכן', '✓ Lecture name cleared': '✓ שם ההרצאה נמחק',
    'Reopen check-ins': 'פתיחת הרישום מחדש', 'Check-ins reopened': 'הרישום נפתח מחדש',
    // ---- round 2 pages
    "Students check in": "רישום נוכחות",
    "Classroom photo": "צלמו את הכיתה",
    "Cross-check and approve": "אישור",
    "Take photo": "צילום",
    "Choose photo": "בחרו תמונה",
    "Show larger": "הגדלה",
    "Open the phone camera and point it at the code. The upload page opens on the phone.": "סרקו את הקוד במצלמת הטלפון כדי לצלם ולהעלות.",
    "Show the phone QR code larger": "הגדלת ה-QR לטלפון",
    "Large QR code for the phone upload page": "קוד QR גדול לעמוד ההעלאה בטלפון",
    "The phone link is still loading. Try again in a moment.": "הקישור לטלפון עדיין נטען. נסו שוב בעוד רגע.",
    "Point the camera at the room so everyone is in the picture.": "ודאו שרואים את כולם בתמונה.",
    "Starting the camera…": "מפעילים את המצלמה…",
    "Switch camera": "החלפת מצלמה",
    "Retake": "צילום מחדש",
    "Capture": "צילום",
    "Use this photo": "השתמשו בתמונה",
    "Captured classroom photo": "תמונת הכיתה שצולמה",
    "Camera permission was blocked. Allow the camera in the browser, or choose a photo file instead.": "הגישה למצלמה חסומה. אשרו אותה בדפדפן או בחרו תמונה.",
    "The camera needs HTTPS or localhost. Choose a photo file instead.": "אי אפשר לפתוח כאן מצלמה. בחרו תמונה.",
    "No camera was found on this computer. Choose a photo file instead.": "לא נמצאה מצלמה. בחרו תמונה.",
    "Could not capture the photo. Try again.": "לא הצלחנו לצלם. נסו שוב.",
    "Scan this code to open the upload page on the phone.": "סרקו את הקוד במצלמת הטלפון.",
    "QR check-ins": "נרשמו ב-QR",
    "No questions yet": "עדיין אין שאלות",
    "Ask the first one above. Everyone in the course can answer.": "שאלו את השאלה הראשונה.",
    "Choose a video file": "בחרו סרטון",
    "MP4, WebM, MOV, MPEG, AVI or WMV": "MP4, WebM, MOV, MPEG, AVI או WMV",
    "or a public YouTube link": "או קישור YouTube ציבורי",
    "Edit the summary": "עריכת הסיכום",
    "Lecture summary text": "טקסט סיכום ההרצאה",
    "Public YouTube URL": "קישור YouTube ציבורי",
    "AI feedback will appear here after the lecturer approves the grade.": "משוב AI יופיע כאן אחרי שהמרצה יאשר את הציון.",
    "AI feedback will appear here after the AI reviews a submission.": "משוב AI יופיע כאן אחרי שה-AI יבדוק הגשה.",
    "AI-reviewed": "קיבלו משוב AI",
    "Grades approved": "ציונים אושרו",
    "Average AI grade": "ציון AI ממוצע",
    "Most similar text": "ההגשות הדומות ביותר",
    "Waiting for your approval": "מחכה לאישור שלכם",
    "File unreadable": "אי אפשר לקרוא את הקובץ",
    "AI review pending": "משוב AI בהכנה",
    "AI grade": "ציון AI",
    "Feedback": "משוב",
    "Your file could not be read": "לא הצלחנו לקרוא את הקובץ",
    "Waiting for your lecturer's grade": "מחכה לציון מהמרצה",
    "Your work was submitted. Your grade and feedback appear here once your lecturer approves them.": "הציון והמשוב יופיעו כאן אחרי שהמרצה יאשר אותם.",
    "Your work was submitted. Your grade and feedback appear here after the due date, once your lecturer approves them.": "הציון והמשוב יופיעו כאן אחרי מועד ההגשה, כשהמרצה יאשר אותם.",
    "Waiting for grade": "מחכה לציון",
    "✓ Submitted. Your last approved grade stays until your lecturer approves the new version.": "✓ הוגש. הציון הקודם נשאר עד שהמרצה יאשר ציון חדש.",
    "✓ Submitted. Your grade appears after your lecturer approves it.": "✓ הוגש. הציון יופיע אחרי אישור המרצה.",
    "Checking your files": "בודקים את הקבצים",
    "Attendance steps": "שלבי הנוכחות",
    // ---- sign-in by email, sessions, live connection
    'Close check-in': 'סגירת הרישום',
    'Reopen check-ins? Students will be able to scan again until you close check-in.': 'לפתוח את הרישום מחדש?',
    'Students in the room, without you': 'כמה סטודנטים בכיתה?',
    'AI feedback shared with the class': 'משוב AI לכל הכיתה',
    'AI feedback on classmates\' submissions, without names or grades. Each one appears after the lecturer approves its grade.': 'משוב AI על הגשות אחרות, בלי שמות ובלי ציונים.',
    'Students see the AI feedback on a submission here, without names or grades, only after you approve its grade. What you write to a student stays private.': 'אחרי אישור הציון כל הכיתה רואה את משוב ה-AI, בלי שם ובלי ציון. המשוב שלכם נשאר פרטי.',
    'Write your question…': 'כתבו את השאלה…',
    'Send question': 'שלחו שאלה',
    'Ask a question': 'שאלו שאלה',
    'Three steps to your first lecture': 'שלושה צעדים להרצאה הראשונה',
    'Copy the course code': 'העתקת קוד הקורס',
    'Start the lecture': 'התחילו את ההרצאה',
    'Waiting for your lecturer’s approval:': 'מחכים לאישור המרצה:',
    'This due date has passed, so every submission will be late. Publish anyway?': 'תאריך ההגשה כבר עבר. לפרסם בכל זאת?',
    'The site was updated.': 'האתר עודכן.', 'Load the new version': 'לטעינת הגרסה החדשה',
    'Email': 'מייל', 'Try it with a test account': 'נסו עם חשבון בדיקה', 'Enter as a lecturer': 'כניסה כמרצה',
    'Enter as a student': 'כניסה כסטודנט', 'Choose another test account': 'חשבון בדיקה אחר',
    'or sign in with your email': 'או כניסה עם המייל שלכם', 'Send me a code': 'שלחו לי קוד',
    'To try both roles together, open the second one in a private window.': 'רוצים להיות גם מרצה וגם סטודנט? פתחו חלון פרטי.',
    'You signed in with another account': 'נכנסתם עם חשבון אחר', 'Continue with the new account': 'המשיכו עם החשבון החדש',
    'One browser can hold one account at a time. To be a lecturer and a student together, open the second one in a private window.': 'כדי להיות גם מרצה וגם סטודנט, פתחו חלון פרטי.', 'Enter': 'כניסה',
    'Your full name (new students only)': 'שם מלא (לסטודנטים חדשים בלבד)', 'New student? Enter your email. Your account is created when you confirm the code.': 'סטודנטים חדשים? הזינו מייל, והחשבון ייפתח אחרי הזנת הקוד.',
    'Check your inbox and spam folder for an 8-digit code.': 'חפשו קוד בן 8 ספרות בתיבת המייל ובתיקיית הספאם.',
    'Too many codes for this email today. Try again tomorrow': 'נשלחו יותר מדי קודים לכתובת הזאת היום. נסו שוב מחר', 'The daily email limit is reached. Try again tomorrow': 'הגענו למכסת המיילים היומית. נסו שוב מחר',
    'The test accounts are very busy. Try again in a few minutes': 'חשבונות הבדיקה עמוסים מאוד. נסו שוב בעוד כמה דקות', 'Test students': 'סטודנטים לבדיקה', 'You created many courses in a short time. Try again in an hour': 'יצרתם הרבה קורסים בזמן קצר. נסו שוב בעוד שעה', 'There is no room for more. Delete something to continue': 'אין מקום לעוד. מחקו משהו כדי להמשיך', 'You sent many files in a short time. Try again later': 'שלחתם הרבה קבצים בזמן קצר. נסו שוב מאוחר יותר', 'The test site has no room for more files now': 'אין עכשיו מקום באתר לעוד קבצים',
    'Lecturer entry is not enabled on this site yet.': 'אי אפשר עדיין להיכנס כמרצה באתר הזה.', 'This email is not in the demo. Use one of the two buttons above.': 'המייל הזה לא קיים בהדגמה. השתמשו בכפתורים למעלה.',
    'A lecture summary is not saved yet. Sign out and lose it?': 'הסיכום עוד לא נשמר. לצאת ולאבד אותו?',
    'Needs an invite code': 'צריך קוד הזמנה',
    'I have an invite code': 'יש לי קוד הזמנה', 'Test account': 'חשבון בדיקה', 'Invite code': 'קוד הזמנה', 'Sign in with invite code': 'כניסה עם קוד הזמנה', 'Enter your invite code.': 'הזינו את קוד ההזמנה.',
    'Test accounts with fictional names. Do not enter real personal information.': 'חשבונות בדיקה. אל תכתבו בהם מידע אישי.',
    'Test Instructor': 'מרצה לבדיקה',
    'This invite code does not open this account': 'קוד ההזמנה לא מתאים לחשבון הזה', 'Too many wrong codes. Try again in a few minutes': 'יותר מדי קודים שגויים. נסו שוב בעוד כמה דקות',
    'Demo mode.': 'מצב הדגמה.', 'Test accounts only. The verification code is shown on this screen instead of being sent by email.': 'קוד האימות מוצג כאן ולא נשלח במייל.',
    'Email codes are not connected on this site yet. For now, sign in with one of the test accounts.': 'שליחת קודים במייל עוד לא מחוברת באתר. בינתיים היכנסו עם אחד מחשבונות הבדיקה.',
    'Email codes are not connected on this site yet.': 'שליחת קודים במייל עוד לא מחוברת באתר.',
    'Check your inbox. If this email is registered, an 8-digit code is on its way.': 'אם המייל רשום אצלנו, נשלח אליו קוד בן 8 ספרות.',
    'Enter the 8-digit code to continue.': 'הזינו את הקוד בן 8 הספרות כדי להמשיך.', 'Your session ended. Sign in again to continue.': 'יצאתם מהחשבון. היכנסו שוב.',
    'Could not sign out. Check your connection and try again.': 'היציאה לא הצליחה. בדקו את החיבור ונסו שוב.',
    '● Live now': '● מתקיימת עכשיו', 'Live updates': 'מתעדכן בזמן אמת', 'Reconnecting…': 'מתחברים מחדש…',
    'This lecture has already ended.': 'ההרצאה הזאת כבר הסתיימה.', 'This lecture was deleted by the lecturer.': 'המרצה מחק את ההרצאה הזאת.', 'This assignment was deleted by the lecturer.': 'המרצה מחק את המטלה הזאת.',
    // ---- dashboard and course page
    'Could not load courses': 'הקורסים לא נטענו', 'Please refresh the page and try again.': 'רעננו את העמוד ונסו שוב.',
    'Unread notifications': 'התראות שלא נקראו', 'Copy course code': 'העתקת קוד הקורס', 'Copy course code:': 'העתיקו את קוד הקורס:',
    'New lectures, polls and assignments will appear here.': 'הרצאות, סקרים ומטלות חדשות יופיעו כאן.',
    'New questions, submissions and requests to join will appear here.': 'שאלות, הגשות ובקשות הצטרפות חדשות יופיעו כאן.', 'All messages deleted.': 'כל ההתראות נמחקו.',
    'Unable to load students.': 'הסטודנטים לא נטענו.',
    'Could not load lecture history.': 'ההרצאות הקודמות לא נטענו.',
    'Lecture name': 'שם ההרצאה', 'Publishing…': 'מפרסמים…', 'Saving…': 'שומרים…', 'Files to submit': 'קבצים להגשה', 'Progress': 'התקדמות', 'Add your files. Your lecturer reviews your work.': 'הוסיפו את הקבצים. המרצה יבדוק את העבודה.', 'e.g. CRS-729': 'לדוגמה: CRS-729',
    // ---- summary sources
    'From the Zoom transcript': 'מתוך תמלול ה-Zoom', 'Key sentences selected automatically from the transcript. Not written by AI.': 'נבחרו אוטומטית מהתמלול, בלי AI.',
    'AI summaries are not set up on this server. You can still write the summary by hand.': 'סיכום AI לא זמין כאן. אפשר לכתוב סיכום ידנית.',
    // ---- requests to join a course
    'Send request': 'שלחו בקשה', 'Request sent. You can open the course after your lecturer approves it.': 'הבקשה נשלחה ומחכה לאישור המרצה.',
    'You are already enrolled': 'כבר הצטרפתם לקורס הזה', 'Your request was declined. Please speak to your lecturer': 'הבקשה נדחתה. פנו למרצה', 'This request was already answered': 'הבקשה כבר טופלה',
    'Approve': 'אישור', 'Decline': 'דחייה', 'Request declined': 'הבקשה נדחתה', 'Request approved': 'הבקשה אושרה', 'New request to join': 'בקשת הצטרפות חדשה',
    'Your request to join a course was declined. Please speak to your lecturer': 'הבקשה שלכם להצטרף לקורס נדחתה. אפשר לפנות למרצה',
    // ---- server messages: sign-in and permissions
    'Something went wrong on the server. Please try again.': 'משהו השתבש בשרת. נסו שוב.', 'Please check what you entered and try again.': 'בדקו את מה שהזנתם ונסו שוב.', 'Invalid or expired code': 'הקוד שגוי או שפג תוקפו. בדקו אותו או בקשו קוד חדש', 'Wait one minute before requesting a new code': 'חכו דקה לפני בקשת קוד חדש',
    'Too many sign-in requests. Try again in a few minutes': 'יותר מדי בקשות כניסה. נסו שוב בעוד כמה דקות', 'Email delivery is not configured on the server': 'שליחת מיילים לא מוגדרת בשרת',
    'Sign in required': 'צריך להיכנס לחשבון', 'Session ended. Sign in again': 'יצאתם מהחשבון. היכנסו שוב', 'Cross-site request blocked': 'הבקשה נחסמה כי הגיעה מאתר אחר',
    // ---- server messages: courses, assignments, summaries
    'Lecturer account required': 'נדרש חשבון מרצה', 'Student account required': 'נדרש חשבון סטודנט', 'Could not allocate a course ID': 'הקורס לא נוצר. נסו שוב',
    'Student is not enrolled in this course': 'הסטודנט לא בקורס הזה', 'Notification not found': 'ההתראה לא נמצאה',
    'Submission not found': 'ההגשה לא נמצאה', 'Enter a title': 'הזינו שם', 'Enter a real due date and hour': 'הזינו תאריך ושעה תקינים להגשה', 'The file is not available': 'הקובץ לא זמין',
    'Provide readable assignment instructions or enter them as text': 'צרפו קובץ הנחיות קריא או כתבו את ההנחיות', 'Not permitted to download this submission': 'אין הרשאה להוריד את ההגשה הזאת',
    'This grade is already approved, so its review stays as it is': 'הציון כבר אושר, ולכן אי אפשר לשנות את המשוב', 'At least two readable submissions are required': 'צריך לפחות שתי הגשות שאפשר לקרוא',
    'Set GEMINI_API_KEY to enable real AI comparison': 'השוואת AI לא זמינה. צריך להגדיר GEMINI_API_KEY בשרת', 'A comparison is already being generated': 'ההשוואה כבר בהכנה',
    // Rare errors and picture texts
    'Connection lost.': 'החיבור נותק.',
    'Phone link unavailable on this network.': 'אי אפשר ליצור קישור לטלפון ברשת הזאת.',
    'Copy this phone link:': 'העתיקו את הקישור לטלפון:',
    'Submit it as PDF, DOCX, ZIP, a picture or source files.': 'הגישו אותו כקובץ PDF,‏ DOCX,‏ ZIP, תמונה או קובצי קוד.',
    'Dynamic QR code for attendance': 'קוד QR מתחלף לנוכחות',
    'QR link to phone photo uploader': 'קוד QR להעלאת תמונה מהטלפון',
    'QR code for checking in': 'קוד QR לרישום נוכחות',
    'The second vote started. Vote again after the discussion': 'ההצבעה השנייה התחילה. הצביעו שוב אחרי הדיון',
    'The slides file is too large': 'קובץ המצגת גדול מדי',
    'Choose a PDF or PPTX file': 'בחרו קובץ PDF או PPTX',
    'The number is too large': 'המספר גדול מדי',
    'There is no earlier version': 'אין גרסה קודמת',
    'Attendance was already restarted. Nothing was deleted': 'הנוכחות כבר הופעלה מחדש. שום דבר לא נמחק',
    'Invite codes are not in use on this server': 'אין שימוש בקודי הזמנה בשרת הזה',
    'Unknown checklist item': 'הסעיף לא קיים ברשימה',
    'Approve the grade to ask for a revision': 'כדי לבקש תיקון צריך לאשר את הציון',
    'Gemini did not answer in time. Try again, or use a shorter file': 'Gemini לא ענה בזמן. נסו שוב, או השתמשו בקובץ קצר יותר',
    'Gemini returned an empty answer': 'Gemini החזיר תשובה ריקה',
    'Gemini returned an unreadable answer': 'Gemini החזיר תשובה שאי אפשר לקרוא',
    'Gemini could not process this video file. Try MP4 (H.264)': 'Gemini לא הצליח לעבד את הסרטון. נסו קובץ MP4 (H.264)',
    'Gemini took too long to process the video. Try a shorter or smaller file': 'העיבוד של הסרטון ב-Gemini נמשך יותר מדי זמן. נסו קובץ קצר או קטן יותר',
    'Visible only to you: the attached file could not be read automatically.': 'לא הצלחנו לקרוא את הקובץ המצורף. רק אתם רואים את זה.',
    'The AI still receives a PDF itself when possible. If the reviews look wrong, attach the file again as PDF or Word.': 'אם משובי ה-AI נראים שגויים, צרפו את הקובץ שוב כ-PDF או Word.',
    'No machine-readable text found; scanned PDFs or binary files need conversion': 'לא נמצא טקסט בקובץ. נסו קובץ שאינו סרוק',
    'Gemini API key is not configured on the server': 'מפתח Gemini לא מוגדר בשרת',
    'Please upload MP4, WebM, MOV, MPEG, AVI, WMV or 3GP video': 'העלו סרטון בפורמט MP4, WebM, MOV, MPEG, AVI, WMV או 3GP', 'The video file is empty': 'קובץ הווידאו ריק', 'The summary is not available yet': 'הסיכום עדיין לא זמין',
    'Not shared yet': 'עדיין לא שותף',
    'New class forum question': 'שאלה חדשה מסטודנט', 'New forum reply': 'תגובה חדשה לשאלה', 'An answer is still unclear': 'תשובה שעדיין לא ברורה',
    // ---- symbols that point in reading direction
    '→': '←', '←': '→',
  };
  // 2027-01-09 is 9.1.2027 in Hebrew, and "2027-01-09 at 23:59" also has its hour.
  const day = date => date.replace(/^(\d{4})-0?(\d+)-0?(\d+)(?: at (\d\d:\d\d))?$/, (m, y, mo, d, hour) => `${d}.${mo}.${y}${hour ? ` בשעה ${hour}` : ''}`);
  const PATTERNS = [
    [/^(\d+) courses?$/, (m, n) => n === '1' ? 'קורס אחד' : `${n} קורסים`],
    [/^(\d+) live$/, (m, n) => n === '1' ? 'מתקיימת עכשיו' : `${n} מתקיימות עכשיו`],
    [/^(\d+) (past|ended)$/, (m, n) => n === '1' ? 'הרצאה אחת הסתיימה' : `${n} הסתיימו`],
    [/^No student of this course has the address (\S+)$/, (m, email) => `אין בקורס סטודנט עם הכתובת ${email}`],
    [/^(.+) may be somebody else in this line\. Write the email too$/, (m, name) => `לא בטוח שהכוונה בשורה הזאת לסטודנט ${name}. הוסיפו לשורה גם אימייל`],
    [/^(.+) is written without an email, so only the student with the email got this work$/, (m, name) => `${name} מופיע בשורה בלי אימייל, ולכן רק הסטודנט שהאימייל שלו בשורה קיבל את העבודה`],
    [/^Due: (.+)$/, (m, d) => `להגשה עד: ${day(d)}`],
    [/^Due · (.+)$/, (m, d) => `להגשה עד · ${day(d)}`],
    [/^Due (.+?)\. (.*)$/, (m, d, rest) => `להגשה עד ${day(d)}. ${t(rest)}`],
    [/^Notifications: (.+) unread$/, (m, n) => `התראות: ${n} שלא נקראו`],
    [/^Lecture #(\d+)$/, (m, n) => `הרצאה ${n}`],
    [/^Lecture #(\d+) is live$/, (m, n) => `הרצאה ${n} מתקיימת עכשיו`],
    [/^Lecture #(\d+) · live$/, (m, n) => `הרצאה ${n} · עכשיו`],
    [/^Lecture #(\d+) deleted$/, (m, n) => `הרצאה ${n} נמחקה`],
    [/^The lecture "(.+)" was deleted$/, (m, title) => `ההרצאה "${title}" נמחקה`],
    [/^Delete lecture #(\d+)$/, (m, n) => `מחיקת הרצאה ${n}`],
    [/^Delete (.+)$/, (m, name) => `מחיקת ${/^Lecture #\d+$/.test(name) ? t(name) : name}`],
    [/^Submit (\d+) files$/, (m, n) => `הגשת ${n} קבצים`],
    [/^↓ Download · (.+)$/, (m, f) => `↓ הורדה · ${f}`],
    [/^Evaluation rubric\n([\s\S]*)$/, (m, r) => `מחוון\n${r}`],
    [/^Submission (\d+)$/, (m, n) => `הגשה ${n}`],
    [/^Grade: (\d+)$/, (m, n) => `ציון: ${n}`],
    [/^Submitted on (.+) at (.+)$/, (m, date, time) => `הוגש ב-${date} בשעה ${time}`],
    [/^Submitted files: (.+)$/, (m, names) => `הקבצים שהוגשו: ${names}`],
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
    [/^Unsupported file type: (.+)\. Use PDF, DOCX, ZIP, a picture, text or source code$/, (m, f) => `סוג קובץ לא נתמך: ${f}. השתמשו ב-PDF, DOCX, ZIP, תמונה, טקסט או קוד`],
    [/^(.+) is empty$/, (m, f) => `הקובץ ${f} ריק`],
    [/^Video summary failed: (.+)\. The transcript was saved, so you can write the summary from it later$/, (m, why) => `יצירת הסיכום נכשלה: ${t(why)}. התמלול נשמר, ואפשר לכתוב ממנו את הסיכום מאוחר יותר`],
    [/^Video summary failed: (.+)$/, (m, why) => `יצירת הסיכום נכשלה: ${t(why)}`],
    [/^AI comparison failed: (.+)$/, (m, why) => `ההשוואה נכשלה: ${t(why)}`],
    [/^This video is (\d+) MB .*$/, (m, n) => `הסרטון בגודל ${n}MB. המגבלה היא 500MB. דחסו אותו או העלו חלק קצר יותר.`],
    [/^You have been enrolled in (.+)$/, (m, c) => `הצטרפתם לקורס ${c}`],
    [/^You are now enrolled in (.+)$/, (m, c) => `הצטרפתם לקורס ${c}`],
    [/^(.+) asks to join (.+)$/, (m, who, c) => `${who}: בקשה להצטרף לקורס ${c}`],
    [/^Waiting for approval \((\d+)\)$/, (m, n) => `מחכים לאישור (${n})`],
    [/^(.+)\. (Trying again automatically|Re-run the review)$/, (m, error, next) => `${t(error)}. ${next === 'Re-run the review' ? 'בקשו משוב חדש' : 'ננסה שוב אוטומטית'}`],
    [/^Could not reach Gemini \((.+)\)$/, 'אין חיבור ל-Gemini ($1)'],
    [/^Gemini error (\d+)(.*)$/s, 'שגיאה $1 מ-Gemini$2'],
    [/^Gemini returned no answer \((.+)\)$/, 'Gemini לא החזיר תשובה ($1)'],
    [/^Gemini answered in an unexpected format \((.+)\)$/s, 'Gemini החזיר תשובה במבנה לא צפוי ($1)'],
    [/^Video summary failed \((.+)\)\. Please try again$/, 'יצירת הסיכום נכשלה ($1). נסו שוב'],
    [/^Could not extract document text: (.+)$/, 'לא הצלחנו לקרוא את הטקסט בקובץ: $1'],
    [/^(Approve|Decline) (.+)$/, (m, what, who) => `${what === 'Approve' ? 'אישור' : 'דחייה'}: ${who}`],
    [/^The lecture in "(.+)" has started\. Enter now\?$/, (m, title) => `ההרצאה בקורס "${title}" התחילה. להיכנס עכשיו?`],
    [/^Decline the request of (.+)\?$/, (m, who) => `לדחות את הבקשה של ${who}?`],
    [/^(.+) submitted (.+)$/, (m, who, what) => `הגשה של ${who}: ${what}`],
    [/^Your grade for (.+) is available$/, (m, what) => `הציון שלכם במטלה ${what} זמין`],
    [/^Course is now called (.+)$/, (m, c) => `שם הקורס החדש: ${c}`],
    [/^(.+) was removed by the lecturer$/, (m, x) => `המרצה הסיר את ${x}`],
    [/^The AI review of (.+) for (.+) is ready$/, (m, who, what) => `משוב ה-AI על ההגשה של ${who} במטלה ${what} מוכן`],
    [/^(.+) · due (.+)$/, (m, x, d) => `${x} · להגשה עד ${day(d)}`],
    [/^Slide (\d+)$/, (m, n) => `שקופית ${n}`],
    [/^✓ Assignment deleted(.*)\.$/, (m, rest) => `✓ המטלה נמחקה${rest.replace(/ \(with (\d+) submissions?\)/, (all, n) => n === '1' ? ' (כולל הגשה אחת)' : ` (כולל ${n} הגשות)`)}.`],
    [/^(.+?)… (\d+)%( \(estimated\))?( · (\d+):(\d+) elapsed)?$/, (m, label, p, est, el, mm, ss) =>
      `${t(label)}… ${p}%${est ? ' (הערכה)' : ''}${el ? ` · ${mm}:${ss} עברו` : ''}`],
    [/^✓ (.+) · 100%$/, (m, label) => `✓ ${t(label)} · 100%`],
    [/^Delete "(.+)"\?\n\nAll student submissions, AI reviews and grades for this assignment will be deleted too\. This cannot be undone\.$/s,
      (m, x) => `למחוק את "${x}"?\n\nגם כל ההגשות, המשובים והציונים יימחקו. אי אפשר לבטל את זה.`],
    [/^Delete the lecture "(.+)"\?\n\nIts slides, attendance, questions, polls and summary will be removed\. This cannot be undone\.$/s,
      (m, title) => `למחוק את ההרצאה "${title}"?\n\nהמצגת, הנוכחות, השאלות, הסקרים והסיכום יימחקו. אי אפשר לבטל את זה.`],
    [/^Delete lecture #(\d+)\?\n\nIts slides, attendance, questions, polls and summary will be removed\. This cannot be undone\.$/s,
      (m, n) => `למחוק את הרצאה ${n}?\n\nהמצגת, הנוכחות, השאלות, הסקרים והסיכום יימחקו. אי אפשר לבטל את זה.`],
    [/^Delete "(.+)" \((.+)\)\?\nThis will also delete its lectures, assignments, and related course data\. This action cannot be undone\.$/s,
      (m, x, id) => `למחוק את "${x}" (${id})?\nגם ההרצאות, המטלות וכל נתוני הקורס יימחקו. אי אפשר לבטל את זה.`],
    [/^Your files are ([\d.]+) MB together\. (.+)$/, (m, n) => `הקבצים יחד בגודל ${n}MB. המגבלה היא 50MB, אז השאירו את קובצי הווידאו והנתונים בחוץ ושמרו רק את הקוד.`],
    [/^Server error \((\d+)\)$/, (m, c) => `שגיאת שרת (${c})`],
  ];
  const own = (table, key) => table && Object.prototype.hasOwnProperty.call(table, key) ? table[key] : undefined;
  // The attendance and live features keep their strings in i18n-attendance.js and i18n-live.js.
  function lookup(core, symbol = '') {
    const word = own(HE, core) ?? own(window.SC_HE, core);
    if (word !== undefined) return word;
    for (const [re, to] of [...PATTERNS, ...(window.SC_HE_PATTERNS || [])]) {
      if (symbol && !re.source.includes(symbol)) continue;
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
    // "✓ Something", "✕ Something", "⚠ …": translate after the symbol, so it never becomes a part of a name in the sentence
    const sym = core.match(/^((?:[✓✕⚠↓↻＋✧✎●○■▶×]|🔔)\s*)(.+)$/s);
    const found = lookup(core, sym?.[1].trim());
    if (found !== undefined) return lead + found + trail;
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
  // Firefox draws Hebrew letters in the reverse order when English words on the screen are changed to Hebrew in place.
  // New text in place of the old makes it draw the line again.
  const FIREFOX = CSS.supports('-moz-orient', 'inline');
  function write(node, text) {
    if (!FIREFOX) { node.nodeValue = text; return; }
    const fresh = document.createTextNode(text);
    originals.set(fresh, originals.get(node));
    node.replaceWith(fresh);
  }
  function translateTextNode(node) {
    const parent = node.parentElement;
    if (!parent || SKIP.has(parent.tagName) || parent.closest('[data-no-translate]')) return;
    const current = node.nodeValue;
    let orig = originals.get(node);
    // If the app changed the text since we translated it, the new text is the new original.
    if (orig === undefined || (current !== orig.en && current !== orig.he)) orig = {en: current, he: null};
    if (lang === 'he') { const he = t(orig.en); orig.he = he; originals.set(node, orig); if (current !== he) write(node, he); }
    else { originals.set(node, orig); if (current !== orig.en) write(node, orig.en); }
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
    // The next one is found first, because write() can put another node in place of this one.
    for (let n = tw.nextNode(), next; n; n = next) { next = tw.nextNode(); if (n.nodeType === 3) translateTextNode(n); else translateAttrs(n); }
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
  function apply(next) {
    lang = next;
    document.documentElement.lang = lang === 'he' ? 'he' : 'en';
    document.documentElement.dir = lang === 'he' ? 'rtl' : 'ltr';
    document.querySelectorAll('.lang-toggle').forEach(b => {
      b.querySelector('.lang-label').textContent = lang === 'he' ? 'English' : 'עברית';
      b.querySelector('.lang-icon').textContent = lang === 'he' ? 'EN' : 'עב';
      b.setAttribute('aria-label', lang === 'he' ? 'English: change the language' : 'עברית: החלפת שפה');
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


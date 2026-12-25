/* Hebrew for the parts that only the light look draws (studio.js). Read by t() in i18n.js. */
Object.assign((window.SC_HE = window.SC_HE || {}), {
  "Places in this course": "אזורים בקורס",
  "Overview": "מבט כללי",
  "Timeline": "ציר הזמן",
  "Parts of the control room": "אזורים במסך ההרצאה",
  "Plan": "מהלך",
  "Lesson": "השיעור",
  "The lecture has started": "ההרצאה התחילה",
  "Your lecture is running": "ההרצאה שלכם מתקיימת עכשיו",
  "Join the lecture": "להצטרף להרצאה",
  "Return to the lecture": "לחזור להרצאה",
  "Continue where you stopped": "להמשיך מהמקום שבו עצרתם",
  "Your next step": "הצעד הבא שלכם",
  "You are up to date": "הכול מעודכן",
  "Nothing waits for you in this course now.": "שום דבר לא מחכה לכם עכשיו בקורס הזה.",
  "The next class is empty": "השיעור הבא עוד ריק",
  "Write its parts now, and one button runs them in class.": "כתבו עכשיו את החלקים, ובשיעור כפתור אחד יפעיל אותם.",
  "Plan the next class": "לתכנן את השיעור הבא",
  "Open the plan": "פתיחת התוכנית", "and 1 more in the course": "ועוד אחד בקורס",
  "Open the course": "לפתוח את הקורס",
  "Then": "אחר כך",
  "Topics for the next class": "נושאים לשיעור הבא",
  "You have not opened every slide": "יש שקופיות שעוד לא פתחתם",
  "The next class is planned": "השיעור הבא מתוכנן"
});
(window.SC_HE_PATTERNS = window.SC_HE_PATTERNS || []).push(
  [/^and (\d+) more in the course$/, 'ועוד $1 בקורס'],
  [/^(\d+) parts, (\d+) minutes$/, (m, a, b) => `${a} חלקים, ${b} דקות`],
  [/^1 part, (\d+) minutes?$/, (m, a) => (a === '1' ? 'חלק אחד, דקה אחת' : `חלק אחד, ${a} דקות`)],
  [/^Continue from slide (\d+)$/, (m, n) => `להמשיך משקופית ${n}`]
);

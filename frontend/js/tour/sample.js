/* The quick tour: a course that exists only in the memory of this page.
   /tour is the real app inside a frame (welcome.js opens it). This file loads before every other script and stands in for the
   server, the live connection, the storage and the history of the browser, so the app works as usual and nothing leaves the
   page. The server adds a rule that forbids this page any connection, and the frame may not open the camera.
   When the frame is removed, everything here is gone. */
window.SCSample = (() => {
  if (window.top === window) location.replace('/');  // nobody opens the tour as a page of its own

  /* ---- Storage and history of this frame only ---- */
  const memory = () => {
    const values = new Map();
    return {getItem: key => values.get(String(key)) ?? null, setItem: (key, value) => { values.set(String(key), String(value)); },
      removeItem: key => { values.delete(String(key)); }, clear: () => values.clear(), key: index => [...values.keys()][index] ?? null, get length() { return values.size; }};
  };
  const asked = new URLSearchParams(location.search), language = asked.get('lang') === 'he' ? 'he' : 'en';
  const staff = asked.get('role') === 'lecturer';  // whose tour it is
  for (const name of ['localStorage', 'sessionStorage']) Object.defineProperty(window, name, {value: memory()});
  localStorage.setItem('smartclass-lang', language);
  localStorage.setItem('smartclass-signed-in', '1');
  addEventListener('storage', event => event.stopImmediatePropagation(), true);  // another tab of the site has nothing to say here
  let place = null;
  Object.defineProperty(history, 'state', {get: () => place});
  history.pushState = history.replaceState = state => { place = state; };

  /* ---- The course ---- */
  const TEXT = {
    en: {
      me: 'Sample Student', course: 'Data Structures', lecture: 'Stacks', earlier: 'Arrays and lists', teacher: 'Dr. Dana Levi', classmate: 'Omer',
      slides: [['What is a stack?', 'It works like a pile of plates', 'push puts an item on top', 'pop takes the top item'],
        ['Which item leaves first?', 'Put in A, then B, then C', 'pop returns C, the last one in', 'Now B is on top'],
        ['What if the stack is empty?', 'There is nothing to take out', 'pop has to report an error', 'So we check before we call it']],
      question: 'When is a stack better than a list?', answer: 'When you always need the last item first, like Undo.',
      poll: 'We put in A and then B. What does pop return?', options: ['A', 'B'],
      homework: 'Build a stack', task: 'Write a stack with push, pop and peek.',
      practice: 'We put in 5 and then 7. What is on top?', choices: ['5', '7'],
      tutor: 'This is a sample course. In your own course the AI answers here.',
      summary: 'A stack works like a pile of plates.\n\n- push puts an item on top.\n- pop takes out the last item that went in.',
      lecturer: 'Sample Lecturer', student: 'Student', notes: ['Why does C leave first, and not A?', 'What stays inside after pop?'],
      unclear: {overview: 'Most of the class followed. The order of taking out needs one more example.', topic: 'The order of taking items out', why: 'Some expected the first item in to leave first.', idea: 'Take plates off a real pile, one by one.'}
    },
    he: {
      me: 'משתמש לדוגמה', course: 'מבני נתונים', lecture: 'מחסנית', earlier: 'מערכים ורשימות', teacher: 'ד״ר דנה לוי', classmate: 'עומר',
      slides: [['מהי מחסנית?', 'עובדת כמו ערימת צלחות', 'הפעולה push מניחה פריט למעלה', 'הפעולה pop מוציאה את הפריט העליון'],
        ['איזה פריט יוצא ראשון?', 'מכניסים את A, אחר כך B ואז C', 'הפעולה pop מחזירה את C, שנכנס אחרון', 'עכשיו B נמצא למעלה'],
        ['מה קורה כשהמחסנית ריקה?', 'אין פריט שאפשר להוציא', 'הפעולה pop צריכה לדווח על שגיאה', 'לכן בודקים לפני שקוראים לה']],
      question: 'מתי מחסנית עדיפה על רשימה?', answer: 'כשתמיד צריך קודם את הפריט האחרון, כמו בביטול פעולה.',
      poll: 'הכנסנו את A ואחר כך את B. מה מחזירה הפעולה pop?', options: ['A', 'B'],
      homework: 'בונים מחסנית', task: 'כתבו מחסנית עם הפעולות push, pop ו־peek.',
      practice: 'הכנסנו 5 ואחר כך 7. מה נמצא למעלה?', choices: ['5', '7'],
      tutor: 'זה קורס לדוגמה. בקורס שלכם ה-AI יענה כאן.',
      summary: 'מחסנית עובדת כמו ערימת צלחות.\n\n- הפעולה push מניחה פריט למעלה.\n- הפעולה pop מוציאה את הפריט שנכנס אחרון.',
      lecturer: 'מרצה לדוגמה', student: 'סטודנט', notes: ['למה C יוצא ראשון ולא A?', 'מה נשאר בפנים אחרי pop?'],
      unclear: {overview: 'רוב הכיתה הבינה. כדאי להראות עוד דוגמה אחת לסדר ההוצאה.', topic: 'סדר ההוצאה מהמחסנית', why: 'חלק חשבו שהפריט הראשון שנכנס הוא גם הראשון שיוצא.', idea: 'להוריד צלחות מערימה אמיתית, אחת אחרי השנייה.'}
    }
  }[language];
  const COURSE = 'SAMPLE-1', LECTURE = 2, EARLIER = 1, POLL = 1, OTHERS = [6, 14];  // how many classmates voted for each option
  const ago = minutes => new Date(Date.now() - minutes * 60000).toISOString();
  const day = days => { const date = new Date(Date.now() + days * 86400000); return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`; };
  const started = ago(12), marks = new Map(), questions = [], answers = new Map();
  let chat = {messages: [{by_ai: false, text: TEXT.question}, {by_ai: true, text: TEXT.answer}], can_ask: true};
  let live = true, checkedIn = false, slide = 1, vote = null;
  // The side of the lecturer: whether today's lecture has begun, who came, who voted, and the three steps of the attendance.
  const CLASS = 20, LOST = {1: 1, 2: 5, 3: 3};  // how many students marked every slide
  let begun = true, came = 0, voted = 0, checkIn = true, counted = null, approved = false, polling = true;

  const homework = () => ({id: 1, title: TEXT.homework, description: TEXT.task, due_date: dueFrom(day(6), LAST_HOUR), has_reference: false, my_submission: null, course_id: COURSE, course_title: TEXT.course});
  const lecture = id => ({id, number: id, course_id: COURSE, title: id === LECTURE ? TEXT.lecture : TEXT.earlier, is_active: id === LECTURE && live, has_summary: id === EARLIER || !live,
    started_at: id === LECTURE ? started : ago(7 * 1440), ended_at: id === LECTURE && live ? null : ago(id === LECTURE ? 1 : 7 * 1440 - 90)});
  const votes = () => staff ? [Math.round(voted * .3), voted - Math.round(voted * .3)] : OTHERS.map((count, index) => count + (vote === index ? 1 : 0));
  const poll = () => ({poll_id: POLL, question: TEXT.poll, options: TEXT.options, allow_multiple: false, is_active: live && polling, expires_at: null, is_concept: false, round: 1, correct_option: null, slide: 2, both_rounds: null,
    movement: null, results: live && vote === null && !staff ? null : votes(), first_results: null, total_votes: votes().reduce((sum, count) => sum + count, 0), first_total_votes: null, comments_paused: false, comments: []});
  const status = id => {
    const {title, number, is_active, started_at, ended_at} = lecture(id);
    return {session_id: id, course_id: COURSE, course_title: TEXT.course, role: staff ? 'lecturer' : 'student', title, number, is_active, attendance_open: is_active, attendance_approved: !is_active,
      checked_in: checkedIn || !is_active, slide, slide_count: TEXT.slides.length, my_attendance: {said: null, approved: !is_active, exception: null, time: null}, zoom_url: null, started_at, ended_at};
  };
  const state = id => ({type: 'state', ...status(id), slides_rev: 'sample', max_slide: slide, attendance_round: 1, exceptions_rev: '', forum_rev: String(questions.length), summary_rev: String(live), polls: id === LECTURE ? [poll()] : [],
    ...(staff && {online: came, checked_in_count: came, attendance_open: live && checkIn, attendance_approved: approved || !live, class_size: CLASS, lost_count: LOST[slide], lost_percent: LOST[slide] * 100 / CLASS, lost_notes: slide === 2 ? TEXT.notes : []})});
  const forum = () => [...questions, {id: 1, student_name: TEXT.classmate, mine: false, is_lecturer: false, message: TEXT.question, slide: 1, status: 'got_it', created_at: ago(6), me_too: 3, me_too_mine: false,
    replies: [{id: 1, author_name: TEXT.teacher, is_lecturer: true, message: TEXT.answer, created_at: ago(4)}]}];
  const practice = () => {
    const chosen = answers.get(1);
    return {questions: [{id: 1, kind: 'choice', question: TEXT.practice, options: TEXT.choices, source: TEXT.lecture, session_id: LECTURE, slide: 2, by_ai: false, mine: false, solution: null,
      answer: chosen === undefined ? null : {text: null, choice: chosen, result: chosen === 1 ? 'right' : 'wrong', feedback: null}, correct_option: chosen === 1 ? 1 : null, hints: []}], sources: [], stuck: [], understood: [], can_create: false, can_ask_ai: false};
  };
  const mine = () => [...marks].map(([number, note]) => ({slide: number, title: TEXT.slides[number - 1][0], note}));

  /* ---- Only the lecturer sees these ---- */
  function crosscheck() {
    const status = counted === null ? 'no_count' : came > counted ? 'more_checkins' : came < counted ? 'more_people' : 'match';
    const message = {no_count: 'Count the students in the room, without yourself, and type the number.', match: `${came} check-ins match the headcount.`,
      more_checkins: `${came} checked in but ${counted} ${counted === 1 ? 'student was' : 'students were'} counted. Restart attendance, count again, or approve with the discrepancy noted.`,
      more_people: `${counted} students counted, ${came} checked in. ${counted - came} ${counted - came === 1 ? 'student' : 'students'} did not check in.`}[status];
    return {status, scanned: came, people: counted, without_phone: 0, late: 0, difference: counted === null ? null : Math.abs(came - counted), message};
  }
  const students = count => Array.from({length: count}, (_, index) => ({email: `student${index + 1}`, name: `${TEXT.student} ${index + 1}`, time: ago(10), waiting: false}));
  const room = id => ({session_id: id, is_active: live, qr_enabled: live && checkIn, attendance_round: 1, checked_in_count: came, student_count: CLASS, students: students(came), photo: null, headcount: counted,
    crosscheck: crosscheck(), exceptions: {call_number: null, entries: [], can_add: []}, attendance_approved: approved || !live, approved_at: approved || !live ? ago(1) : null, approved_with_discrepancy: false, report_ready: false, class_list_saved: true});
  const unclear = () => {
    const share = number => ({students: LOST[number], percent: LOST[number] * 100 / CLASS}), {overview, topic, why, idea} = TEXT.unclear;
    return {students: 8, class_size: CLASS, writing: false, can_ask_ai: false, report: {overview, topics: [{title: topic, why, idea, slides: [2], ...share(2)}], created_at: ago(1)},
      slides: [2, 3, 1].map(number => ({slide: number, title: TEXT.slides[number - 1][0], ...share(number), notes: number === 2 ? TEXT.notes : [], questions: number === 1 ? 1 : 0, waiting: 0}))};
  };
  const step = change => () => { change(); setTimeout(tell); return {ok: true}; };
  const TEACHING = [
    ['GET /api/auth/me', () => ({email: 'sample', name: TEXT.lecturer, role: 'lecturer'})],
    ['GET /api/assignments', () => []],
    [`GET /api/courses/${COURSE}/sessions`, () => [...(begun ? [lecture(LECTURE)] : []), lecture(EARLIER)]],
    [`GET /api/courses/${COURSE}/students`, () => students(CLASS)],
    [`GET /api/courses/${COURSE}/(?:drafts|join-requests)`, () => []],
    [`POST /api/courses/${COURSE}/drafts`, () => ({id: 1, course_id: COURSE, course_title: TEXT.course, title: TEXT.lecture, slide_count: 0, slides_rev: '', polls: []})],
    ['POST /api/drafts/1/start', () => { live = begun = true; return {session_id: LECTURE}; }],
    [`GET /api/courses/${COURSE}/link`, () => ({token: null})],
    // The code changes like the real one, and it opens nothing.
    ['GET /api/sessions/(\\d+)/qr', () => { const code = String(10000000 + Math.floor(Math.random() * 90000000)); return {qr_enabled: checkIn, qr_code: `QR-${code}`, qr_text: `SAMPLE ${code}`, expires_in_seconds: 10, period_seconds: 10}; }],
    ['GET /api/sessions/(\\d+)/live-state', (_, id) => room(Number(id))],
    ['GET /api/sessions/(\\d+)/photo-link', () => ({path: '/mobile-photo'})],
    ['GET /api/sessions/(\\d+)/summary-job', () => ({state: 'idle', stage: null, error: null, stage_elapsed: 0, elapsed: 0})],
    ['GET /api/sessions/(\\d+)/prepared-polls', () => []],
    ['GET /api/sessions/(\\d+)/unclear', unclear],
    ['POST /api/sessions/(\\d+)/qr-control', ({enabled}) => step(() => { checkIn = enabled; if (enabled) counted = null; })()],
    ['POST /api/sessions/(\\d+)/headcount', ({people}) => step(() => { counted = people; })()],
    ['POST /api/sessions/(\\d+)/approve', step(() => { approved = true; })],
    ['POST /api/sessions/(\\d+)/reset-attendance', step(() => { came = 0; counted = null; checkIn = true; })],
    ['POST /api/sessions/(\\d+)/slide', ({slide: number}) => step(() => { slide = number; })()],
    ['POST /api/polls/(\\d+)/close', step(() => { polling = false; })]
  ];

  /* ---- The answers of the server. Whatever is not here does not exist in the sample. ---- */
  const ROUTES = [...(staff ? TEACHING : []),
    ['GET /api/health', () => ({ok: true, demo: false, email: false, invites: false, signup: false, gemini: true, zoom: false, version: null})],
    ['GET /api/auth/me', () => ({email: 'sample', name: TEXT.me, role: 'student'})],
    ['GET /api/notifications', () => ({unread_total: 0, unread_by_course: {}, items: []})],
    ['GET /api/email-updates', () => ({available: false, on: true, has_mailbox: false})],
    ['GET /api/join-requests', () => []],
    ['GET /api/courses', () => [{course_id: COURSE, title: TEXT.course, description: '', live: live ? {session_id: LECTURE, title: TEXT.lecture, number: LECTURE} : null}]],
    ['GET /api/assignments', () => [homework()]],
    [`GET /api/courses/${COURSE}`, () => ({course_id: COURSE, title: TEXT.course, description: ''})],
    [`GET /api/courses/${COURSE}/sessions`, () => [lecture(LECTURE), lecture(EARLIER)]],
    [`GET /api/courses/${COURSE}/assignments`, () => [homework()]],
    [`GET /api/courses/${COURSE}/practice`, practice],
    [`GET /api/courses/${COURSE}/practice/chat`, () => chat],
    [`POST /api/courses/${COURSE}/practice/chat`, ({text}) => { chat = {...chat, messages: [...chat.messages, {by_ai: false, text}, {by_ai: true, text: TEXT.tutor}]}; return chat; }],
    [`DELETE /api/courses/${COURSE}/practice/chat`, () => { chat = {...chat, messages: []}; return chat; }],
    [`GET /api/courses/${COURSE}/page`, () => ({can_ask_ai: false, sections: [], published: false, file_name: null, by_ai: false, updated_at: null})],
    ['POST /api/notifications/read-course', () => ({ok: true, updated: 0})],
    ['GET /api/sessions/(\\d+)/status', (_, id) => status(Number(id))],
    ['GET /api/sessions/(\\d+)/summary', (_, id) => ({summary: Number(id) === LECTURE && live ? null : TEXT.summary, transcript_summary: null})],
    ['GET /api/sessions/(\\d+)/unclear', () => ({mine: mine(), can_practice: false})],
    ['GET /api/sessions/(\\d+)/forum', (_, id) => (Number(id) === LECTURE ? forum() : [])],
    ['GET /api/sessions/(\\d+)/polls', (_, id) => (Number(id) === LECTURE ? [{...poll(), my_votes: vote === null ? [] : [vote]}] : [])],
    ['POST /api/attendance/scan', () => { checkedIn = true; return {time: new Date().toISOString(), status: 'ok'}; }],
    ['POST /api/sessions/(\\d+)/lost', ({lost, slide: number, note}) => {
      if (lost) marks.set(number, note ?? marks.get(number) ?? ''); else marks.delete(number);
      return {type: 'lost', slide: number, lost, note: marks.get(number) || null};
    }],
    ['POST /api/sessions/(\\d+)/forum', ({message, slide: number}) => {
      questions.unshift({id: 100 + questions.length, student_name: TEXT.me, mine: true, is_lecturer: false, message, slide: number || null, status: 'unanswered', created_at: new Date().toISOString(), me_too: 0, me_too_mine: false, replies: []});
      return {ok: true};
    }],
    ['POST /api/polls/(\\d+)/vote', ({option, chosen}) => { vote = chosen ? option : null; setTimeout(tell); return {my_votes: vote === null ? [] : [vote], round: 1}; }]
  ].map(([route, answer]) => [new RegExp(`^${route}$`), answer]);
  window.fetch = async (path, {method = 'GET', body} = {}) => {
    const wanted = `${method} ${String(path).split('?')[0]}`;
    for (const [route, answer] of ROUTES) {
      const found = route.exec(wanted);
      if (found) return Response.json(answer(typeof body === 'string' ? JSON.parse(body) : {}, ...found.slice(1)));
    }
    return Response.json({detail: 'This is only a sample course'}, {status: 404});
  };

  const sockets = new Set();
  const tell = () => sockets.forEach(socket => socket.send());
  window.WebSocket = class {
    static OPEN = 1;
    readyState = 1;
    constructor(url) { this.id = Number(/\d+$/.exec(url)[0]); sockets.add(this); setTimeout(() => this.send()); }
    send() { if (sockets.has(this)) this.onmessage?.({data: JSON.stringify(state(this.id))}); }
    close() { sockets.delete(this); this.readyState = 3; }
  };

  /* ---- The slides are drawn here, in the look of the examples ---- */
  function picture(number) {
    const [title, ...lines] = TEXT.slides[number - 1], he = language === 'he', side = he ? 1200 : 80, box = he ? 90 : 890;
    const words = (text, y, size, weight) => `<text x="${side}" y="${y}" font-size="${size}" font-weight="${weight}" fill="#fff" direction="${he ? 'rtl' : 'ltr'}">${text}</text>`;
    const items = {1: ['C', 'B', 'A'], 2: ['B', 'A'], 3: []}[number];
    const stack = items.map((name, index) => `<rect x="${box + 12}" y="${520 - (items.length - 1 - index) * 100}" width="276" height="92" fill="#ffb070"/><text x="${box + 150}" y="${582 - (items.length - 1 - index) * 100}" font-size="46" font-weight="700" fill="#0b2e3a" text-anchor="middle">${name}</text>`).join('');
    const out = number === 2 ? `<g transform="rotate(-7 ${box + 150} 250)"><rect x="${box + 12}" y="200" width="276" height="92" fill="#fff"/><text x="${box + 150}" y="262" font-size="46" font-weight="700" fill="#0b2e3a" text-anchor="middle">C</text></g>` : '';
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720" font-family="Rubik, Assistant, 'Segoe UI', Arial, sans-serif"><rect width="1280" height="720" fill="#0b2e3a"/>${words(title, 150, 62, 700)}${lines.map((line, index) => words(line, 300 + index * 90, 36, 400)).join('')}<path d="M${box} 300V624H${box + 300}V300" fill="none" stroke="#7fd8c0" stroke-width="8"/>${stack}${out}</svg>`;
    return `data:image/svg+xml,${encodeURIComponent(svg)}`;
  }

  /* After the scripts of the app: the two places that would leave the page. */
  addEventListener('DOMContentLoaded', () => {
    window.slideUrl = (_, number) => picture(number);
    window.sure = async () => true;  // there is nothing here to lose, so nothing asks twice
    window.startCameraScanner = () => submitCheckin({sessionId: LECTURE, code: 'QR-12345678', method: 'camera'});
  }, {capture: true, once: true});

  return {COURSE, LECTURE, staff, slides: TEXT.slides.length, tell,
    get came() { return came; }, get votes() { return voted; }, get checkIn() { return checkIn; }, get counted() { return counted; }, get approved() { return approved; }, get polling() { return polling; },
    set(now) {
      ({live, checkedIn, slide, begun, came, votes: voted, checkIn, counted, approved, polling} = {live, checkedIn, slide, begun, came, votes: voted, checkIn, counted, approved, polling: true, ...now});
    }};
})();

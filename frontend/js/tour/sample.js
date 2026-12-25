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
  const language = new URLSearchParams(location.search).get('lang') === 'he' ? 'he' : 'en';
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
      summary: 'A stack works like a pile of plates.\n\n- push puts an item on top.\n- pop takes out the last item that went in.'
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
      summary: 'מחסנית עובדת כמו ערימת צלחות.\n\n- הפעולה push מניחה פריט למעלה.\n- הפעולה pop מוציאה את הפריט שנכנס אחרון.'
    }
  }[language];
  const COURSE = 'SAMPLE-1', LECTURE = 2, EARLIER = 1, POLL = 1, OTHERS = [6, 14];  // how many classmates voted for each option
  const ago = minutes => new Date(Date.now() - minutes * 60000).toISOString();
  const day = days => { const date = new Date(Date.now() + days * 86400000); return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`; };
  const started = ago(12), marks = new Map(), questions = [], answers = new Map();
  let live = true, checkedIn = false, slide = 1, vote = null;

  const homework = () => ({id: 1, title: TEXT.homework, description: TEXT.task, due_date: day(6), has_reference: false, my_submission: null, course_id: COURSE, course_title: TEXT.course});
  const lecture = id => ({id, number: id, course_id: COURSE, title: id === LECTURE ? TEXT.lecture : TEXT.earlier, is_active: id === LECTURE && live, has_summary: id === EARLIER || !live,
    started_at: id === LECTURE ? started : ago(7 * 1440), ended_at: id === LECTURE && live ? null : ago(id === LECTURE ? 1 : 7 * 1440 - 90)});
  const votes = () => OTHERS.map((count, index) => count + (vote === index ? 1 : 0));
  const poll = () => ({poll_id: POLL, question: TEXT.poll, options: TEXT.options, allow_multiple: false, is_active: live, expires_at: null, is_concept: false, round: 1, correct_option: null, slide: 2, both_rounds: null,
    results: live && vote === null ? null : votes(), first_results: null, total_votes: votes().reduce((sum, count) => sum + count, 0), first_total_votes: null, comments_paused: false, comments: []});
  const status = id => {
    const {title, number, is_active, started_at, ended_at} = lecture(id);
    return {session_id: id, course_id: COURSE, course_title: TEXT.course, role: 'student', title, number, is_active, attendance_open: is_active, attendance_approved: !is_active,
      checked_in: checkedIn || !is_active, slide, slide_count: TEXT.slides.length, my_attendance: {said: null, approved: !is_active, exception: null, time: null}, zoom_url: null, started_at, ended_at};
  };
  const state = id => ({type: 'state', ...status(id), slides_rev: 'sample', max_slide: slide, attendance_round: 1, exceptions_rev: '', forum_rev: String(questions.length), summary_rev: String(live), polls: id === LECTURE ? [poll()] : []});
  const forum = () => [...questions, {id: 1, student_name: TEXT.classmate, mine: false, is_lecturer: false, message: TEXT.question, slide: 1, status: 'got_it', created_at: ago(6), me_too: 3, me_too_mine: false,
    replies: [{id: 1, author_name: TEXT.teacher, is_lecturer: true, message: TEXT.answer, created_at: ago(4)}]}];
  const practice = () => {
    const chosen = answers.get(1);
    return {questions: [{id: 1, kind: 'choice', question: TEXT.practice, options: TEXT.choices, source: TEXT.lecture, session_id: LECTURE, slide: 2, by_ai: false, mine: false, solution: null,
      answer: chosen === undefined ? null : {text: null, choice: chosen, result: chosen === 1 ? 'right' : 'wrong', feedback: null}, correct_option: chosen === 1 ? 1 : null}], sources: [], stuck: [], can_create: false, can_ask_ai: false};
  };
  const mine = () => [...marks].map(([number, note]) => ({slide: number, title: TEXT.slides[number - 1][0], note}));

  /* ---- The answers of the server. Whatever is not here does not exist in the sample. ---- */
  const ROUTES = [
    ['GET /api/health', () => ({ok: true, demo: false, email: false, invites: false, signup: false, gemini: true, zoom: false, version: null})],
    ['GET /api/auth/me', () => ({email: 'sample', name: TEXT.me, role: 'student'})],
    ['GET /api/notifications', () => ({unread_total: 0, unread_by_course: {}, items: []})],
    ['GET /api/join-requests', () => []],
    ['GET /api/courses', () => [{course_id: COURSE, title: TEXT.course, description: '', live: live ? {session_id: LECTURE, title: TEXT.lecture, number: LECTURE} : null}]],
    ['GET /api/assignments', () => [homework()]],
    [`GET /api/courses/${COURSE}`, () => ({course_id: COURSE, title: TEXT.course, description: ''})],
    [`GET /api/courses/${COURSE}/sessions`, () => [lecture(LECTURE), lecture(EARLIER)]],
    [`GET /api/courses/${COURSE}/assignments`, () => [homework()]],
    [`GET /api/courses/${COURSE}/practice`, practice],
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
    window.startCameraScanner = () => submitCheckin({sessionId: LECTURE, code: 'QR-12345678', method: 'camera'});
  }, {capture: true, once: true});

  return {COURSE, LECTURE, slides: TEXT.slides.length, tell,
    set({live: isLive = live, checkedIn: inside = checkedIn, slide: number = slide}) { live = isLive; checkedIn = inside; slide = number; }};
})();

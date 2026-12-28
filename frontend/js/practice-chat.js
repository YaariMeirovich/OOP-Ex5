/* The second part of the practice zone: a chat with the AI about anything that is not clear.
   practice.js shows it in place of the questions, and gives it the course and where the student got stuck. */
class PracticeChat {
  // drafts: get() and set(text) of the question that was typed and not sent. changed(): the page may show or hide "New chat".
  constructor(drafts, changed) {
    this.drafts = drafts;
    this.changed = changed;
    this.course = null;
    this.node = makeNode('div', 'pr-chat');
    this.log = makeNode('div', 'chat-log');
    this.log.setAttribute('role', 'log');
    this.log.setAttribute('aria-label', 'The chat with the AI');
    this.log.tabIndex = 0;
    this.error = makeNode('p', 'pr-missing');
    this.error.setAttribute('role', 'alert');
    this.form = this.composer();
    this.hint = makeNode('p', 'sc-hint', 'The AI knows the slides of this course, and it can be wrong. The chat is private: your lecturer does not see it.');
  }

  get path() { return `/api/courses/${encodeURIComponent(this.course)}/practice/chat`; }
  get started() { return Boolean(this.data?.messages.length); }

  forget() {
    this.course = this.data = this.waiting = null;
    this.error.textContent = '';
    this.node.replaceChildren();
  }

  // help: {stuck, sources} of the practice zone, for the first ideas.
  async open(course, help) {
    if (course !== this.course) { this.forget(); this.course = course; this.field.value = this.drafts.get(); this.grow(); }
    this.help = help;
    if (this.waiting) return;
    try {
      const fresh = await api(this.path);
      if (course === this.course && !this.waiting) this.receive(fresh);
    } catch { if (course === this.course && !this.data) this.node.replaceChildren(makeNode('p', 'course-empty', 'Could not load the chat.')); }
  }

  receive(fresh) {
    if (JSON.stringify(fresh) === JSON.stringify(this.data) && this.node.contains(this.log)) return;
    this.data = fresh;
    this.draw();
  }

  /* ---- What is on the screen ---- */
  draw() {
    const {messages, can_ask} = this.data, rows = messages.map(message => this.bubble(message));
    if (this.waiting) rows.push(this.bubble({text: this.waiting}), this.thinking());
    else if (can_ask && messages.length) rows.push(this.ideas(PracticeChat.NEXT));
    this.log.replaceChildren(...rows);
    const parts = rows.length ? [this.log] : can_ask ? [this.welcome()] : [];
    if (can_ask || this.waiting) parts.push(this.error, this.form, this.hint);
    else parts.push(makeNode('p', 'course-empty', 'The chat is not available right now. Try again later.'));
    syncChildren(this.node, parts);  // the field stays in its place, so the keyboard of a phone stays open
    this.showNewest();
    this.changed();
  }

  // The start of the last answer, and not its end, because that is where reading begins.
  showNewest() {
    const last = [...this.log.querySelectorAll('.chat-line')].at(-1);
    if (!last) return;
    const from = last.classList.contains('by-ai') ? last.previousElementSibling || last : last;
    if (getComputedStyle(this.log).overflowY === 'visible') from.scrollIntoView({block: 'start', behavior: 'instant'});  // a phone
    else this.log.scrollTop = from.offsetTop - 8;
  }

  bubble({by_ai, text}) {
    const line = makeNode('div', `chat-line ${by_ai ? 'by-ai' : 'by-me'}`), words = makeNode('div', 'chat-words');
    line.append(makeNode('span', 'sr-file', by_ai ? 'AI' : 'You'), words);
    words.append(...(by_ai ? PracticeChat.formatted(text) : [userText('p', '', text)]));
    return line;
  }

  thinking() {
    const line = makeNode('div', 'chat-line by-ai is-thinking'), words = makeNode('div', 'chat-words'), dots = makeNode('span', 'chat-dots');
    dots.setAttribute('aria-hidden', 'true');
    dots.append(makeNode('i'), makeNode('i'), makeNode('i'));
    words.append(makeNode('span', '', 'The AI is writing…'), dots);
    line.append(words);
    return line;
  }

  welcome() {
    const box = makeNode('div', 'chat-welcome'), first = [], {stuck = [], sources = []} = this.help || {};
    for (const {title, slides} of stuck) for (const {slide} of slides) if (first.length < 2) first.push(`Can you explain slide ${slide} of “${title}”?`);
    if (sources.some(source => source.kind === 'lecture')) first.push('What are the main ideas of the last lecture?');
    first.push('Ask me a short question to check that I understand');
    box.append(makeNode('h3', '', 'What is not clear?'), makeNode('p', '', 'Write a question in your own words, or start with one of these:'), this.ideas(first.slice(0, 3)));
    return box;
  }

  // A press sends the words of the button, in the language of the page.
  ideas(list) {
    const box = makeNode('div', 'chat-ideas');
    box.append(...list.map(text => makeButton('chat-idea', text, () => this.ask(SC_I18N.t(text)))));
    return box;
  }

  composer() {
    const form = makeNode('form', 'chat-form'), field = this.field = makeNode('textarea', 'field-control');
    Object.assign(field, {rows: 1, maxLength: 4000, dir: 'auto', placeholder: 'Write a question…'});
    field.setAttribute('aria-label', 'Your question to the AI');
    field.addEventListener('input', () => { this.drafts.set(field.value); this.error.textContent = ''; this.grow(); });
    // On a computer Enter sends and Shift+Enter starts a line. On a phone Enter is always a new line.
    field.addEventListener('keydown', event => {
      if (event.key !== 'Enter' || event.shiftKey || event.isComposing || matchMedia('(pointer: coarse)').matches) return;
      event.preventDefault();
      form.requestSubmit();
    });
    this.send = makeNode('button', 'btn btn-ink', 'Send');
    this.send.type = 'submit';
    form.append(field, this.send);
    form.addEventListener('submit', event => {
      event.preventDefault();
      if (field.value.trim()) this.ask(field.value.trim(), true); else field.focus();
    });
    return form;
  }
  grow() {
    this.field.style.height = 'auto';
    if (this.field.scrollHeight) this.field.style.height = `${Math.min(this.field.scrollHeight + 4, 180)}px`;
  }

  /* ---- A question ---- */
  async ask(text, typed = false) {
    if (this.waiting) return;
    const course = this.course, clear = () => { this.field.value = ''; this.drafts.set(''); this.grow(); };
    this.waiting = text;
    this.error.textContent = '';
    this.send.disabled = true;
    if (typed) clear();
    this.draw();
    let fresh = null, problem = '';
    try { fresh = await api(this.path, {method: 'POST', json: {text}}); } catch (error) { problem = error.message; }
    this.send.disabled = false;
    if (course !== this.course) return;  // another course, or another person
    this.waiting = null;
    if (fresh) this.data = fresh;
    else {
      // Nothing is lost: the question goes back to the field, unless something new was typed there.
      if (!this.field.value.trim()) { this.field.value = text; this.drafts.set(text); }
      this.error.textContent = problem;
    }
    this.draw();
    this.grow();
    if (matchMedia('(pointer: fine)').matches) focusIfLost(this.field);
  }

  async startAgain() {
    if (this.waiting || !await sure('Start a new chat? The messages here will be deleted.', 'New chat', {danger: true})) return;
    const course = this.course;
    try {
      const fresh = await api(this.path, {method: 'DELETE'});
      if (course === this.course) { this.error.textContent = ''; this.receive(fresh); this.field.focus(); }
    } catch (error) { showToast(error.message, true); }
  }

  /* ---- The words of the AI: paragraphs, code, and the few signs of Markdown that it may still use ---- */
  static formatted(text) {
    return text.split(/```[\w+#-]*[ \t]*\n?([^]*?)(?:```|$)/).flatMap((part, index) => {
      if (index % 2) return part.trim() ? [codeBlock(part.replace(/\s+$/, ''))] : [];
      return part.split(/\n\s*\n/).filter(words => words.trim()).map(words => PracticeChat.paragraph(words.trim()));
    });
  }
  static paragraph(words) {
    const clean = words.replace(/^#{1,6} +/gm, '').replace(/^(\s*)[*-] +/gm, '$1• '), node = userText('p', '', '');
    for (const piece of clean.split(/(`[^`\n]+`|\*\*[^*\n]+\*\*)/)) {
      if (/^`.+`$/.test(piece)) { const code = makeNode('code', '', piece.slice(1, -1)); code.dir = 'ltr'; node.append(code); }
      else if (/^\*\*.+\*\*$/.test(piece)) node.append(makeNode('strong', '', piece.slice(2, -2)));
      else if (piece) node.append(piece.replace(CALL, '\u2066$&\u2069'));
    }
    if (startsWrong(clean)) node.dir = 'rtl';
    return node;
  }
}
// What a student usually asks after an answer.
PracticeChat.NEXT = ['Can you explain it more simply?', 'Can you give an example?', 'Ask me a question about it'];

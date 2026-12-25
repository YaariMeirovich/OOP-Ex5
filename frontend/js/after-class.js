/* The lecturer's page after class: a number on every tab, the class drawn as seats, and all the slides on the wall,
   with the ones that were hard. What stands inside every tab is written by its own file. */
const SCAfter = (function () {
  const SEATS = 60;  // a larger class is drawn as 50 seats, in the right proportion. The exact numbers stand beside them
  let hard = new Map();  // slide: percent of the class

  // Every tab says its result before it is opened. The number is a hint to the eye, and the panel says it in words.
  function figure(tab, text) {
    const button = byId(`tab-${tab}`);
    let node = button.querySelector('.tab-figure');
    if (!node) { node = makeNode('b', 'tab-figure'); node.ariaHidden = 'true'; node.setAttribute('data-no-translate', ''); button.prepend(node); }
    node.textContent = String(text);
  }

  function seats(some, all) {
    const row = makeNode('span', 'seats'), size = all > SEATS ? 50 : all, lit = all > SEATS ? Math.max(some ? 1 : 0, Math.round(some / all * size)) : some;
    row.ariaHidden = 'true';
    row.append(...Array.from({length: size}, (_, index) => makeNode('i', index < lit ? 'on' : '')));
    return row;
  }

  function questions(all, open) {
    figure('forum', all);
    const line = byId('forum-line');
    line.textContent = open ? (open === 1 ? '1 question is waiting for an answer.' : `${open} questions are waiting for an answer.`) : 'Every question has an answer.';
    line.classList.toggle('hidden', !all || currentUser.role !== 'lecturer' || currentSessionIsActive);
  }

  // A small picture of a slide. The address is known only when the lecture is connected.
  function thumbnail(number) {
    const image = makeNode('img');
    Object.assign(image, {alt: '', loading: 'lazy', decoding: 'async'});
    image.dataset.thumb = number;
    const url = SCLive.picture(number);
    if (url) image.src = url;
    return image;
  }

  function marked(data) {
    hard = new Map(data.slides.filter(row => row.slide && row.students).map(row => [row.slide, row.percent]));
    figure('unclear', `${Math.max(0, ...hard.values())}%`);
    drawStrip();
  }
  function drawStrip() {
    const {slide: now, slideCount} = SCLive.view(), stage = byId('live-stage');
    let strip = stage.querySelector('.slide-strip');
    if (!byId('session-view-section').classList.contains('after-class') || slideCount < 2) { strip?.remove(); return; }
    if (!strip) { strip = makeNode('nav', 'slide-strip'); strip.setAttribute('aria-label', 'All the slides'); stage.append(strip); }
    if (strip.childElementCount !== slideCount) strip.replaceChildren(...Array.from({length: slideCount}, (_, index) => {
      const key = makeButton('strip-slide', '', () => SCLive.show(index + 1));
      key.append(thumbnail(index + 1), numberText('span', 'strip-number', index + 1));
      return key;
    }));
    [...strip.children].forEach((key, index) => {
      const number = index + 1, percent = hard.get(number);
      if (number === now) key.setAttribute('aria-current', 'true'); else key.removeAttribute('aria-current');
      key.setAttribute('aria-label', percent ? `Slide ${number}, ${percent}% did not understand` : `Slide ${number}`);
      key.querySelector('.strip-hard')?.remove();
      if (percent) key.append(numberText('b', 'strip-hard', `${percent}%`));
    });
  }

  document.addEventListener('sc:leave', () => { hard = new Map(); document.querySelectorAll('.tab-figure').forEach(node => node.remove()); });
  document.addEventListener('sc:state', ({detail: {state}}) => {
    if (state.is_active) return;
    document.querySelectorAll('#session-view-section img[data-thumb]').forEach(image => {
      const url = SCLive.picture(Number(image.dataset.thumb));
      if (url && image.getAttribute('src') !== url) image.src = url;
    });
    drawStrip();
  });
  document.addEventListener('sc:view', drawStrip);
  return {figure, seats, questions, thumbnail, marked};
}());

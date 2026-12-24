/* Shared by the lecture page (runner.js) and the projector: the names of the parts and one clock. */
const PART_NAMES = {talk: 'Talk', task: 'Task', question: 'Question', break: 'Break'};
const hasClock = part => Boolean(part && (part.kind === 'task' || part.kind === 'break'));

/* One clock on every screen: the server sends the seconds that are left, and this computer only counts down.
   So a wrong clock on a phone does not matter, and a new state after a break in the connection corrects it. */
function partClock() {
  let id = null, zero = 0, began = 0;
  return {
    set(part) {
      const now = performance.now(), end = now + (part?.seconds_left || 0) * 1000;
      if (part?.id !== id || Math.abs(end - zero) > 1500) zero = end;
      if (part?.id !== id) began = now - (part?.seconds_in || 0) * 1000;
      id = part ? part.id : null;
    },
    left: () => Math.max(0, Math.ceil((zero - performance.now()) / 1000)),
    minutesIn: () => Math.floor((performance.now() - began) / 60000),
    text() { const left = this.left(); return `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`; }
  };
}
/* For screen readers: the start, the last minute, more time and the end. Not every second.
   before = the stage that was said last for this part, or null on a page that just met it (perhaps in the middle). */
const clockStage = (part, left) => (!hasClock(part) ? 'open' : left <= 0 ? 'up' : left <= 60 ? 'last' : 'running');
function clockWords(part, left, before, moreTime) {
  const stage = clockStage(part, left), rest = part.kind === 'break';
  if (stage === 'open') return part.kind === 'question' ? 'A question is open' : 'The next part has started';
  if (moreTime) return 'More time was added';
  if (stage === 'up') return 'Time is up';
  if (before) return stage === 'last' ? 'One minute left' : 'More time was added';
  if (part.seconds_in < 10) return rest ? 'The break has started' : 'A new task has started';
  if (stage === 'last') return 'Less than a minute left';
  return rest ? 'It is a break now' : 'A task is running';
}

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
/* For screen readers: the start, the last minute and the end. Not every second. */
function clockWords(part, left) {
  if (!part) return '';
  if (!hasClock(part)) return part.kind === 'question' ? 'A question is open' : 'The next part has started';
  if (left <= 0) return 'Time is up';
  return left <= 60 ? 'One minute left' : part.kind === 'break' ? 'The break has started' : 'A new task has started';
}

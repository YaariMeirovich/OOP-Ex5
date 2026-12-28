/* Three photo steps, used by the lecturer page and by the phone page.
   They are three views of the same room and not three parts of it, so one photo is enough. */
const PHOTO_STEPS = ['Front', 'Left side', 'Right side'];
const PHOTO_TYPES = ['image/jpeg', 'image/png', 'image/webp'], MAX_PHOTO_BYTES = 12 * 1024 * 1024;

// takePhoto(step) is optional: without it the file button also offers the phone's camera.
function createPhotoSteps(list, {takePhoto = null, changed, problem}) {
  let photos = [null, null, null], locked = false;  // each: {file, url, count, scanned}
  const button = (className, text, action) => { const b = makeNode('button', className, text); b.type = 'button'; b.disabled = locked; b.onclick = action; return b; };
  const forgetCounts = () => photos.forEach(photo => { if (photo) photo.count = null; });  // they belonged to the previous set

  const steps = {
    chosen: () => photos.filter(Boolean),
    choose: index => list.querySelectorAll('input')[index].click(),
    set(index, file) {
      if (locked || !file) return;
      if (!PHOTO_TYPES.includes(file.type)) return problem('Use JPEG, PNG or WebP photos');
      if (file.size > MAX_PHOTO_BYTES) return problem('Use a photo under 12 MB.');
      problem('');
      if (photos[index]) URL.revokeObjectURL(photos[index].url);
      photos[index] = {file, url: URL.createObjectURL(file), count: null};
      forgetCounts();
      render();
    },
    remove(index) { URL.revokeObjectURL(photos[index].url); photos[index] = null; forgetCounts(); render(); },
    clear() { steps.chosen().forEach(photo => URL.revokeObjectURL(photo.url)); photos = [null, null, null]; render(); },
    // The photos of a smart scan take the place of everything that was chosen before.
    fill(files) {
      steps.clear();
      photos = photos.map((none, i) => (files[i] ? {file: files[i], url: URL.createObjectURL(files[i]), count: null, scanned: true} : null));
      render();
    },
    lock(value) { locked = value; render(); },
    showCounts(counts) { steps.chosen().forEach((photo, i) => { photo.count = counts[i]; }); render(); }
  };

  function render() {
    const scanned = photos.some(photo => photo?.scanned);  // photos of a smart scan have no known side, so all are only numbered
    list.replaceChildren(...PHOTO_STEPS.map((name, index) => {
      const photo = photos[index], item = makeNode('li', `photo-step${photo ? ' filled' : ''}`);
      const title = makeNode('strong', '', scanned ? `Photo ${index + 1}` : name);
      const picture = photo ? makeNode('img') : makeNode('span', 'photo-step-number', String(index + 1));
      if (photo) { picture.src = photo.url; picture.alt = ''; }
      const text = makeNode('div', 'photo-step-text');
      text.append(title, makeNode('span', '', 'Each photo must show the whole room'));
      if (photo && photo.count !== null) text.append(makeNode('b', '', `Estimate: ${photo.count}`));
      const input = makeNode('input', 'sr-file');
      input.type = 'file'; input.accept = PHOTO_TYPES.join(); input.tabIndex = -1; input.setAttribute('aria-hidden', 'true');
      input.onchange = () => steps.set(index, input.files[0]);
      const actions = makeNode('div', 'photo-step-actions');
      if (photo) actions.append(button('btn btn-quiet btn-sm row-remove', 'Remove', () => steps.remove(index)));
      else {
        if (takePhoto) actions.append(button('btn btn-quiet btn-sm', 'Take photo', () => takePhoto(index)));
        actions.append(button('btn btn-quiet btn-sm', takePhoto ? 'Choose photo' : 'Add photo', () => input.click()));
      }
      // A photo can also be dropped on its step.
      item.ondragover = event => { event.preventDefault(); item.classList.add('dragging'); };
      item.ondragleave = () => item.classList.remove('dragging');
      item.ondrop = event => { event.preventDefault(); item.classList.remove('dragging'); steps.set(index, event.dataTransfer.files[0]); };
      item.append(picture, text, actions, input);
      return item;
    }));
    changed();
  }
  return steps;
}

// Only numbers: the server does not know from which side a photo was taken.
const photoCountsText = counts => counts.map((n, i) => `Photo ${i + 1}: ${n}`).join(' · ');

// The numbers are compared and never added. photo: {counts, median, min, max, disagree}
function photoVerdict(photo) {
  return photo.disagree ? '⚠ The photos disagree. Count by hand.'
    : photo.counts.length === 1 ? 'One photo only, so there is nothing to compare it with. Count by hand to check it.'
      : 'The photos are close to each other. They can still miss people, so count by hand.';
}

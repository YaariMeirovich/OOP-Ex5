/* The photo of the class that is chosen as a file, used by the lecturer page and by the phone page. */
const PHOTO_TYPES = ['image/jpeg', 'image/png', 'image/webp'], MAX_PHOTO_BYTES = 12 * 1024 * 1024;

// takePhoto() is optional: without it the file button also offers the phone's camera. canTake() says whether to show its button now.
function createClassPhoto(box, {takePhoto = null, canTake = () => Boolean(takePhoto), changed, problem}) {
  let photo = null, locked = false;  // photo: {file, url, points}
  const button = (className, text, action) => { const b = makeNode('button', className, text); b.type = 'button'; b.disabled = locked; b.onclick = action; return b; };
  const forget = () => { if (photo) URL.revokeObjectURL(photo.url); photo = null; };

  const chosen = {
    get file() { return photo?.file ?? null; },
    choose: () => box.querySelector('input').click(),
    set(file) {
      if (locked || !file) return;
      if (!PHOTO_TYPES.includes(file.type)) return problem('Use JPEG, PNG or WebP photos');
      if (file.size > MAX_PHOTO_BYTES) return problem('Use a photo under 12 MB.');
      problem('');
      forget();
      photo = {file, url: URL.createObjectURL(file), points: null};
      render();
    },
    clear() { forget(); render(); },
    lock(value) { locked = value; render(); },
    showPoints(points) { if (photo) photo.points = points; render(); },
    render
  };

  function render() {
    box.classList.toggle('filled', Boolean(photo));
    const input = makeNode('input', 'sr-file'), actions = makeNode('div', 'photo-step-actions');
    input.type = 'file'; input.accept = PHOTO_TYPES.join(); input.tabIndex = -1; input.setAttribute('aria-hidden', 'true');
    input.onchange = () => chosen.set(input.files[0]);
    if (photo) actions.append(button('btn btn-quiet btn-sm row-remove', 'Remove', chosen.clear));
    else {
      if (takePhoto && canTake()) actions.append(button('btn btn-quiet btn-sm', 'Take photo', takePhoto));
      actions.append(button('btn btn-quiet btn-sm', 'Choose a photo file', () => input.click()));
    }
    const parts = [actions, input];
    if (photo?.points) parts.unshift(countedPicture(photo.url, photo.points));
    else if (photo) { const picture = makeNode('img'); picture.src = photo.url; picture.alt = ''; parts.unshift(picture); }
    box.replaceChildren(...parts.flat());
    changed();
  }
  // A photo can also be dropped here.
  box.ondragover = event => { event.preventDefault(); box.classList.add('dragging'); };
  box.ondragleave = () => box.classList.remove('dragging');
  box.ondrop = event => { event.preventDefault(); box.classList.remove('dragging'); chosen.set(event.dataTransfer.files[0]); };
  return chosen;
}

// The photo with a dot on everyone who was counted, so the lecturer sees who was missed. points: [x, y] in thousandths of the picture.
function countedPicture(url, points) {
  const figure = makeNode('figure', 'counted'), image = makeNode('img');
  image.src = url; image.alt = 'The photo with a dot on everyone who was counted';
  figure.append(image, ...(points || []).map(([x, y]) => {
    const dot = makeNode('i');
    dot.style.left = `${x / 10}%`; dot.style.top = `${y / 10}%`;
    return dot;
  }));
  return [figure, makeNode('p', 'sc-hint', 'A dot marks everyone who was counted. Look for people without a dot.')];
}

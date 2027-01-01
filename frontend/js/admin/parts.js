/* The admin portal: calls to the server, small page elements, messages and windows. dom.js and i18n.js load before this. */

const Admin = {me: null};

/* Every answer comes from /api/admin, which checks the administrator again. An ended sign-in returns to the sign-in page. */
Admin.api = async (path, {method = 'GET', json, form} = {}) => {
  const options = {method, cache: 'no-store'};
  if (json !== undefined) { options.body = JSON.stringify(json); options.headers = {'Content-Type': 'application/json'}; }
  if (form) options.body = form;
  let response;
  try { response = await fetch(`/api/admin${path}`, options); }
  catch (e) { throw new Error('Unable to reach SmartClass. Please try again.'); }
  if (response.ok) return response.headers.get('content-type')?.includes('json') ? response.json() : response;
  const {detail} = await response.json().catch(() => ({}));
  if (response.status === 401 || response.status === 403) {
    if (document.querySelector('dialog[open]')) throw new Error('Your sign-in ended. Sign in again in another tab, then come back and press the button once more');  // nothing that was typed is lost
    location.replace('/');  // the sign-in page says why: see restoreAdmin() in sign-in.js
    return new Promise(() => {});
  }
  const text = typeof detail === 'string' ? detail : detail?.message;
  throw Object.assign(new Error(text || (response.status === 413 ? 'The file is too large. Split it into smaller files' : response.status >= 500 ? 'Something went wrong on the server. Please try again.'
    : 'Please check what you entered and try again.')), {code: detail?.code});
};

Admin.download = async (button, path, name) => {
  button.disabled = true;
  try {
    const link = Object.assign(document.createElement('a'), {href: URL.createObjectURL(await (await Admin.api(path)).blob()), download: name});
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
  } catch (error) { Admin.toast(error.message, true); } finally { button.disabled = false; }
};

/* ---- Page elements ---- */
const ICONS = {
  plus: 'M12 5v14M5 12h14', search: 'M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13ZM15.5 15.5 20 20', edit: 'M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4',
  off: 'M12 3.5V12M7 6.5a7.5 7.5 0 1 0 10 0', on: 'M5 12.5l4.5 4.5L19 7.5', up: 'M12 19V6M6.5 11 12 5.5 17.5 11', down: 'M12 5v13M6.5 13l5.5 5.5 5.5-5.5',
  upload: 'M12 16V4M7 9l5-5 5 5M4 16v4h16v-4', download: 'M12 4v12M7 11l5 5 5-5M4 16v4h16v-4', next: 'M9 5l7 7-7 7', before: 'M15 5l-7 7 7 7', refresh: 'M19.5 12a7.5 7.5 0 1 1-2.200-5.300M19.5 4v4h-4',
};
Admin.icon = (name, flips = false) => {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), path = document.createElementNS(svg.namespaceURI, 'path');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  if (flips) svg.classList.add('flips');
  path.setAttribute('d', ICONS[name]);
  svg.append(path);
  return svg;
};
/* Admin.el('div', {class: 'x', onclick: f}, child, 'text') */
Admin.el = (tag, options = {}, ...children) => {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(options)) {
    if (value === undefined || value === null || value === false) continue;
    if (name.startsWith('on')) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value === true ? '' : value);
  }
  node.append(...children.filter(child => child !== null && child !== undefined && child !== false && child !== ''));
  return node;
};
Admin.button = (text, {icon, kind = '', label, ...options} = {}) =>
  Admin.el('button', {type: 'button', class: `btn ${kind}`, 'aria-label': label, title: kind.startsWith('row') && text, ...options}, icon && Admin.icon(icon), Admin.el('span', {}, text));
Admin.name = (text, tag = 'span', className = '') => userText(tag, className, text);  // never translated
Admin.email = text => { const node = userText('span', 'email', text); node.dir = 'ltr'; return node; };
Admin.date = value => value ? new Date(value).toLocaleDateString(pageLocale(), {day: 'numeric', month: 'short', year: 'numeric'}) : '';
Admin.fixed = (text, className = '') => { const node = makeNode('span', className, text); node.setAttribute('data-no-translate', ''); return node; };

const STATES = {active: 'Active', disabled: 'Disabled', institution_off: 'Institution disabled', no_institution: 'No institution'};
Admin.state = state => Admin.el('span', {class: `state ${state}`}, Admin.el('i', {'aria-hidden': 'true'}), Admin.el('span', {}, STATES[state]));
Admin.role = role => Admin.el('span', {class: `role ${role}`}, role === 'lecturer' ? 'Lecturer' : 'Student');

let toastTimer = null;
Admin.toast = (message, isError = false) => {
  const node = byId('toast');
  node.textContent = message;
  node.className = isError ? 'show error' : 'show';
  // A message must be above an open window, which the browser draws over everything else.
  (document.querySelector('dialog[open]') || document.body).append(node);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { node.className = ''; }, isError ? 7000 : 3800);
};

/* ---- Windows. <dialog> keeps the keyboard inside, closes with Escape and gives the focus back. ---- */
Admin.window = ({title, about = '', wide = false, body, foot = []}) => {
  const heading = Admin.el('h2', {id: 'window-title'}, title);
  const dialog = Admin.el('dialog', {class: wide ? 'window wide' : 'window', 'aria-labelledby': 'window-title'},
    Admin.el('header', {}, heading, Admin.el('button', {type: 'button', class: 'icon-btn', 'aria-label': 'Close', onclick: () => dialog.close()}, Admin.fixed('×'))),
    Admin.el('div', {class: 'window-body'}, about && Admin.el('p', {class: 'about'}, about), body),
    foot.length > 0 && Admin.el('footer', {}, ...foot));
  const opener = document.activeElement;
  dialog.addEventListener('close', () => {
    if (dialog.contains(byId('toast'))) document.body.append(byId('toast'));
    dialog.remove();
    if (opener?.isConnected) opener.focus(); else byId('page').focus({preventScroll: true});
  });
  document.body.append(dialog);
  dialog.showModal();
  return dialog;
};

// The reason stands in the window. When it was closed before the answer came, the reason still has to be seen.
Admin.refused = (dialog, problem, {message}) => {
  if (!dialog.isConnected) return Admin.toast(message, true);
  problem.textContent = message;
  problem.scrollIntoView({block: 'nearest'});
};

/* A window with fields. fields: [{name, label, hint, value, choices, type, required, locked}]
   save(values, again) may throw: then the window stays open with everything that was typed, and the reason above the buttons. */
Admin.form = ({title, about, fields, submit, again, save}) => {
  const inputs = {};
  const rows = fields.map(field => {
    const id = `field-${field.name}`;
    let input;
    if (field.type === 'roles') {
      input = Admin.el('div', {class: 'choice', role: 'radiogroup', 'aria-labelledby': `${id}-label`}, ...field.choices.map(([value, text]) =>
        Admin.el('label', {}, Admin.el('input', {type: 'radio', name: field.name, value, checked: value === field.value, required: true, disabled: field.locked}), Admin.el('span', {}, text))));
      inputs[field.name] = () => input.querySelector('input:checked')?.value;
    } else if (field.type === 'check') {
      input = Admin.el('input', {id, type: 'checkbox', checked: field.value});
      inputs[field.name] = () => input.checked;
      return Admin.el('div', {class: 'field check'}, Admin.el('label', {}, input, Admin.el('span', {}, field.label)), field.hint && Admin.el('small', {}, field.hint));
    } else {
      if (field.choices) {
        input = Admin.el('select', {id, required: field.required, disabled: field.locked}, ...field.choices.map(([value, text, isWord]) => {
          const option = Admin.el('option', {value, selected: String(value) === String(field.value ?? '')}, text);
          if (!isWord) option.setAttribute('data-no-translate', '');
          return option;
        }));
      } else input = Admin.el('input', {id, type: field.type || 'text', maxlength: field.max, required: field.required, dir: field.type === 'email' ? 'ltr' : 'auto', placeholder: field.placeholder, autocomplete: 'off', spellcheck: 'false', disabled: field.locked, 'aria-describedby': field.hint ? `${id}-hint` : undefined});
      if (!field.choices) input.value = field.value ?? '';
      inputs[field.name] = () => input.value.trim();
    }
    return Admin.el('div', {class: 'field'},
      Admin.el(field.type === 'roles' ? 'span' : 'label', field.type === 'roles' ? {id: `${id}-label`, class: 'label'} : {for: id}, field.label, !field.required && !field.locked && !field.plain && Admin.el('em', {}, '(optional)')),
      input, field.hint && Admin.el('small', {id: `${id}-hint`}, field.hint));
  });
  const problem = Admin.el('p', {class: 'problem', role: 'alert'});
  const form = Admin.el('form', {novalidate: true}, ...rows, problem);
  const main = Admin.el('button', {type: 'button', class: 'btn main'}, Admin.el('span', {}, submit));
  const more = again && Admin.button(again, {});
  const dialog = Admin.window({title, about, body: form, foot: [main, more, Admin.button('Cancel', {kind: 'plain', onclick: () => dialog.close()})].filter(Boolean)});
  let busy = false;
  const send = async another => {
    if (busy) return;
    problem.textContent = '';
    form.querySelectorAll('[aria-invalid]').forEach(node => node.removeAttribute('aria-invalid'));
    form.querySelectorAll('input:not([type=radio], [type=checkbox])').forEach(input => { input.value = input.value.trim(); });  // only spaces is an empty field
    const wrong = [...form.elements].find(node => !node.checkValidity());
    if (wrong) {
      wrong.setAttribute('aria-invalid', 'true');
      problem.textContent = wrong.type === 'email' && wrong.value ? 'This is not a full email address' : 'Fill in the marked field';
      return wrong.focus();
    }
    busy = main.disabled = true;
    if (more) more.disabled = true;
    try { await save(Object.fromEntries(Object.entries(inputs).map(([name, read]) => [name, read()])), another); if (!another) dialog.close(); }
    catch (error) { Admin.refused(dialog, problem, error); }
    finally { busy = main.disabled = false; if (more) more.disabled = false; }
  };
  main.addEventListener('click', () => send(false));
  more?.addEventListener('click', () => send(true));
  form.addEventListener('submit', event => event.preventDefault());
  form.addEventListener('keydown', event => { if (event.key === 'Enter' && event.target.matches('input') && !event.repeat) { event.preventDefault(); send(false); } });
  form.querySelector('input:not([type=radio]):not(:disabled), select:not(:disabled)')?.focus();
  return {dialog, form};
};

/* A question before a change of somebody's access. The keyboard starts at "Cancel". action() may throw. */
Admin.confirm = ({title, who, lines, yes, danger = true, action}) => {
  const problem = Admin.el('p', {class: 'problem', role: 'alert'}), cancel = Admin.button('Cancel', {kind: 'plain', onclick: () => dialog.close()});
  const button = Admin.button(yes, {kind: danger ? 'danger' : 'main', onclick: async () => {
    button.disabled = true;
    problem.textContent = '';
    try { await action(); dialog.close(); } catch (error) { Admin.refused(dialog, problem, error); } finally { button.disabled = false; }
  }});
  const dialog = Admin.window({title, body: Admin.el('div', {class: 'question'}, who, ...lines.map(line => Admin.el('p', {}, line)), problem), foot: [button, cancel]});
  dialog.setAttribute('role', 'alertdialog');
  cancel.focus();
};

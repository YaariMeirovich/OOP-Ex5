/* The pages of the portal, the menu and the address bar. This file starts everything. */

(() => {
  const {el, api} = Admin;
  const page = byId('page');
  let turn = 0;

  const head = (title, about, ...actions) => el('header', {class: 'page-head'}, el('div', {}, title, about && el('p', {class: 'page-about'}, about)), el('div', {class: 'page-actions'}, ...actions));
  const h1 = text => el('h1', {}, text);

  /* SUPER_ADMIN_NAME can hold two names, "Hebrew|English" */
  const myName = () => { const names = Admin.me.name.split('|'); return (document.documentElement.lang === 'he' ? names[0] : names.at(-1)).trim(); };

  /* ---- Overview ---- */
  async function overview() {
    const name = myName();
    const title = name ? el('h1', {}, el('span', {}, 'Welcome,'), ' ', Admin.name(name)) : h1('Welcome');
    const cards = [['institutions', 'Active institutions'], ['lecturers', 'Active lecturers'], ['students', 'Active students'], ['people', 'Total active users']]
      .map(([key, text]) => [key, Admin.fixed('–', 'figure'), text]);
    const notice = el('p', {class: 'notice', hidden: true});
    const list = Admin.institutions.list({onChange: () => numbers()});
    async function numbers() {
      const data = await api('/overview').catch(error => { Admin.toast(error.message, true); });
      if (!data) return;
      cards.forEach(([key, node]) => { node.textContent = data[key].toLocaleString(pageLocale()); });
      notice.hidden = !data.unassigned;
      notice.replaceChildren(el('span', {}, data.managed_access ? `Users without an institution, who cannot sign in: ${data.unassigned}` : `Users without an institution: ${data.unassigned}`),
        el('a', {href: '/admin/users?tab=unassigned', 'data-go': true}, 'Review them'));
    }
    page.replaceChildren(head(title, 'Manage institutions and users',
      Admin.button('Add user', {icon: 'plus', kind: 'main', onclick: () => Admin.users.add({}, list.changed)}),
      Admin.button('Add institution', {icon: 'plus', onclick: () => Admin.institutions.add(list.changed)})),
    el('dl', {class: 'figures'}, ...cards.map(([, node, text]) => el('div', {}, el('dt', {}, text), el('dd', {}, node)))), notice,
    el('div', {class: 'section-head'}, el('h2', {}, 'Institutions'), el('a', {href: '/admin/users', 'data-go': true, class: 'btn'}, 'View all users')), list.node);
    await Promise.all([numbers(), list.load()]);
  }

  /* ---- Institutions ---- */
  async function institutions() {
    const list = Admin.institutions.list();
    page.replaceChildren(head(h1('Institutions'), 'Open an institution to manage its lecturers and students.', Admin.button('Add institution', {icon: 'plus', kind: 'main', onclick: () => Admin.institutions.add(list.changed)})), list.node);
    await list.load();
  }
  async function institution(id) {
    const mine = turn;
    const crumbs = el('nav', {class: 'crumbs', 'aria-label': 'Where you are'}, el('a', {href: '/admin/institutions', 'data-go': true}, 'Institutions'), Admin.fixed('/'));
    let data;
    try { data = await api(`/institutions/${id}`); } catch (error) {
      if (mine === turn) page.replaceChildren(crumbs, el('div', {class: 'message'}, el('strong', {}, error.message), Admin.button('Try again', {icon: 'refresh', onclick: show})));
      return;
    }
    if (mine !== turn) return;
    const top = el('div');
    crumbs.append(Admin.name(data.name, 'b'));
    const draw = now => {
      data = now;
      crumbs.lastChild.replaceWith(Admin.name(data.name, 'b'));
      const other = [data.english_name !== data.name && data.english_name, data.short_name].filter(Boolean);
      top.replaceChildren(head(el('div', {class: 'title-line'}, Admin.name(data.name, 'h1'), Admin.state(data.active ? 'active' : 'disabled')), other.length ? el('span', {class: 'other-names'}, ...other.map(text => Admin.name(text))) : '',
        ...(data.active ? [Admin.button('Add user', {icon: 'plus', kind: 'main', onclick: () => users.add()})] : []), ...Admin.institutions.buttons(data, saved => { if (saved.active !== data.active) show(); else draw(saved); }, false)),
      data.active ? '' : el('p', {class: 'notice off'}, 'This institution is disabled, so its users cannot sign in.'));
    };
    const users = Admin.users.list({institution: data, onChange: () => api(`/institutions/${id}`).then(draw).catch(error => Admin.toast(error.message, true))});
    draw(data);
    page.replaceChildren(crumbs, top, users.node);
    await users.load();
  }

  /* ---- Users and activity ---- */
  async function people() {
    const mine = turn, choices = await api('/institutions/choices').catch(() => []);
    if (mine !== turn) return;
    const users = Admin.users.list({choices});
    page.replaceChildren(head(h1('Users'), 'Lecturers and students of all the institutions.', Admin.button('Add user', {icon: 'plus', kind: 'main', onclick: () => users.add()})), users.node);
    if (new URLSearchParams(location.search).get('tab') === 'unassigned') users.open('unassigned'); else await users.load();
  }
  const ACTIONS = {
    institution_added: 'Institution added', institution_edited: 'Institution edited', institution_renamed: 'Institution renamed', institution_deactivated: 'Institution was disabled', institution_reactivated: 'Institution reactivated',
    user_added: 'User added', user_edited: 'User edited', user_deactivated: 'User disabled', user_reactivated: 'User reactivated', user_assigned: 'Institution changed', csv_imported: 'CSV import',
  };
  const CHANGED = {name: 'Name changed', email: 'Email changed', role: 'Role changed', 'email, role': 'Email and role changed'};
  function detailOf({action, detail}) {
    if (action === 'user_edited') return CHANGED[detail] || '';
    if (action === 'csv_imported') return `Users added: ${detail}`;
    if (action === 'institution_deactivated' || action === 'institution_reactivated') return `Users of the institution: ${detail}`;
    if (!detail) return '';
    const [before, after] = detail.split(' → ').map(name => name === '-' ? el('span', {class: 'none'}, 'Not assigned') : Admin.name(name));
    return el('span', {class: 'move'}, before, Admin.icon('next', true), el('span', {class: 'unseen'}, 'changed to'), after);
  }
  async function activity() {
    const list = Admin.list({
      url: () => '/activity', params: {page: 1}, label: 'Activity Log',
      columns: [{title: 'Time', className: 'date'}, {title: 'Action', className: 'lead'}, {title: 'User', className: 'person'}, {title: 'Institution', className: 'place'}, {title: 'Details', className: 'detail'}],
      row: item => [Admin.fixed(new Date(item.at).toLocaleString(pageLocale(), {day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23'})), el('strong', {}, ACTIONS[item.action] || item.action),
        item.user ? [Admin.name(item.user.name), Admin.email(item.user.email)] : '', item.institution ? el('a', {href: `/admin/institutions/${item.institution.id}`, 'data-go': true}, Admin.name(item.institution.name)) : '', detailOf(item)],
      empty: () => [el('strong', {}, 'No activity yet'), el('p', {}, 'Every change you make in the admin console is listed here.')],
    });
    page.replaceChildren(head(h1('Activity Log'), 'Every change that was made in the admin console, newest first.'), list.node);
    await list.load();
  }

  /* ---- The address, the menu and the language ---- */
  const ROUTES = [[/^\/admin\/?$/, overview, 'overview'], [/^\/admin\/institutions\/?$/, institutions, 'institutions'], [/^\/admin\/institutions\/(\d+)$/, institution, 'institutions'],
    [/^\/admin\/users\/?$/, people, 'users'], [/^\/admin\/activity\/?$/, activity, 'activity']];
  function show() {
    turn++;
    byId('who-name').textContent = myName();
    const [pattern, open, name] = ROUTES.find(([route]) => route.test(location.pathname)) || ROUTES[0];
    document.querySelectorAll('.side nav a').forEach(link => { if (link.dataset.page === name) link.setAttribute('aria-current', 'page'); else link.removeAttribute('aria-current'); });
    return open(location.pathname.match(pattern)?.[1]);
  }
  async function go(address) {
    if (!Admin.me) return location.assign(address);  // the portal could not start, so the menu tries again
    history.pushState(null, '', address);
    menu(false);
    await show();
    scrollTo(0, 0);
    page.focus({preventScroll: true});
  }
  function menu(open) {
    const was = document.body.classList.contains('menu');
    document.body.classList.toggle('menu', open);
    byId('shade').hidden = !open;
    page.inert = open;
    byId('menu-open').setAttribute('aria-expanded', String(open));
    if (open) byId('side').querySelector('a').focus(); else if (was) byId('menu-open').focus();
  }
  document.addEventListener('click', event => {
    const link = event.target.closest('a[data-go], .side nav a');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.button) return;
    event.preventDefault();
    go(link.getAttribute('href'));
  });
  addEventListener('popstate', () => { document.querySelector('dialog[open]')?.close(); show(); });
  byId('menu-open').addEventListener('click', () => menu(!document.body.classList.contains('menu')));
  byId('shade').addEventListener('click', () => menu(false));
  document.addEventListener('keydown', event => { if (event.key === 'Escape' && document.body.classList.contains('menu')) menu(false); });
  document.querySelectorAll('.lang-toggle').forEach(button => button.addEventListener('click', () => { SC_I18N.toggle(); if (Admin.me) show(); }));  // drawn again: dates have words
  byId('sign-out').addEventListener('click', async () => {
    try { await api('/logout', {method: 'POST'}); } catch (error) { return Admin.toast(error.message, true); }
    try { ['smartclass-signed-in', 'smartclass-admin'].forEach(name => localStorage.removeItem(name)); } catch (e) {}
    location.replace('/');
  });
  byId('workspace').addEventListener('click', async () => {
    try { await api('/workspace', {method: 'POST'}); } catch (error) { return Admin.toast(error.message, true); }
    try { localStorage.setItem('smartclass-signed-in', '1'); } catch (e) {}
    location.assign('/');
  });

  document.addEventListener('DOMContentLoaded', async () => {
    try { Admin.me = await api('/me'); } catch (error) {
      document.body.classList.remove('opening');
      return page.replaceChildren(el('div', {class: 'message'}, el('strong', {}, error.message), Admin.button('Try again', {icon: 'refresh', onclick: () => location.reload()})));
    }
    try { localStorage.setItem('smartclass-admin', '1'); } catch (e) {}
    byId('who-email').textContent = Admin.me.email;
    byId('workspace').hidden = !Admin.me.workspace;
    document.body.classList.remove('opening');
    show();
  });
})();

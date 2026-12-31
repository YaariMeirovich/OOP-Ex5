/* One list of the portal: search, choices, a table that sorts, pages, and what to say when it is empty or cannot load.
   The server searches, sorts and cuts the pages, so the browser never holds everybody. */

Admin.list = ({url, params, columns, row, empty, nothing, label, onLoad, tools = [], filters = [], searchLabel}) => {
  const {el} = Admin;
  let turn = 0, timer = null;
  const search = searchLabel && el('input', {type: 'search', placeholder: searchLabel, 'aria-label': searchLabel, dir: 'auto', maxlength: 100, autocomplete: 'off'});
  const selects = filters.map(({name, label: text, choices}) => {
    const select = el('select', {'aria-label': text, onchange: () => { params[name] = select.value; params.page = 1; load(); }}, ...choices.map(([value, words, isName]) => {
      const option = el('option', {value, selected: String(params[name] ?? '') === String(value)}, words);
      if (isName) option.setAttribute('data-no-translate', '');
      return option;
    }));
    return select;
  });
  const clear = Admin.button('Clear filters', {kind: 'plain', onclick: () => reset()});
  const refresh = el('button', {type: 'button', class: 'icon-btn', 'aria-label': 'Refresh', title: 'Refresh', onclick: () => load()}, Admin.icon('refresh'));
  const heads = columns.map(({title, sort, className, hidden}) => {
    const cell = el('th', {scope: 'col', class: className});
    if (!sort) { cell.append(hidden ? el('span', {class: 'unseen'}, title) : title); return cell; }
    cell.append(el('button', {type: 'button', onclick: () => {
      params.down = params.sort === sort ? !params.down : false;
      params.sort = sort; params.page = 1;
      load();
    }}, el('span', {}, title), Admin.icon('up')));
    cell.dataset.sort = sort;
    return cell;
  });
  const body = el('tbody'), table = el('table', {'aria-label': label}, el('thead', {}, el('tr', {}, ...heads)), body);
  const message = el('div', {class: 'message', hidden: true}), pager = el('div', {class: 'pager', hidden: true});
  const holder = el('div', {class: 'table'}, table, message);
  const node = el('section', {class: 'list'}, el('div', {class: 'tools'},
    search && el('label', {class: 'search'}, Admin.icon('search'), search), ...selects, clear, el('span', {class: 'spring'}), ...tools, refresh), holder, pager);

  const shown = () => filters.filter((_, i) => !selects[i].hidden);  // a hidden choice belongs to the open tab
  const filtered = () => Boolean(params.q || shown().some(({name}) => params[name]));
  const query = () => new URLSearchParams(Object.entries(params).filter(([, value]) => value !== '' && value !== undefined && value !== null && value !== false)).toString();
  function reset() {
    params.q = ''; params.page = 1;
    if (search) search.value = '';
    shown().forEach(filter => { params[filter.name] = ''; selects[filters.indexOf(filter)].value = ''; });
    load();
  }
  function say(...children) { message.replaceChildren(...children); message.hidden = false; table.hidden = true; pager.hidden = true; }
  function pages({total, page, size}) {
    const last = Math.max(1, Math.ceil(total / size));
    pager.hidden = last === 1;
    const go = (to, text, icon) => el('button', {type: 'button', class: 'icon-btn', 'aria-label': text, disabled: to < 1 || to > last, onclick: async () => {
      params.page = to; await load(); node.scrollIntoView({block: 'start'}); pager.querySelector('button:not(:disabled)')?.focus({preventScroll: true});
    }}, Admin.icon(icon, true));
    pager.replaceChildren(el('span', {}, `${(page - 1) * size + 1}–${Math.min(total, page * size)} of ${total}`), go(page - 1, 'Previous page', 'before'), go(page + 1, 'Next page', 'next'));
  }
  async function load() {
    const mine = ++turn;
    clear.hidden = !filtered();
    heads.forEach(cell => {
      const on = cell.dataset.sort && cell.dataset.sort === params.sort;
      if (cell.dataset.sort) cell.setAttribute('aria-sort', on ? (params.down ? 'descending' : 'ascending') : 'none');
    });
    if (!body.childElementCount && message.hidden) body.replaceChildren(...Array.from({length: 5}, () => el('tr', {class: 'waiting', 'aria-hidden': 'true'}, ...columns.map(() => el('td', {}, el('i'))))));
    holder.setAttribute('aria-busy', 'true');
    try {
      const data = await Admin.api(`${url()}?${query()}`);
      if (mine !== turn) return;
      if (!data.items.length && data.total && params.page > 1) { params.page = Math.ceil(data.total / data.size); return load(); }
      body.replaceChildren(...data.items.map(item => {
        const cells = row(item);
        return el('tr', {'data-id': item.id}, ...cells.map((cell, i) => {
          const td = el('td', {class: columns[i].className}, ...[cell].flat());
          if (columns[i].small) td.prepend(el('span', {class: 'small-title'}, columns[i].title));
          return td;
        }));
      }));
      message.hidden = true; table.hidden = false;
      if (data.items.length) pages(data);
      else say(...(filtered() ? [el('strong', {}, nothing), Admin.button('Clear filters', {onclick: reset})] : empty()));
      onLoad?.(data);
    } catch (error) {
      if (mine === turn) say(el('strong', {}, error.message), Admin.button('Try again', {icon: 'refresh', onclick: () => { say(); message.hidden = true; table.hidden = false; load(); }}));
    } finally { if (mine === turn) holder.removeAttribute('aria-busy'); }
  }
  search?.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => { params.q = search.value.trim(); params.page = 1; load(); }, 250); });
  return {node, load, query, body};
};

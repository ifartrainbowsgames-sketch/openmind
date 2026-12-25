/* Spriglet wiki: menu and search. No server, no libraries; works by double-click.
   New page? Add it to PAGES and run tools/make_index.py. */
(function () {
  'use strict';

  var PAGES = [
    ['', [['index', 'Start'], ['path', 'The whole path'], ['status', 'Where we are']]],
    ['Playing', [['home', 'His home'], ['catching', 'Catching'], ['daily', 'Every day'], ['coins', 'Coins and hats'], ['babies', 'Babies'], ['help', 'Give away, get help']]],
    ['The frog', [['frog', 'Meet the frog'], ['looks', 'His looks']]],
    ['Showing him', [['launch', 'Launch plan'], ['posts', 'Ready texts']]],
    ['Making it', [['upload', 'Into Second Life'], ['scripts', 'Scripts'], ['server', 'Server'], ['decisions', 'What we decided'], ['details/index', 'Small print']]]
  ];

  var base = document.currentScript.src.replace(/assets\/wiki\.js.*$/, '');
  var here = document.body.getAttribute('data-page');
  var main = document.querySelector('main');

  function el(tag, attrs, text) {
    var n = document.createElement(tag);
    for (var k in attrs || {}) n.setAttribute(k, attrs[k]);
    if (text != null) n.textContent = text;
    return n;
  }

  /* Menu */
  var frame = el('div', { 'class': 'frame' });
  var side = el('header', { 'class': 'side' });
  var inner = el('div', { 'class': 'side-in' });
  var brand = el('a', { 'class': 'brand', href: base + 'index.html' }, 'Spriglet');
  var button = el('button', { 'class': 'menu-button', type: 'button', 'aria-expanded': 'false', 'aria-controls': 'menu' }, 'Menu');
  var nav = el('nav', { 'class': 'menu', id: 'menu', 'aria-label': 'Wiki' });
  PAGES.forEach(function (group) {
    if (group[0]) nav.appendChild(el('h2', {}, group[0]));
    var ul = el('ul');
    group[1].forEach(function (p) {
      var li = el('li'), a = el('a', { href: base + p[0] + '.html' }, p[1]);
      if (p[0] === here || (p[0] === 'details/index' && /^details\//.test(here))) a.setAttribute('aria-current', 'page');
      li.appendChild(a); ul.appendChild(li);
    });
    nav.appendChild(ul);
  });
  button.addEventListener('click', function () {
    var open = side.classList.toggle('open');
    button.setAttribute('aria-expanded', String(open));
    button.textContent = open ? 'Close' : 'Menu';
  });

  function field(label) {
    var form = el('form', { 'class': 'find', role: 'search' });
    var input = el('input', { type: 'search', 'aria-label': 'Search the wiki', placeholder: label, autocomplete: 'off', spellcheck: 'false' });
    form.appendChild(input);
    form.addEventListener('submit', function (e) { e.preventDefault(); show(input.value); });
    input.addEventListener('focus', load);
    input.addEventListener('input', function () { show(input.value); });
    input.addEventListener('keydown', function (e) { if (e.key === 'Escape') { input.value = ''; show(''); } });
    return form;
  }

  inner.appendChild(brand); inner.appendChild(button); inner.appendChild(field('Search')); inner.appendChild(nav);
  side.appendChild(inner);
  var page = el('div', { 'class': 'page' });
  var hero = document.querySelector('.hero');
  main.classList.add('page-in'); main.id = 'main';
  document.body.insertBefore(el('a', { 'class': 'skip', href: '#main' }, 'Skip the menu'), document.body.firstChild);
  document.body.insertBefore(frame, main);
  if (hero) { hero.classList.add('page-in'); hero.appendChild(field('What do you want to know?')); page.appendChild(hero); }
  page.appendChild(main);
  frame.appendChild(side); frame.appendChild(page);
  var results = el('section', { 'class': 'page-in', hidden: '' });
  var said = el('div', { 'class': 'quiet', role: 'status' });
  page.appendChild(said); page.appendChild(results);

  /* Search */
  var index = null, waiting = null;
  function load() {
    if (index || waiting !== null) return;
    waiting = '';
    var s = el('script', { src: base + 'assets/search-index.js' });
    s.onload = function () {
      index = window.WIKI_INDEX.map(function (e) {
        return { url: e[0], page: e[1], head: e[2], text: e[3], words: e[4], small: e[5], lt: (e[1] + ' ' + e[4]).toLowerCase(), lh: e[2].toLowerCase(), lx: e[3].toLowerCase() };
      });
      if (waiting) show(waiting);
    };
    document.head.appendChild(s);
  }

  function esc(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
  function has(hay, w) { return new RegExp('(^|[^a-z0-9])' + esc(w)).test(hay); }
  function whole(hay, w) { return new RegExp('(^|[^a-z0-9])' + esc(w) + '($|[^a-z0-9])').test(hay); }

  function search(q) {
    var words = q.toLowerCase().split(/\s+/).filter(Boolean), out = [];
    index.forEach(function (e) {
      var score = 0;
      for (var i = 0; i < words.length; i++) {
        var w = words[i], s = 0;
        if (has(e.lh, w)) s += 8;
        if (has(e.lt, w)) s += e.head ? 3 : 10;
        if (has(e.lx, w)) s += 2;
        if (!s && w.length > 3 && (e.lh + ' ' + e.lx).indexOf(w) >= 0) s = 1;
        if (!s) return;
        if (whole(e.lt + ' ' + e.lh, w)) s += 6; else if (whole(e.lx, w)) s += 1;
        score += s;
      }
      out.push([e.small ? score / 6 : score, e]);
    });
    out.sort(function (a, b) { return b[0] - a[0]; });
    return { words: words, list: out.slice(0, 40).map(function (x) { return x[1]; }), total: out.length };
  }

  function marked(node, text, words) {
    var re = new RegExp('(' + words.map(esc).join('|') + ')', 'ig');
    text.split(re).forEach(function (part, i) { node.appendChild(i % 2 ? el('mark', {}, part) : document.createTextNode(part)); });
    return node;
  }
  function snippet(e, words) {
    var at = -1;
    words.forEach(function (w) { var p = e.lx.indexOf(w); if (p >= 0 && (at < 0 || p < at)) at = p; });
    var from = Math.max(0, at - 60);
    if (from) from = e.text.indexOf(' ', from) + 1;
    var cut = e.text.slice(from, from + 190);
    if (from + 190 < e.text.length) cut = cut.replace(/\s\S*$/, '') + ' …';
    return (from ? '… ' : '') + cut;
  }

  function show(q) {
    q = q.trim();
    if (!q) { results.hidden = true; main.hidden = false; waiting = index ? waiting : ''; return; }
    if (!index) { load(); waiting = q; return; }
    var r = search(q), sheet = el('div', { 'class': 'sheet' });
    results.textContent = '';
    if (!r.list.length) {
      var none = el('div', { 'class': 'empty' });
      none.appendChild(el('img', { src: base + 'pictures/grass.webp', alt: '', width: 540, height: 400 }));
      none.appendChild(el('h1', {}, 'Nobody looks out'));
      none.appendChild(el('p', {}, 'No page has “' + q + '”. Try one shorter word.'));
      sheet.appendChild(none);
    } else {
      sheet.appendChild(el('h1', {}, r.total === 1 ? '1 place' : r.total > 40 ? 'The best 40 of ' + r.total + ' places' : r.total + ' places'));
      var ul = el('ul', { 'class': 'hits' });
      r.list.forEach(function (e) {
        var li = el('li'), a = el('a', { href: base + e.url });
        a.appendChild(marked(el('b'), e.head || e.page, r.words));
        if (e.head || e.small) a.appendChild(el('small', {}, (e.head ? 'In ' + e.page : '') + (e.small ? (e.head ? ', small print' : 'Small print') : '')));
        a.appendChild(marked(el('p'), snippet(e, r.words), r.words));
        a.addEventListener('click', function () {          /* a place on this page: bring the page back before the jump */
          if (a.href.split('#')[0] !== location.href.split('#')[0]) return;
          document.querySelectorAll('.find input').forEach(function (i) { i.value = ''; });
          show('');
        });
        li.appendChild(a); ul.appendChild(li);
      });
      sheet.appendChild(ul);
    }
    results.appendChild(sheet);
    said.textContent = sheet.querySelector('h1').textContent;
    main.hidden = true; results.hidden = false;
  }

  document.addEventListener('keydown', function (e) {
    if (e.key === '/' && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) {
      e.preventDefault();
      (hero || side).querySelector('input').focus();
    }
  });

  /* Texts to copy */
  document.querySelectorAll('.copy').forEach(function (box) {
    var b = el('button', { type: 'button', 'class': 'copy-button' }, 'Copy text'), text = box.textContent;
    b.addEventListener('click', function () {
      function done() { b.textContent = 'Copied'; said.textContent = 'Copied'; setTimeout(function () { b.textContent = 'Copy text'; }, 2000); }
      function old() {                       /* browsers that do not allow the new way in a local file */
        var t = el('textarea'); t.value = text; document.body.appendChild(t); t.select();
        if (document.execCommand('copy')) done();
        t.remove();
      }
      if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, old); else old();
    });
    box.insertAdjacentElement('afterend', b);
  });

  /* The jump to #part has to happen again, because the page was put into the frame */
  if (location.hash.length > 1) {
    var t = document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (t) t.scrollIntoView();
  }
})();

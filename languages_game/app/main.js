// The menu: the word of the day first, the other games under it.
import { daily, dailyState } from './daily.js';
import { readDuel } from './duel_link.js';
import { gender, genderTitle } from './gender.js';
import { LEARNED, LEVELS } from './languages.js';
import { LENGTH, judge, newSeed } from './logic.js';
import { el, languageName, setLanguage, show, t, top } from './page.js';
import { order } from './order.js';
import { streak } from './progress.js';
import { best, choose, learned, level, progress, sync, telegram, today } from './store.js';
import { LANGUAGE_NAMES } from './strings.js';
import { verbs } from './verbs.js';

const GAMES = {
  gender: { play: gender, title: genderTitle },
  verbs: { play: verbs, title: () => t('verbs') },
  order: { play: order, title: () => t('order') },
};
let data = {};
let atHome = false;

// As the site does: Russian goes to Ukrainian, the rest to English, unless the player chose a language here.
function language() {
  const code = (telegram?.initDataUnsafe?.user?.language_code || navigator.language || '').toLowerCase().split('-')[0];
  const known = code === 'ru' ? 'uk' : code;
  return progress.settings.lang || (known in LANGUAGE_NAMES ? known : 'en');
}

async function load(code) {
  const lang = language();
  setLanguage(lang);
  if (data.language === lang && data.code === code) return;
  const response = await fetch(`data/${code}-${lang}.json`);
  if (!response.ok) throw new Error(response.status);
  data = { ...await response.json(), language: lang, code };
}

// Shows a screen that needs the words of a language, or what went wrong.
async function start(code, screen) {
  try {
    await load(code);
    screen();
  } catch {
    show([el('section', { class: 'answer' }, el('p', {}, t('failed')),
      el('button', { class: 'main', onclick: () => start(code, screen) }, t('retry')))]);
  }
}

const menu = () => start(learned(language()), home);

function leaveMenu() {
  atHome = false;
  telegram?.BackButton?.show();
}

function play(key, round = { level: level(), seed: newSeed() }) {
  leaveMenu();
  // Another round after a duel stays at the level of the duel.
  GAMES[key].play(data, round, menu, () => play(key, { level: round.level, seed: newSeed() }));
}

function invitation(duel) {
  leaveMenu();
  show([
    top(t('duel'), menu),
    el('section', { class: 'answer' },
      el('p', { class: 'note' }, t('invited')),
      el('p', { class: 'word' }, GAMES[duel.game].title(duel.code)),
      el('p', {}, `${languageName(duel.code)} · ${LEVELS[duel.level]}`),
      el('p', {}, t('rival', { n: duel.rival })),
      el('div', { class: 'actions' },
        el('button', { class: 'main', onclick: () => play(duel.game, duel) }, t('accept')),
        el('button', { onclick: menu }, t('home')))),
  ]);
}

function streakLine() {
  const now = today();
  const days = streak(progress.days, now);
  if (!days) return el('p', { class: 'streak' }, t('noStreak'));
  return el('p', { class: 'streak' }, el('b', {}, t('streak', { n: days })),
    !progress.days.includes(now) && ` · ${t('streakRisk')}`);
}

function dailyCard() {
  const state = dailyState(data);
  const last = state.guesses.at(-1) || '';
  const marks = last ? judge(last, state.answer) : [];
  const about = !state.over ? t('dailyAbout')
    : last === state.answer ? t('dailyWon', { n: state.guesses.length }) : t('dailyLost');
  const label = state.over ? t('result') : last ? t('goOn') : t('play');
  return el('section', { class: 'daily' },
    el('div', { class: 'sample', 'aria-hidden': 'true' }, ...Array.from({ length: LENGTH }, (_none, i) =>
      el('span', { class: `cell ${marks[i] || ''}` }, last[i] || ''))),
    el('h2', {}, t('daily')), el('p', {}, about),
    el('button', { class: 'main', onclick: () => { leaveMenu(); daily(data, menu); } }, label));
}

const ICONS = {
  gender: '<path d="M8 4 4 8l4 4M4 8h16M16 12l4 4-4 4M20 16H4"/>',
  verbs: '<path d="M4 5v5h5M4.6 10A8 8 0 1 1 4 13M12 8.5V13l3 2"/>',
  order: '<rect x="3" y="4" width="8" height="6" rx="2"/><rect x="14" y="4" width="7" height="6" rx="2"/>'
    + '<rect x="3" y="14" width="12" height="6" rx="2"/><path d="M19 14v6"/>',
};

function row(key) {
  const record = best(data.code, key);
  const icon = el('span', { 'aria-hidden': 'true' });
  icon.innerHTML = `<svg viewBox="0 0 24 24">${ICONS[key]}</svg>`;
  return el('button', { class: 'row', onclick: () => play(key) },
    icon.firstChild,
    el('span', { class: 'text' }, el('b', {}, GAMES[key].title(data.code)), el('small', {}, t(`${key}About`))),
    record ? el('span', { class: 'best', 'aria-label': t('best', { n: record }) }, String(record)) : null,
    el('span', { class: 'go', 'aria-hidden': 'true' }, '›'));
}

function select(name, codes, chosen, label, change) {
  return el('select', {
    'aria-label': t(name),
    onchange: (event) => { choose({ [change]: event.target.value }); menu(); },
  }, ...codes.map((code) => el('option', { value: code, selected: code === chosen }, label(code))));
}

function home() {
  atHome = true;
  telegram?.BackButton?.hide();
  show([
    el('header', { class: 'title' },
      // Telegram writes the name of the bot above the page itself.
      telegram ? streakLine() : el('h1', {}, 'Languages Game'),
      select('language', Object.keys(LANGUAGE_NAMES), data.language, (code) => LANGUAGE_NAMES[code], 'lang')),
    telegram ? '' : streakLine(),
    el('label', { class: 'list learn' }, el('span', {}, t('learn')),
      select('learn', Object.keys(LEARNED), data.code, languageName, 'learn')),
    dailyCard(),
    el('div', { class: 'levels', role: 'group', 'aria-label': t('level') }, ...Object.entries(LEVELS).map(([number, range]) =>
      el('button', {
        'aria-pressed': String(Number(number) === level()),
        onclick: () => { choose({ level: Number(number) }); home(); },
      }, el('b', {}, range), el('small', {}, t(`level${number}`))))),
    el('div', { class: 'list' },
      LEARNED[data.code].articles && row('gender'),
      data.verbs && row('verbs'),
      row('order')),
    el('a', {
      class: 'more',
      href: 'https://t.me/langs_app',
      onclick: (event) => {
        if (!telegram) return;
        event.preventDefault();
        telegram.openTelegramLink(event.currentTarget.href);
      },
    }, t('more')),
    data.credit ? el('p', { class: 'credit' }, t('credit', { list: data.credit })) : '',
  ]);
}

if (telegram) {
  telegram.ready();
  telegram.expand();
  if (telegram.isVersionAtLeast('6.1')) {
    // The same colour as the page (--bg), so that they are not two pieces.
    telegram.setHeaderColor('secondary_bg_color');
    telegram.setBackgroundColor('secondary_bg_color');
  }
  telegram.BackButton?.onClick(menu);
  // Dragging tiles about should not close the game.
  if (telegram.isVersionAtLeast('7.7')) telegram.disableVerticalSwipes();
}
document.documentElement.classList.toggle('in-telegram', Boolean(telegram));
const duel = readDuel(new URLSearchParams(window.location.search).get('duel'));
if (duel) start(duel.code, () => invitation(duel));
else menu();
sync(() => { if (atHome) menu(); });

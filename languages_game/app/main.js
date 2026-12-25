// The menu: the word of the day first, the other games under it.
import { daily, dailyState } from './daily.js';
import { newSeed, readDuel } from './duel_link.js';
import { gender } from './gender.js';
import { LEARNED } from './languages.js';
import { LENGTH, judge } from './logic.js';
import { LEVELS, pageLanguage } from './names.js';
import { el, languageName, setLanguage, show, t, titleOf, top } from './page.js';
import { order } from './order.js';
import { streak } from './progress.js';
import { best, choose, learned, level, progress, sync, telegram, today } from './store.js';
import { LANGUAGE_NAMES } from './strings.js';
import { verbs } from './verbs.js';

const GAMES = { gender, verbs, order };
let data = {};
let atHome = false;

// The one the player chose here, or that of Telegram (or the browser).
function language() {
  return progress.settings.lang || pageLanguage(telegram?.initDataUnsafe?.user?.language_code || navigator.language);
}

async function load(code) {
  const lang = language();
  setLanguage(lang);
  if (data.language === lang && data.code === code) return;
  const response = await fetch(`data/${code}-${lang}.json`);
  if (!response.ok) throw new Error(response.status);
  data = { ...await response.json(), language: lang, code };
}

// The words that count as a guess of the word of the day: a big file, so only
// for those who play it.
const known = {};
async function knownWords(code) {
  if (!known[code]) {
    const response = await fetch(`words/${code}.json`);
    if (!response.ok) throw new Error(response.status);
    known[code] = (await response.json()).words;
  }
  return known[code];
}

// Shows a screen that needs the words of a language, or what went wrong.
async function start(code, screen) {
  try {
    await load(code);
    await screen();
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
  // Another round after a duel stays at the level of the duel, and one in a chat
  // counts for its table too.
  GAMES[key](data, round, menu, () => play(key, { level: round.level, seed: newSeed(), group: round.group }));
}

function invitation(duel) {
  leaveMenu();
  show([
    top(duel.group ? 'Languages Game' : t('duel'), menu),
    el('section', { class: 'answer' },
      el('p', { class: 'note' }, t(duel.group ? 'groupInvited' : 'invited')),
      el('p', { class: 'word' }, titleOf(duel.code, duel.game)),
      el('p', {}, `${languageName(duel.code)} · ${LEVELS[duel.level]}`),
      !duel.group && el('p', {}, t('rival', { n: duel.rival })),
      el('div', { class: 'actions' },
        el('button', { class: 'main', onclick: () => play(duel.game, duel) }, t(duel.group ? 'play' : 'accept')),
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

const playDaily = (more) => {
  leaveMenu();
  start(data.code, async () => daily(data, await knownWords(data.code), menu, more));
};

function dailyCard() {
  const state = dailyState(data);
  const { guesses } = state.game;
  const last = guesses.at(-1) || '';
  const marks = last ? judge(last, state.answer) : [];
  const about = !state.over ? t('dailyAbout')
    : last === state.answer ? t('dailyWon', { n: guesses.length }) : t('dailyLost');
  return el('section', { class: 'daily' },
    el('div', { class: 'sample', 'aria-hidden': 'true' }, ...Array.from({ length: LENGTH }, (_none, i) =>
      el('span', { class: `cell ${marks[i] || ''}` }, last[i] || ''))),
    el('h2', {}, t('daily')), el('p', {}, about),
    el('div', { class: 'actions' },
      el('button', { class: 'main', onclick: () => playDaily(state.over) },
        t(state.over ? 'anotherWord' : last ? 'goOn' : 'play')),
      state.over && el('button', { onclick: () => playDaily(false) }, t('result'))));
}

const ICONS = {
  gender: '<path d="M8 4 4 8l4 4M4 8h16M16 12l4 4-4 4M20 16H4"/>',
  verbs: '<path d="M4 5v5h5M4.6 10A8 8 0 1 1 4 13M12 8.5V13l3 2"/>',
  order: '<rect x="3" y="4" width="8" height="6" rx="2"/><rect x="14" y="4" width="7" height="6" rx="2"/>'
    + '<rect x="3" y="14" width="12" height="6" rx="2"/><path d="M19 14v6"/>',
  group: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 19.5c0-3.5 2.8-5.5 6.5-5.5s6.5 2 6.5 5.5M16 4.8a3.5 3.5 0 0 1 0 6.4'
    + 'M18.5 14.4c1.9.8 3 2.5 3 5.1"/>',
};

function row(key, title, onclick, record = 0) {
  const icon = el('span', { 'aria-hidden': 'true' });
  icon.innerHTML = `<svg viewBox="0 0 24 24">${ICONS[key]}</svg>`;
  return el('button', { class: 'row', onclick },
    icon.firstChild,
    el('span', { class: 'text' }, el('b', {}, title), el('small', {}, t(`${key}About`))),
    record ? el('span', { class: 'best', 'aria-label': t('best', { n: record }) }, String(record)) : null,
    el('span', { class: 'go', 'aria-hidden': 'true' }, '›'));
}

const gameRow = (key) => row(key, titleOf(data.code, key), () => play(key), best(data.code, key));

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
      LEARNED[data.code].articles && gameRow('gender'),
      data.verbs && gameRow('verbs'),
      gameRow('order')),
    // Closes the page, lets the player choose a chat and offers the games there.
    telegram?.isVersionAtLeast('6.7') ? el('div', { class: 'list' },
      row('group', t('group'), () => telegram.switchInlineQuery('', ['users', 'groups', 'channels']))) : '',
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
// From the bot's button, or from a link that opens the Mini App at once.
const duel = readDuel(new URLSearchParams(window.location.search).get('duel') || telegram?.initDataUnsafe?.start_param);
if (duel) start(duel.code, () => invitation(duel));
else menu();
sync(() => { if (atHome) menu(); });

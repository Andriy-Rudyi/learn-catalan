// The menu: the word of the day first, the other games under it.
import { daily, dailyState } from './daily.js';
import { gender } from './gender.js';
import { order } from './order.js';
import { plain } from './logic.js';
import { el, setLanguage, show, t } from './page.js';
import { streak } from './progress.js';
import { choose, progress, sync, telegram, today } from './store.js';
import { LANGUAGE_NAMES } from './strings.js';

const LEVELS = { 1: 'A1–A2', 2: 'B1–B2', 3: 'C1' };
const data = {};
let atHome = false;

// As the site does: Russian goes to Ukrainian, Catalan to Spanish, the rest
// to English, unless the player chose a language here.
function language() {
  const code = (telegram?.initDataUnsafe?.user?.language_code || navigator.language || '').toLowerCase().split('-')[0];
  const known = { ru: 'uk', ca: 'es' }[code] || code;
  return progress.settings.lang || (known in LANGUAGE_NAMES ? known : 'en');
}

async function fetchJson(name) {
  const response = await fetch(`data/${name}.json`);
  if (!response.ok) throw new Error(name);
  return response.json();
}

async function load() {
  const code = language();
  setLanguage(code);
  if (data.language !== code) {
    const [words, own] = await Promise.all([data.words || fetchJson('words'), fetchJson(code)]);
    Object.assign(data, { words, own, language: code });
  }
}

async function start() {
  try {
    await load();
    home();
  } catch {
    show([el('section', { class: 'answer' }, el('p', {}, t('failed')),
      el('button', { class: 'main', onclick: start }, t('retry')))]);
  }
}

function open(game) {
  atHome = false;
  telegram?.BackButton?.show();
  game(data, home);
}

function streakLine() {
  const now = today();
  const days = streak(progress.days, now);
  if (!days) return el('p', { class: 'streak' }, t('noStreak'));
  return el('p', { class: 'streak' }, el('b', {}, `🔥 ${t('streak', { n: days })}`),
    !progress.days.includes(now) && el('span', {}, t('streakRisk')));
}

function dailyCard() {
  const state = dailyState(data);
  const won = state.guesses.includes(plain(state.word));
  const about = !state.over ? t('dailyAbout')
    : won ? t('dailyWon', { n: state.guesses.length }) : t('dailyLost');
  const label = state.over ? t('result') : state.guesses.length ? t('goOn') : t('play');
  return el('section', { class: 'card daily' },
    el('div', { class: 'sample', 'aria-hidden': 'true' }, ...[...'salut'].map((letter, i) =>
      el('span', { class: `cell ${['right', 'none', 'near', 'right', 'none'][i]}` }, letter))),
    el('h2', {}, t('daily')), el('p', {}, about),
    el('button', { class: 'main', onclick: () => open(daily) }, label));
}

function card(key, tiles, game) {
  const best = progress.best[key + (progress.settings.level || 1)];
  return el('button', { class: 'card small', onclick: () => open(game) },
    el('span', { class: `icon ${key}`, 'aria-hidden': 'true' }, ...tiles.map((tile) => el('i', {}, tile))),
    el('span', { class: 'text' }, el('b', {}, t(key)), el('small', {}, t(`${key}About`)),
      best ? el('small', { class: 'best' }, t('best', { n: best })) : null));
}

function home() {
  atHome = true;
  telegram?.BackButton?.hide();
  const level = progress.settings.level || 1;
  show([
    el('header', { class: 'title' },
      el('img', { src: 'pictures/logo.png', alt: '', width: 52, height: 52 }),
      el('div', {}, el('h1', {}, 'Languages Game'), el('p', { class: 'note' }, t('tagline'))),
      el('select', {
        'aria-label': t('language'),
        onchange: (event) => { choose({ lang: event.target.value }); start(); },
      }, ...Object.entries(LANGUAGE_NAMES).map(([code, name]) =>
        el('option', { value: code, selected: code === data.language }, name)))),
    streakLine(),
    dailyCard(),
    el('div', { class: 'levels', role: 'group', 'aria-label': t('level') }, ...Object.entries(LEVELS).map(([number, range]) =>
      el('button', {
        'aria-pressed': String(Number(number) === level),
        onclick: () => { choose({ level: Number(number) }); home(); },
      }, el('b', {}, range), el('small', {}, t(`level${number}`))))),
    card('gender', ['el', 'la'], gender),
    card('order', ['1', '2', '3'], order),
    el('a', {
      class: 'more',
      href: 'https://t.me/langs_app',
      onclick: (event) => {
        if (!telegram) return;
        event.preventDefault();
        telegram.openTelegramLink(event.currentTarget.href);
      },
    }, t('more')),
    data.own.credit ? el('p', { class: 'note centre' }, data.own.credit) : '',
  ]);
}

if (telegram) {
  telegram.ready();
  telegram.expand();
  telegram.BackButton?.onClick(home);
  // Dragging tiles about should not close the game.
  if (telegram.isVersionAtLeast('7.7')) telegram.disableVerticalSwipes();
}
document.documentElement.classList.toggle('in-telegram', Boolean(telegram));
start();
sync(() => { if (atHome) start(); });

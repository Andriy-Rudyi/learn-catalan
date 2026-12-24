// Small helpers every screen uses: elements, texts, messages.
import { LEARNED_NAMES, gameTitle } from './names.js';
import { telegram } from './store.js';
import { STRINGS } from './strings.js';

let language = 'en';

export function setLanguage(code) {
  language = code;
  document.documentElement.lang = code;
}

export function t(key, values = {}) {
  let text = STRINGS[language][key];
  if (typeof text === 'object') {
    text = text[new Intl.PluralRules(language).select(values.n)] || text.other;
  }
  return text.replace(/\{(\w+)\}/g, (_match, name) => values[name]);
}

export const languageName = (code) => LEARNED_NAMES[language][code];
export const titleOf = (code, game) => gameTitle(language, code, game);

// el('button', { class: 'x', onclick: f }, 'text', child…)
export function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (name.startsWith('on')) node[name] = value;
    else if (value === true) node.setAttribute(name, '');
    else if (value !== false && value != null) node.setAttribute(name, value);
  }
  node.append(...children.filter((child) => child != null && child !== false));
  return node;
}

// Shows a screen in place of the last one, which first gets to stop its
// timers and key listeners.
let leave = null;
export function show(nodes, onLeave = null) {
  leave?.();
  leave = onLeave;
  document.getElementById('app').replaceChildren(...nodes);
  document.getElementById('message').classList.remove('shown');
  window.scrollTo(0, 0);
}

export function shareText(text, link) {
  if (telegram) {
    telegram.openTelegramLink(`https://t.me/share/url?url=${encodeURIComponent(link)}&text=${encodeURIComponent(text)}`);
  } else if (navigator.share) {
    navigator.share({ text: `${text}\n${link}` }).catch(() => {});
  } else {
    navigator.clipboard?.writeText(`${text}\n${link}`).then(() => say(t('copied')), () => {});
  }
}

let hiding;
// `quiet`: only for screen readers, when the page already shows it in colour.
export function say(text, quiet = false) {
  const box = document.getElementById('message');
  box.textContent = text;
  box.classList.toggle('shown', !quiet);
  clearTimeout(hiding);
  hiding = setTimeout(() => box.classList.remove('shown'), 2200);
}

export function buzz(kind) {
  if (telegram?.isVersionAtLeast('6.1')) telegram.HapticFeedback.notificationOccurred(kind);
}

export function top(title, onBack, extra = null) {
  return el('header', { class: 'top' },
    el('button', { class: 'back', 'aria-label': t('back'), onclick: onBack }, '‹'),
    el('h1', {}, title), extra);
}

// What the games and the languages to learn are called in every language of the
// page. The bot says it in chats, and the build copies this file next to the
// page (scripts/build_languages_game.py).
export const LEVELS = { 1: 'A1–A2', 2: 'B1–B2', 3: 'C1' };

export const LEARNED_NAMES = {
  uk: { ca: 'Каталанська', es: 'Іспанська', fr: 'Французька', de: 'Німецька', en: 'Англійська', uk: 'Українська' },
  en: { ca: 'Catalan', es: 'Spanish', fr: 'French', de: 'German', en: 'English', uk: 'Ukrainian' },
  es: { ca: 'Catalán', es: 'Español', fr: 'Francés', de: 'Alemán', en: 'Inglés', uk: 'Ucraniano' },
  fr: { ca: 'Catalan', es: 'Espagnol', fr: 'Français', de: 'Allemand', en: 'Anglais', uk: 'Ukrainien' },
  ca: { ca: 'Català', es: 'Castellà', fr: 'Francès', de: 'Alemany', en: 'Anglès', uk: 'Ucraïnès' },
  de: { ca: 'Katalanisch', es: 'Spanisch', fr: 'Französisch', de: 'Deutsch', en: 'Englisch', uk: 'Ukrainisch' },
};

// Of the genders the nouns of a language have, in the order of the buttons (in
// Ukrainian, "my").
export const ARTICLES = {
  ca: { m: 'el', f: 'la' },
  es: { m: 'el', f: 'la' },
  fr: { m: 'le', f: 'la' },
  de: { m: 'der', f: 'die', n: 'das' },
  uk: { m: 'мій', f: 'моя', n: 'моє' },
};

const GAMES = {
  uk: { gender: '{list}?', or: 'чи', verbs: 'Неправильні дієслова', order: 'Збери речення' },
  en: { gender: '{list}?', or: 'or', verbs: 'Irregular verbs', order: 'Build the sentence' },
  es: { gender: '¿{list}?', or: 'o', verbs: 'Verbos irregulares', order: 'Ordena la frase' },
  fr: { gender: '{list} ?', or: 'ou', verbs: 'Verbes irréguliers', order: 'La phrase en ordre' },
  ca: { gender: '{list}?', or: 'o', verbs: 'Verbs irregulars', order: 'Ordena la frase' },
  de: { gender: '{list}?', or: 'oder', verbs: 'Unregelmäßige Verben', order: 'Satz bauen' },
};

// "Der, die чи das?", "Збери речення"
export function gameTitle(language, code, game) {
  const names = GAMES[language];
  if (game !== 'gender') return names[game];
  const articles = Object.values(ARTICLES[code]);
  const list = `${articles.slice(0, -1).join(', ')} ${names.or} ${articles.at(-1)}`;
  return names.gender.replace('{list}', list[0].toUpperCase() + list.slice(1));
}

// The language of the page for a language of Telegram, as the site does:
// Russian goes to Ukrainian, what is not here to English.
export function pageLanguage(telegramCode) {
  const code = String(telegramCode || '').toLowerCase().split('-')[0];
  const known = code === 'ru' ? 'uk' : code;
  return Object.hasOwn(LEARNED_NAMES, known) ? known : 'en';
}

// What the bot itself says, in the languages of the games. "" is everyone
// else, as in the Bot API. Limits: about 120 characters, description 512.
export const TEXTS = {
  '': {
    about: 'Short word games: Catalan, Spanish, French, German and English. A few minutes a day, free.',
    description: 'Learn a language by playing, a few minutes a day: Catalan, Spanish, French, German or English.\n\n• Word of the day: one word for everyone, six tries\n• El or la? Der, die or das? Articles in 60 seconds\n• Build the sentence from its words\n\nChoose a game and your level. Free.',
    welcome: 'Hi! Choose a language and a game, a few minutes a day are enough.\n\n• Word of the day: one word for everyone, six tries\n• El or la? Der, die or das? Articles in 60 seconds\n• Build the sentence from its words',
    play: 'Play',
  },
  uk: {
    about: 'Короткі ігри зі словами: каталанська, іспанська, французька, німецька й англійська. Безкоштовно.',
    description: 'Вчіть мову граючи, кілька хвилин на день: каталанську, іспанську, французьку, німецьку чи англійську.\n\n• Слово дня: одне на всіх, шість спроб\n• El чи la? Der, die чи das? Артиклі за 60 секунд\n• Збери речення зі слів\n\nВиберіть гру і свій рівень. Безкоштовно.',
    welcome: 'Привіт! Виберіть мову і гру, досить кількох хвилин на день.\n\n• Слово дня: одне на всіх, шість спроб\n• El чи la? Der, die чи das? Артиклі за 60 секунд\n• Збери речення зі слів',
    play: 'Грати',
  },
  es: {
    about: 'Juegos de palabras cortos: catalán, francés, alemán e inglés. Unos minutos al día, gratis.',
    description: 'Aprende un idioma jugando, unos minutos al día: catalán, francés, alemán o inglés.\n\n• La palabra del día: una para todos, seis intentos\n• ¿El o la? ¿Der, die o das? Los artículos en 60 segundos\n• Ordena la frase\n\nElige un juego y tu nivel. Gratis.',
    welcome: '¡Hola! Elige un idioma y un juego: bastan unos minutos al día.\n\n• La palabra del día: una para todos, seis intentos\n• ¿El o la? ¿Der, die o das? Los artículos en 60 segundos\n• Ordena la frase',
    play: 'Jugar',
  },
  fr: {
    about: 'Petits jeux de mots : catalan, espagnol, allemand et anglais. Quelques minutes par jour, gratuit.',
    description: 'Apprenez une langue en jouant, quelques minutes par jour : catalan, espagnol, allemand ou anglais.\n\n• Le mot du jour : le même pour tous, six essais\n• El ou la ? Der, die ou das ? Les articles en 60 secondes\n• Remettez la phrase en ordre\n\nChoisissez un jeu et votre niveau. Gratuit.',
    welcome: 'Bonjour ! Choisissez une langue et un jeu : quelques minutes par jour suffisent.\n\n• Le mot du jour : le même pour tous, six essais\n• El ou la ? Der, die ou das ? Les articles en 60 secondes\n• Remettez la phrase en ordre',
    play: 'Jouer',
  },
};

// The languages of Telegram that take another one's texts, as on the site.
const SAME_AS = { ru: 'uk', ca: 'es' };
export const CODES = [...Object.keys(TEXTS), ...Object.keys(SAME_AS)];

export function textsFor(code) {
  const short = String(code || '').toLowerCase().split('-')[0];
  return TEXTS[SAME_AS[short] || short] || TEXTS[''];
}

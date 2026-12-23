// What the bot itself says, in the languages of the games. "" is everyone
// else, as in the Bot API. Limits: about 120 characters, description 512.
export const TEXTS = {
  '': {
    about: 'Three quick games to learn Catalan: the word of the day, el or la, build the sentence. Free.',
    description: 'Learn Catalan by playing, a few minutes a day:\n\n🟩 Word of the day: one word for everyone, six tries\n⚡ El or la? The gender of nouns in 60 seconds\n🧩 Build the sentence from its words\n\nChoose a game and your level. Free.',
    welcome: 'Hi! Here you learn Catalan by playing, a few minutes a day.\n\n🟩 Word of the day: one word for everyone, six tries\n⚡ El or la? The gender of nouns in 60 seconds\n🧩 Build the sentence from its words',
    play: 'Play',
  },
  uk: {
    about: 'Три короткі гри, щоб учити каталанську: слово дня, el чи la, збери речення. Безкоштовно.',
    description: 'Вчіть каталанську граючи, кілька хвилин на день:\n\n🟩 Слово дня: одне на всіх, шість спроб\n⚡ El чи la? Рід іменників за 60 секунд\n🧩 Збери речення зі слів\n\nВиберіть гру і свій рівень. Безкоштовно.',
    welcome: 'Привіт! Тут вчать каталанську граючи, кілька хвилин на день.\n\n🟩 Слово дня: одне на всіх, шість спроб\n⚡ El чи la? Рід іменників за 60 секунд\n🧩 Збери речення зі слів',
    play: 'Грати',
  },
  es: {
    about: 'Tres juegos rápidos para aprender catalán: la palabra del día, el o la, ordena la frase. Gratis.',
    description: 'Aprende catalán jugando, unos minutos al día:\n\n🟩 La palabra del día: una para todos, seis intentos\n⚡ ¿El o la? El género de los nombres en 60 segundos\n🧩 Ordena la frase\n\nElige un juego y tu nivel. Gratis.',
    welcome: '¡Hola! Aquí se aprende catalán jugando, unos minutos al día.\n\n🟩 La palabra del día: una para todos, seis intentos\n⚡ ¿El o la? El género de los nombres en 60 segundos\n🧩 Ordena la frase',
    play: 'Jugar',
  },
  fr: {
    about: 'Trois jeux rapides pour apprendre le catalan : le mot du jour, el ou la, la phrase en ordre. Gratuit.',
    description: 'Apprenez le catalan en jouant, quelques minutes par jour :\n\n🟩 Le mot du jour : le même pour tous, six essais\n⚡ El ou la ? Le genre des noms en 60 secondes\n🧩 Remettez la phrase en ordre\n\nChoisissez un jeu et votre niveau. Gratuit.',
    welcome: 'Bonjour ! Ici, on apprend le catalan en jouant, quelques minutes par jour.\n\n🟩 Le mot du jour : le même pour tous, six essais\n⚡ El ou la ? Le genre des noms en 60 secondes\n🧩 Remettez la phrase en ordre',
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

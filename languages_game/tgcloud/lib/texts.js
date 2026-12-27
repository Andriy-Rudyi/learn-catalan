// What the bot itself says, in the languages of the games. "" is everyone
// else, as in the Bot API. Limits: about 120 characters, description 512.
import { pageLanguage } from './names.js';

export const TEXTS = {
  '': {
    about: 'Short word games: Catalan, Spanish, French, German, English and Ukrainian. Free.',
    description: 'Learn a language by playing, a few minutes a day: Catalan, Spanish, French, German, English or Ukrainian.\n\n• Word of the day: one word for everyone, six tries\n• El or la? Der, die or das? Articles in 60 seconds\n• English irregular verbs\n• Build the sentence from its words\n\nChoose a game and your level. Free.',
    welcome: 'Hi! Choose a language and a game, a few minutes a day are enough.\n\n• Word of the day: one word for everyone, six tries\n• El or la? Der, die or das? Articles in 60 seconds\n• English irregular verbs\n• Build the sentence from its words',
    play: 'Play',
    duel: 'You have been challenged to a duel! The score to beat is {n}.',
    round: 'The same questions for everyone. Who gets the most right?',
  },
  uk: {
    about: 'Короткі мовні ігри: каталанська, іспанська, французька, німецька й англійська. Безкоштовно.',
    description: 'Вчіть мову граючи, кілька хвилин на день: каталанську, іспанську, французьку, німецьку чи англійську.\n\n• Слово дня: одне на всіх, шість спроб\n• El чи la? Der, die чи das? Артиклі за 60 секунд\n• Неправильні дієслова англійської\n• Збери речення зі слів\n\nВиберіть гру і свій рівень. Безкоштовно.',
    welcome: 'Привіт! Виберіть мову і гру, досить кількох хвилин на день.\n\n• Слово дня: одне на всіх, шість спроб\n• El чи la? Der, die чи das? Артиклі за 60 секунд\n• Неправильні дієслова англійської\n• Збери речення зі слів',
    play: 'Грати',
    duel: 'Вас викликали на дуель! Результат суперника: {n}.',
    round: 'Усім однакові запитання. Хто набере більше?',
  },
  es: {
    about: 'Juegos de palabras cortos: catalán, francés, alemán, inglés y ucraniano. Gratis.',
    description: 'Aprende un idioma jugando, unos minutos al día: catalán, francés, alemán, inglés o ucraniano.\n\n• La palabra del día: una para todos, seis intentos\n• ¿El o la? ¿Der, die o das? Los artículos en 60 segundos\n• Los verbos irregulares del inglés\n• Ordena la frase\n\nElige un juego y tu nivel. Gratis.',
    welcome: '¡Hola! Elige un idioma y un juego: bastan unos minutos al día.\n\n• La palabra del día: una para todos, seis intentos\n• ¿El o la? ¿Der, die o das? Los artículos en 60 segundos\n• Los verbos irregulares del inglés\n• Ordena la frase',
    play: 'Jugar',
    duel: '¡Te han retado a un duelo! Puntos de tu rival: {n}.',
    round: 'Las mismas preguntas para todos. ¿Quién saca más puntos?',
  },
  fr: {
    about: 'Petits jeux de mots : catalan, espagnol, allemand, anglais et ukrainien. Gratuit.',
    description: 'Apprenez une langue en jouant, quelques minutes par jour : catalan, espagnol, allemand, anglais ou ukrainien.\n\n• Le mot du jour : le même pour tous, six essais\n• El ou la ? Der, die ou das ? Les articles en 60 secondes\n• Les verbes irréguliers de l’anglais\n• Remettez la phrase en ordre\n\nChoisissez un jeu et votre niveau. Gratuit.',
    welcome: 'Bonjour ! Choisissez une langue et un jeu : quelques minutes par jour suffisent.\n\n• Le mot du jour : le même pour tous, six essais\n• El ou la ? Der, die ou das ? Les articles en 60 secondes\n• Les verbes irréguliers de l’anglais\n• Remettez la phrase en ordre',
    play: 'Jouer',
    duel: 'On vous défie en duel ! Score à battre : {n}.',
    round: 'Les mêmes questions pour tous. Qui fera le meilleur score ?',
  },
  ca: {
    about: 'Jocs de paraules curts: castellà, francès, alemany, anglès i ucraïnès. Gratis.',
    description: 'Aprèn un idioma jugant, uns minuts al dia: castellà, francès, alemany, anglès o ucraïnès.\n\n• La paraula del dia: una per a tothom, sis intents\n• El o la? Der, die o das? Els articles en 60 segons\n• Els verbs irregulars de l’anglès\n• Ordena la frase\n\nTria un joc i el teu nivell. Gratis.',
    welcome: 'Hola! Tria un idioma i un joc: amb uns minuts al dia n’hi ha prou.\n\n• La paraula del dia: una per a tothom, sis intents\n• El o la? Der, die o das? Els articles en 60 segons\n• Els verbs irregulars de l’anglès\n• Ordena la frase',
    play: 'Juga',
    duel: 'T’han reptat a un duel! Punts del teu rival: {n}.',
    round: 'Les mateixes preguntes per a tothom. Qui en fa més?',
  },
  de: {
    about: 'Kurze Wortspiele: Katalanisch, Spanisch, Französisch, Englisch und Ukrainisch. Kostenlos.',
    description: 'Lernen Sie spielend eine Sprache, ein paar Minuten am Tag: Katalanisch, Spanisch, Französisch, Englisch oder Ukrainisch.\n\n• Wort des Tages: eines für alle, sechs Versuche\n• El oder la? Le oder la? Artikel in 60 Sekunden\n• Unregelmäßige Verben im Englischen\n• Sätze aus Wörtern bauen\n\nWählen Sie ein Spiel und Ihr Niveau. Kostenlos.',
    welcome: 'Hallo! Wählen Sie eine Sprache und ein Spiel: Ein paar Minuten am Tag genügen.\n\n• Wort des Tages: eines für alle, sechs Versuche\n• El oder la? Le oder la? Artikel in 60 Sekunden\n• Unregelmäßige Verben im Englischen\n• Sätze aus Wörtern bauen',
    play: 'Spielen',
    duel: 'Sie wurden zum Duell gefordert! Punkte des Gegners: {n}.',
    round: 'Dieselben Fragen für alle. Wer schafft die meisten?',
  },
};

// Russian takes the Ukrainian texts, as on the site.
export const CODES = [...Object.keys(TEXTS), 'ru'];

export const textsFor = (code) => TEXTS[pageLanguage(code)] || TEXTS[''];

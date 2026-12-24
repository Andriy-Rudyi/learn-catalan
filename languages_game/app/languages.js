import { ARTICLES } from './names.js';

// What differs between the languages one can learn here.
//   rows:     the letters of its keyboard
//   accents:  a letter whose accent does not count, and what it is typed as
//   articles: of the genders its nouns have
export const LEARNED = {
  ca: {
    rows: ['qwertyuiop', 'asdfghjklç', 'zxcvbnm'], accents: ['à', 'a'], articles: ARTICLES.ca,
  },
  es: {
    rows: ['qwertyuiop', 'asdfghjklñ', 'zxcvbnm'], accents: ['á', 'a'], articles: ARTICLES.es,
  },
  fr: {
    rows: ['azertyuiop', 'qsdfghjklm', 'wxcvbn'], accents: ['é', 'e'], articles: ARTICLES.fr,
  },
  de: {
    rows: ['qwertzuiopü', 'asdfghjklöä', 'yxcvbnm'], articles: ARTICLES.de,
  },
  en: { rows: ['qwertyuiop', 'asdfghjkl', 'zxcvbnm'] },
  uk: {
    rows: ['йцукенгшщзхї', 'фівапролджє', 'ячсмитьбю'], articles: ARTICLES.uk,
  },
};

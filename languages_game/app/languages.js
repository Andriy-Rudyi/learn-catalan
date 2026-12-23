export const LEVELS = { 1: 'A1–A2', 2: 'B1–B2', 3: 'C1' };

// What differs between the languages one can learn here.
//   rows:     the letters of its keyboard
//   accents:  a letter whose accent does not count, and what it is typed as
//   articles: of the genders its nouns have, in the order of the buttons (in
//             Ukrainian, "my")
export const LEARNED = {
  ca: {
    rows: ['qwertyuiop', 'asdfghjklç', 'zxcvbnm'], accents: ['à', 'a'], articles: { m: 'el', f: 'la' },
  },
  es: {
    rows: ['qwertyuiop', 'asdfghjklñ', 'zxcvbnm'], accents: ['á', 'a'], articles: { m: 'el', f: 'la' },
  },
  fr: {
    rows: ['azertyuiop', 'qsdfghjklm', 'wxcvbn'], accents: ['é', 'e'], articles: { m: 'le', f: 'la' },
  },
  de: {
    rows: ['qwertzuiopü', 'asdfghjklöä', 'yxcvbnm'], articles: { m: 'der', f: 'die', n: 'das' },
  },
  en: { rows: ['qwertyuiop', 'asdfghjkl', 'zxcvbnm'] },
  uk: {
    rows: ['йцукенгшщзхї', 'фівапролджє', 'ячсмитьбю'], articles: { m: 'мій', f: 'моя', n: 'моє' },
  },
};

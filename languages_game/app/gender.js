// El or la? Der, die or das? The article shows the gender of a noun; in
// Ukrainian, which has none, "my" does.
import { LEARNED } from './languages.js';
import { t } from './page.js';
import { quick } from './quick.js';

// "El чи la?", "Der, die чи das?"
export function genderTitle(code) {
  const articles = Object.values(LEARNED[code].articles);
  const list = `${articles.slice(0, -1).join(', ')} ${t('or')} ${articles.at(-1)}`;
  return t('gender', { list: list[0].toUpperCase() + list.slice(1) });
}

export function gender(data, round, home, again) {
  const { code } = data;
  const { articles } = LEARNED[code];
  const choices = Object.entries(articles).map(([kind, text]) => ({ text, label: t(kind) }));
  quick({
    code,
    game: 'gender',
    title: genderTitle(code),
    questions: data.nouns.filter(([_word, _kind, group]) => group === round.level)
      .map(([word, kind, _group, translation]) => ({
        word, translation, choices, right: articles[kind], answer: `${articles[kind]} ${word}`,
      })),
    round,
    again,
    home,
  });
}

// The irregular verbs of English: the past simple or the past participle.
import { shuffle, verbQuestions } from './logic.js';
import { t } from './page.js';
import { quick } from './quick.js';
import { level } from './store.js';

export function verbs(data, home) {
  quick({
    code: data.code,
    game: 'verbs',
    title: t('verbs'),
    questions: data.verbs.filter((verb) => verb[4] === level()).flatMap(verbQuestions)
      .map((question) => ({ ...question, choices: shuffle(question.choices).map((text) => ({ text })) })),
    pause: 2200, // three forms take longer to read than an article
    home,
  });
}

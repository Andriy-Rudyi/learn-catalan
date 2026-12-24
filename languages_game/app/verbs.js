// The irregular verbs of English: the past simple or the past participle.
import { shuffle, verbQuestions } from './logic.js';
import { titleOf } from './page.js';
import { quick } from './quick.js';

export function verbs(data, round, home, again) {
  quick({
    code: data.code,
    game: 'verbs',
    title: titleOf(data.code, 'verbs'),
    questions: data.verbs.filter((verb) => verb[4] === round.level).flatMap(verbQuestions)
      .map((question) => ({ ...question, choices: shuffle(question.choices).map((text) => ({ text })) })),
    pause: 2200, // three forms take longer to read than an article
    round,
    again,
    home,
  });
}

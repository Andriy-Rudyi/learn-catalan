// Sets the bot's descriptions in every language. Run by the workflow after a
// deploy; a text that has not changed is not sent, as Telegram limits these calls.
import { api } from 'sdk';
import { CODES, textsFor } from '../lib/texts.js';

export default async function () {
  let changed = 0;
  for (const language_code of CODES) {
    const { about, description } = textsFor(language_code);
    if ((await api.getMyShortDescription({ language_code })).short_description !== about) {
      await api.setMyShortDescription({ short_description: about, language_code });
      changed += 1;
    }
    if ((await api.getMyDescription({ language_code })).description !== description) {
      await api.setMyDescription({ description, language_code });
      changed += 1;
    }
  }
  return { changed };
}

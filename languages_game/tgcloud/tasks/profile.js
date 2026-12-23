// Sets the bot's descriptions in every language, its menu button and its
// avatar. Run by the workflow after a deploy, which gives the avatar
// (deploy/telegram/games-avatar.jpg) as base64; what has not changed is not
// sent, as Telegram limits these calls.
import { api, InputFile, kv } from 'sdk';
import { ADDRESS } from '../lib/address.js';
import { bytes } from '../lib/base64.js';
import { CODES, textsFor } from '../lib/texts.js';

export default async function ({ avatar } = {}) {
  const changed = [];
  // Asked all at once: a run has 3 seconds.
  const published = await Promise.all(CODES.map((language_code) => Promise.all([
    api.getMyShortDescription({ language_code }), api.getMyDescription({ language_code })])));
  for (const [i, language_code] of CODES.entries()) {
    const { about, description } = textsFor(language_code);
    if (published[i][0].short_description !== about) {
      await api.setMyShortDescription({ short_description: about, language_code });
      changed.push(`about ${language_code}`);
    }
    if (published[i][1].description !== description) {
      await api.setMyDescription({ description, language_code });
      changed.push(`description ${language_code}`);
    }
  }

  const button = await api.getChatMenuButton({});
  if (button.web_app?.url !== ADDRESS) {
    await api.setChatMenuButton({ menu_button: { type: 'web_app', text: 'Games', web_app: { url: ADDRESS } } });
    changed.push('menu button');
  }

  if (avatar && (await kv.get('avatar')) !== avatar) {
    const photo = new InputFile(bytes(avatar), 'avatar.jpg', { type: 'image/jpeg' });
    await api.setMyProfilePhoto({ photo: { type: 'static', photo } });
    await kv.set('avatar', avatar);
    changed.push('avatar');
  }
  return { changed };
}

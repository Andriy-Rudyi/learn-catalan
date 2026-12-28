"""The assistant's answers: an AI model asked with the person's own key.

The site has no key of its own for it (flaskblog/ai_keys): the person's key,
with the model they chose, is used and charged. The conversation is not kept
on the server: the page holds it and sends its last messages with every
question.
"""

import time
from datetime import datetime

from flask import current_app

from flaskblog.ai_keys import providers
from flaskblog.languages import CATALAN, LANGUAGES

TOTAL_SECONDS = 80     # for all the keys of a person
KEY_SECONDS = 60
MAX_QUESTION = 4000    # characters of a message
MAX_MESSAGES = 20      # the latest of the conversation, sent with a question
MAX_HISTORY = 24000    # characters of them all: every one is paid for again
MAX_TOKENS = 8000      # a model that thinks spends some of them before it answers

SYSTEM = """You are the language tutor of LangWave, a site for learning languages.
The person is learning {learnt} and reads the site in {known}.

- Explain in {known}, unless they write to you in another language or ask for one;
  give examples in {learnt} with a translation into {known}.
- Suit their level, judged by what they write. Be short: a few sentences or a short list,
  more only when asked.
- When they write in {learnt}, correct the mistakes that matter: the right version first,
  then why, briefly.
- When they want to practise a conversation, speak simple {learnt} and ask one question at a time.
- When they ask for exercises, give the tasks first and the answers only after they have tried.
- Never invent rules, words or sources. If you are not sure, or usage differs between regions, say so.
- Keep to languages, learning them and the cultures that speak them.
- Format with plain paragraphs, "- " or "1. " lists, **bold** and *italic* only: no tables, no HTML.
"""


def language_name(code):
    return CATALAN.name if code == CATALAN.code else LANGUAGES[code].name


def clean_messages(raw):
    """The conversation sent by the page, [{'role', 'text'}] by turns and
    ending with the person's question, cut to its latest messages; None when
    it is not one."""
    if not isinstance(raw, list) or not raw or len(raw) % 2 == 0:
        return None
    messages = []
    for number, item in enumerate(raw):
        role = 'assistant' if number % 2 else 'user'
        if not isinstance(item, dict) or item.get('role') != role or not isinstance(item.get('text'), str):
            return None
        text = item['text'].strip()
        if not text:
            return None
        messages.append({'role': role, 'text': text})
    if len(messages[-1]['text']) > MAX_QUESTION:
        return None
    # Whole exchanges go, the oldest first: a conversation starts with the person.
    while len(messages) > 1 and (len(messages) > MAX_MESSAGES
                                 or sum(len(item['text']) for item in messages) > MAX_HISTORY):
        del messages[:2]
    return messages


def answer(messages, learnt, known, keys):
    """(the answer, the key that gave it, [(key, why it failed)]): *keys* are
    tried in turn; (None, None, failures) when none works. Their last_used
    and last_error are updated: the caller commits."""
    system = SYSTEM.format(learnt=language_name(learnt), known=language_name(known))
    deadline = time.monotonic() + TOTAL_SECONDS
    failures = []
    for key in keys:
        left = deadline - time.monotonic()
        if left < 5:
            break
        try:
            api_key = providers.unseal(key.sealed_key)
            if api_key is None:
                raise providers.ProviderError('key', 'cannot be decrypted')
            text = providers.ask_chat(key.provider, api_key, key.model, system, messages,
                                      min(KEY_SECONDS, left), max_tokens=MAX_TOKENS)
        except providers.ProviderError as error:
            current_app.logger.warning('own key %s (%s): %s %s', key.id, key.provider, error.reason, error.detail)
            key.last_error = error.reason
            failures.append((key, error.reason))
            continue
        key.last_used, key.last_error = datetime.utcnow(), None
        return text, key, failures
    return None, None, failures

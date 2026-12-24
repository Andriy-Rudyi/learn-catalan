// Stands in for the platform's "sdk": keeps kv and cache in memory, writes down api calls.
export const store = new Map();
export const calls = [];
export const answers = {};

export class BotApiError extends Error {
  constructor(code) {
    super(`error ${code}`);
    this.code = code;
  }
}
export class EndpointError extends Error {}
export class InputFile {
  constructor(content, name, options) {
    Object.assign(this, { content, name, ...options });
  }
}

const right = (key) => {
  if (!/^[\w.:/-]{1,128}$/.test(key)) throw new Error(`not a key: ${key}`);
  return key;
};
export const kv = {
  get: async (key) => (store.has(right(key)) ? JSON.parse(store.get(key)) : null),
  set: async (key, value) => { store.set(right(key), JSON.stringify(value)); },
  add: async (key, value) => (store.has(right(key)) ? false : Boolean(store.set(key, JSON.stringify(value)))),
  compareAndSwap: async (key, expected, value) => {
    const ok = store.get(right(key)) === JSON.stringify(expected);
    if (ok) store.set(key, JSON.stringify(value));
    return { ok, value: JSON.parse(store.get(key)) };
  },
};
export const cache = {
  get: (key) => kv.get(`cache:${key}`),
  set: (key, value) => kv.set(`cache:${key}`, value),
};
export const api = new Proxy({}, {
  get: (_target, method) => async (params) => {
    calls.push([method, params]);
    return answers[method]?.(params) ?? {};
  },
});

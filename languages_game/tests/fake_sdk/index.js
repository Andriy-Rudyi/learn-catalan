// Stands in for the platform's "sdk": keeps kv in memory, writes down api calls.
export const store = new Map();
export const calls = [];
export const answers = {};

export class BotApiError extends Error {
  constructor(code) {
    super(`error ${code}`);
    this.code = code;
  }
}
export class InputFile {
  constructor(content, name, options) {
    Object.assign(this, { content, name, ...options });
  }
}

export const kv = {
  get: async (key) => (store.has(key) ? JSON.parse(store.get(key)) : null),
  set: async (key, value) => { store.set(key, JSON.stringify(value)); },
};
export const api = new Proxy({}, {
  get: (_target, method) => async (params) => {
    calls.push([method, params]);
    return answers[method]?.(params) ?? {};
  },
});

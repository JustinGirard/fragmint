/** Fragmint-owned error boundary; RPC errors may have an underlying cause. */
export class FragmintError extends Error {
  constructor(message, { cause } = {}) {
    super(message, { cause });
    this.name = 'FragmintError';
  }
}

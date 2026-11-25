/** Only the demo domain command; no real graph, peer, or authentication logic. */
export type CommandHandler = (data: Record<string, unknown>) => unknown | Promise<unknown>;
export type CommandRegistry = ReadonlyMap<string, CommandHandler>;

export function helloWorld(data: Record<string, unknown>): { message: string } {
  if (typeof data.name !== 'string' || !data.name.trim()) throw new Error('name_must_be_nonempty_string');
  return { message: `Hello, ${data.name}!` };
}

export function createHelloRegistry(): CommandRegistry {
  return new Map<string, CommandHandler>([['hello_world', helloWorld]]);
}

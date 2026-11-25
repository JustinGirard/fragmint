/** Browser-side demonstration command registry, not an inbound web server. */
export function helloWorld({ name }) {
  if (typeof name !== 'string' || name.trim().length === 0) {
    throw new TypeError('name_must_be_nonempty_string');
  }
  return { message: `Hello, ${name}!` };
}

export function createHelloRegistry() {
  return new Map([['hello_world', helloWorld]]);
}

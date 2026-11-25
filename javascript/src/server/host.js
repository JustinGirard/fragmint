import { createHelloRegistry } from './commands.js';

/**
 * In-process peer request handler. This is NOT a network listener/relay.
 * The transport boundary is a browser MessagePort acquired by its caller.
 */
export class FragmintPeerHandler {
  constructor(registry = createHelloRegistry()) { this.registry = registry; }

  async handle(request) {
    if (!request || typeof request.command_id !== 'string' || !request.data || typeof request.data !== 'object') {
      throw new Error('invalid_command_envelope');
    }
    const handler = this.registry.get(request.command_id);
    if (!handler) throw new Error(`unknown_command:${request.command_id}`);
    return await handler(request.data);
  }

  attach(port) {
    const onMessage = async (event) => {
      const packet = event.data;
      if (!packet || typeof packet.id !== 'string') return;
      try { port.postMessage({ id: packet.id, result: await this.handle(packet.request) }); }
      catch (error) { port.postMessage({ id: packet.id, error: String(error.message ?? error) }); }
    };
    port.addEventListener('message', onMessage);
    port.start?.();
    return () => port.removeEventListener('message', onMessage);
  }
}

/** Send one demonstrator request over a caller-provided browser MessagePort. */
export function requestPeer(port, request, { timeoutMs = 3000 } = {}) {
  return new Promise((resolve, reject) => {
    const id = `fragmint-${Math.random().toString(36).slice(2)}`;
    const cleanup = () => { clearTimeout(timer); port.removeEventListener('message', onMessage); };
    const onMessage = (event) => {
      if (event.data?.id !== id) return;
      cleanup();
      if ('error' in event.data) reject(new Error(event.data.error));
      else resolve(event.data.result);
    };
    const timer = setTimeout(() => { cleanup(); reject(new Error('peer_timeout')); }, timeoutMs);
    port.addEventListener('message', onMessage);
    port.start?.();
    port.postMessage({ id, request });
  });
}

/** Separate Node.js HTTP host - NOT imported by the browser-safe package root. */
import { createServer, type IncomingMessage, type Server, type ServerResponse } from 'node:http';
import type { AddressInfo } from 'node:net';
import { createHelloRegistry } from './commands.js';
import type { CommandRegistry } from './commands.js';

const MAX_BODY_BYTES = 64 * 1024;

export class FragmintHost {
  private readonly registry: CommandRegistry;
  private readonly server: Server;

  constructor(registry: CommandRegistry = createHelloRegistry()) {
    this.registry = registry;
    this.server = createServer((request, response) => { void this.dispatch(request, response); });
  }

  private async dispatch(request: IncomingMessage, response: ServerResponse): Promise<void> {
    const reply = (status: number, result: unknown): void => {
      if (!response.headersSent) {
        response.writeHead(status, { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' });
      }
      response.end(JSON.stringify(result));
    };
    if (request.url !== '/cmd' || request.method !== 'POST') {
      reply(404, { error: 'unknown_route' }); return;
    }
    try {
      const parts: Buffer[] = [];
      let total = 0;
      for await (const chunk of request) {
        const buffer = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk as Uint8Array);
        total += buffer.length;
        if (total > MAX_BODY_BYTES) throw new Error('request_too_large');
        parts.push(buffer);
      }
      const payload: unknown = JSON.parse(Buffer.concat(parts).toString('utf8'));
      if (!payload || typeof payload !== 'object' || Array.isArray(payload)) throw new Error('invalid_command_envelope');
      const envelope = payload as Record<string, unknown>;
      if (typeof envelope.command_id !== 'string' || !envelope.data || typeof envelope.data !== 'object' || Array.isArray(envelope.data)) {
        throw new Error('invalid_command_envelope');
      }
      const handler = this.registry.get(envelope.command_id);
      if (!handler) { reply(404, { error: `unknown_command:${envelope.command_id}` }); return; }
      reply(201, await handler(envelope.data as Record<string, unknown>));
    } catch (err) {
      const error = err instanceof Error ? err.message : String(err);
      reply(error === 'request_too_large' ? 413 : 400, { error });
    }
  }

  async listen(port = 8765, host = '127.0.0.1'): Promise<number> {
    return await new Promise<number>((resolve, reject) => {
      const onError = (error: Error): void => { this.server.off('error', onError); reject(error); };
      this.server.once('error', onError);
      this.server.listen(port, host, () => {
        this.server.off('error', onError);
        resolve((this.server.address() as AddressInfo).port);
      });
    });
  }

  async close(): Promise<void> {
    if (!this.server.listening) return;
    await new Promise<void>((resolve, reject) => {
      this.server.close((err) => err ? reject(err) : resolve());
    });
  }
}

import { FragmintError } from './errors.js';
import { validateInvoke, HELLO_WORLD_COMMAND } from './models.js';

/**
 * Browser-first HTTP transport facade using NodeJobs JS invocation keys.
 * Deliberately does not import Node-only child_process or MCP SDK.
 * The separate upstream NodeJobs JS implementation is currently private.
 */
export class FragmintClient {
  constructor({ servers, fetchFn = globalThis.fetch } = {}) {
    if (!servers || typeof servers !== 'object') throw new FragmintError('servers_required');
    if (typeof fetchFn !== 'function') throw new FragmintError('fetch_required');
    this.servers = servers;
    this.fetchFn = fetchFn;
  }

  /** @param {{serverAlias:string,commandId:string,data:object}} request */
  async invoke(request) {
    const { server, commandId, data } = validateInvoke(request, this.servers);
    const base = server.baseUrl ?? `${server.protocol ?? 'http'}://${server.host ?? '127.0.0.1'}:${server.port}`;
    const path = server.path ?? '/cmd';
    if (!/^https?:\/\//.test(base) || !path.startsWith('/')) throw new FragmintError('invalid_http_endpoint');
    const transportCommand = server.commands?.[commandId]?.transportCommand ?? commandId;
    let response;
    try {
      response = await this.fetchFn(`${base.replace(/\/$/, '')}${path}`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ command_id: transportCommand, data }),
      });
    } catch (cause) {
      throw new FragmintError('transport_failed', { cause });
    }
    if (![200, 201].includes(response.status)) {
      throw new FragmintError(`http_${response.status}:${await response.text()}`);
    }
    try { return await response.json(); }
    catch (cause) { throw new FragmintError('invalid_json_response', { cause }); }
  }

  async helloWorld(name = 'world', { serverAlias = 'local' } = {}) {
    return this.invoke({ serverAlias, commandId: HELLO_WORLD_COMMAND, data: { name } });
  }
}

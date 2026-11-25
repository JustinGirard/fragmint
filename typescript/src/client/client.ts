import { FragmintError } from './errors.js';
import { HELLO_WORLD_COMMAND } from './models.js';
import type { HelloWorldResult, InvokeSpec, ServerSpec } from './models.js';

export interface FragmintClientOptions {
  servers: Record<string, ServerSpec>;
  fetchFn?: typeof fetch;
}

/** HTTP-only first TypeScript client adapter (Node-oriented SDK, browser-safe imports).
 * This is NEW TypeScript client code aligned to NodeJobs' existing JS InvokeSpec;
 * NodeJobs currently has BaseData.ts but no published TS ClientService.
 */
export class FragmintClient {
  readonly servers: Record<string, ServerSpec>;
  private readonly fetchFn: typeof fetch;

  constructor({ servers, fetchFn = globalThis.fetch }: FragmintClientOptions) {
    if (!servers || typeof servers !== 'object') throw new FragmintError('servers_required');
    if (typeof fetchFn !== 'function') throw new FragmintError('fetch_required');
    this.servers = servers;
    this.fetchFn = fetchFn;
  }

  async invoke({ serverAlias, commandId, data }: InvokeSpec): Promise<unknown> {
    if (!serverAlias?.trim()) throw new FragmintError('server_alias_required');
    if (!commandId?.trim()) throw new FragmintError('command_id_required');
    if (!data || typeof data !== 'object' || Array.isArray(data)) throw new FragmintError('data_must_be_object');
    const server = this.servers[serverAlias];
    if (!server) throw new FragmintError(`unknown_server_alias:${serverAlias}`);
    if (server.transport && server.transport !== 'http') throw new FragmintError(`unsupported_transport:${server.transport}`);
    const spec = server.commands?.[commandId];
    for (const param of spec?.requiredParams ?? []) {
      if (!Object.prototype.hasOwnProperty.call(data, param)) throw new FragmintError(`missing_required_param:${param}`);
    }
    const url = server.baseUrl ?? `${server.protocol ?? 'http'}://${server.host ?? '127.0.0.1'}:${server.port}`;
    const path = server.path ?? '/cmd';
    if (!/^https?:\/\//.test(url) || !path.startsWith('/')) throw new FragmintError('invalid_http_endpoint');
    let response: Response;
    try {
      response = await this.fetchFn(`${url.replace(/\/$/, '')}${path}`, {
        method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ command_id: spec?.transportCommand ?? commandId, data }),
      });
    } catch (cause) {
      throw new FragmintError('transport_failed', { cause });
    }
    if (response.status !== 200 && response.status !== 201) {
      throw new FragmintError(`http_${response.status}:${await response.text()}`);
    }
    try { return await response.json() as unknown; }
    catch (cause) { throw new FragmintError('invalid_json_response', { cause }); }
  }

  async helloWorld(name = 'world', serverAlias = 'local'): Promise<HelloWorldResult> {
    return await this.invoke({ serverAlias, commandId: HELLO_WORLD_COMMAND, data: { name } }) as HelloWorldResult;
  }
}

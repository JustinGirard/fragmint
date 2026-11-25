/**
 * NodeJobs-compatible JS field names (not a new BaseData implementation).
 * Keep validation intentionally minimal until upstream JS BaseData can be
 * distributed browser-safely; see docs/dependency-audit.md.
 */
import { FragmintError } from './errors.js';

export const HELLO_WORLD_COMMAND = 'hello_world';

/** @param {unknown} request */
export function validateInvoke(request, servers) {
  if (!request || typeof request !== 'object' || Array.isArray(request)) {
    throw new FragmintError('invalid_invoke_payload');
  }
  const { serverAlias, commandId, data } = request;
  if (typeof serverAlias !== 'string' || !serverAlias.trim()) throw new FragmintError('server_alias_required');
  if (typeof commandId !== 'string' || !commandId.trim()) throw new FragmintError('command_id_required');
  if (!data || typeof data !== 'object' || Array.isArray(data)) throw new FragmintError('data_must_be_object');
  const server = servers[serverAlias.trim()];
  if (!server) throw new FragmintError(`unknown_server_alias:${serverAlias}`);
  if (server.transport && server.transport !== 'http') throw new FragmintError(`unsupported_browser_transport:${server.transport}`);
  const required = server.commands?.[commandId.trim()]?.requiredParams ?? [];
  for (const key of required) {
    if (!Object.hasOwn(data, key)) throw new FragmintError(`missing_required_param:${key}`);
  }
  return { commandId: commandId.trim(), data, server };
}

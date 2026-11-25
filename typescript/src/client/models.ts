/** NodeJobs JS/TypeScript-facing vocabulary; not an existing TS ClientService. */
export const HELLO_WORLD_COMMAND = 'hello_world' as const;

export interface ServerSpec {
  transport?: 'http';
  baseUrl?: string;
  host?: string;
  port?: number;
  protocol?: 'http' | 'https';
  path?: string;
  commands?: Record<string, { requiredParams: string[]; transportCommand?: string }>;
}

export interface InvokeSpec {
  serverAlias: string;
  commandId: string;
  data: Record<string, unknown>;
}

export interface HelloWorldResult { message: string; }

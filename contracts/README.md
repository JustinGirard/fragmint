# Shared contracts

Fixtures here document **only implemented** cross-language behavior. The RPC envelope uses the existing NodeJobs/ThinHost HTTP `/cmd` shape (`command_id`, `data`). The high-level invocation API uses language-specific NodeJobs conventions (Python/C# snake_case, JS/TS camelCase). A new command requires a spec and fixture update before being advertised as supported.

No authentication, transport availability, graph, peer, or publication protocol is specified by this scaffold. Future protocol decisions should live in this directory only after review.

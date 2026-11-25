namespace Fragmint.Client;

/// <summary>Only the demonstration contract, not a graph data model.</summary>
public sealed record HelloWorldResult(string Message);

/// <summary>Reserved for future application-facing domain models.</summary>
public sealed record FragmintServerConfig(Uri BaseUrl, string CommandPath = "/cmd");

namespace Fragmint.Client;

using System.Net;
using System.Net.Http.Json;
using System.Text.Json;

/// <summary>
/// Thin initial HTTP command client. Uses existing NodeJobs /cmd wire envelope,
/// not an invented Fragmint protocol. Nodejobs.Client is not yet published on
/// NuGet, so its ClientService is not silently copied into this package.
/// </summary>
public sealed class FragmintClient : IDisposable
{
    private readonly HttpClient _httpClient;
    private readonly bool _ownsClient;
    private readonly FragmintServerConfig _server;

    public FragmintClient(FragmintServerConfig server, HttpClient? httpClient = null)
    {
        _server = server;
        _ownsClient = httpClient is null;
        _httpClient = httpClient ?? new HttpClient();
    }

    /// <summary>Advanced raw-command escape hatch; domain operations belong here later.</summary>
    public async Task<JsonElement> InvokeAsync(
        string commandId,
        IReadOnlyDictionary<string, object?> data,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(commandId)) throw new FragmintException("command_id_required");
        if (data is null) throw new FragmintException("data_required");
        if (!_server.CommandPath.StartsWith('/')) throw new FragmintException("invalid_command_path");
        var endpoint = new Uri(_server.BaseUrl, _server.CommandPath);
        using var request = new HttpRequestMessage(HttpMethod.Post, endpoint)
        {
            Content = JsonContent.Create(new { command_id = commandId, data })
        };
        using var response = await _httpClient.SendAsync(request, cancellationToken).ConfigureAwait(false);
        var body = await response.Content.ReadAsStringAsync(cancellationToken).ConfigureAwait(false);
        if (response.StatusCode != HttpStatusCode.OK && response.StatusCode != HttpStatusCode.Created)
            throw new FragmintException($"http_{(int)response.StatusCode}:{body}");
        try
        {
            using var json = JsonDocument.Parse(body);
            return json.RootElement.Clone();
        }
        catch (JsonException error)
        {
            throw new FragmintException("invalid_json_response", error);
        }
    }

    public async Task<HelloWorldResult> HelloWorldAsync(
        string name = "world", CancellationToken cancellationToken = default)
    {
        var data = new Dictionary<string, object?> { ["name"] = name };
        var result = await InvokeAsync("hello_world", data, cancellationToken).ConfigureAwait(false);
        var parsed = result.Deserialize<HelloWorldResult>(new JsonSerializerOptions(JsonSerializerDefaults.Web));
        return parsed ?? throw new FragmintException("invalid_hello_world_result");
    }

    public void Dispose()
    {
        if (_ownsClient) _httpClient.Dispose();
    }
}

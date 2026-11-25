namespace Fragmint.Server;

using System.Net;
using System.Text;
using System.Text.Json;

/// <summary>
/// Deliberately minimal loopback-only HTTP host for the sample. This is not
/// an existing Nodejobs.Client command host, and has NO authentication.
/// Replace the host adapter when an upstream .NET command host becomes available.
/// </summary>
public sealed class FragmintHost : IAsyncDisposable
{
    private readonly HttpListener _listener = new();
    private Task? _loop;
    public int Port { get; }

    public FragmintHost(int port = 8765)
    {
        if (port < 1 || port > 65535) throw new ArgumentOutOfRangeException(nameof(port));
        Port = port;
        _listener.Prefixes.Add($"http://127.0.0.1:{port}/");
    }

    public void Start()
    {
        if (_listener.IsListening) throw new InvalidOperationException("host_already_started");
        _listener.Start();
        _loop = Task.Run(ServeAsync);
    }

    private async Task ServeAsync()
    {
        while (_listener.IsListening)
        {
            HttpListenerContext context;
            try { context = await _listener.GetContextAsync().ConfigureAwait(false); }
            catch (HttpListenerException) when (!_listener.IsListening) { break; }
            catch (ObjectDisposedException) when (!_listener.IsListening) { break; }
            await DispatchAsync(context).ConfigureAwait(false);
        }
    }

    private static async Task DispatchAsync(HttpListenerContext context)
    {
        var response = context.Response;
        try
        {
            if (context.Request.HttpMethod != "POST" || context.Request.Url?.AbsolutePath != "/cmd")
            {
                await WriteJsonAsync(response, 404, new { error = "unknown_route" });
                return;
            }
            if (context.Request.ContentLength64 > 65536)
            {
                await WriteJsonAsync(response, 413, new { error = "request_too_large" });
                return;
            }
            using var buffer = new MemoryStream();
            await context.Request.InputStream.CopyToAsync(buffer).ConfigureAwait(false);
            if (buffer.Length > 65536)
            {
                await WriteJsonAsync(response, 413, new { error = "request_too_large" });
                return;
            }
            buffer.Position = 0;
            using var body = await JsonDocument.ParseAsync(buffer).ConfigureAwait(false);
            if (!body.RootElement.TryGetProperty("command_id", out var id)
                || id.ValueKind != JsonValueKind.String
                || !body.RootElement.TryGetProperty("data", out var data))
                throw new ArgumentException("invalid_command_envelope");
            var result = FragmintCommands.Handle(id.GetString()!, data);
            await WriteJsonAsync(response, 201, result);
        }
        catch (KeyNotFoundException error) { await WriteJsonAsync(response, 404, new { error = error.Message }); }
        catch (Exception error) { await WriteJsonAsync(response, 400, new { error = error.Message }); }
        finally { response.Close(); }
    }

    private static async Task WriteJsonAsync(HttpListenerResponse response, int status, object result)
    {
        var payload = JsonSerializer.SerializeToUtf8Bytes(result);
        response.StatusCode = status;
        response.ContentType = "application/json; charset=utf-8";
        response.ContentLength64 = payload.LongLength;
        await response.OutputStream.WriteAsync(payload).ConfigureAwait(false);
    }

    public async Task StopAsync()
    {
        if (!_listener.IsListening) return;
        _listener.Stop();
        if (_loop is not null) await _loop.ConfigureAwait(false);
    }

    public async ValueTask DisposeAsync()
    {
        await StopAsync().ConfigureAwait(false);
        _listener.Close();
    }
}

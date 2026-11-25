namespace Fragmint.Tests;

using Fragmint.Client;
using System.Net.Http;
using Xunit;

public sealed class FragmintClientTests
{
    [Fact]
    public async Task OutboundClientUsesCommandEnvelope()
    {
        using var handler = new FakeHandler();
        using var http = new HttpClient(handler);
        using var client = new FragmintClient(new FragmintServerConfig(new Uri("http://127.0.0.1:8765/")), http);
        var result = await client.HelloWorldAsync("Fragmint");
        Assert.Equal("Hello, Fragmint!", result.Message);
        Assert.Contains("\"command_id\":\"hello_world\"", handler.LastBody);
        Assert.Contains("\"name\":\"Fragmint\"", handler.LastBody);
    }

    private sealed class FakeHandler : HttpMessageHandler
    {
        public string LastBody { get; private set; } = "";
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            LastBody = await request.Content!.ReadAsStringAsync(ct);
            return new HttpResponseMessage(System.Net.HttpStatusCode.Created)
            {
                Content = new StringContent("{\"message\":\"Hello, Fragmint!\"}")
            };
        }
    }
}

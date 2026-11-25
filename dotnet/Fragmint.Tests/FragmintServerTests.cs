namespace Fragmint.Tests;

using Fragmint.Client;
using Fragmint.Server;
using System.Net;
using System.Net.Sockets;
using Xunit;

public sealed class FragmintServerTests
{
    [Fact]
    public async Task RealLoopbackServerDispatchesHelloWorld()
    {
        var port = AvailablePort();
        await using var host = new FragmintHost(port);
        host.Start();
        using var client = new FragmintClient(new FragmintServerConfig(new Uri($"http://127.0.0.1:{port}/")));
        var result = await client.HelloWorldAsync("Fragmint");
        Assert.Equal("Hello, Fragmint!", result.Message);
    }

    private static int AvailablePort()
    {
        var socket = new TcpListener(IPAddress.Loopback, 0);
        socket.Start();
        var port = ((IPEndPoint)socket.LocalEndpoint).Port;
        socket.Stop();
        return port;
    }
}

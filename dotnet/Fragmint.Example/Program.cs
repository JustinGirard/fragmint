using Fragmint.Client;
using Fragmint.Server;

await using var host = new FragmintHost(8765);
host.Start();
using var client = new FragmintClient(new FragmintServerConfig(new Uri("http://127.0.0.1:8765/")));
var reply = await client.HelloWorldAsync("Fragmint");
Console.WriteLine(reply.Message); // Hello, Fragmint!

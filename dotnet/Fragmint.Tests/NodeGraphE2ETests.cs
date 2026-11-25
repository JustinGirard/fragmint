namespace Fragmint.Tests;

using Fragmint.Client;
using Xunit;

// Approved Python journey translated to C#. The real-HTTP fixture and domain API
// are TDD targets; this is not a claim that the current scaffold passes the test.
public sealed class NodeGraphE2ETests
{
    private const bool Debug = true;
    private static void DPrint(string message)
    {
        if (Debug) Console.WriteLine($"PROOF {message}");
    }

    [Fact]
    public async Task DeveloperCanTakeNodeAndGraphFullCircleOverRealHttp()
    {
        await using var host = await RealHttpHostFixture.StartAsync();
        var testAccount = host.TestAccount;
        var testFile = host.TestFile;
        var testBytes = host.TestBytes;
        using var client = Fragmint.Connect(
            host: host.Url,
            account: Fragmint.Account(email: testAccount.Email, token: testAccount.Token));

        // 1. No graph setup required for the first node.
        var d_profile = await client.Nodes.CreateAsync(
            client.Nodes.Args.Create(type: "FieldSet", name: "Profile"));
        var d_default_graph = await client.Graphs.DefaultAsync(client.Graphs.Args.Default());
        Assert.Equal(d_default_graph.Id, d_profile.GraphId);
        Assert.Equivalent(
            new[] { d_default_graph },
            await client.Graphs.ListAsync(client.Graphs.Args.List()));
        DPrint($"default graph: {d_default_graph.Id}, {d_profile.Id}");

        // 2. Edit, then read through a fresh client to prove persistence.
        await client.Nodes.EditAsync(client.Nodes.Args.Edit(
            id: d_profile.Id,
            data: client.Nodes.Args.ProfileFields(title: "Hello", count: 2)));
        using var reopened = Fragmint.Connect(host: host.Url, account: testAccount.Credentials);
        var d_reloaded = await reopened.Nodes.GetAsync(reopened.Nodes.Args.Get(id: d_profile.Id));
        Assert.Equivalent(client.Nodes.Args.ProfileFields(title: "Hello", count: 2), d_reloaded.Data);
        DPrint($"node edit persisted: {d_profile.Id}");

        // 3. Export one node as portable data; import a copy into another graph.
        var d_node_export = await reopened.Nodes.ExportAsync(
            reopened.Nodes.Args.Export(id: d_profile.Id));
        var d_project = await reopened.Graphs.CreateAsync(
            reopened.Graphs.Args.Create(name: "My Project"));
        var d_imported_node = await reopened.Nodes.ImportAsync(
            reopened.Nodes.Args.Import(source: d_node_export, graph: d_project.Id));
        Assert.NotEqual(d_profile.Id, d_imported_node.Id);
        Assert.Equal(d_project.Id, d_imported_node.GraphId);
        d_reloaded = await reopened.Nodes.GetAsync(reopened.Nodes.Args.Get(id: d_profile.Id));
        Assert.Equivalent(d_reloaded.Data, d_imported_node.Data);
        DPrint($"node import: {d_profile.Id}, {d_imported_node.Id}");

        // 4. Build and edit a graph, explicitly selecting it.
        var d_second = await reopened.Nodes.CreateAsync(reopened.Nodes.Args.Create(
            type: "FieldSet", name: "Settings", graph: d_project.Id));
        await reopened.Nodes.EditAsync(reopened.Nodes.Args.Edit(
            id: d_second.Id,
            data: reopened.Nodes.Args.SettingsFields(theme: "dark")));
        var d_project_read = await reopened.Graphs.GetAsync(
            reopened.Graphs.Args.Get(id: d_project.Id));
        Assert.True(new HashSet<string>(d_project_read.Nodes.Select(d_n => d_n.Name))
            .SetEquals(new[] { "Profile", "Settings" }));
        var d_default_read = await reopened.Graphs.GetAsync(
            reopened.Graphs.Args.Get(id: d_default_graph.Id));
        Assert.True(new HashSet<string>(d_default_read.Nodes.Select(d_n => d_n.Id))
            .SetEquals(new[] { d_profile.Id }));
        DPrint($"explicit graph isolated: {d_project.Id}");

        // 5. Export the complete graph; import it under a new identity.
        var d_graph_export = await reopened.Graphs.ExportAsync(
            reopened.Graphs.Args.Export(id: d_project.Id));
        var d_restored = await reopened.Graphs.ImportAsync(
            reopened.Graphs.Args.Import(source: d_graph_export, name: "Restored Project"));
        Assert.NotEqual(d_project.Id, d_restored.Id);
        d_project_read = await reopened.Graphs.GetAsync(reopened.Graphs.Args.Get(id: d_project.Id));
        Assert.True(host.EquivalentGraph(d_restored, d_project_read));
        DPrint($"graph import: {d_project.Id}, {d_restored.Id}");

        // 6. Upload real local bytes into that graph.
        var d_receipt = await reopened.Graphs.UploadAsync(reopened.Graphs.Args.Upload(
            id: d_restored.Id, source: testFile, path: "assets/example.bin"));
        Assert.Equal(testBytes.Length, d_receipt.Size);
        Assert.Equal(host.Sha256(testBytes), d_receipt.Sha256);
        Assert.Equal(testBytes, await host.ServerFileBytesAsync(d_restored.Id, "assets/example.bin"));
        DPrint($"upload bytes: {d_receipt.Size}, {d_receipt.Sha256}");

        // 7. Download the graph, including its uploaded file.
        var d_archive = await reopened.Graphs.DownloadAsync(
            reopened.Graphs.Args.Download(id: d_restored.Id));
        Assert.Equal(testBytes, host.ArchiveContents(d_archive)["assets/example.bin"]);
        DPrint($"download archive: {d_restored.Id}");

        // 8. Re-import the downloaded graph and check the whole round trip.
        var d_round_trip = await reopened.Graphs.ImportAsync(
            reopened.Graphs.Args.Import(source: d_archive, name: "Round Trip"));
        Assert.True(host.EquivalentGraph(d_round_trip, d_restored));
        Assert.Equal(
            testBytes,
            await host.ServerFileBytesAsync(d_round_trip.Id, "assets/example.bin"));
        DPrint($"graph round trip: {d_round_trip.Id}");
    }
}

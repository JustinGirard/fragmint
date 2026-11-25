namespace Fragmint.Server;

using System.Text.Json;

/// <summary>Single demo command-handler core, with room for future domain commands.</summary>
public static class FragmintCommands
{
    public static object Handle(string commandId, JsonElement data)
    {
        if (commandId != "hello_world") throw new KeyNotFoundException($"unknown_command:{commandId}");
        if (data.ValueKind != JsonValueKind.Object || !data.TryGetProperty("name", out var name)
            || name.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(name.GetString()))
            throw new ArgumentException("name_must_be_nonempty_string");
        return new { message = $"Hello, {name.GetString()}!" };
    }
}

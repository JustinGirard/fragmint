namespace Fragmint.Client;

public sealed class FragmintException : Exception
{
    public FragmintException(string message) : base(message) { }
    public FragmintException(string message, Exception inner) : base(message, inner) { }
}

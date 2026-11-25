# Fragmint for .NET (`Fragmint`)

A small .NET 8 scaffold with a client using the existing NodeJobs HTTP `/cmd` envelope and a deliberately minimal **loopback-only** `HttpListener` host. The upstream `Nodejobs.Client` source exists but its NuGet publication is unverified; this scaffold therefore does not pretend to import it or silently vendor it. When the upstream package becomes available, migrate the HTTP adapter to the genuine `ClientService` contract. See `docs/dependency-audit.md`.

```sh
dotnet restore dotnet/Fragmint.sln
dotnet build dotnet/Fragmint.sln -c Release
dotnet test dotnet/Fragmint.sln -c Release --no-build
dotnet run --project dotnet/Fragmint.Example/Fragmint.Example.csproj
dotnet pack dotnet/Fragmint/Fragmint.csproj -c Release
```

Run from repository root. Example output: `Hello, Fragmint!`. Security: no auth, only loopback. It is not a full .NET NodeJobs server port.

using System.Diagnostics;

namespace BloodLab.Harness;

/// <summary>Observability: every step is a span; the Host exports spans to ClickHouse.</summary>
public static class Telemetry
{
    public const string SourceName = "BloodLab.Harness";
    public static readonly ActivitySource Source = new(SourceName);
}

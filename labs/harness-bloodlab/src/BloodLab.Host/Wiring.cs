using System.Collections.Concurrent;
using System.Diagnostics;
using BloodLab.Domain.Interpretation;
using BloodLab.Harness;
using BloodLab.Infrastructure;
using BloodLab.ML;
using Microsoft.Extensions.AI;
using ModelContextProtocol.Client;
using Neo4j.Driver;
using OllamaSharp;
using OpenTelemetry;
using OpenTelemetry.Trace;

namespace BloodLab.Host;

public sealed record Settings(string OllamaUrl, string Model, string ClickHouse, string Neo4jUrl, string Neo4jUser, string Neo4jPassword, string? McpUrl, string? ReviewerUrl, string Skills)
{
    public static Settings FromEnvironment()
    {
        static string Env(string name, string fallback) => Environment.GetEnvironmentVariable(name) is { Length: > 0 } v ? v : fallback;
        var password = Env("LAB_PASSWORD", "bloodlab-local");
        return new(
            Env("OLLAMA_URL", "http://127.0.0.1:11434"), Env("OLLAMA_MODEL", "qwen3:8b"),
            Env("CLICKHOUSE", $"Host=127.0.0.1;Port=8123;Username=lab;Password={password}"),
            Env("NEO4J_URL", "bolt://127.0.0.1:7687"), "neo4j", password,
            Environment.GetEnvironmentVariable("MCP_URL"), Environment.GetEnvironmentVariable("REVIEWER_URL"),
            Env("SKILLS_DIR", FindUpwards("skills")));
    }

    /// <summary>"dotnet run" starts in the project folder, so look for the folder in the parents too.</summary>
    public static string FindUpwards(string name)
    {
        for (var dir = new DirectoryInfo(Directory.GetCurrentDirectory()); dir is not null; dir = dir.Parent)
            if (Directory.Exists(Path.Combine(dir.FullName, name))) return Path.Combine(dir.FullName, name);
        return name;
    }
}

/// <summary>Sends every finished span to ClickHouse.</summary>
public sealed class ClickHouseSpanExporter(ClickHouseStore store) : BaseExporter<Activity>
{
    public override ExportResult Export(in Batch<Activity> batch)
    {
        try
        {
            foreach (var activity in batch) store.RecordSpanAsync(activity).GetAwaiter().GetResult();
            return ExportResult.Success;
        }
        catch (Exception e)
        {
            Console.Error.WriteLine($"span export failed: {e.Message}");
            return ExportResult.Failure;
        }
    }
}

/// <summary>Lab alert channel: the console and a list the API exposes. A real service would page a person.</summary>
public sealed class AlertLog : IAlertSink
{
    private readonly ConcurrentQueue<Alert> _alerts = new();

    public IEnumerable<Alert> List() => _alerts;

    public Task RaiseAsync(Alert alert, CancellationToken ct)
    {
        _alerts.Enqueue(alert);
        Console.Error.WriteLine($"ALERT order {alert.OrderId}: {alert.Reason}");
        return Task.CompletedTask;
    }
}

public sealed class ConsoleApproval(string approver, bool auto) : IApprovalGate
{
    public Task<ApprovalDecision> DecideAsync(InterpretationReport report, ApprovalEvidence evidence, CancellationToken ct)
    {
        Console.WriteLine($"\n----- source report -----\n{evidence.Source}");
        Console.WriteLine($"\n----- flagged by the harness -----\n{LabHarness.Describe(evidence.Findings)}");
        foreach (var note in evidence.Notes) Console.WriteLine($"NOTE: {note}");
        foreach (var problem in evidence.OpenProblems) Console.WriteLine($"OPEN PROBLEM: {problem}");
        Console.WriteLine($"\n----- preliminary report, order {report.OrderId} -----\n{report.Text}\n-----");
        if (auto) return Task.FromResult(new ApprovalDecision(true, "auto-approval (lab only)", ""));
        Console.Write("Release this report? [y/N] ");
        var yes = string.Equals(Console.ReadLine()?.Trim(), "y", StringComparison.OrdinalIgnoreCase);
        return Task.FromResult(new ApprovalDecision(yes, approver, yes ? "" : "rejected at the console"));
    }
}

/// <summary>For the HTTP API: the run waits until a person posts a decision.</summary>
public sealed class PendingApprovals : IApprovalGate
{
    private readonly ConcurrentDictionary<string, (InterpretationReport Report, ApprovalEvidence Evidence, TaskCompletionSource<ApprovalDecision> Decision)> _pending = new();

    public IEnumerable<object> List() => _pending.Values.Select(p => new { p.Report.OrderId, p.Report.Text, p.Evidence.Source, p.Evidence.Findings, p.Evidence.Notes, p.Evidence.OpenProblems });

    public bool Decide(string orderId, ApprovalDecision decision) => _pending.TryRemove(orderId, out var p) && p.Decision.TrySetResult(decision);

    public async Task<ApprovalDecision> DecideAsync(InterpretationReport report, ApprovalEvidence evidence, CancellationToken ct)
    {
        var source = new TaskCompletionSource<ApprovalDecision>(TaskCreationOptions.RunContinuationsAsynchronously);
        if (!_pending.TryAdd(report.OrderId, (report, evidence, source))) throw new InvalidOperationException("This order already waits for approval.");
        try { return await source.Task.WaitAsync(ct); }
        finally { _pending.TryRemove(report.OrderId, out _); }
    }
}

public sealed class Lab : IAsyncDisposable
{
    public required Settings Settings { get; init; }
    public required ClickHouseStore ClickHouse { get; init; }
    public required Neo4jStore Graph { get; init; }
    public required IDriver Driver { get; init; }
    public required IChatClient Chat { get; init; }
    public required IReadOnlyList<AITool> Tools { get; init; }
    public required PatternClassifier Classifier { get; init; }
    public required SkillLibrary Skills { get; init; }
    public McpClient? Mcp { get; init; }
    public AlertLog Alerts { get; } = new();
    public TracerProvider? Tracing { get; init; }
    private readonly HttpClient _http = new() { Timeout = TimeSpan.FromMinutes(5) };

    public static async Task<Lab> OpenAsync(Settings settings, CancellationToken ct = default)
    {
        var clickHouse = new ClickHouseStore(settings.ClickHouse);
        await clickHouse.EnsureSchemaAsync(ct);
        // The containers are published on 127.0.0.1 only, so IPv6 is not needed.
        var driver = GraphDatabase.Driver(settings.Neo4jUrl, AuthTokens.Basic(settings.Neo4jUser, settings.Neo4jPassword), o => o.WithIpv6Enabled(false));
        var graph = new Neo4jStore(driver);
        var tracing = Sdk.CreateTracerProviderBuilder()
            .AddSource(Telemetry.SourceName)
            .AddProcessor(new BatchActivityExportProcessor(new ClickHouseSpanExporter(clickHouse)))
            .Build();

        McpClient? mcp = null;
        IReadOnlyList<AITool> tools = [];
        if (settings.McpUrl is { } url)
        {
            mcp = await McpClient.CreateAsync(new HttpClientTransport(new HttpClientTransportOptions { Endpoint = new Uri(url) }), cancellationToken: ct);
            tools = [.. await mcp.ListToolsAsync(cancellationToken: ct)];
        }

        var http = new HttpClient { BaseAddress = new Uri(settings.OllamaUrl), Timeout = TimeSpan.FromMinutes(10) };
        IChatClient chat = new ChatClientBuilder(new OllamaApiClient(http, settings.Model))
            .UseOpenTelemetry(sourceName: Telemetry.SourceName)
            .Build();

        return new Lab
        {
            Settings = settings, ClickHouse = clickHouse, Graph = graph, Driver = driver, Chat = chat, Tools = tools,
            Classifier = PatternClassifier.Train(), Skills = SkillLibrary.Load(settings.Skills), Mcp = mcp, Tracing = tracing,
        };
    }

    public LabHarness Harness(HarnessOptions options, IApprovalGate approval)
    {
        IReviewerChannel? reviewer = Settings.ReviewerUrl is { } url && options.AgentReview ? new A2AReviewer(new Uri(url), _http) : null;
        var agents = new SubAgents(Chat, options.Sandbox ? Tools : [], () => Model.Options());
        return new LabHarness(agents, new HarnessPorts(Graph, ClickHouse, Graph, approval, Classifier, reviewer, Alerts), Skills, options);
    }

    public async ValueTask DisposeAsync()
    {
        Tracing?.Dispose();
        if (Mcp is not null) await Mcp.DisposeAsync();
        await Driver.DisposeAsync();
        ClickHouse.Dispose();
        _http.Dispose();
    }
}

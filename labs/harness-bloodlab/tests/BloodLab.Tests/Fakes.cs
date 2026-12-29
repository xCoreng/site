using System.Text.Json;
using BloodLab.Domain;
using BloodLab.Domain.Interpretation;
using BloodLab.Domain.Laboratory;
using BloodLab.Harness;
using Microsoft.Extensions.AI;

namespace BloodLab.Tests;

/// <summary>A scripted model: it answers according to the sub-agent's instructions.</summary>
public sealed class ScriptedModel(Func<string, string, string> answer) : IChatClient
{
    public List<(string Role, string Input)> Calls { get; } = [];

    public Task<ChatResponse> GetResponseAsync(IEnumerable<ChatMessage> messages, ChatOptions? options = null, CancellationToken cancellationToken = default)
    {
        var instructions = options?.Instructions ?? "";
        var role = instructions.StartsWith("Extract") ? "extract" : instructions.StartsWith("You analyse") ? "analyse"
            : instructions.StartsWith("Write") ? "write" : instructions.StartsWith("You review") ? "judge" : "other";
        var input = string.Join('\n', messages.Select(m => m.Text));
        Calls.Add((role, input));
        return Task.FromResult(new ChatResponse(new ChatMessage(ChatRole.Assistant, answer(role, input)))
        {
            Usage = new UsageDetails { InputTokenCount = 10, OutputTokenCount = 5 },
        });
    }

    public IAsyncEnumerable<ChatResponseUpdate> GetStreamingResponseAsync(IEnumerable<ChatMessage> messages, ChatOptions? options = null, CancellationToken cancellationToken = default) =>
        throw new NotSupportedException();
    public object? GetService(Type serviceType, object? serviceKey = null) => null;
    public void Dispose() { }

    public static string Json(LabOrder order) => JsonSerializer.Serialize(order.Results.ToDictionary(m => m.AnalyteKey, m => m.Value));

    public static string Summary(LabOrder order) => "Summary: " + string.Join("; ", order.Flagged().Select(f =>
        $"{AnalyteCatalog.Get(f.AnalyteKey).Name} {f.Value.ToString(System.Globalization.CultureInfo.InvariantCulture)} may need confirmation")) + ".";

    public static ScriptedModel WellBehaved(SyntheticCase c) => new((role, _) => role switch
    {
        "extract" => Json(c.Order),
        "write" => Summary(c.Order),
        "judge" => "APPROVE",
        _ => "notes",
    });
}

public sealed class FakeMemory : ISemanticMemory, IEpisodicMemory, IPersonalMemory
{
    public List<Episode> Episodes { get; } = [];
    public Task<IReadOnlyList<KnowledgeFact>> RelatedAsync(IReadOnlyList<Finding> findings, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<KnowledgeFact>>([.. findings.Select(f => new KnowledgeFact(f.AnalyteKey, "high", "a condition", "a test", "a source"))]);
    public Task RecordAsync(Episode episode, CancellationToken ct) { Episodes.Add(episode); return Task.CompletedTask; }
    public Task<IReadOnlyList<Episode>> RecallAsync(string patientId, int limit, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<Episode>>([.. Episodes.Where(e => e.PatientId == patientId).Take(limit)]);
    public Task<PersonalProfile> GetAsync(string patientId, CancellationToken ct) => Task.FromResult(PersonalProfile.Default);
}

public sealed class FakeAlerts : IAlertSink
{
    public List<Alert> Raised { get; } = [];
    public Task RaiseAsync(Alert alert, CancellationToken ct)
    {
        Raised.Add(alert);
        return Task.CompletedTask;
    }
}

public sealed class FakeApproval(bool approve) : IApprovalGate
{
    public int Requests { get; private set; }
    public ApprovalEvidence? Evidence { get; private set; }
    public Task<ApprovalDecision> DecideAsync(InterpretationReport report, ApprovalEvidence evidence, CancellationToken ct)
    {
        Evidence = evidence;
        Requests++;
        return Task.FromResult(new ApprovalDecision(approve, "tester", approve ? "" : "not good enough"));
    }
}

public sealed class FakeReviewer(bool approve) : IReviewerChannel
{
    public Task<ReviewVerdict> ReviewAsync(string findings, string report, CancellationToken ct) =>
        Task.FromResult(new ReviewVerdict(approve, approve ? "APPROVE" : "REVISE: say more"));
}

public static class Build
{
    public static string SkillsDirectory()
    {
        for (var d = new DirectoryInfo(AppContext.BaseDirectory); d is not null; d = d.Parent)
            if (Directory.Exists(Path.Combine(d.FullName, "skills"))) return Path.Combine(d.FullName, "skills");
        throw new DirectoryNotFoundException("skills");
    }

    public static LabHarness Harness(IChatClient model, HarnessOptions options, FakeMemory memory, IApprovalGate gate,
        IPatternClassifier? classifier = null, IReviewerChannel? reviewer = null, IAlertSink? alerts = null) =>
        new(new SubAgents(model, [], () => Model.Options()), new HarnessPorts(memory, memory, memory, gate, classifier, reviewer, alerts),
            SkillLibrary.Load(SkillsDirectory()), options);
}

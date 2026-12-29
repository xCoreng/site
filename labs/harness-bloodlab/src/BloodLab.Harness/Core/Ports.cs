using BloodLab.Domain.Interpretation;
using BloodLab.Domain.Laboratory;

namespace BloodLab.Harness;

/// <summary>Semantic knowledge: stable facts and relations (Neo4j in the lab).</summary>
public interface ISemanticMemory
{
    Task<IReadOnlyList<KnowledgeFact>> RelatedAsync(IReadOnlyList<Finding> findings, CancellationToken ct);
}

public sealed record KnowledgeFact(string Analyte, string Direction, string Condition, string ConfirmWith, string Source);

/// <summary>Episodic experience: what happened in earlier runs (ClickHouse in the lab).</summary>
public interface IEpisodicMemory
{
    Task RecordAsync(Episode episode, CancellationToken ct);
    Task<IReadOnlyList<Episode>> RecallAsync(string patientId, int limit, CancellationToken ct);
}

public sealed record Episode(DateTimeOffset At, string RunId, string PatientId, string Kind, string Content);

/// <summary>Personalised memory: how this subject wants to be addressed.</summary>
public interface IPersonalMemory
{
    Task<PersonalProfile> GetAsync(string patientId, CancellationToken ct);
}

public sealed record PersonalProfile(string ReadingLevel, string Language, IReadOnlyList<string> KnownContext)
{
    public static readonly PersonalProfile Default = new("plain", "en", []);
}

public interface ISandbox
{
    Task<string> RunAsync(string jsonRequest, CancellationToken ct);
}

/// <summary>Agent-to-agent: an independent reviewer reached over a protocol.</summary>
public interface IReviewerChannel
{
    Task<ReviewVerdict> ReviewAsync(string findings, string report, CancellationToken ct);
}

public sealed record ReviewVerdict(bool Approved, string Comment);

/// <summary>Human in the loop.</summary>
public interface IApprovalGate
{
    Task<ApprovalDecision> DecideAsync(InterpretationReport report, ApprovalEvidence evidence, CancellationToken ct);
}

/// <summary>What the approver must see next to the draft.</summary>
public sealed record ApprovalEvidence(string Source, IReadOnlyList<Finding> Findings, IReadOnlyList<string> Notes, IReadOnlyList<string> OpenProblems);

/// <summary>Tells a person that a run needs attention. Written by code, never by the model.</summary>
public interface IAlertSink
{
    Task RaiseAsync(Alert alert, CancellationToken ct);
}

public sealed record Alert(string OrderId, string PatientId, string Reason);

public sealed record ApprovalDecision(bool Approved, string Approver, string Reason);

/// <summary>Second opinion from a classical model (ML.NET).</summary>
public interface IPatternClassifier
{
    (Pattern Pattern, float Confidence) Classify(LabOrder order);
}

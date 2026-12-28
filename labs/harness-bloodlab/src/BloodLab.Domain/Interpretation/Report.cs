using BloodLab.Domain.Laboratory;

namespace BloodLab.Domain.Interpretation;

public enum ReportState { Draft, Evaluated, PendingApproval, Released, Rejected, Escalated }

public sealed record DomainEvent(string Name, string Detail, DateTimeOffset At);

/// <summary>Aggregate root of the Interpretation context. Nothing reaches a patient without a named approver.</summary>
public sealed class InterpretationReport(string orderId, string patientId)
{
    private readonly List<DomainEvent> _events = [];

    public string OrderId { get; } = orderId;
    public string PatientId { get; } = patientId;
    public string Text { get; private set; } = "";
    public ReportState State { get; private set; } = ReportState.Draft;
    public string? ApprovedBy { get; private set; }
    public IReadOnlyList<DomainEvent> Events => _events;

    public void Write(string text)
    {
        Require(ReportState.Draft);
        ArgumentException.ThrowIfNullOrWhiteSpace(text);
        Text = text;
        Raise("ReportDrafted", $"{text.Length} chars");
    }

    public void MarkEvaluated(bool passed, string detail)
    {
        Require(ReportState.Draft);
        if (passed) State = ReportState.Evaluated;
        Raise(passed ? "ReportPassedEvaluation" : "ReportFailedEvaluation", detail);
    }

    public void RequestApproval()
    {
        Require(ReportState.Evaluated);
        State = ReportState.PendingApproval;
        Raise("ApprovalRequested", OrderId);
    }

    public void Approve(string approver)
    {
        Require(ReportState.PendingApproval);
        ArgumentException.ThrowIfNullOrWhiteSpace(approver);
        (State, ApprovedBy) = (ReportState.Released, approver);
        Raise("ReportReleased", approver);
    }

    public void Reject(string approver, string reason)
    {
        Require(ReportState.PendingApproval);
        State = ReportState.Rejected;
        Raise("ReportRejected", $"{approver}: {reason}");
    }

    /// <summary>Critical values and repeated evaluation failures bypass the model and go to a person.</summary>
    public void Escalate(string reason)
    {
        if (State is ReportState.Released or ReportState.Rejected) throw new InvalidOperationException("A closed report cannot be escalated.");
        State = ReportState.Escalated;
        Raise("Escalated", reason);
    }

    private void Require(ReportState expected)
    {
        if (State != expected) throw new InvalidOperationException($"Operation requires state {expected}; report is {State}.");
    }

    private void Raise(string name, string detail) => _events.Add(new DomainEvent(name, detail, DateTimeOffset.UtcNow));
}

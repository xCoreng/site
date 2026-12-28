namespace BloodLab.Harness;

/// <summary>One switch per component, so that each one can be removed and measured.</summary>
public sealed record HarnessOptions
{
    public bool Sandbox { get; init; } = true;
    public bool SubAgents { get; init; } = true;
    public bool Compression { get; init; } = true;
    public bool Evaluator { get; init; } = true;
    public bool ApprovalLoop { get; init; } = true;
    public bool SemanticMemory { get; init; } = true;
    public bool EpisodicMemory { get; init; } = true;
    public bool PersonalMemory { get; init; } = true;
    public bool Skills { get; init; } = true;
    public bool Constraints { get; init; } = true;
    public bool Heuristics { get; init; } = true;
    public bool AgentReview { get; init; } = true;
    public int MaxRevisions { get; init; } = 2;
    public int ContextBudgetTokens { get; init; } = 3000;

    public static HarnessOptions Full => new();

    public static HarnessOptions Bare => new()
    {
        Sandbox = false, SubAgents = false, Compression = false, Evaluator = false, ApprovalLoop = false,
        SemanticMemory = false, EpisodicMemory = false, PersonalMemory = false, Skills = false,
        Constraints = false, Heuristics = false, AgentReview = false,
    };
}

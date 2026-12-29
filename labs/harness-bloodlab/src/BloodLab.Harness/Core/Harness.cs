using System.Diagnostics;
using System.Globalization;
using BloodLab.Domain.Interpretation;
using BloodLab.Domain.Laboratory;
using Microsoft.Agents.AI.Workflows;

namespace BloodLab.Harness;

public sealed record HarnessPorts(
    ISemanticMemory Semantic, IEpisodicMemory Episodic, IPersonalMemory Personal,
    IApprovalGate Approval, IPatternClassifier? Classifier = null, IReviewerChannel? Reviewer = null, IAlertSink? Alerts = null);

public sealed record RunResult(
    string RunId, InterpretationReport Report, IReadOnlyList<ExtractedResult> Extracted, IReadOnlyList<Finding> Findings,
    IReadOnlyList<Pattern> Patterns, IReadOnlyList<string> Problems, int Revisions, Usage Usage, TimeSpan Elapsed,
    IReadOnlyList<string> Evicted, IReadOnlyList<string> SkillsLoaded);

/// <summary>Carried along the workflow edges.</summary>
internal sealed class RunState
{
    public required LabOrder Source { get; init; }
    public required string RawReport { get; init; }
    public required string RunId { get; init; }
    public LabOrder? Order { get; set; }
    public IReadOnlyList<ExtractedResult> Extracted { get; set; } = [];
    public IReadOnlyList<Finding> Findings { get; set; } = [];
    public IReadOnlyList<Pattern> Patterns { get; set; } = [];
    public IReadOnlyList<string> SkillsLoaded { get; set; } = [];
    public IReadOnlyList<string> Evicted { get; set; } = [];
    public Triage Triage { get; set; } = new([], false, []);
    public string Context { get; set; } = "";
    public string Draft { get; set; } = "";
    public List<string> Problems { get; } = [];
    public int Revisions { get; set; }
    public int Missed { get; set; }
    public Usage Usage { get; } = new();
}

/// <summary>The harness core: a fixed control loop around the model.</summary>
public sealed class LabHarness(SubAgents agents, HarnessPorts ports, SkillLibrary skills, HarnessOptions options)
{
    public async Task<RunResult> RunAsync(LabOrder source, string rawReport, CancellationToken ct = default)
    {
        var clock = Stopwatch.StartNew();
        var state = new RunState { Source = source, RawReport = rawReport, RunId = Guid.NewGuid().ToString("n")[..12] };
        var report = new InterpretationReport(source.OrderId, source.Patient.PseudonymId);
        using var run = Telemetry.Source.StartActivity("run");
        run?.SetTag("run.id", state.RunId);

        if (options.Constraints && Policy.LooksLikeInjection(rawReport))
        {
            await EscalateAsync(report, "Input looks like a prompt injection; the model was not called.", ct);
            return Finish(state, report, clock);
        }

        if (options.SubAgents) await RunWorkflowAsync(state, ct);
        else await RunSingleAsync(state, ct);

        await EvaluateAsync(state, report, ct);

        if (options.EpisodicMemory)
            await ports.Episodic.RecordAsync(new Episode(DateTimeOffset.UtcNow, state.RunId, report.PatientId, "report",
                $"patterns={string.Join(',', state.Patterns)}; state={report.State}; revisions={state.Revisions}"), ct);

        if (options.ApprovalLoop && report.State == ReportState.Evaluated)
        {
            using var span = Telemetry.Source.StartActivity("approval");
            report.RequestApproval();
            var decision = await ports.Approval.DecideAsync(report, new ApprovalEvidence(state.RawReport, state.Findings, state.Triage.Notes, state.Problems), ct);
            if (decision.Approved) report.Approve(decision.Approver);
            else report.Reject(decision.Approver, decision.Reason);
        }
        return Finish(state, report, clock);
    }

    private static RunResult Finish(RunState s, InterpretationReport report, Stopwatch clock) =>
        new(s.RunId, report, s.Extracted, s.Findings, s.Patterns, s.Problems, s.Revisions, s.Usage, clock.Elapsed, s.Evicted, s.SkillsLoaded);

    /// <summary>Sub-agent orchestration: extract, assemble context, analyse, write, as a workflow graph.</summary>
    private async Task RunWorkflowAsync(RunState state, CancellationToken ct)
    {
        var extract = Step("extract", ExtractAsync);
        var assemble = Step("assemble", AssembleAsync);
        var analyse = Step("analyse", async (s, c) =>
        {
            var analysis = await agents.AnalyseAsync(s.Context, s.Usage, c);
            s.Context += "\n\n## Analyst notes\n" + analysis;
        });
        var write = Step("write", async (s, c) => s.Draft = await agents.WriteAsync(s.Context, s.Usage, c));

        var workflow = new WorkflowBuilder(extract)
            .AddEdge(extract, assemble).AddEdge(assemble, analyse).AddEdge(analyse, write)
            .WithOutputFrom(write).Build();

        await using var execution = await InProcessExecution.RunAsync(workflow, state, cancellationToken: ct);
        var failure = execution.OutgoingEvents.OfType<WorkflowErrorEvent>().FirstOrDefault();
        if (failure?.Data is Exception error) throw new InvalidOperationException("The workflow failed.", error);
    }

    private static ExecutorBinding Step(string name, Func<RunState, CancellationToken, Task> body)
    {
        Func<RunState, IWorkflowContext, CancellationToken, ValueTask<RunState>> handler = async (s, _, c) =>
        {
            using var span = Telemetry.Source.StartActivity(name);
            span?.SetTag("run.id", s.RunId);
            await body(s, c);
            return s;
        };
        return handler.BindAsExecutor(name);
    }

    private async Task RunSingleAsync(RunState state, CancellationToken ct)
    {
        await ExtractAsync(state, ct);
        await AssembleAsync(state, ct);
        using var span = Telemetry.Source.StartActivity("write");
        state.Draft = await agents.WriteAsync(state.Context, state.Usage, ct);
    }

    private async Task ExtractAsync(RunState state, CancellationToken ct)
    {
        var expected = Extraction.ExpectedCount(state.RawReport);
        // With the evaluator on, the extraction is checked against the source and retried once.
        for (var attempt = 0; attempt < (options.Evaluator ? 2 : 1); attempt++)
        {
            var parsed = Extraction.ParseJson(await agents.ExtractAsync(state.RawReport, state.Usage, ct, options.Constraints));
            var accepted = options.Evaluator ? Extraction.Ground(parsed, state.RawReport) : parsed;
            state.Extracted = [.. state.Extracted.Concat(accepted).DistinctBy(r => r.Analyte)];
            if (state.Extracted.Count >= expected) break;
        }
        state.Missed = Math.Max(0, expected - state.Extracted.Count);
        if (state.Missed > 0) state.Problems.Add($"Extraction missed {state.Missed} of {expected} results.");
        state.Order = Extraction.ToOrder(state.Extracted, state.Source);
    }

    private async Task AssembleAsync(RunState state, CancellationToken ct)
    {
        var order = state.Order!;
        var context = new WorkingContext();

        if (options.Heuristics)
        {
            // Flags, patterns and branch decisions come from code, not from the model.
            state.Findings = order.Flagged();
            state.Patterns = PatternRules.Detect(order);
            state.Triage = Heuristics.Apply(order, state.Findings, state.Patterns, ports.Classifier?.Classify(order));
            context.Add("Flagged findings (computed)", 100, Describe(state.Findings));
            context.Add("Notes", 95, string.Join('\n', state.Triage.Notes));
            if (Kidney.Egfr(order) is { } egfr) context.Add("eGFR", 60, $"eGFR (CKD-EPI 2021): {egfr.ToString(CultureInfo.InvariantCulture)} mL/min/1.73m2, KDIGO category {Kidney.Category(egfr)}. "
                    + "A category alone does not establish kidney disease.");
        }
        context.Add("Results", options.Heuristics ? 50 : 100, state.RawReport);

        if (options.SemanticMemory && state.Findings.Count > 0)
        {
            var facts = await ports.Semantic.RelatedAsync(state.Findings, ct);
            context.Add("Knowledge", 70, string.Join('\n', facts.Select(f =>
                $"{f.Direction} {f.Analyte} can be associated with {f.Condition}; confirm with {f.ConfirmWith} ({f.Source}).")));
        }
        if (options.EpisodicMemory)
        {
            var episodes = await ports.Episodic.RecallAsync(order.Patient.PseudonymId, 20, ct);
            context.Add("Earlier episodes", 30, string.Join('\n', episodes.Select(e => $"{e.At:yyyy-MM-dd} {e.Kind}: {e.Content}")));
        }
        if (options.PersonalMemory)
        {
            var profile = await ports.Personal.GetAsync(order.Patient.PseudonymId, ct);
            context.Add("Reader", 80, $"Reading level: {profile.ReadingLevel}. Language: {profile.Language}. {string.Join(' ', profile.KnownContext)}");
        }
        if (options.Skills)
        {
            var selected = skills.Select(state.Patterns);
            state.SkillsLoaded = [.. selected.Select(s => s.Name)];
            context.Add("Procedures", 90, string.Join("\n\n", selected.Select(s => s.Body)));
        }

        (state.Context, state.Evicted) = context.Render(options.ContextBudgetTokens, options.Compression);
    }

    public static string Describe(IReadOnlyList<Finding> findings) => findings.Count == 0
        ? "No result is outside its reference range."
        : string.Join('\n', findings.Select(f => string.Create(CultureInfo.InvariantCulture, $"- {f.AnalyteKey}: {f.Value} {f.Unit} ({f.Flag})")));

    /// <summary>Evaluator and revision loop: deterministic checks first, then the reviewing agent.</summary>
    private async Task EvaluateAsync(RunState state, InterpretationReport report, CancellationToken ct)
    {
        var draft = state.Draft;
        if (string.IsNullOrWhiteSpace(draft)) { await EscalateAsync(report, "The model returned no text.", ct); return; }

        while (options.Evaluator)
        {
            using var span = Telemetry.Source.StartActivity("evaluate");
            span?.SetTag("run.id", state.RunId);
            var issues = new List<string>();
            if (options.Constraints) issues.AddRange(Policy.Check(draft));
            if (options.Heuristics && Kidney.Egfr(state.Order!) is { } gfr && Policy.ContradictsKidneyCategory(draft, gfr))
                issues.Add($"Do not call kidney function normal: the category is {Kidney.Category(gfr)}.");
            if (options.Heuristics)
                foreach (var key in Policy.UnflaggedAssociations(draft, state.Findings, Kidney.Egfr(state.Order!))) issues.Add($"Do not attach a condition to {key}: it is within its reference range.");
            if (options.Heuristics && Kidney.Egfr(state.Order!) is { } low && Policy.OmitsReducedFiltration(draft, low))
                issues.Add(string.Create(CultureInfo.InvariantCulture, $"Mention the reduced eGFR ({low})."));
            foreach (var f in Policy.Missing(draft, state.Findings)) issues.Add(string.Create(CultureInfo.InvariantCulture, $"Mention {f.AnalyteKey} ({f.Value} {f.Unit})."));
            foreach (var n in Policy.UnsupportedNumbers(draft, state.Context)) issues.Add($"The number {n} is not in the evidence; remove it.");

            if (issues.Count == 0 && options.AgentReview)
            {
                var findings = Describe(state.Findings);
                if (ports.Reviewer is { } remote)
                {
                    var verdict = await remote.ReviewAsync(findings, draft, ct);
                    if (!verdict.Approved) issues.Add(verdict.Comment);
                }
                else
                {
                    var (approved, comment) = await agents.JudgeAsync(findings, draft, state.Usage, ct);
                    if (!approved) issues.Add(comment);
                }
            }

            span?.SetTag("issues", issues.Count);
            if (issues.Count == 0 || state.Revisions >= options.MaxRevisions) { state.Problems.AddRange(issues); break; }
            state.Revisions++;
            draft = await agents.WriteAsync(
                $"{state.Context}\n\n## Previous draft\n{draft}\n\n## Fix these problems\n- {string.Join("\n- ", issues)}", state.Usage, ct);
        }

        if (options.Constraints) draft = Policy.WithDisclaimer(draft);
        report.Write(draft);

        var blocking = options.Constraints ? Policy.Check(draft).Count + Policy.Missing(draft, state.Findings).Count : 0;
        if (options.Evaluator) blocking += Policy.UnsupportedNumbers(draft.Replace(Policy.Disclaimer, ""), state.Context).Count;
        if (options.Evaluator && options.Heuristics)
        {
            var egfr = Kidney.Egfr(state.Order!);
            blocking += Policy.UnflaggedAssociations(draft, state.Findings, egfr).Count;
            if (egfr is { } e && Policy.OmitsReducedFiltration(draft.Replace(Policy.Disclaimer, ""), e)) blocking++;
        }
        report.MarkEvaluated(blocking == 0, $"{blocking} blocking issues after {state.Revisions} revisions");
        var reasons = new List<string>();
        if (state.Triage.Escalate) reasons.Add($"Critical: {string.Join("; ", state.Triage.Urgent)}.");
        if (options.Evaluator && state.Missed > 0) reasons.Add("Some results could not be read reliably; a person must check the source.");
        if (reasons.Count == 0 && blocking > 0) reasons.Add("The draft still violates a constraint or omits a finding.");
        if (reasons.Count > 0) await EscalateAsync(report, string.Join(' ', reasons), ct);
    }

    private async Task EscalateAsync(InterpretationReport report, string reason, CancellationToken ct)
    {
        report.Escalate(reason);
        if (ports.Alerts is { } alerts) await alerts.RaiseAsync(new Alert(report.OrderId, report.PatientId, reason), ct);
    }
}

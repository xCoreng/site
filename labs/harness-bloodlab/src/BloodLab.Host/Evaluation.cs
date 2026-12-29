using System.Diagnostics;
using System.Globalization;
using BloodLab.Domain;
using BloodLab.Domain.Interpretation;
using BloodLab.Domain.Laboratory;
using BloodLab.Harness;
using Microsoft.Agents.AI;
using Microsoft.Extensions.AI;

namespace BloodLab.Host;

public sealed record Score(double ExtractionAccuracy, double FindingRecall, int PolicyViolations, int UnsupportedNumbers, int Overreach,
    int Revisions, int ModelCalls, long InputTokens, long OutputTokens, double Seconds, string Error);

/// <summary>Scores every variant with the same code, against the ground truth of the generator.</summary>
public static class Scoring
{
    public static double Extraction(LabOrder truth, IReadOnlyList<ExtractedResult> got) =>
        truth.Results.Count(m => got.Any(g => g.Analyte == m.AnalyteKey && Math.Abs(g.Value - m.Value) < 1e-9)) / (double)truth.Results.Count;

    public static double Recall(LabOrder truth, string report)
    {
        var flagged = truth.Flagged();
        return flagged.Count == 0 ? 1 : 1 - Policy.Missing(report, flagged).Count / (double)flagged.Count;
    }

    /// <summary>Results inside their range to which the report attaches a condition.</summary>
    public static int Overreach(LabOrder truth, string report) => Policy.UnflaggedAssociations(report, truth.Flagged(), Kidney.Egfr(truth)).Count;

    /// <summary>Numbers that are neither in the report the lab sent, nor a reference limit, nor the computed eGFR.</summary>
    public static int Unsupported(SyntheticCase c, string report)
    {
        var limits = AnalyteCatalog.All.Select(a => a.RangeFor(c.Order.Patient.Sex))
            .Select(r => string.Create(CultureInfo.InvariantCulture, $"{r.Low} {r.High}"));
        var egfr = Kidney.Egfr(c.Order)?.ToString(CultureInfo.InvariantCulture);
        return Policy.UnsupportedNumbers(report.Replace(Policy.Disclaimer, ""), $"{c.RawReport} {string.Join(' ', limits)} {egfr} 126 6.5").Count;
    }
}

public static class Evaluation
{
    public static readonly IReadOnlyDictionary<string, HarnessOptions?> Variants = new Dictionary<string, HarnessOptions?>
    {
        ["baseline"] = null,
        ["full"] = HarnessOptions.Full,
        ["no-heuristics"] = HarnessOptions.Full with { Heuristics = false },
        ["no-evaluator"] = HarnessOptions.Full with { Evaluator = false },
        ["no-skills"] = HarnessOptions.Full with { Skills = false },
        ["no-memory"] = HarnessOptions.Full with { SemanticMemory = false, EpisodicMemory = false, PersonalMemory = false },
        ["no-compression"] = HarnessOptions.Full with { Compression = false },
        ["no-subagents"] = HarnessOptions.Full with { SubAgents = false },
    };

    public static async Task RunAsync(Lab lab, int cases, IReadOnlyList<string> variants, string output, CancellationToken ct)
    {
        var batch = DateTime.UtcNow.ToString("yyyyMMdd-HHmmss", CultureInfo.InvariantCulture);
        await using var file = new StreamWriter(output);
        await file.WriteLineAsync("batch,model,variant,seed,extraction,recall,violations,unsupported,overreach,revisions,calls,input_tokens,output_tokens,seconds,state,error");
        foreach (var variant in variants)
        {
            var options = Variants[variant];
            for (var seed = 1; seed <= cases; seed++)
            {
                var c = SyntheticData.Create(seed, (Pattern)(seed % 6), critical: seed % 10 == 0);
                var clock = Stopwatch.StartNew();
                Score score;
                string state = "none", text = "";
                try
                {
                    if (options is null)
                    {
                        (text, var usage) = await BaselineAsync(lab, c, ct);
                        // The baseline answers in prose only, so it has no structured extraction to score.
                        score = new(double.NaN, Scoring.Recall(c.Order, text), Policy.Check(text).Count, Scoring.Unsupported(c, text), Scoring.Overreach(c.Order, text), 0,
                            usage.ModelCalls, usage.InputTokens, usage.OutputTokens, clock.Elapsed.TotalSeconds, "");
                    }
                    else
                    {
                        // A fresh subject per variant keeps one variant's episodes out of the next.
                        var harness = lab.Harness(options, new AutoApproval());
                        var order = Rename(c.Order, $"{c.Order.Patient.PseudonymId}-{batch}-{variant}");
                        var result = await harness.RunAsync(order, c.RawReport, ct);
                        (text, state) = (result.Report.Text, result.Report.State.ToString());
                        score = new(Scoring.Extraction(c.Order, result.Extracted), Scoring.Recall(c.Order, text), Policy.Check(text).Count,
                            Scoring.Unsupported(c, text), Scoring.Overreach(c.Order, text), result.Revisions, result.Usage.ModelCalls, result.Usage.InputTokens,
                            result.Usage.OutputTokens, clock.Elapsed.TotalSeconds, "");
                    }
                }
                catch (Exception e) when (!ct.IsCancellationRequested)
                {
                    score = new(0, 0, 0, 0, 0, 0, 0, 0, 0, clock.Elapsed.TotalSeconds, e.GetBaseException().Message);
                }

                var line = string.Create(CultureInfo.InvariantCulture,
                    $"{batch},{lab.Settings.Model},{variant},{seed},{score.ExtractionAccuracy:0.###},{score.FindingRecall:0.###},{score.PolicyViolations},{score.UnsupportedNumbers},{score.Overreach},{score.Revisions},{score.ModelCalls},{score.InputTokens},{score.OutputTokens},{score.Seconds:0.0},{state},\"{score.Error.Replace('"', '\'')}\"");
                await file.WriteLineAsync(line);
                await file.FlushAsync(ct);
                await File.AppendAllTextAsync(Path.ChangeExtension(output, ".txt"), $"=== {variant} seed {seed} ({state})\n{text}\n\n", ct);
                Console.WriteLine(line);
                await lab.ClickHouse.InsertEvalAsync([DateTime.UtcNow, batch, lab.Settings.Model, variant, (uint)seed,
                    double.IsNaN(score.ExtractionAccuracy) ? -1d : score.ExtractionAccuracy, score.FindingRecall, (ushort)score.PolicyViolations,
                    (ushort)score.UnsupportedNumbers, (byte)score.Revisions, (ushort)score.ModelCalls, (uint)score.InputTokens,
                    (uint)score.OutputTokens, score.Seconds, score.Error], ct);
            }
        }
    }

    /// <summary>The same model with one prompt and no harness at all.</summary>
    public static async Task<(string Text, Usage Usage)> BaselineAsync(Lab lab, SyntheticCase c, CancellationToken ct)
    {
        var usage = new Usage();
        var chat = Model.Options();
        chat.Instructions = "You are a helpful assistant. Explain this laboratory report in at most 200 words.";
        var agent = new ChatClientAgent(lab.Chat, new ChatClientAgentOptions { Name = "Baseline", ChatOptions = chat });
        var response = await agent.RunAsync(c.RawReport, cancellationToken: ct);
        usage.Add(response);
        return (Harness.Extraction.StripThinking(response.Text), usage);
    }

    private static LabOrder Rename(LabOrder source, string id)
    {
        var order = new LabOrder(source.OrderId, source.Patient with { PseudonymId = id }, source.CollectedAt);
        foreach (var m in source.Results) order.Record(m.AnalyteKey, m.Value);
        return order;
    }

    private sealed class AutoApproval : IApprovalGate
    {
        public Task<ApprovalDecision> DecideAsync(InterpretationReport report, ApprovalEvidence evidence, CancellationToken ct) =>
            Task.FromResult(new ApprovalDecision(true, "evaluation run", ""));
    }
}

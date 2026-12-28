using System.Globalization;
using BloodLab.Domain.Interpretation;
using BloodLab.Domain.Laboratory;

namespace BloodLab.Harness;

public sealed record Triage(bool Escalate, bool ClassifierDisagrees, IReadOnlyList<string> Notes);

/// <summary>Decision heuristics: what to do at the branches, decided before the model writes.</summary>
public static class Heuristics
{
    public static Triage Apply(LabOrder order, IReadOnlyList<Finding> findings, IReadOnlyList<Pattern> patterns,
        (Pattern Pattern, float Confidence)? secondOpinion)
    {
        var notes = new List<string>();
        var critical = findings.Where(f => f.IsCritical).ToList();
        foreach (var f in critical)
            notes.Add(string.Create(CultureInfo.InvariantCulture, $"CRITICAL: {f.AnalyteKey} {f.Value} {f.Unit}. Say that a clinician must be contacted now."));
        if (order.ValueOf("hemoglobin") is not null && order.ValueOf("ferritin") is null)
            notes.Add("Ferritin was not measured: recommend it before discussing iron status.");

        var disagrees = false;
        if (secondOpinion is { Confidence: >= 0.6f } opinion)
        {
            disagrees = opinion.Pattern == Pattern.None ? patterns.Count > 0 : !patterns.Contains(opinion.Pattern);
            if (disagrees) notes.Add($"The statistical model suggests {opinion.Pattern} but the rules do not agree: state the uncertainty.");
        }
        return new Triage(critical.Count > 0, disagrees, notes);
    }
}

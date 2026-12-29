using System.Globalization;
using BloodLab.Domain.Interpretation;
using BloodLab.Domain.Laboratory;

namespace BloodLab.Harness;

public sealed record Triage(IReadOnlyList<string> Urgent, bool ClassifierDisagrees, IReadOnlyList<string> Notes)
{
    public bool Escalate => Urgent.Count > 0;
}

/// <summary>Decision heuristics: what to do at the branches, decided before the model writes.</summary>
public static class Heuristics
{
    public static Triage Apply(LabOrder order, IReadOnlyList<Finding> findings, IReadOnlyList<Pattern> patterns,
        (Pattern Pattern, float Confidence)? secondOpinion)
    {
        var notes = new List<string>();
        var critical = findings.Where(f => f.IsCritical).ToList();
        var urgent = critical.Select(f => string.Create(CultureInfo.InvariantCulture, $"{f.AnalyteKey} {f.Value} {f.Unit}")).ToList();
        var egfr = Kidney.Egfr(order);
        // Rules over more than one value: a single critical limit per analyte does not see these.
        if (egfr < 15) urgent.Add(string.Create(CultureInfo.InvariantCulture, $"eGFR {egfr} (kidney failure range)"));
        if (new[] { "hemoglobin", "wbc", "platelets" }.All(k => findings.Any(f => f.AnalyteKey == k && f.Flag is Flag.Low or Flag.CriticalLow)))
            urgent.Add("haemoglobin, white cells and platelets all low");
        foreach (var u in urgent) notes.Add($"CRITICAL: {u}. Say that a clinician must be contacted now.");
        if (egfr < 60)
            notes.Add(string.Create(CultureInfo.InvariantCulture, $"eGFR {egfr} is below 60: say that filtration looks reduced and needs to be repeated."));
        if (order.ValueOf("hemoglobin") is not null && order.ValueOf("ferritin") is null)
            notes.Add("Ferritin was not measured: recommend it before discussing iron status.");

        var disagrees = false;
        if (secondOpinion is { Confidence: >= 0.6f } opinion)
        {
            disagrees = opinion.Pattern == Pattern.None ? patterns.Count > 0 : !patterns.Contains(opinion.Pattern);
            if (disagrees) notes.Add($"The statistical model suggests {opinion.Pattern} but the rules do not agree: state the uncertainty.");
        }
        return new Triage(urgent, disagrees, notes);
    }
}

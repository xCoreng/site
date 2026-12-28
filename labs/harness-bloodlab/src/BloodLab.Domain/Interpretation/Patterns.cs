using BloodLab.Domain.Laboratory;

namespace BloodLab.Domain.Interpretation;

/// <summary>Patterns are hypotheses to be confirmed by a clinician, never diagnoses.</summary>
public enum Pattern { None, IronDeficiency, Dysglycaemia, ReducedKidneyFunction, ThyroidUnderactivity, InflammatoryResponse }

public static class PatternRules
{
    public static IReadOnlyList<Pattern> Detect(LabOrder order)
    {
        var sex = order.Patient.Sex;
        bool Below(string k) => order.ValueOf(k) is { } v && v < AnalyteCatalog.Get(k).RangeFor(sex).Low;
        bool Above(string k) => order.ValueOf(k) is { } v && v > AnalyteCatalog.Get(k).RangeFor(sex).High;

        var found = new List<Pattern>();
        if (Below("hemoglobin") && Below("ferritin")) found.Add(Pattern.IronDeficiency);
        // ADA diagnostic thresholds: HbA1c >= 6.5 % or fasting glucose >= 126 mg/dL (needs confirmation).
        if (order.ValueOf("hba1c") >= 6.5 || order.ValueOf("glucose") >= 126) found.Add(Pattern.Dysglycaemia);
        if (Above("creatinine") && Kidney.Egfr(order) < 60) found.Add(Pattern.ReducedKidneyFunction);
        if (Above("tsh")) found.Add(Pattern.ThyroidUnderactivity);
        if (Above("wbc")) found.Add(Pattern.InflammatoryResponse);
        return found;
    }
}

public static class Kidney
{
    /// <summary>CKD-EPI 2021 creatinine equation (race-free), mL/min/1.73 m2.</summary>
    public static double? Egfr(double creatinine, int ageYears, Sex sex)
    {
        if (creatinine <= 0 || ageYears < 18) return null;
        var (kappa, alpha) = sex == Sex.Female ? (0.7, -0.241) : (0.9, -0.302);
        var egfr = 142 * Math.Pow(Math.Min(creatinine / kappa, 1), alpha) * Math.Pow(Math.Max(creatinine / kappa, 1), -1.200)
                   * Math.Pow(0.9938, ageYears) * (sex == Sex.Female ? 1.012 : 1.0);
        return Math.Round(egfr, 1);
    }

    public static double? Egfr(LabOrder order) =>
        order.ValueOf("creatinine") is { } c ? Egfr(c, order.Patient.AgeYears, order.Patient.Sex) : null;
}

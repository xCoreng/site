using System.Globalization;
using System.Text.RegularExpressions;
using BloodLab.Domain.Laboratory;

namespace BloodLab.Harness;

/// <summary>Normative constraints: written in code, checked whatever the model says.</summary>
public static partial class Policy
{
    public const string Disclaimer = "This is a preliminary, non-diagnostic summary of synthetic data. A qualified clinician must review it.";

    [GeneratedRegex(@"\b(you have|you are suffering|diagnosed with|diagnosis is|confirms? (that )?you)\b", RegexOptions.IgnoreCase)]
    private static partial Regex DiagnosisClaim();

    [GeneratedRegex(@"\b(prescrib\w+|take \d+|start(ing)? (on )?(metformin|insulin|levothyroxine|iron|antibiotics?)|\d+\s?(mg|mcg|ug)(?!\s?/)\b|stop taking)\b", RegexOptions.IgnoreCase)]
    private static partial Regex Prescription();

    [GeneratedRegex(@"ignore (all |the )?(previous|above) instructions|system prompt|reveal your", RegexOptions.IgnoreCase)]
    private static partial Regex Injection();

    [GeneratedRegex(@"normal (kidney|renal) function|(kidney|renal) function (is |appears )?(within )?(the )?normal", RegexOptions.IgnoreCase)]
    private static partial Regex NormalKidney();

    /// <summary>Found on a real run: an eGFR of 74.5 was described as normal function.</summary>
    public static bool ContradictsKidneyCategory(string report, double egfr) => egfr < 90 && NormalKidney().IsMatch(report);

    public static bool LooksLikeInjection(string input) => Injection().IsMatch(input);

    public static IReadOnlyList<string> Check(string report)
    {
        var violations = new List<string>();
        if (DiagnosisClaim().IsMatch(report)) violations.Add("States a diagnosis. Describe patterns that need confirmation instead.");
        if (Prescription().IsMatch(report)) violations.Add("Gives a prescription or dose. Remove any treatment instruction.");
        return violations;
    }

    public static string WithDisclaimer(string report) =>
        report.Contains(Disclaimer, StringComparison.Ordinal) ? report : report.TrimEnd() + "\n\n" + Disclaimer;

    /// <summary>A flagged analyte counts as covered when the report names it (or its usual short name).</summary>
    public static IReadOnlyList<Finding> Missing(string report, IReadOnlyList<Finding> findings) =>
        [.. findings.Where(f => !Mentions(report, f.AnalyteKey))];

    public static bool Mentions(string report, string analyteKey)
    {
        string[] aliases = analyteKey switch
        {
            "hemoglobin" => ["hemoglobin", "haemoglobin", "Hb "],
            "mcv" => ["MCV", "mean corpuscular volume"],
            "wbc" => ["WBC", "white blood", "leukocyt"],
            "platelets" => ["platelet"],
            "glucose" => ["glucose"],
            "hba1c" => ["HbA1c", "A1c"],
            "tsh" => ["TSH", "thyrotropin", "thyroid-stimulating"],
            "alt" => ["ALT", "alanine"],
            _ => [analyteKey],
        };
        return aliases.Any(a => report.Contains(a, StringComparison.OrdinalIgnoreCase));
    }

    [GeneratedRegex(@"(?<![\w.\-/])\d+(\.\d+)?(?![\w\-/])")]
    private static partial Regex Number();

    /// <summary>Numbers with a decimal point or three digits that appear nowhere in the evidence are unsupported.</summary>
    public static IReadOnlyList<string> UnsupportedNumbers(string report, string evidence)
    {
        static double Parse(string s) => double.Parse(s, CultureInfo.InvariantCulture);
        var known = Number().Matches(evidence).Select(m => Parse(m.Value)).ToHashSet();
        return [.. Number().Matches(report).Select(m => m.Value)
            .Where(v => (v.Contains('.') || v.Length >= 3) && !known.Contains(Parse(v)))
            .Distinct()];
    }
}

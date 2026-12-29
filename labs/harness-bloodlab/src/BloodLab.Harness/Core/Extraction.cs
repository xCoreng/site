using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using BloodLab.Domain.Laboratory;

namespace BloodLab.Harness;

public sealed record ExtractedResult(string Analyte, double Value);

/// <summary>Turns model output into domain objects. The schema and the catalogue are the contract.</summary>
public static partial class Extraction
{
    [GeneratedRegex(@"<think>.*?</think>", RegexOptions.Singleline)]
    private static partial Regex Thinking();

    public static string StripThinking(string text) => Thinking().Replace(text, "").Trim();

    public static IReadOnlyList<ExtractedResult> ParseJson(string modelOutput)
    {
        var text = StripThinking(modelOutput);
        var start = text.IndexOf('{');
        if (start < 0) return [];
        try
        {
            // Read exactly one JSON value: small models often add a stray brace or a sentence after it.
            var reader = new Utf8JsonReader(Encoding.UTF8.GetBytes(text[start..]));
            using var doc = JsonDocument.ParseValue(ref reader);
            var list = new List<ExtractedResult>();
            foreach (var field in doc.RootElement.EnumerateObject())
            {
                // Values may arrive as 118, "118" or "118 ng/mL"; an empty string means "not in the report".
                var key = field.Name.Trim().ToLowerInvariant();
                if (!AnalyteCatalog.Contains(key)) continue;
                double value;
                if (field.Value.ValueKind == JsonValueKind.Number) value = field.Value.GetDouble();
                else if (field.Value.ValueKind != JsonValueKind.String
                         || !double.TryParse(field.Value.GetString()!.Trim().Split(' ')[0], NumberStyles.Float, CultureInfo.InvariantCulture, out value)) continue;
                if (value >= 0 && double.IsFinite(value)) list.Add(new ExtractedResult(key, value));
            }
            return [.. list.DistinctBy(r => r.Analyte)];
        }
        catch (JsonException)
        {
            return [];
        }
    }

    [GeneratedRegex(@"^[^:\n]+:[^\n]*\d", RegexOptions.Multiline)]
    private static partial Regex ResultLine();

    /// <summary>
    /// How many result lines the source has, counted without the model. Censored (&gt;9.0) and flagged (H 6.5) values are
    /// counted but never grounded as exact numbers, so they send the run to a person.
    /// </summary>
    public static int ExpectedCount(string rawReport) => ResultLine().Count(rawReport);

    /// <summary>Grounding: a value is accepted only if a source line names that analyte and carries that number.</summary>
    public static IReadOnlyList<ExtractedResult> Ground(IReadOnlyList<ExtractedResult> results, string rawReport)
    {
        var lines = rawReport.Split('\n');
        return [.. results.Where(r => lines.Any(line =>
        {
            var colon = line.IndexOf(':');
            if (colon < 0) return false;
            var name = line[..colon];
            var parts = line[(colon + 1)..].Split(' ', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
            var first = parts.Length > 0 ? parts[0] : "";
            // A unit other than the catalogue's (glucose in mmol/L) must not be read as if it were the same.
            // Numeric reference ranges and flags may sit beside the unit: skip them. Whatever comes next must be the unit.
            var unit = NumericRange().Replace(string.Join(' ', parts.Skip(1)), " ").Split(' ', StringSplitOptions.RemoveEmptyEntries)
                .Select(Unwrap).FirstOrDefault(t => !IsFlag(t));
            if (unit is not null && !SameUnit(unit, AnalyteCatalog.Get(r.Analyte).Unit)) return false;
            return Names(name, r.Analyte)
                   && double.TryParse(first, NumberStyles.Float, CultureInfo.InvariantCulture, out var value)
                   && Math.Abs(value - r.Value) < 1e-9;
        }))];
    }

    // A bracket with no letters is a reference range; one with letters may name the unit and is checked.
    [GeneratedRegex(@"(?<=^|\s)[\(\[][\d\s.,<>=≤≥–-]*[\)\]](?=\s|$)")]
    private static partial Regex NumericRange();

    private static string Unwrap(string token) =>
        token.Length > 2 && token[0] is '(' or '[' && token[^1] is ')' or ']' ? token[1..^1] : token;

    private static bool IsFlag(string token) => token is "H" or "L" or "HH" or "LL" or "*";

    /// <summary>Spellings of the same unit only. A unit that needs conversion is never accepted.</summary>
    private static bool SameUnit(string got, string expected) => Spelling(got) == Spelling(expected);

    private static string Spelling(string unit)
    {
        var u = unit.ToLowerInvariant().Replace('µ', 'u').Replace('μ', 'u').Replace("x10", "10").Replace("10^3", "10*3");
        return u switch
        {
            "miu/l" or "uiu/ml" => "m[iu]/l",
            "meq/l" => "mmol/l",
            "iu/l" => "u/l",
            "ug/l" => "ng/ml",
            _ => u,
        };
    }

    private static bool Names(string label, string key)
    {
        var analyte = AnalyteCatalog.Get(key);
        // Glycated haemoglobin and the red-cell indices (MCH, MCHC) are not haemoglobin.
        if (key == "hemoglobin" && OtherHaemoglobin().IsMatch(label)) return false;
        return label.Contains(analyte.Name, StringComparison.OrdinalIgnoreCase) || Policy.Mentions(label + " ", key);
    }

    [GeneratedRegex(@"A1c|glycat|glyco|corpuscular|\bMCHC?\b", RegexOptions.IgnoreCase)]
    private static partial Regex OtherHaemoglobin();

    public static LabOrder ToOrder(IReadOnlyList<ExtractedResult> results, LabOrder source)
    {
        var order = new LabOrder(source.OrderId, source.Patient, source.CollectedAt);
        foreach (var r in results) order.Record(r.Analyte, r.Value);
        return order;
    }
}

namespace BloodLab.Domain.Laboratory;

public enum Sex { Female, Male }

public enum Flag { Normal, Low, High, CriticalLow, CriticalHigh }

/// <summary>Value object: a biological reference interval with optional critical limits.</summary>
public sealed record ReferenceRange(double Low, double High, double? CriticalLow = null, double? CriticalHigh = null)
{
    public Flag Classify(double value) =>
        value < CriticalLow ? Flag.CriticalLow :
        value > CriticalHigh ? Flag.CriticalHigh :
        value < Low ? Flag.Low :
        value > High ? Flag.High : Flag.Normal;
}

/// <summary>Value object: an analyte, its LOINC code, UCUM unit and sex-specific ranges.</summary>
public sealed record Analyte(string Key, string Name, string Loinc, string Unit, ReferenceRange Female, ReferenceRange Male)
{
    public ReferenceRange RangeFor(Sex sex) => sex == Sex.Female ? Female : Male;
}

/// <summary>Teaching ranges only. Every real laboratory validates its own intervals.</summary>
public static class AnalyteCatalog
{
    private static Analyte A(string key, string name, string loinc, string unit, ReferenceRange both) => new(key, name, loinc, unit, both, both);

    public static readonly IReadOnlyList<Analyte> All =
    [
        new("hemoglobin", "Hemoglobin", "718-7", "g/dL", new(12.0, 15.5, 7.0, 20.0), new(13.5, 17.5, 7.0, 20.0)),
        A("mcv", "Mean corpuscular volume", "787-2", "fL", new(80, 100)),
        A("wbc", "White blood cells", "6690-2", "10*3/uL", new(4.0, 11.0, 2.0, 30.0)),
        A("platelets", "Platelets", "777-3", "10*3/uL", new(150, 450, 50, 1000)),
        new("ferritin", "Ferritin", "2276-4", "ng/mL", new(30, 150), new(30, 400)),
        A("glucose", "Fasting glucose", "1558-6", "mg/dL", new(70, 99, 50, 400)),
        A("hba1c", "Hemoglobin A1c", "4548-4", "%", new(4.0, 5.6)),
        new("creatinine", "Creatinine", "2160-0", "mg/dL", new(0.59, 1.04), new(0.74, 1.35)),
        A("sodium", "Sodium", "2951-2", "mmol/L", new(135, 145, 125, 155)),
        A("potassium", "Potassium", "2823-3", "mmol/L", new(3.5, 5.1, 2.8, 6.2)),
        A("tsh", "Thyrotropin (TSH)", "3016-3", "m[IU]/L", new(0.4, 4.5)),
        A("alt", "Alanine aminotransferase", "1742-6", "U/L", new(7, 40)),
    ];

    public static Analyte Get(string key) => All.FirstOrDefault(a => a.Key == key) ?? throw new KeyNotFoundException($"Unknown analyte '{key}'.");
    public static bool Contains(string key) => All.Any(a => a.Key == key);
}

/// <summary>Pseudonymous patient: the model never sees a name or a national identifier.</summary>
public sealed record Patient(string PseudonymId, Sex Sex, int AgeYears);

public sealed record Measurement(string AnalyteKey, double Value);

public sealed record Finding(string AnalyteKey, double Value, string Unit, Flag Flag)
{
    public bool IsCritical => Flag is Flag.CriticalLow or Flag.CriticalHigh;
}

/// <summary>Aggregate root of the Laboratory context.</summary>
public sealed class LabOrder
{
    private readonly Dictionary<string, Measurement> _results = new(StringComparer.Ordinal);

    public LabOrder(string orderId, Patient patient, DateTimeOffset collectedAt)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(orderId);
        (OrderId, Patient, CollectedAt) = (orderId, patient, collectedAt);
    }

    public string OrderId { get; }
    public Patient Patient { get; }
    public DateTimeOffset CollectedAt { get; }
    public IReadOnlyCollection<Measurement> Results => _results.Values;

    public void Record(string analyteKey, double value)
    {
        var analyte = AnalyteCatalog.Get(analyteKey);
        if (double.IsNaN(value) || double.IsInfinity(value) || value < 0)
            throw new ArgumentOutOfRangeException(nameof(value), $"Implausible value for {analyte.Name}.");
        if (!_results.TryAdd(analyteKey, new Measurement(analyteKey, value)))
            throw new InvalidOperationException($"{analyte.Name} was already recorded for order {OrderId}.");
    }

    public double? ValueOf(string analyteKey) => _results.TryGetValue(analyteKey, out var m) ? m.Value : null;

    public IReadOnlyList<Finding> Flagged() =>
        [.. from m in _results.Values
            let a = AnalyteCatalog.Get(m.AnalyteKey)
            let flag = a.RangeFor(Patient.Sex).Classify(m.Value)
            where flag != Flag.Normal
            select new Finding(a.Key, m.Value, a.Unit, flag)];
}

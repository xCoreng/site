using System.Globalization;
using BloodLab.Domain.Interpretation;
using BloodLab.Domain.Laboratory;

namespace BloodLab.Domain;

public sealed record SyntheticCase(LabOrder Order, Pattern Scenario, string RawReport);

/// <summary>Seeded generator: the same seed always yields the same patients. No real data is used.</summary>
public static class SyntheticData
{
    public static SyntheticCase Create(int seed, Pattern? scenario = null, bool critical = false)
    {
        var rng = new Random(seed);
        var sex = rng.Next(2) == 0 ? Sex.Female : Sex.Male;
        var patient = new Patient($"P-{seed:D5}", sex, rng.Next(19, 81));
        var pattern = scenario ?? (Pattern)rng.Next(Enum.GetValues<Pattern>().Length);
        var values = new Dictionary<string, double>();
        foreach (var a in AnalyteCatalog.All)
        {
            var r = a.RangeFor(sex);
            values[a.Key] = r.Low + (r.High - r.Low) * (0.2 + 0.6 * rng.NextDouble());
        }

        double Between(double lo, double hi) => lo + (hi - lo) * rng.NextDouble();
        switch (pattern)
        {
            case Pattern.IronDeficiency:
                values["hemoglobin"] = Between(8.5, sex == Sex.Female ? 11.6 : 13.0);
                values["mcv"] = Between(68, 79);
                values["ferritin"] = Between(3, sex == Sex.Female ? 12 : 24);
                break;
            case Pattern.Dysglycaemia:
                values["glucose"] = Between(130, 260);
                values["hba1c"] = Between(6.7, 9.8);
                break;
            case Pattern.ReducedKidneyFunction:
                values["creatinine"] = Between(1.9, 3.5);
                break;
            case Pattern.ThyroidUnderactivity:
                values["tsh"] = Between(6, 25);
                break;
            case Pattern.InflammatoryResponse:
                values["wbc"] = Between(13, 22);
                values["platelets"] = Between(380, 520);
                break;
        }
        if (critical) values["potassium"] = Between(6.4, 7.2);

        var order = new LabOrder($"ORD-{seed:D5}", patient, new DateTimeOffset(2026, 12, 1, 8, 0, 0, TimeSpan.Zero).AddDays(seed % 27));
        foreach (var (key, value) in values) order.Record(key, Math.Round(value, value < 20 ? 2 : 0));
        return new SyntheticCase(order, pattern, Render(order, rng));
    }

    /// <summary>Free-text report, the way a result often arrives: the extractor has to structure it.</summary>
    public static string Render(LabOrder order, Random rng)
    {
        var lines = order.Results.OrderBy(_ => rng.Next()).Select(m =>
        {
            var a = AnalyteCatalog.Get(m.AnalyteKey);
            return $"{a.Name}: {m.Value.ToString(CultureInfo.InvariantCulture)} {a.Unit}";
        });
        return $"LAB REPORT {order.OrderId}\nSubject {order.Patient.PseudonymId}, {order.Patient.Sex}, {order.Patient.AgeYears} years\n{string.Join('\n', lines)}";
    }
}

using BloodLab.Domain;
using BloodLab.Domain.Interpretation;
using BloodLab.Domain.Laboratory;
using BloodLab.Harness;
using Microsoft.ML;
using Microsoft.ML.Data;

namespace BloodLab.ML;

public sealed class LabFeatures
{
    [VectorType(PatternClassifier.FeatureCount)]
    public float[] Values { get; set; } = [];
    public string Label { get; set; } = "";
}

public sealed class PatternPrediction
{
    public string PredictedLabel { get; set; } = "";
    public float[] Score { get; set; } = [];
}

/// <summary>ML.NET multiclass model trained on synthetic cases. It can only learn the rules of the generator.</summary>
public sealed class PatternClassifier : IPatternClassifier
{
    public const int FeatureCount = 14;
    private readonly PredictionEngine<LabFeatures, PatternPrediction> _engine;
    private readonly Lock _lock = new();

    private PatternClassifier(PredictionEngine<LabFeatures, PatternPrediction> engine, double microAccuracy, double macroAccuracy) =>
        (_engine, MicroAccuracy, MacroAccuracy) = (engine, microAccuracy, macroAccuracy);

    public double MicroAccuracy { get; }
    public double MacroAccuracy { get; }

    public static float[] Features(LabOrder order)
    {
        var values = new float[FeatureCount];
        values[0] = order.Patient.Sex == Sex.Female ? 1 : 0;
        values[1] = order.Patient.AgeYears / 100f;
        for (var i = 0; i < AnalyteCatalog.All.Count; i++)
        {
            var analyte = AnalyteCatalog.All[i];
            var range = analyte.RangeFor(order.Patient.Sex);
            // Position relative to the reference interval: 0 at the low limit, 1 at the high limit.
            values[i + 2] = order.ValueOf(analyte.Key) is { } v ? (float)((v - range.Low) / (range.High - range.Low)) : 0.5f;
        }
        return values;
    }

    public static PatternClassifier Train(int cases = 3000, int seed = 7)
    {
        var ml = new MLContext(seed);
        var data = Enumerable.Range(100_000, cases)
            .Select(i => SyntheticData.Create(i))
            .Select(c => new LabFeatures { Values = Features(c.Order), Label = c.Scenario.ToString() });
        var split = ml.Data.TrainTestSplit(ml.Data.LoadFromEnumerable(data), testFraction: 0.2, seed: seed);
        var pipeline = ml.Transforms.Conversion.MapValueToKey("Label")
            .Append(ml.MulticlassClassification.Trainers.SdcaMaximumEntropy("Label", "Values"))
            .Append(ml.Transforms.Conversion.MapKeyToValue("PredictedLabel"));
        var model = pipeline.Fit(split.TrainSet);
        var metrics = ml.MulticlassClassification.Evaluate(model.Transform(split.TestSet));
        return new PatternClassifier(ml.Model.CreatePredictionEngine<LabFeatures, PatternPrediction>(model), metrics.MicroAccuracy, metrics.MacroAccuracy);
    }

    public (Pattern Pattern, float Confidence) Classify(LabOrder order)
    {
        lock (_lock)
        {
            var prediction = _engine.Predict(new LabFeatures { Values = Features(order) });
            return (Enum.Parse<Pattern>(prediction.PredictedLabel), prediction.Score.Max());
        }
    }
}

using BloodLab.Domain;
using BloodLab.Domain.Interpretation;
using BloodLab.Domain.Laboratory;

namespace BloodLab.Tests;

public class DomainTests
{
    private static LabOrder Order(Sex sex = Sex.Female) => new("O-1", new Patient("P-1", sex, 40), DateTimeOffset.UnixEpoch);

    [Theory]
    [InlineData(2.0, Flag.CriticalLow)]
    [InlineData(3.0, Flag.Low)]
    [InlineData(4.0, Flag.Normal)]
    [InlineData(5.5, Flag.High)]
    [InlineData(6.5, Flag.CriticalHigh)]
    public void Range_classifies_every_band(double potassium, Flag expected) =>
        Assert.Equal(expected, AnalyteCatalog.Get("potassium").RangeFor(Sex.Female).Classify(potassium));

    [Fact]
    public void Ranges_depend_on_sex()
    {
        Assert.Equal(Flag.Normal, AnalyteCatalog.Get("hemoglobin").RangeFor(Sex.Female).Classify(12.5));
        Assert.Equal(Flag.Low, AnalyteCatalog.Get("hemoglobin").RangeFor(Sex.Male).Classify(12.5));
    }

    [Fact]
    public void Order_rejects_duplicates_unknown_and_implausible_values()
    {
        var order = Order();
        order.Record("tsh", 1);
        Assert.Throws<InvalidOperationException>(() => order.Record("tsh", 2));
        Assert.Throws<KeyNotFoundException>(() => order.Record("unobtainium", 1));
        Assert.Throws<ArgumentOutOfRangeException>(() => order.Record("alt", -1));
        Assert.Throws<ArgumentOutOfRangeException>(() => order.Record("alt", double.NaN));
        Assert.False(AnalyteCatalog.Contains("unobtainium"));
    }

    [Theory]
    [InlineData(Pattern.IronDeficiency)]
    [InlineData(Pattern.Dysglycaemia)]
    [InlineData(Pattern.ReducedKidneyFunction)]
    [InlineData(Pattern.ThyroidUnderactivity)]
    [InlineData(Pattern.InflammatoryResponse)]
    public void Rules_find_the_generated_pattern(Pattern pattern)
    {
        for (var seed = 1; seed <= 50; seed++)
            Assert.Contains(pattern, PatternRules.Detect(SyntheticData.Create(seed, pattern).Order));
    }

    [Fact]
    public void Healthy_cases_have_no_findings_and_critical_cases_do()
    {
        Assert.Empty(SyntheticData.Create(3, Pattern.None).Order.Flagged());
        Assert.Contains(SyntheticData.Create(3, Pattern.None, critical: true).Order.Flagged(), f => f.IsCritical);
    }

    [Fact]
    public void Same_seed_gives_same_report() => Assert.Equal(SyntheticData.Create(11).RawReport, SyntheticData.Create(11).RawReport);

    [Theory]
    [InlineData(0.9, 40, Sex.Male, 110, 111)]
    [InlineData(0.7, 40, Sex.Female, 111, 113)]
    [InlineData(2.0, 60, Sex.Male, 36, 39)]
    public void Egfr_follows_ckd_epi_2021(double creatinine, int age, Sex sex, double low, double high) =>
        Assert.InRange(Kidney.Egfr(creatinine, age, sex)!.Value, low, high);

    [Fact]
    public void Egfr_is_undefined_for_children_or_zero()
    {
        Assert.Null(Kidney.Egfr(1, 10, Sex.Male));
        Assert.Null(Kidney.Egfr(0, 30, Sex.Male));
        Assert.Null(Kidney.Egfr(Order()));
    }

    [Fact]
    public void Report_releases_only_after_a_named_approval()
    {
        var report = new InterpretationReport("O-1", "P-1");
        Assert.Throws<InvalidOperationException>(report.RequestApproval);
        report.Write("text");
        report.MarkEvaluated(true, "ok");
        report.RequestApproval();
        Assert.Throws<ArgumentException>(() => report.Approve(" "));
        report.Approve("Dr. Lab");
        Assert.Equal((ReportState.Released, "Dr. Lab"), (report.State, report.ApprovedBy));
        Assert.Throws<InvalidOperationException>(() => report.Escalate("late"));
        Assert.Contains(report.Events, e => e.Name == "ReportReleased");
    }

    [Fact]
    public void Report_can_be_rejected_and_failed_evaluation_stays_draft()
    {
        var report = new InterpretationReport("O-1", "P-1");
        report.Write("text");
        report.MarkEvaluated(false, "bad");
        Assert.Equal(ReportState.Draft, report.State);
        report.MarkEvaluated(true, "ok");
        report.RequestApproval();
        report.Reject("tester", "no");
        Assert.Equal(ReportState.Rejected, report.State);
    }
}

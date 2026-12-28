using BloodLab.Infrastructure;
using BloodLab.SandboxRunner;

namespace BloodLab.Tests;

public class SandboxTests
{
    [Theory]
    [InlineData("1+2*3", 7)]
    [InlineData("(1+2)*3", 9)]
    [InlineData("-4/2", -2)]
    [InlineData("10 - 2.5", 7.5)]
    public void Calculator_evaluates(string expression, double expected) => Assert.Equal(expected, Calculator.Evaluate(expression), 6);

    [Theory]
    [InlineData("")]
    [InlineData("System.Exit(1)")]
    [InlineData("(1+2")]
    [InlineData("1+")]
    [InlineData("2)")]
    public void Calculator_rejects_everything_else(string expression) => Assert.ThrowsAny<FormatException>(() => Calculator.Evaluate(expression));

    [Fact]
    public void Calculator_rejects_division_by_zero() => Assert.Throws<ArithmeticException>(() => Calculator.Evaluate("1/0"));

    [Fact]
    public void Container_has_no_network_no_capabilities_and_a_read_only_mount()
    {
        var args = DockerSandbox.Arguments("n", "/app-dir", "image").ToList();
        Assert.Equal("none", args[args.IndexOf("--network") + 1]);
        Assert.Equal("ALL", args[args.IndexOf("--cap-drop") + 1]);
        Assert.Contains("--read-only", args);
        Assert.Contains("/app-dir:/app:ro", args);
    }
}

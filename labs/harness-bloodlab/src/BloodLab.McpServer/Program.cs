using System.ComponentModel;
using System.Text.Json;
using BloodLab.Domain.Interpretation;
using BloodLab.Domain.Laboratory;
using BloodLab.Harness;
using BloodLab.Infrastructure;
using ModelContextProtocol.Server;

// Prompts and parsers use a dot as the decimal separator on every machine.
System.Globalization.CultureInfo.DefaultThreadCurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
System.Globalization.CultureInfo.CurrentCulture = System.Globalization.CultureInfo.InvariantCulture;

var builder = WebApplication.CreateBuilder(args);
var runner = builder.Configuration["Sandbox:Runner"] ?? Path.Combine(builder.Environment.ContentRootPath, "..", "..", "artifacts", "sandbox");
builder.Services.AddSingleton<ISandbox>(new DockerSandbox(runner));
builder.Services.AddMcpServer().WithHttpTransport(o => o.Stateless = true).WithTools<LabTools>();
var app = builder.Build();
app.MapMcp("/mcp");
app.Run(builder.Configuration["Urls"] ?? "http://127.0.0.1:5101");

/// <summary>Agent-to-tools protocol: the tools live behind MCP, not inside the agent.</summary>
[McpServerToolType]
internal sealed class LabTools(ISandbox sandbox)
{
    [McpServerTool(Name = "reference_range"), Description("Reference range of one analyte for a sex.")]
    public static string ReferenceRange([Description("analyte key, e.g. ferritin")] string analyte, [Description("female or male")] string sex)
    {
        if (!AnalyteCatalog.Contains(analyte.ToLowerInvariant())) return "unknown analyte";
        var a = AnalyteCatalog.Get(analyte.ToLowerInvariant());
        var range = a.RangeFor(sex.StartsWith('f') || sex.StartsWith('F') ? Sex.Female : Sex.Male);
        return string.Create(System.Globalization.CultureInfo.InvariantCulture, $"{a.Name}: {range.Low} to {range.High} {a.Unit}");
    }

    [McpServerTool(Name = "egfr"), Description("Estimated GFR with the CKD-EPI 2021 creatinine equation.")]
    public static string Egfr([Description("serum creatinine in mg/dL")] double creatinine, int ageYears, [Description("female or male")] string sex) =>
        Kidney.Egfr(creatinine, ageYears, sex.StartsWith('f') || sex.StartsWith('F') ? Sex.Female : Sex.Male)?.ToString(System.Globalization.CultureInfo.InvariantCulture)
        ?? "not defined for this input";

    [McpServerTool(Name = "calculate"), Description("Evaluates an arithmetic expression inside an isolated container.")]
    public Task<string> Calculate(string expression, CancellationToken ct) =>
        sandbox.RunAsync(JsonSerializer.Serialize(new { expression }), ct);
}

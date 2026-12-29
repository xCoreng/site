using BloodLab.Domain;
using BloodLab.Domain.Interpretation;
using BloodLab.Harness;
using BloodLab.Host;

var command = args.FirstOrDefault() ?? "help";
string Option(string name, string fallback) => Array.IndexOf(args, name) is var i and >= 0 && i + 1 < args.Length ? args[i + 1] : fallback;
bool Has(string name) => args.Contains(name);
using var stop = new CancellationTokenSource();

// Prompts and parsers use a dot as the decimal separator on every machine.
System.Globalization.CultureInfo.DefaultThreadCurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
System.Globalization.CultureInfo.CurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
Console.CancelKeyPress += (_, e) => { e.Cancel = true; stop.Cancel(); };

if (command is not ("seed" or "run" or "eval" or "serve"))
{
    Console.WriteLine("""
        seed                                   create the ClickHouse tables and the Neo4j graph
        run  [--seed 1] [--critical] [--yes]   interpret one synthetic report, then ask for approval
        eval [--cases 12] [--variants a,b] [--out results.csv]
        serve                                  HTTP API with pending approvals
        """);
    return;
}

await using var lab = await Lab.OpenAsync(Settings.FromEnvironment(), stop.Token);

switch (command)
{
    case "seed":
        await lab.Graph.SeedAsync(stop.Token);
        foreach (var i in Enumerable.Range(1, 12))
            await lab.Graph.SaveProfileAsync($"P-{i:D5}", new PersonalProfile(i % 2 == 0 ? "clinical" : "plain", "en", []), stop.Token);
        Console.WriteLine($"Seeded. ML.NET micro accuracy on synthetic hold-out: {lab.Classifier.MicroAccuracy:0.000}. Tools: {lab.Tools.Count}.");
        break;

    case "run":
    {
        var c = SyntheticData.Create(int.Parse(Option("--seed", "1")), critical: Has("--critical"));
        Console.WriteLine(c.RawReport);
        var harness = lab.Harness(HarnessOptions.Full, new ConsoleApproval(Environment.UserName, Has("--yes")));
        var result = await harness.RunAsync(c.Order, c.RawReport, stop.Token);
        if (result.Report.State == ReportState.Escalated) Console.WriteLine($"\n----- ESCALATED to a person -----\n{result.Report.Text}");
        Console.WriteLine($"""

            run {result.RunId}: {result.Report.State}
            patterns: {string.Join(", ", result.Patterns)}   skills: {string.Join(", ", result.SkillsLoaded)}
            revisions: {result.Revisions}   model calls: {result.Usage.ModelCalls}   tokens: {result.Usage.InputTokens} in, {result.Usage.OutputTokens} out
            seconds: {result.Elapsed.TotalSeconds:0.0}   open problems: {result.Problems.Count}
            """);
        foreach (var problem in result.Problems) Console.WriteLine($"  - {problem}");
        break;
    }

    case "eval":
        var variants = Option("--variants", string.Join(',', Evaluation.Variants.Keys)).Split(',');
        await Evaluation.RunAsync(lab, int.Parse(Option("--cases", "12")), variants, Option("--out", "results.csv"), stop.Token);
        break;

    case "serve":
    {
        var builder = WebApplication.CreateBuilder();
        var app = builder.Build();
        var approvals = new PendingApprovals();
        var harness = lab.Harness(HarnessOptions.Full, approvals);
        app.MapPost("/runs/{seed:int}", async (int seed, CancellationToken ct) =>
        {
            var c = SyntheticData.Create(seed);
            var r = await harness.RunAsync(c.Order, c.RawReport, ct);
            // Text leaves only after a named approval; rejected and escalated drafts stay inside.
            var released = r.Report.State == ReportState.Released;
            return Results.Ok(new { r.RunId, State = r.Report.State.ToString(), Text = released ? r.Report.Text : null, r.Report.ApprovedBy });
        });
        app.MapGet("/approvals", () => approvals.List());
        app.MapGet("/alerts", () => lab.Alerts.List());
        app.MapPost("/approvals/{orderId}", (string orderId, ApprovalDecision decision) =>
            approvals.Decide(orderId, decision) ? Results.Accepted() : Results.NotFound());
        await app.RunAsync("http://127.0.0.1:5100");
        break;
    }
}

using System.Diagnostics;
using BloodLab.Harness;

namespace BloodLab.Infrastructure;

/// <summary>Sandbox: a throwaway container with no network, a read-only file system, no capabilities and tight limits.</summary>
public sealed class DockerSandbox(string runnerDirectory, string image = "mcr.microsoft.com/dotnet/runtime:11.0") : ISandbox
{
    public static IReadOnlyList<string> Arguments(string name, string runnerDirectory, string image) =>
    [
        "run", "--rm", "-i", "--name", name, "--network", "none", "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", "--memory", "128m", "--cpus", "1", "--pids-limit", "64",
        "--user", "65534:65534", "-v", $"{runnerDirectory}:/app:ro", image, "dotnet", "/app/BloodLab.SandboxRunner.dll",
    ];

    public async Task<string> RunAsync(string jsonRequest, CancellationToken ct)
    {
        var name = $"bloodlab-sbx-{Guid.NewGuid():n}";
        var info = new ProcessStartInfo("docker") { RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true };
        foreach (var argument in Arguments(name, Path.GetFullPath(runnerDirectory), image)) info.ArgumentList.Add(argument);
        using var process = Process.Start(info) ?? throw new InvalidOperationException("Docker did not start.");
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(ct);
        timeout.CancelAfter(TimeSpan.FromSeconds(20));
        try
        {
            await process.StandardInput.WriteAsync(jsonRequest.AsMemory(), timeout.Token);
            process.StandardInput.Close();
            var output = process.StandardOutput.ReadToEndAsync(timeout.Token);
            var error = process.StandardError.ReadToEndAsync(timeout.Token);
            await process.WaitForExitAsync(timeout.Token);
            return process.ExitCode == 0 ? (await output).Trim() : $"sandbox error: {(await error).Trim()}";
        }
        catch (OperationCanceledException)
        {
            // Only the container this call created is removed.
            Process.Start(new ProcessStartInfo("docker", ["rm", "-f", name]) { RedirectStandardOutput = true })?.WaitForExit(5000);
            process.Kill(entireProcessTree: true);
            ct.ThrowIfCancellationRequested();
            return "sandbox error: time limit exceeded";
        }
    }
}

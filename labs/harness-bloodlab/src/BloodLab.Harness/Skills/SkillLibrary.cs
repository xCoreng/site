using BloodLab.Domain.Interpretation;

namespace BloodLab.Harness;

public sealed record Skill(string Name, string Description, IReadOnlyList<string> Triggers, string Body);

/// <summary>Operational procedures kept as files and loaded only when a matching pattern appears.</summary>
public sealed class SkillLibrary(IReadOnlyList<Skill> skills)
{
    public IReadOnlyList<Skill> All => skills;

    public static SkillLibrary Load(string directory) =>
        new([.. Directory.EnumerateFiles(directory, "SKILL.md", SearchOption.AllDirectories).Order(StringComparer.Ordinal).Select(f => Parse(File.ReadAllText(f)))]);

    public static Skill Parse(string markdown)
    {
        var parts = markdown.Replace("\r\n", "\n").Split("---\n", 3);
        if (parts.Length < 3) throw new FormatException("A skill needs YAML front matter.");
        var meta = parts[1].Split('\n', StringSplitOptions.RemoveEmptyEntries)
            .Select(l => l.Split(':', 2)).Where(p => p.Length == 2)
            .ToDictionary(p => p[0].Trim(), p => p[1].Trim(), StringComparer.OrdinalIgnoreCase);
        var triggers = meta.GetValueOrDefault("triggers", "").Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        return new Skill(meta["name"], meta["description"], triggers, parts[2].Trim());
    }

    /// <summary>Progressive disclosure decided by the harness: "always" skills plus those a pattern triggers.</summary>
    public IReadOnlyList<Skill> Select(IReadOnlyList<Pattern> patterns) =>
        [.. skills.Where(s => s.Triggers.Contains("always") || patterns.Any(p => s.Triggers.Contains(p.ToString())))];
}

using System.Text;

namespace BloodLab.Harness;

public sealed record ContextBlock(string Name, int Priority, string Content);

/// <summary>Working context plus compression: a token budget, priority eviction and line-wise truncation.</summary>
public sealed class WorkingContext
{
    private readonly List<ContextBlock> _blocks = [];

    public void Add(string name, int priority, string content)
    {
        if (!string.IsNullOrWhiteSpace(content)) _blocks.Add(new ContextBlock(name, priority, content.Trim()));
    }

    /// <summary>Rough estimate (four characters per token); the real count comes back from the model.</summary>
    public static int EstimateTokens(string text) => (text.Length + 3) / 4;

    public (string Text, IReadOnlyList<string> Evicted) Render(int budgetTokens, bool compress)
    {
        var evicted = new List<string>();
        var sb = new StringBuilder();
        var used = 0;
        foreach (var block in _blocks.OrderByDescending(b => b.Priority))
        {
            var content = block.Content;
            var cost = EstimateTokens(content);
            if (compress && used + cost > budgetTokens)
            {
                var room = (budgetTokens - used) * 4;
                var kept = new StringBuilder();
                foreach (var line in content.Split('\n'))
                {
                    if (kept.Length + line.Length + 1 > room) break;
                    kept.AppendLine(line);
                }
                evicted.Add(block.Name);
                if (kept.Length == 0) continue;
                content = kept.ToString().TrimEnd() + "\n(truncated to fit the context budget)";
                cost = EstimateTokens(content);
            }
            used += cost;
            sb.Append("## ").AppendLine(block.Name).AppendLine(content).AppendLine();
        }
        return (sb.ToString().TrimEnd(), evicted);
    }
}

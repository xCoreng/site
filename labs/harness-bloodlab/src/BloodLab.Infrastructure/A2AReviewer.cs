using A2A;
using BloodLab.Harness;

namespace BloodLab.Infrastructure;

public sealed class A2AReviewer(Uri endpoint, HttpClient http) : IReviewerChannel
{
    public async Task<ReviewVerdict> ReviewAsync(string findings, string report, CancellationToken ct)
    {
        using var client = new A2AClient(endpoint, http);
        var response = await client.SendMessageAsync(new SendMessageRequest
        {
            Message = new Message
            {
                MessageId = Guid.NewGuid().ToString("n"),
                Role = Role.User,
                Parts = [Part.FromText($"FINDINGS\n{findings}\n\nSUMMARY\n{report}")],
            },
        }, ct);
        var text = string.Join(' ', response.Message?.Parts.Select(p => p.Text) ?? []).Trim();
        return new ReviewVerdict(text.StartsWith("APPROVE", StringComparison.OrdinalIgnoreCase), text);
    }
}

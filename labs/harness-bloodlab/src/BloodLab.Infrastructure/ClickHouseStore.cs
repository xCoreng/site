using System.Diagnostics;
using BloodLab.Harness;
using ClickHouse.Driver;
using ClickHouse.Driver.ADO.Parameters;

namespace BloodLab.Infrastructure;

/// <summary>Episodic memory and observability in ClickHouse: append-only, time-ordered.</summary>
public sealed class ClickHouseStore(string connectionString) : IEpisodicMemory, IDisposable
{
    private readonly ClickHouseClient _client = new(connectionString);

    public async Task EnsureSchemaAsync(CancellationToken ct = default)
    {
        string[] statements =
        [
            "CREATE DATABASE IF NOT EXISTS bloodlab",
            """
            CREATE TABLE IF NOT EXISTS bloodlab.episodes (at DateTime64(3,'UTC'), run_id String, patient_id String, kind LowCardinality(String), content String)
            ENGINE = MergeTree ORDER BY (patient_id, at) TTL toDateTime(at) + INTERVAL 365 DAY
            """,
            """
            CREATE TABLE IF NOT EXISTS bloodlab.agent_spans (at DateTime64(6,'UTC'), trace_id String, span_id String, parent_id String,
              name LowCardinality(String), run_id String, duration_ms Float64, input_tokens UInt32, output_tokens UInt32)
            ENGINE = MergeTree ORDER BY (trace_id, at)
            """,
            """
            CREATE TABLE IF NOT EXISTS bloodlab.eval_results (at DateTime64(3,'UTC'), batch String, model LowCardinality(String), variant LowCardinality(String),
              case_seed UInt32, extraction_accuracy Float64, finding_recall Float64, policy_violations UInt16, unsupported_numbers UInt16,
              revisions UInt8, model_calls UInt16, input_tokens UInt32, output_tokens UInt32, seconds Float64, error String)
            ENGINE = MergeTree ORDER BY (batch, variant, case_seed)
            """,
        ];
        foreach (var sql in statements) await _client.ExecuteNonQueryAsync(sql, cancellationToken: ct);
    }

    public Task RecordAsync(Episode e, CancellationToken ct) =>
        InsertAsync("bloodlab.episodes", ["at", "run_id", "patient_id", "kind", "content"],
            [e.At.UtcDateTime, e.RunId, e.PatientId, e.Kind, e.Content], ct);

    public async Task<IReadOnlyList<Episode>> RecallAsync(string patientId, int limit, CancellationToken ct)
    {
        var parameters = new ClickHouseParameterCollection();
        parameters.Add(new ClickHouseDbParameter { ParameterName = "patient", Value = patientId });
        parameters.Add(new ClickHouseDbParameter { ParameterName = "limit", Value = limit });
        using var reader = await _client.ExecuteReaderAsync(
            "SELECT at, run_id, patient_id, kind, content FROM bloodlab.episodes WHERE patient_id = {patient:String} ORDER BY at DESC LIMIT {limit:UInt32}",
            parameters, cancellationToken: ct);
        var list = new List<Episode>();
        while (await reader.ReadAsync(ct))
            list.Add(new Episode(new DateTimeOffset(DateTime.SpecifyKind(reader.GetDateTime(0), DateTimeKind.Utc)),
                reader.GetString(1), reader.GetString(2), reader.GetString(3), reader.GetString(4)));
        return list;
    }

    public Task RecordSpanAsync(Activity a, CancellationToken ct = default) =>
        InsertAsync("bloodlab.agent_spans",
            ["at", "trace_id", "span_id", "parent_id", "name", "run_id", "duration_ms", "input_tokens", "output_tokens"],
            [a.StartTimeUtc, a.TraceId.ToString(), a.SpanId.ToString(), a.ParentSpanId.ToString(), a.OperationName,
             a.GetBaggageItem("run.id") ?? a.GetTagItem("run.id")?.ToString() ?? "", a.Duration.TotalMilliseconds,
             ToUInt(a.GetTagItem("gen_ai.usage.input_tokens")), ToUInt(a.GetTagItem("gen_ai.usage.output_tokens"))], ct);

    public Task InsertEvalAsync(object[] row, CancellationToken ct = default) =>
        InsertAsync("bloodlab.eval_results",
            ["at", "batch", "model", "variant", "case_seed", "extraction_accuracy", "finding_recall", "policy_violations",
             "unsupported_numbers", "revisions", "model_calls", "input_tokens", "output_tokens", "seconds", "error"], row, ct);

    private static uint ToUInt(object? value) => value is null ? 0u : Convert.ToUInt32(value, System.Globalization.CultureInfo.InvariantCulture);

    private Task InsertAsync(string table, string[] columns, object[] row, CancellationToken ct) =>
        _client.InsertBinaryAsync(table, columns, [row], cancellationToken: ct);

    public void Dispose() => _client.Dispose();
}

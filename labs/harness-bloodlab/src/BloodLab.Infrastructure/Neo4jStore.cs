using BloodLab.Domain.Laboratory;
using BloodLab.Harness;
using Neo4j.Driver;

namespace BloodLab.Infrastructure;

/// <summary>Semantic and personalised memory as a graph.</summary>
public sealed class Neo4jStore(IDriver driver) : ISemanticMemory, IPersonalMemory
{
    private static readonly (string Analyte, string Direction, string Condition, string Confirm, string Source)[] Knowledge =
    [
        ("hemoglobin", "low", "anaemia", "ferritin, MCV and reticulocytes", "WHO haemoglobin guideline 2024"),
        ("ferritin", "low", "depleted iron stores", "clinical history of blood loss and diet", "WHO ferritin guideline 2020"),
        ("mcv", "low", "microcytosis, common in iron deficiency and thalassaemia trait", "ferritin and haemoglobin electrophoresis", "haematology textbooks"),
        ("glucose", "high", "impaired glucose regulation", "a repeated fasting glucose or HbA1c", "ADA Standards of Care"),
        ("hba1c", "high", "prediabetes or diabetes range", "a second abnormal test, which may come from the same sample, and clinical review", "ADA Standards of Care"),
        ("creatinine", "high", "reduced kidney filtration", "repeat creatinine, eGFR and urine albumin", "KDIGO 2024 CKD guideline"),
        ("tsh", "high", "an underactive thyroid pattern", "free T4", "ATA guidance"),
        ("wbc", "high", "infection or inflammation", "differential count and clinical examination", "haematology textbooks"),
        ("platelets", "high", "a reactive increase", "a repeat count after recovery", "haematology textbooks"),
        ("potassium", "high", "hyperkalaemia, which can affect heart rhythm", "an urgent repeat sample, without delaying clinical action; an ECG checks the heart, and a normal tracing does not exclude danger", "KDIGO potassium conference 2020"),
    ];

    public async Task SeedAsync(CancellationToken ct = default)
    {
        await Run("CREATE CONSTRAINT analyte_key IF NOT EXISTS FOR (a:Analyte) REQUIRE a.key IS UNIQUE", new { }, ct);
        await Run("CREATE CONSTRAINT patient_id IF NOT EXISTS FOR (p:Patient) REQUIRE p.id IS UNIQUE", new { }, ct);
        // The wording of a fact can change between versions: replace old edges instead of adding beside them.
        await Run("MATCH (:Condition)-[r:CONFIRMED_BY]->(:Test) DELETE r", new { }, ct);
        foreach (var k in Knowledge)
            await Run("""
                MERGE (a:Analyte {key: $analyte}) SET a.loinc = $loinc
                MERGE (c:Condition {name: $condition})
                MERGE (t:Test {name: $confirm})
                MERGE (a)-[:SUGGESTS {direction: $direction, source: $source}]->(c)
                MERGE (c)-[:CONFIRMED_BY]->(t)
                """, new { analyte = k.Analyte, loinc = AnalyteCatalog.Get(k.Analyte).Loinc, condition = k.Condition, confirm = k.Confirm, direction = k.Direction, source = k.Source }, ct);
    }

    public Task SaveProfileAsync(string patientId, PersonalProfile profile, CancellationToken ct = default) =>
        Run("MERGE (p:Patient {id: $id}) SET p.readingLevel = $level, p.language = $language, p.context = $context",
            new { id = patientId, level = profile.ReadingLevel, language = profile.Language, context = profile.KnownContext }, ct);

    public async Task<IReadOnlyList<KnowledgeFact>> RelatedAsync(IReadOnlyList<Finding> findings, CancellationToken ct)
    {
        var pairs = findings.Select(f => new Dictionary<string, object>
        {
            ["key"] = f.AnalyteKey,
            ["direction"] = f.Flag is Flag.Low or Flag.CriticalLow ? "low" : "high",
        }).ToList();
        var result = await driver.ExecutableQuery("""
                UNWIND $pairs AS pair
                MATCH (a:Analyte {key: pair.key})-[s:SUGGESTS {direction: pair.direction}]->(c:Condition)-[:CONFIRMED_BY]->(t:Test)
                RETURN a.key AS analyte, s.direction AS direction, c.name AS condition, t.name AS confirm, s.source AS source
                ORDER BY analyte
                """)
            .WithParameters(new Dictionary<string, object> { ["pairs"] = pairs })
            .ExecuteAsync(ct);
        return [.. result.Result.Select(r => new KnowledgeFact(r["analyte"].As<string>(), r["direction"].As<string>(),
            r["condition"].As<string>(), r["confirm"].As<string>(), r["source"].As<string>()))];
    }

    public async Task<PersonalProfile> GetAsync(string patientId, CancellationToken ct)
    {
        var result = await driver.ExecutableQuery("MATCH (p:Patient {id: $id}) RETURN p.readingLevel AS level, p.language AS language, p.context AS context")
            .WithParameters(new { id = patientId }).ExecuteAsync(ct);
        var r = result.Result.FirstOrDefault();
        return r is null ? PersonalProfile.Default
            : new PersonalProfile(r["level"].As<string>(), r["language"].As<string>(), r["context"].As<List<string>>());
    }

    private Task Run(string cypher, object parameters, CancellationToken ct) =>
        driver.ExecutableQuery(cypher).WithParameters(parameters).ExecuteAsync(ct);
}

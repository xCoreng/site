# BloodLab: a harness around a local LLM, in C# and .NET

Companion lab of the xCoreng Technologies article. It interprets **synthetic** blood results with Qwen 3 on Ollama.
It is teaching code. It is not a medical device and gives no diagnosis.

## Requirements
.NET 11 SDK, Docker with Compose, Ollama.

## Run
```powershell
ollama pull qwen3:8b
docker pull mcr.microsoft.com/dotnet/runtime:11.0
docker compose up -d
dotnet publish src/BloodLab.SandboxRunner -c Release -o artifacts/sandbox
dotnet build -c Release
# terminal 2: tools over MCP      dotnet run -c Release --project src/BloodLab.McpServer
# terminal 3: reviewer over A2A   dotnet run -c Release --project src/BloodLab.ReviewerAgent
$env:MCP_URL="http://127.0.0.1:5101/mcp"; $env:REVIEWER_URL="http://127.0.0.1:5102/a2a"
dotnet run -c Release --project src/BloodLab.Host -- seed
dotnet run -c Release --project src/BloodLab.Host -- run --seed 1
dotnet run -c Release --project src/BloodLab.Host -- run --seed 10 --critical
dotnet run -c Release --project src/BloodLab.Host -- eval --cases 12 --out results.csv
dotnet test tests/BloodLab.Tests -p:CollectCoverage=true
```
Settings come from environment variables: `OLLAMA_URL`, `OLLAMA_MODEL`, `CLICKHOUSE`, `NEO4J_URL`, `LAB_PASSWORD`.
The default password is for a lab whose ports are bound to 127.0.0.1 only.

## Layout
| Project | Role |
| --- | --- |
| Domain | Aggregates, value objects, rules, synthetic data |
| Harness | Control loop, sub-agents, memory ports, skills, policy, heuristics, compression |
| Infrastructure | ClickHouse, Neo4j, Docker sandbox, A2A client |
| ML | ML.NET second opinion |
| McpServer | Agent-to-tools protocol |
| ReviewerAgent | Agent-to-agent protocol |
| Host | CLI, HTTP API, telemetry export, evaluation |
| SandboxRunner | The only code that runs inside the sandbox |

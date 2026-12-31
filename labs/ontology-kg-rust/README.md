# Ontology and knowledge graph lab in Rust

Companion code of the xCoreng article. A cancelled flight, 180 active bookings, 12 connections,
40 free seats: model it, infer who is affected, explain why, validate, plan and gate the action.
All data is synthetic and generated from a fixed seed. No API key, service or LLM is required.

## Run

```bash
cargo run --release            # steps 1 to 9
cargo run --release -- bench   # step 10
cargo test --release           # 25 tests
cd crosscheck && cargo run --release   # compare with the `reasonable` OWL 2 RL reasoner
```

With Docker only: `docker build -t kg-lab . && docker run --rm kg-lab`

Single steps: `load`, `reason`, `validate`, `rebook`, `access`, `identity`, `finance`, `bench`.
Also `generate` (writes `data/airline.ttl`) and `tool '{"tool":"affected_passengers","flight":"FL207"}'`.

## Layout

| Path | Content |
|---|---|
| `ontology/` | the model (RDFS and OWL 2 RL, Turtle) |
| `shapes/` | SHACL constraints |
| `rules/`, `queries/` | SPARQL |
| `src/reason.rs` | forward-chaining reasoner with provenance |
| `src/agent.rs` | tool boundary, rebooking planner, approval gate |
| `src/access.rs` | labels per fact, inherited by inferences |

## Limits

A teaching lab, not a product: see "Known limits" in the article.

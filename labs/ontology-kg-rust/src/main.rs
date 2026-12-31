use anyhow::{Result, bail};
use kg_lab::reason::Graph;
use kg_lab::store::{parse, row, select, store_of};
use kg_lab::{AIR, access, agent, finance, identity, scenario, validate};
use oxigraph::model::Triple;
use std::time::Instant;

const ONTOLOGY: &str = include_str!("../ontology/airline.ttl");
const SHAPES: &str = include_str!("../shapes/airline.ttl");
const SEED: u64 = 207;
type Step = (&'static str, fn() -> Result<()>);

fn build(extra: u32) -> Result<Graph> {
    let mut g = Graph::new(&parse(ONTOLOGY)?)?;
    g.assert(&parse(&scenario::airline(SEED, extra))?);
    Ok(g)
}

fn title(t: &str) {
    println!("\n=== {t} ===");
}

fn step_load() -> Result<()> {
    title("1. Model and facts");
    let onto = parse(ONTOLOGY)?;
    let facts = parse(&scenario::airline(SEED, 0))?;
    println!(
        "ontology triples: {}\nfact triples:     {}",
        onto.len(),
        facts.len()
    );
    title("2. SPARQL over asserted facts");
    let store = store_of(&facts)?;
    for r in select(&store, include_str!("../queries/bookings-per-flight.rq"))? {
        println!("{}", row(&r).join("  "));
    }
    let n = select(
        &store,
        &format!("SELECT (COUNT(*) AS ?n) WHERE {{ ?b a <{AIR}AffectedBooking> }}"),
    )?;
    println!("affected bookings before reasoning: {}", row(&n[0])[0]);
    Ok(())
}

fn step_reason() -> Result<()> {
    title("3. Inference (OWL 2 RL subset) and rules (SPARQL)");
    let mut g = build(0)?;
    let before = g.len();
    let owl = g.materialise();
    println!("triples before: {before}\ninferred by OWL rules: {owl}");
    let more = agent::infer(&mut g, &agent::AIRLINE_RULES)?;
    println!("added by the connection rule and its consequences: {more}");
    let store = agent::export(&g)?;
    println!(
        "{}",
        agent::call_tool(&store, r#"{"tool":"affected_passengers","flight":"FL207"}"#)?
    );
    for r in select(&store, agent::SEATS)? {
        let r = row(&r);
        println!("free seats on {}: {}", r[0], r[5]);
    }
    title("4. Why is passenger 118 affected?");
    let Some(k) = g.find(AIR, "P118", "type", "AffectedPassenger") else {
        bail!("not inferred")
    };
    let mut proof = Vec::new();
    g.explain(k, 0, &mut proof);
    println!("{}", proof.join("\n"));
    Ok(())
}

fn step_validate() -> Result<()> {
    title("5. Validation (SHACL) versus inference (OWL)");
    let clean = parse(&scenario::airline(SEED, 0))?;
    let onto = parse(ONTOLOGY)?;
    let with_model = |data: &[Triple]| [onto.as_slice(), data].concat();
    println!(
        "clean data, without the class hierarchy: {} violations",
        validate::validate(SHAPES, &clean)?.len()
    );
    println!(
        "clean data, with the ontology:           {} violations",
        validate::validate(SHAPES, &with_model(&clean))?.len()
    );
    let dirty = parse(&format!(
        "{}{}",
        scenario::airline(SEED, 0),
        scenario::DEFECTS
    ))?;
    println!("after injecting three broken records:");
    for v in validate::validate(SHAPES, &with_model(&dirty))? {
        println!("  {:<8} {:<14} {}", v.focus, v.path, v.constraint);
    }
    let mut g = Graph::new(&onto)?;
    g.assert(&dirty);
    g.materialise();
    println!("OWL on the same data raises no error. It infers:");
    for line in g.triples_named("sameAs") {
        println!("  {line}");
    }
    Ok(())
}

fn step_rebook() -> Result<()> {
    title("6. Agent tools, rebooking offers and approval gate");
    let onto = parse(ONTOLOGY)?;
    let facts = parse(&scenario::airline(SEED, 0))?;
    let store = agent::export(&agent::pipeline(&onto, &facts)?)?;
    let p = agent::propose(&store, "FL207")?;
    println!(
        "offers {}: {} with a seat, {} without",
        p.id(),
        p.assignments.len(),
        p.unassigned.len()
    );
    for a in p.assignments.iter().take(3) {
        println!(
            "  {} {} -> {} ({})",
            a.booking, a.passenger, a.flight, a.reason
        );
    }
    println!("  ...");
    let mut reasons = std::collections::BTreeMap::<&str, usize>::new();
    for (_, why) in &p.unassigned {
        *reasons.entry(why).or_default() += 1;
    }
    for (why, n) in reasons {
        println!("  without a seat {n}: {why}");
    }
    let ok = agent::Approval {
        approver: "ops.lead".into(),
        proposal_id: p.id(),
    };
    println!(
        "commit before anyone answered: {}",
        agent::commit(&onto, &facts, &p, &ok).unwrap_err()
    );

    // the passengers answer: one party of three takes the refund, the others accept
    let party: Vec<String> = select(
        &store,
        &format!("SELECT ?b WHERE {{ ?b <{AIR}party> <{AIR}G2> }}"),
    )?
    .iter()
    .map(|r| row(r)[0].clone())
    .collect();
    let mut answered = facts.clone();
    for a in &p.assignments {
        let choice = if party.contains(&a.booking) {
            "Refund"
        } else {
            "Reroute"
        };
        answered.extend(parse(&format!(
            "<{AIR}{}> <{AIR}passengerChoice> <{AIR}{choice}> .",
            a.booking
        ))?);
        if choice == "Reroute" {
            answered.extend(parse(&format!(
                "<{AIR}{}> <{AIR}acceptedFlight> <{AIR}{}> .",
                a.booking, a.flight
            ))?);
        }
    }
    let p2 = agent::propose(
        &agent::export(&agent::pipeline(&onto, &answered)?)?,
        "FL207",
    )?;
    let accepted = p2.assignments.iter().filter(|a| a.accepted).count();
    println!(
        "new offers {}: {} seats, {accepted} accepted",
        p2.id(),
        p2.assignments.len()
    );
    println!(
        "old approval on new plan: {}",
        agent::commit(&onto, &answered, &p2, &ok).unwrap_err()
    );
    let ok2 = agent::Approval {
        approver: "ops.lead".into(),
        proposal_id: p2.id(),
    };
    let after = agent::commit(&onto, &answered, &p2, &ok2)?;
    println!(
        "committed: {} passengers rebooked",
        after.len() - answered.len()
    );
    println!(
        "same approval on the new facts: {}",
        agent::commit(&onto, &after, &p2, &ok2).unwrap_err()
    );
    let store = agent::export(&agent::pipeline(&onto, &after)?)?;
    println!(
        "{}",
        agent::call_tool(&store, r#"{"tool":"affected_passengers","flight":"FL207"}"#)?
    );
    let left = agent::propose(&store, "FL207")?;
    println!(
        "still to handle: {} with an offer pending, {} without a seat",
        left.assignments.len(),
        left.unassigned.len()
    );
    let attack = r#"{"tool":"affected_passengers","flight":"FL207> ?p ?o . } #"}"#;
    println!(
        "injection attempt: {}",
        agent::call_tool(&store, attack).unwrap_err()
    );
    Ok(())
}

fn step_access() -> Result<()> {
    title("7. Access per fact");
    let mut g = build(0)?;
    agent::infer(&mut g, &agent::AIRLINE_RULES)?;
    let q = format!(
        "PREFIX : <{AIR}> SELECT (COUNT(DISTINCT ?b) AS ?bookings) (COUNT(DISTINCT ?p) AS ?people) (COUNT(DISTINCT ?h) AS ?assist) \
         WHERE {{ {{ ?b a :AffectedBooking }} UNION {{ ?x :hasPassenger ?p }} UNION {{ ?h :needsAssistance true }} }}"
    );
    use access::Label::*;
    for role in [Public, Operations, Personal, Sensitive] {
        let triples = access::view(&g, role)?;
        let r = row(&select(&store_of(&triples)?, &q)?[0]);
        println!(
            "{role:<12?} triples={:<6} affected={:<4} passengers={:<4} assistance={}",
            triples.len(),
            r[0],
            r[1],
            r[2]
        );
    }
    Ok(())
}

fn step_identity() -> Result<()> {
    title("8. Entity resolution");
    let records = identity::sample();
    let (map, review) = identity::resolve(&records);
    for (id, canonical) in &map {
        println!("{id:<10} -> {canonical}");
    }
    println!("human review: {review:?}");
    Ok(())
}

fn step_finance() -> Result<()> {
    title("9. Financial domain: control and concentration");
    let (g, rows) = finance::exposures(1000, 25)?;
    for line in g.triples_named("controls") {
        println!("{line}");
    }
    for r in select(
        &agent::export(&g)?,
        include_str!("../queries/exposure-by-issuer.rq"),
    )? {
        let r = row(&r);
        println!("issuer {:<8} exposure={}", r[0], r[1]);
    }
    for (group, amount, breach) in rows {
        println!(
            "group  {group:<8} exposure={amount:<4} {}",
            if breach {
                "ABOVE 25% of capital"
            } else {
                "within limit"
            }
        );
    }
    Ok(())
}

fn step_bench() -> Result<()> {
    title("10. Benchmark (median of 5 runs)");
    println!(
        "{:>9} {:>9} {:>10} {:>10} {:>10} {:>10} {:>10}",
        "bookings", "triples", "parse ms", "reason ms", "load ms", "query ms", "plan ms"
    );
    for extra in [0u32, 64, 665] {
        let text = scenario::airline(SEED, extra);
        let onto = parse(ONTOLOGY)?;
        let mut samples = vec![Vec::new(); 5];
        let (mut triples, mut bookings) = (0, 0);
        for _ in 0..5 {
            let t = Instant::now();
            let facts = parse(&text)?;
            samples[0].push(t.elapsed().as_secs_f64() * 1e3);
            bookings = facts
                .iter()
                .filter(|x| x.predicate.as_str().ends_with("onFlight"))
                .count();
            let t = Instant::now();
            let mut g = Graph::new(&onto)?;
            g.assert(&facts);
            g.materialise();
            samples[1].push(t.elapsed().as_secs_f64() * 1e3);
            triples = g.len();
            let t = Instant::now();
            let store = agent::export(&g)?;
            samples[2].push(t.elapsed().as_secs_f64() * 1e3);
            let t = Instant::now();
            agent::call_tool(&store, r#"{"tool":"affected_passengers","flight":"FL207"}"#)?;
            samples[3].push(t.elapsed().as_secs_f64() * 1e3);
            let t = Instant::now();
            agent::propose(&store, "FL207")?;
            samples[4].push(t.elapsed().as_secs_f64() * 1e3);
        }
        let med: Vec<f64> = samples
            .iter_mut()
            .map(|s| {
                s.sort_by(f64::total_cmp);
                s[s.len() / 2]
            })
            .collect();
        println!(
            "{bookings:>9} {triples:>9} {:>10.1} {:>10.1} {:>10.1} {:>10.2} {:>10.1}",
            med[0], med[1], med[2], med[3], med[4]
        );
    }
    println!("\nSHACL validation");
    for extra in [0u32, 64] {
        let data = [parse(ONTOLOGY)?, parse(&scenario::airline(SEED, extra))?].concat();
        let t = Instant::now();
        let n = validate::validate(SHAPES, &data)?.len();
        println!(
            "{:>9} triples: {:>8.1} ms, {n} violations",
            data.len(),
            t.elapsed().as_secs_f64() * 1e3
        );
    }
    Ok(())
}

fn main() -> Result<()> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let steps: [Step; 8] = [
        ("load", step_load),
        ("reason", step_reason),
        ("validate", step_validate),
        ("rebook", step_rebook),
        ("access", step_access),
        ("identity", step_identity),
        ("finance", step_finance),
        ("bench", step_bench),
    ];
    match args.first().map(String::as_str).unwrap_or("all") {
        "all" => steps.iter().take(7).try_for_each(|(_, f)| f()),
        "generate" => {
            std::fs::create_dir_all("data")?;
            std::fs::write("data/airline.ttl", scenario::airline(SEED, 0))?;
            println!("wrote data/airline.ttl");
            Ok(())
        }
        "tool" => {
            let Some(json) = args.get(1) else {
                bail!("usage: kg-lab tool '<json>'")
            };
            let facts = parse(&scenario::airline(SEED, 0))?;
            let g = agent::pipeline(&parse(ONTOLOGY)?, &facts)?;
            println!("{}", agent::call_tool(&agent::export(&g)?, json)?);
            Ok(())
        }
        name => match steps.iter().find(|s| s.0 == name) {
            Some((_, f)) => f(),
            None => bail!("unknown step: {name}"),
        },
    }
}

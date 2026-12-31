//! Differential test: our rules against the `reasonable` OWL 2 RL reasoner on the same input.
#![allow(dead_code)]
#[path = "../../src/reason.rs"]
mod reason;
#[path = "../../src/scenario.rs"]
mod scenario;
#[path = "../../src/store.rs"]
mod store;

use anyhow::{Result, ensure};
use oxigraph::model::{NamedOrBlankNode, Term, Triple};
use std::collections::BTreeSet;
use std::time::Instant;

const AIR: &str = "https://xcoreng.com/kg/air#";

/// Instance-level statements about our own vocabulary (schema and blank nodes excluded).
fn comparable(t: &Triple, individuals: &BTreeSet<String>) -> Option<String> {
    let NamedOrBlankNode::NamedNode(s) = &t.subject else { return None };
    let Term::NamedNode(o) = &t.object else { return None };
    let p = t.predicate.as_str();
    let ours = o.as_str().starts_with(AIR) && individuals.contains(s.as_str());
    let relevant = p.ends_with("#type") || p.starts_with(AIR);
    (ours && relevant).then(|| format!("{} {} {}", s.as_str(), p, o.as_str()))
}

fn main() -> Result<()> {
    let onto = store::parse(include_str!("../../ontology/airline.ttl"))?;
    let facts = store::parse(&scenario::airline(207, 0))?;
    let individuals: BTreeSet<String> = facts
        .iter()
        .filter_map(|t| match &t.subject {
            NamedOrBlankNode::NamedNode(n) => Some(n.as_str().to_owned()),
            _ => None,
        })
        .collect();

    let t = Instant::now();
    let mut ours = reason::Graph::new(&onto)?;
    ours.assert(&facts);
    ours.materialise();
    let our_ms = t.elapsed().as_secs_f64() * 1e3;
    let a: BTreeSet<String> = ours
        .keys()
        .map(|&k| ours.triple(k))
        .collect::<Result<Vec<_>>>()?
        .iter()
        .filter_map(|t| comparable(t, &individuals))
        .collect();

    let t = Instant::now();
    let mut theirs = reasonable::reasoner::Reasoner::new();
    theirs.load_triples([onto, facts].concat());
    theirs.reason();
    let their_ms = t.elapsed().as_secs_f64() * 1e3;
    let b: BTreeSet<String> = theirs.get_triples().iter().filter_map(|t| comparable(t, &individuals)).collect();

    println!("kg-lab: {} statements in {our_ms:.1} ms\nreasonable: {} statements in {their_ms:.1} ms", a.len(), b.len());
    let only_a: Vec<_> = a.difference(&b).collect();
    let only_b: Vec<_> = b.difference(&a).collect();
    println!("only in kg-lab: {}\nonly in reasonable: {}", only_a.len(), only_b.len());
    for x in only_a.iter().take(5).chain(only_b.iter().take(5)) {
        println!("  {x}");
    }
    // reasonable 0.4.4 does not implement prp-spo2 (property chains), so `bookedOn` is ours only.
    let chain = |x: &&&String| x.contains("#bookedOn ");
    let unexplained = only_a.iter().filter(|x| !chain(x)).count() + only_b.len();
    println!("explained by property chains: {}\nunexplained differences: {unexplained}", only_a.iter().filter(chain).count());
    ensure!(unexplained == 0, "reasoners disagree");
    Ok(())
}

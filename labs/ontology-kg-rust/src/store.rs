//! Turtle loading and SPARQL over an embedded Oxigraph store.
use anyhow::{Context, Result, bail};
use oxigraph::io::{RdfFormat, RdfParser};
use oxigraph::model::{Term, Triple};
use oxigraph::sparql::{QueryResults, SparqlEvaluator};
use oxigraph::store::Store;

pub fn parse(turtle: &str) -> Result<Vec<Triple>> {
    RdfParser::from_format(RdfFormat::Turtle)
        .rename_blank_nodes()
        .for_reader(turtle.as_bytes())
        .map(|q| Ok(Triple::from(q.context("invalid Turtle")?)))
        .collect()
}

pub fn store_of<'a>(triples: impl IntoIterator<Item = &'a Triple>) -> Result<Store> {
    let store = Store::new()?;
    let mut loader = store.bulk_loader();
    loader.load_quads(
        triples
            .into_iter()
            .map(|t| t.clone().in_graph(oxigraph::model::GraphName::DefaultGraph)),
    )?;
    loader.commit()?;
    Ok(store)
}

/// SELECT: rows of optional terms, in projection order.
pub fn select(store: &Store, query: &str) -> Result<Vec<Vec<Option<Term>>>> {
    let results = SparqlEvaluator::new()
        .parse_query(query)?
        .on_store(store)
        .execute()?;
    let QueryResults::Solutions(solutions) = results else {
        bail!("not a SELECT query")
    };
    let vars = solutions.variables().to_vec();
    solutions
        .map(|s| {
            let s = s?;
            Ok(vars.iter().map(|v| s.get(v).cloned()).collect())
        })
        .collect()
}

pub fn construct(store: &Store, query: &str) -> Result<Vec<Triple>> {
    let results = SparqlEvaluator::new()
        .parse_query(query)?
        .on_store(store)
        .execute()?;
    let QueryResults::Graph(triples) = results else {
        bail!("not a CONSTRUCT query")
    };
    triples.map(|t| Ok(t?)).collect()
}

/// `<https://xcoreng.com/kg/air#P118>` to `P118`; literals to their value.
pub fn short(term: &Term) -> String {
    match term {
        Term::NamedNode(n) => n
            .as_str()
            .rsplit(['#', '/'])
            .next()
            .unwrap_or(n.as_str())
            .to_owned(),
        Term::Literal(l) => l.value().to_owned(),
        other => other.to_string(),
    }
}

pub fn row(r: &[Option<Term>]) -> Vec<String> {
    r.iter()
        .map(|t| t.as_ref().map(short).unwrap_or_default())
        .collect()
}

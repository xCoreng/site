//! Per-fact access control with a default of deny: what is not listed is `Sensitive`.
use crate::AIR;
use crate::reason::{Graph, Key};
use crate::store::short;
use anyhow::Result;
use oxigraph::model::{Term, Triple};
use std::collections::{HashMap, HashSet};

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Label {
    Public,
    Operations,
    Personal,
    Sensitive,
}

const PEOPLE: [&str; 4] = [
    "Passenger",
    "LoyaltyMember",
    "GoldMember",
    "AffectedPassenger",
];
const BOOKINGS: [&str; 3] = ["Booking", "ActiveAtNotice", "AffectedBooking"];
const PUBLIC_CLASSES: [&str; 4] = ["Flight", "CancelledFlight", "Airport", "Status"];

const RDF: &str = "http://www.w3.org/1999/02/22-rdf-syntax-ns#";
const RDFS: &str = "http://www.w3.org/2000/01/rdf-schema#";
const OWL: &str = "http://www.w3.org/2002/07/owl#";
/// Schema terms that describe the model. Any other vocabulary is not trusted.
const SCHEMA: [(&str, &str); 13] = [
    (RDF, "first"),
    (RDF, "rest"),
    (RDFS, "subClassOf"),
    (RDFS, "subPropertyOf"),
    (RDFS, "domain"),
    (RDFS, "range"),
    (OWL, "inverseOf"),
    (OWL, "propertyChainAxiom"),
    (OWL, "onProperty"),
    (OWL, "hasValue"),
    (OWL, "someValuesFrom"),
    (OWL, "intersectionOf"),
    (OWL, "disjointWith"),
];

fn iri(term: &Term) -> String {
    match term {
        Term::NamedNode(n) => n.as_str().to_owned(),
        _ => String::new(),
    }
}

/// What the predicate alone allows, matched on the full IRI. Unknown is `Sensitive`.
fn by_predicate(g: &Graph, (_, p, o): Key) -> Label {
    let predicate = iri(g.dict.term(p));
    if predicate.strip_prefix(RDF) == Some("type") {
        let class = g.dict.term(o);
        // anonymous classes are only as public as the premises that led to them
        if matches!(class, Term::BlankNode(_)) {
            return Label::Public;
        }
        let class = iri(class);
        if [RDF, RDFS, OWL].iter().any(|ns| class.starts_with(ns)) {
            return Label::Public;
        }
        return match class.strip_prefix(AIR) {
            Some(c) if PUBLIC_CLASSES.contains(&c) => Label::Public,
            Some(c) if BOOKINGS.contains(&c) => Label::Operations,
            Some(c) if PEOPLE.contains(&c) => Label::Personal,
            _ => Label::Sensitive,
        };
    }
    if SCHEMA
        .iter()
        .any(|(ns, name)| predicate.strip_prefix(ns) == Some(name))
        && !matches!(g.dict.term(o), Term::Literal(_))
    {
        return Label::Public;
    }
    match predicate.strip_prefix(AIR) {
        Some("from" | "to" | "departs" | "arrives" | "flightStatus") => Label::Public,
        Some("onFlight" | "bookingStatus" | "statusAtNotice" | "rebookedOn" | "capacity") => {
            Label::Operations
        }
        Some(
            "hasPassenger" | "holds" | "bookedOn" | "party" | "passengerChoice" | "acceptedFlight"
            | "connectsTo",
        ) => Label::Personal,
        _ => Label::Sensitive,
    }
}

fn base(g: &Graph, k: Key, people: &HashSet<u32>) -> Label {
    let label = by_predicate(g, k);
    if people.contains(&k.0) || people.contains(&k.2) {
        label.max(Label::Personal)
    } else {
        label
    }
}

/// Labels every triple: its own label, raised to that of its premises or its rule.
pub fn labels(g: &Graph) -> HashMap<Key, Label> {
    // a person is anyone a booking points at, or any individual typed as a passenger
    let people: HashSet<u32> = g
        .keys()
        .filter_map(|&(s, p, o)| match short(g.dict.term(p)).as_str() {
            "hasPassenger" => Some(o),
            "type"
                if PEOPLE.contains(&short(g.dict.term(o)).as_str())
                    && !PEOPLE.contains(&short(g.dict.term(s)).as_str()) =>
            {
                Some(s)
            }
            _ => None,
        })
        .collect();
    const ALL: [Label; 4] = [
        Label::Public,
        Label::Operations,
        Label::Personal,
        Label::Sensitive,
    ];
    let mut out: HashMap<Key, Label> = HashMap::new();
    fn visit(g: &Graph, k: Key, people: &HashSet<u32>, out: &mut HashMap<Key, Label>) -> Label {
        if let Some(&l) = out.get(&k) {
            return l;
        }
        let mut label = base(g, k, people);
        if let Some(d) = g.why.get(&k) {
            label = label.max(ALL[usize::from(d.floor)]);
            for &p in &d.premises {
                label = label.max(visit(g, p, people, out));
            }
        }
        out.insert(k, label);
        label
    }
    for &k in g.keys() {
        visit(g, k, &people, &mut out);
    }
    out
}

/// The only triples a caller with `clearance` may query.
pub fn view(g: &Graph, clearance: Label) -> Result<Vec<Triple>> {
    let labels = labels(g);
    g.keys()
        .filter(|k| labels[*k] <= clearance)
        .map(|&k| g.triple(k))
        .collect()
}

//! A forward-chaining reasoner for a documented subset of OWL 2 RL, with provenance.
//!
//! Rule names follow the W3C OWL 2 Profiles table: cax-sco, prp-spo1, prp-spo2, prp-dom,
//! prp-rng, prp-inv1, prp-inv2, prp-symp, prp-trp, prp-fp, cls-hv1, cls-hv2, cls-svf1,
//! cls-int1, cls-int2 and cax-dw. Evaluation is semi-naive: every triple is taken from a
//! work list once and joined against the triples already indexed.
use anyhow::{Result, bail};
use oxigraph::model::{NamedNode, Term, Triple};
use std::collections::{HashMap, HashSet};

pub type Id = u32;
pub type Key = (Id, Id, Id);

const RDF: &str = "http://www.w3.org/1999/02/22-rdf-syntax-ns#";
const RDFS: &str = "http://www.w3.org/2000/01/rdf-schema#";
const OWL: &str = "http://www.w3.org/2002/07/owl#";

#[derive(Default)]
pub struct Dictionary {
    ids: HashMap<Term, Id>,
    terms: Vec<Term>,
}

impl Dictionary {
    pub fn id(&mut self, t: &Term) -> Id {
        if let Some(&i) = self.ids.get(t) {
            return i;
        }
        let i = self.terms.len() as Id;
        self.terms.push(t.clone());
        self.ids.insert(t.clone(), i);
        i
    }
    pub fn get(&self, t: &Term) -> Option<Id> {
        self.ids.get(t).copied()
    }
    pub fn term(&self, i: Id) -> &Term {
        &self.terms[i as usize]
    }
}

/// Why a triple exists: the rule that produced it and the triples it used.
#[derive(Clone, Debug)]
pub struct Derivation {
    pub rule: &'static str,
    pub premises: Vec<Key>,
    /// Lowest access label of a rule result (rules do not record premises).
    pub floor: u8,
}

#[derive(Default)]
struct Schema {
    sub_class: HashMap<Id, Vec<Id>>,
    sub_prop: HashMap<Id, Vec<Id>>,
    domain: HashMap<Id, Vec<Id>>,
    range: HashMap<Id, Vec<Id>>,
    inverse: HashMap<Id, Vec<Id>>,
    symmetric: HashSet<Id>,
    transitive: HashSet<Id>,
    functional: HashSet<Id>,
    disjoint: Vec<(Id, Id)>,
    /// (chain, target property)
    chains: Vec<(Vec<Id>, Id)>,
    /// restriction class -> (property, value)
    has_value: HashMap<Id, (Id, Id)>,
    has_value_by_prop: HashMap<(Id, Id), Vec<Id>>,
    /// (restriction, property, filler class)
    some: Vec<(Id, Id, Id)>,
    /// (class, members)
    intersections: Vec<(Id, Vec<Id>)>,
}

#[derive(Default)]
pub struct Graph {
    pub dict: Dictionary,
    facts: HashSet<Key>,
    spo: HashMap<(Id, Id), Vec<Id>>,
    ops: HashMap<(Id, Id), Vec<Id>>,
    pub why: HashMap<Key, Derivation>,
    queue: Vec<Key>,
    schema: Schema,
    rdf_type: Id,
    same_as: Id,
}

fn iri(ns: &str, local: &str) -> Term {
    NamedNode::new_unchecked(format!("{ns}{local}")).into()
}

impl Graph {
    pub fn new(ontology: &[Triple]) -> Result<Self> {
        let mut g = Graph::default();
        g.rdf_type = g.dict.id(&iri(RDF, "type"));
        g.same_as = g.dict.id(&iri(OWL, "sameAs"));
        g.compile(ontology)?;
        for t in ontology {
            let k = g.key(t);
            g.insert(k, None);
        }
        Ok(g)
    }

    fn key(&mut self, t: &Triple) -> Key {
        let s = self.dict.id(&Term::from(t.subject.clone()));
        let p = self.dict.id(&t.predicate.clone().into());
        let o = self.dict.id(&t.object);
        (s, p, o)
    }

    pub fn triple(&self, (s, p, o): Key) -> Result<Triple> {
        let subject = match self.dict.term(s) {
            Term::NamedNode(n) => n.clone().into(),
            Term::BlankNode(b) => oxigraph::model::NamedOrBlankNode::from(b.clone()),
            other => bail!("literal in subject position: {other}"),
        };
        let Term::NamedNode(predicate) = self.dict.term(p) else {
            bail!("predicate is not an IRI")
        };
        Ok(Triple::new(
            subject,
            predicate.clone(),
            self.dict.term(o).clone(),
        ))
    }

    fn compile(&mut self, onto: &[Triple]) -> Result<()> {
        let mut by: HashMap<(Term, String), Vec<Term>> = HashMap::new();
        for t in onto {
            by.entry((t.subject.clone().into(), t.predicate.as_str().to_owned()))
                .or_default()
                .push(t.object.clone());
        }
        let one = |s: &Term, p: String| by.get(&(s.clone(), p)).and_then(|v| v.first().cloned());
        let list = |mut head: Term| -> Result<Vec<Term>> {
            let mut out = Vec::new();
            while head != iri(RDF, "nil") {
                let (Some(first), Some(rest)) = (
                    one(&head, format!("{RDF}first")),
                    one(&head, format!("{RDF}rest")),
                ) else {
                    bail!("broken RDF list")
                };
                out.push(first);
                head = rest;
                if out.len() > 64 {
                    bail!("RDF list too long or cyclic")
                }
            }
            Ok(out)
        };
        for t in onto {
            let s: Term = t.subject.clone().into();
            let p = t.predicate.as_str();
            let o = t.object.clone();
            if p == format!("{RDFS}subClassOf") {
                let (a, b) = (self.dict.id(&s), self.dict.id(&o));
                self.schema.sub_class.entry(a).or_default().push(b);
            } else if p == format!("{RDFS}subPropertyOf") {
                let (a, b) = (self.dict.id(&s), self.dict.id(&o));
                self.schema.sub_prop.entry(a).or_default().push(b);
            } else if p == format!("{RDFS}domain") {
                let (a, b) = (self.dict.id(&s), self.dict.id(&o));
                self.schema.domain.entry(a).or_default().push(b);
            } else if p == format!("{RDFS}range") {
                let (a, b) = (self.dict.id(&s), self.dict.id(&o));
                self.schema.range.entry(a).or_default().push(b);
            } else if p == format!("{OWL}inverseOf") {
                let (a, b) = (self.dict.id(&s), self.dict.id(&o));
                self.schema.inverse.entry(a).or_default().push(b);
                self.schema.inverse.entry(b).or_default().push(a);
            } else if p == format!("{OWL}disjointWith") {
                let pair = (self.dict.id(&s), self.dict.id(&o));
                self.schema.disjoint.push(pair);
            } else if p == format!("{OWL}propertyChainAxiom") {
                let chain = list(o)?.iter().map(|x| self.dict.id(x)).collect();
                let target = self.dict.id(&s);
                self.schema.chains.push((chain, target));
            } else if p == format!("{OWL}intersectionOf") {
                let members = list(o)?.iter().map(|x| self.dict.id(x)).collect();
                let class = self.dict.id(&s);
                self.schema.intersections.push((class, members));
            } else if p == format!("{OWL}onProperty") {
                let restriction = self.dict.id(&s);
                let prop = self.dict.id(&o);
                if let Some(v) = one(&s, format!("{OWL}hasValue")) {
                    let v = self.dict.id(&v);
                    self.schema.has_value.insert(restriction, (prop, v));
                    self.schema
                        .has_value_by_prop
                        .entry((prop, v))
                        .or_default()
                        .push(restriction);
                } else if let Some(d) = one(&s, format!("{OWL}someValuesFrom")) {
                    let d = self.dict.id(&d);
                    self.schema.some.push((restriction, prop, d));
                } else {
                    bail!("unsupported restriction: only hasValue and someValuesFrom")
                }
            } else if p == format!("{RDF}type") {
                let s = self.dict.id(&s);
                if o == iri(OWL, "SymmetricProperty") {
                    self.schema.symmetric.insert(s);
                } else if o == iri(OWL, "TransitiveProperty") {
                    self.schema.transitive.insert(s);
                } else if o == iri(OWL, "FunctionalProperty") {
                    self.schema.functional.insert(s);
                }
            }
        }
        Ok(())
    }

    /// Adds a triple once. `why` is `None` for asserted facts.
    fn insert(&mut self, k: Key, why: Option<Derivation>) -> bool {
        // a bad literal in the data must not produce triples with a literal subject
        if why.is_some() && matches!(self.dict.term(k.0), Term::Literal(_)) {
            return false;
        }
        if !self.facts.insert(k) {
            return false;
        }
        let (s, p, o) = k;
        self.spo.entry((s, p)).or_default().push(o);
        self.ops.entry((o, p)).or_default().push(s);
        if let Some(d) = why {
            self.why.insert(k, d);
        }
        self.queue.push(k);
        true
    }

    pub fn assert(&mut self, triples: &[Triple]) {
        for t in triples {
            let k = self.key(t);
            self.insert(k, None);
        }
    }

    /// Adds triples produced outside the OWL rules; they carry no premises.
    pub fn assert_derived(&mut self, triples: &[Triple], rule: &'static str, floor: u8) {
        for t in triples {
            let k = self.key(t);
            let why = Derivation {
                rule,
                premises: Vec::new(),
                floor,
            };
            self.insert(k, Some(why));
        }
    }

    pub fn contains(&self, k: &Key) -> bool {
        self.facts.contains(k)
    }
    pub fn len(&self) -> usize {
        self.facts.len()
    }
    pub fn is_empty(&self) -> bool {
        self.facts.is_empty()
    }
    pub fn keys(&self) -> impl Iterator<Item = &Key> {
        self.facts.iter()
    }
    pub fn objects(&self, s: Id, p: Id) -> &[Id] {
        self.spo.get(&(s, p)).map_or(&[], Vec::as_slice)
    }
    pub fn subjects(&self, p: Id, o: Id) -> &[Id] {
        self.ops.get(&(o, p)).map_or(&[], Vec::as_slice)
    }

    /// Runs to the fixed point and returns the number of inferred triples.
    pub fn materialise(&mut self) -> usize {
        let before = self.why.len();
        // the queue grows while we walk it
        let mut next = 0;
        while next < self.queue.len() {
            let k = self.queue[next];
            next += 1;
            let mut out = Vec::new();
            self.consequences(k, &mut out);
            for (t, d) in out {
                self.insert(t, Some(d));
            }
        }
        self.queue.clear();
        self.why.len() - before
    }

    fn consequences(&self, (s, p, o): Key, out: &mut Vec<(Key, Derivation)>) {
        let sc = &self.schema;
        let ty = self.rdf_type;
        let k = (s, p, o);
        let mut emit = |t: Key, rule: &'static str, premises: Vec<Key>| {
            out.push((
                t,
                Derivation {
                    rule,
                    premises,
                    floor: 0,
                },
            ))
        };
        for &q in sc.sub_prop.get(&p).into_iter().flatten() {
            emit((s, q, o), "prp-spo1", vec![k]);
        }
        for &c in sc.domain.get(&p).into_iter().flatten() {
            emit((s, ty, c), "prp-dom", vec![k]);
        }
        for &c in sc.range.get(&p).into_iter().flatten() {
            emit((o, ty, c), "prp-rng", vec![k]);
        }
        for &q in sc.inverse.get(&p).into_iter().flatten() {
            emit((o, q, s), "prp-inv", vec![k]);
        }
        if sc.symmetric.contains(&p) {
            emit((o, p, s), "prp-symp", vec![k]);
        }
        if sc.transitive.contains(&p) {
            for &z in self.objects(o, p) {
                emit((s, p, z), "prp-trp", vec![k, (o, p, z)]);
            }
            for &w in self.subjects(p, s) {
                emit((w, p, o), "prp-trp", vec![(w, p, s), k]);
            }
        }
        if sc.functional.contains(&p) {
            for &other in self.objects(s, p) {
                if other != o {
                    emit((o, self.same_as, other), "prp-fp", vec![k, (s, p, other)]);
                }
            }
        }
        for (chain, target) in &sc.chains {
            for (i, _) in chain.iter().enumerate().filter(|(_, q)| **q == p) {
                // walk left from s, then right from o
                let mut lefts = vec![(s, Vec::new())];
                for &q in chain[..i].iter().rev() {
                    lefts = lefts
                        .into_iter()
                        .flat_map(|(node, used): (Id, Vec<Key>)| {
                            self.subjects(q, node).iter().map(move |&w| {
                                let mut u = vec![(w, q, node)];
                                u.extend_from_slice(&used);
                                (w, u)
                            })
                        })
                        .collect();
                }
                let mut rights = vec![(o, Vec::new())];
                for &q in &chain[i + 1..] {
                    rights = rights
                        .into_iter()
                        .flat_map(|(node, used): (Id, Vec<Key>)| {
                            self.objects(node, q).iter().map(move |&z| {
                                let mut u = used.clone();
                                u.push((node, q, z));
                                (z, u)
                            })
                        })
                        .collect();
                }
                for (w, left) in &lefts {
                    for (z, right) in &rights {
                        let mut premises = left.clone();
                        premises.push(k);
                        premises.extend_from_slice(right);
                        emit((*w, *target, *z), "prp-spo2", premises);
                    }
                }
            }
        }
        // cls-hv2: the property already has the required value
        for &r in sc.has_value_by_prop.get(&(p, o)).into_iter().flatten() {
            emit((s, ty, r), "cls-hv2", vec![k]);
        }
        // cls-svf1, triggered by the property triple
        for &(r, q, d) in &sc.some {
            if q == p && self.contains(&(o, ty, d)) {
                emit((s, ty, r), "cls-svf1", vec![k, (o, ty, d)]);
            }
        }
        if p != ty {
            return;
        }
        let class = o;
        for &d in sc.sub_class.get(&class).into_iter().flatten() {
            emit((s, ty, d), "cax-sco", vec![k]);
        }
        if let Some(&(q, v)) = sc.has_value.get(&class) {
            emit((s, q, v), "cls-hv1", vec![k]);
        }
        // cls-svf1, triggered by the type triple of the filler
        for &(r, q, d) in &sc.some {
            if d == class {
                for &x in self.subjects(q, s) {
                    emit((x, ty, r), "cls-svf1", vec![(x, q, s), k]);
                }
            }
        }
        for (c, members) in &sc.intersections {
            if *c == class {
                for &m in members {
                    emit((s, ty, m), "cls-int2", vec![k]);
                }
            }
            if members.contains(&class) && members.iter().all(|&m| self.contains(&(s, ty, m))) {
                emit(
                    (s, ty, *c),
                    "cls-int1",
                    members.iter().map(|&m| (s, ty, m)).collect(),
                );
            }
        }
    }

    /// cax-dw: individuals typed with two disjoint classes.
    pub fn inconsistencies(&self) -> Vec<(Id, Id, Id)> {
        let mut out = Vec::new();
        for &(a, b) in &self.schema.disjoint {
            for &x in self.subjects(self.rdf_type, a) {
                if self.contains(&(x, self.rdf_type, b)) {
                    out.push((x, a, b));
                }
            }
        }
        out
    }

    /// Proof tree of a triple, one line per node.
    pub fn explain(&self, k: Key, depth: usize, out: &mut Vec<String>) {
        let name = |i: Id| crate::store::short(self.dict.term(i));
        let label = |i: Id| match self.dict.term(i) {
            Term::BlankNode(_) => {
                if let Some(&(p, v)) = self.schema.has_value.get(&i) {
                    format!("[{} hasValue {}]", name(p), name(v))
                } else if let Some(&(_, p, d)) = self.schema.some.iter().find(|r| r.0 == i) {
                    format!("[{} some {}]", name(p), name(d))
                } else {
                    "[intersection]".to_owned()
                }
            }
            _ => name(i),
        };
        let why = self.why.get(&k);
        out.push(format!(
            "{}{} {} {}   <- {}",
            "  ".repeat(depth),
            label(k.0),
            label(k.1),
            label(k.2),
            why.map_or("asserted", |d| d.rule)
        ));
        if why.is_some_and(|d| d.premises.is_empty()) {
            out.push(format!(
                "{}(SPARQL rule: premises not recorded)",
                "  ".repeat(depth + 1)
            ));
        }
        if why.is_some_and(|d| !d.premises.is_empty()) && depth >= 12 {
            out.push(format!("{}(proof truncated)", "  ".repeat(depth + 1)));
        }
        if let Some(d) = why
            && depth < 12
        {
            for &p in &d.premises {
                self.explain(p, depth + 1, out);
            }
        }
    }

    /// Sorted `subject predicate object` lines for one predicate (local name).
    pub fn triples_named(&self, predicate: &str) -> Vec<String> {
        let name = |i| crate::store::short(self.dict.term(i));
        let mut out: Vec<String> = self
            .keys()
            .filter(|k| name(k.1) == predicate)
            .map(|k| format!("{} {} {}", name(k.0), name(k.1), name(k.2)))
            .collect();
        out.sort();
        out
    }

    /// Looks up a triple by the local names of the airline or finance namespace.
    pub fn find(&self, ns: &str, s: &str, p: &str, o: &str) -> Option<Key> {
        let id = |x: &str| {
            let term = if x == "type" {
                iri(RDF, "type")
            } else {
                iri(ns, x)
            };
            self.dict.get(&term)
        };
        let k = (id(s)?, id(p)?, id(o)?);
        self.contains(&k).then_some(k)
    }
}

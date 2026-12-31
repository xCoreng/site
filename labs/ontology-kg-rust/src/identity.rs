//! Deterministic entity resolution: merge, send to review, or keep apart.
use std::collections::BTreeMap;

#[derive(Clone, Debug)]
pub struct Record {
    pub id: &'static str,
    pub given: &'static str,
    pub family: &'static str,
    pub email: &'static str,
    pub born: &'static str,
}

#[derive(Debug, PartialEq, Eq, Clone, Copy)]
pub enum Decision {
    Merge,
    Review,
    Distinct,
}

fn norm(s: &str) -> String {
    s.trim().to_lowercase()
}

pub fn decide(a: &Record, b: &Record) -> Decision {
    // a missing value is never agreement
    let email = !norm(a.email).is_empty() && norm(a.email) == norm(b.email);
    let born = !a.born.is_empty() && a.born == b.born;
    let family = norm(a.family) == norm(b.family);
    let given = norm(a.given) == norm(b.given);
    match (email, born, family, given) {
        (true, true, true, true) => Decision::Merge,
        // same mailbox and birthday, different first name: twins look exactly like this
        (true, true, _, _) => Decision::Review,
        (false, true, true, true) => Decision::Review,
        _ => Decision::Distinct,
    }
}

/// Union-find over merge decisions only. Returns id -> canonical id and the review queue.
pub fn resolve(
    records: &[Record],
) -> (
    BTreeMap<&'static str, &'static str>,
    Vec<(&'static str, &'static str)>,
) {
    let mut parent: Vec<usize> = (0..records.len()).collect();
    fn root(p: &mut [usize], mut i: usize) -> usize {
        while p[i] != i {
            p[i] = p[p[i]];
            i = p[i];
        }
        i
    }
    let mut review = Vec::new();
    for i in 0..records.len() {
        for j in i + 1..records.len() {
            match decide(&records[i], &records[j]) {
                Decision::Merge => {
                    let (a, b) = (root(&mut parent, i), root(&mut parent, j));
                    parent[a.max(b)] = a.min(b);
                }
                Decision::Review => review.push((records[i].id, records[j].id)),
                Decision::Distinct => {}
            }
        }
    }
    let map = (0..records.len())
        .map(|i| (records[i].id, records[root(&mut parent, i)].id))
        .collect();
    (map, review)
}

pub fn sample() -> Vec<Record> {
    let r = |id, given, family, email, born| Record {
        id,
        given,
        family,
        email,
        born,
    };
    vec![
        r(
            "PSS-118",
            "Marina",
            "Souza",
            "marina.souza@example.com",
            "1990-04-02",
        ),
        r(
            "LOY-88231",
            "Marina",
            "Souza",
            " Marina.Souza@Example.com",
            "1990-04-02",
        ),
        r(
            "PSS-1001",
            "Rafael",
            "Souza",
            "marina.souza@example.com",
            "2016-09-14",
        ),
        r(
            "PSS-1040",
            "Ana",
            "Lima",
            "family.lima@example.com",
            "2001-01-20",
        ),
        r(
            "LOY-90410",
            "Bia",
            "Lima",
            "family.lima@example.com",
            "2001-01-20",
        ),
        r(
            "PSS-1055",
            "Carlos",
            "Nunes",
            "carlos@old.example.com",
            "1975-07-07",
        ),
        r(
            "LOY-91555",
            "Carlos",
            "Nunes",
            "c.nunes@example.com",
            "1975-07-07",
        ),
    ]
}

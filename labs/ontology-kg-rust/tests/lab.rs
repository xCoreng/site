use kg_lab::access::{Label, view};
use kg_lab::agent::{self, AIRLINE_RULES, Approval, MCT};
use kg_lab::identity::{self, Decision};
use kg_lab::reason::Graph;
use kg_lab::store::{parse, row, select, store_of};
use kg_lab::{AIR, finance, scenario, validate};
use oxigraph::model::Triple;
use std::collections::{HashMap, HashSet};

const ONTOLOGY: &str = include_str!("../ontology/airline.ttl");
const SHAPES: &str = include_str!("../shapes/airline.ttl");

fn facts() -> Vec<Triple> {
    parse(&scenario::airline(207, 0)).unwrap()
}

fn graph(facts: &[Triple]) -> Graph {
    let mut g = Graph::new(&parse(ONTOLOGY).unwrap()).unwrap();
    g.assert(facts);
    agent::infer(&mut g, &AIRLINE_RULES).unwrap();
    g
}

fn affected(g: &Graph) -> (String, String) {
    let v = agent::call_tool(
        &agent::export(g).unwrap(),
        r#"{"tool":"affected_passengers","flight":"FL207"}"#,
    )
    .unwrap();
    (v["affected"].to_string(), v["connecting"].to_string())
}

#[test]
fn the_story_holds() {
    assert_eq!(affected(&graph(&facts())), ("180".into(), "12".into()));
}

#[test]
fn every_proof_ends_in_asserted_facts() {
    let g = graph(&facts());
    for (k, d) in &g.why {
        assert!(g.contains(k));
        for premise in &d.premises {
            assert!(g.contains(premise));
        }
    }
    let k = g.find(AIR, "P118", "type", "AffectedPassenger").unwrap();
    let mut proof = Vec::new();
    g.explain(k, 0, &mut proof);
    assert!(
        proof
            .iter()
            .any(|l| l.contains("FL207 flightStatus Cancelled"))
    );
    assert!(proof.iter().any(|l| l.ends_with("<- asserted")));
}

#[test]
fn voided_bookings_are_not_affected() {
    let g = graph(&facts());
    assert!(g.find(AIR, "P2001", "type", "AffectedPassenger").is_none());
}

#[test]
fn shacl_is_clean_with_the_ontology_and_catches_defects() {
    let onto = parse(ONTOLOGY).unwrap();
    let clean = [onto.clone(), facts()].concat();
    assert!(validate::validate(SHAPES, &clean).unwrap().is_empty());
    let dirty = parse(&format!(
        "{}{}",
        scenario::airline(207, 0),
        scenario::DEFECTS
    ))
    .unwrap();
    let found = validate::validate(SHAPES, &[onto, dirty].concat()).unwrap();
    assert_eq!(found.len(), 4, "{found:?}");
}

/// A wrong datatype is silently "not affected" for the reasoner; only validation sees it.
#[test]
fn a_literal_status_is_missed_by_owl_and_caught_by_shacl() {
    let bad = parse(&format!(
        "{}:BKX a :Booking ; :hasPassenger :P118 ; :onFlight :FL207 ; :bookingStatus \"Active\" ; :statusAtNotice \"Active\" .",
        scenario::HEADER
    ))
    .unwrap();
    let all = [facts(), bad.clone()].concat();
    assert!(
        graph(&all)
            .find(AIR, "BKX", "type", "AffectedBooking")
            .is_none()
    );
    let found = validate::validate(SHAPES, &[parse(ONTOLOGY).unwrap(), all].concat()).unwrap();
    assert!(found.iter().any(|v| v.focus == "BKX"), "{found:?}");
}

#[test]
fn rebooking_respects_capacity_parties_and_connection_time() {
    let g = graph(&facts());
    let store = agent::export(&g).unwrap();
    let p = agent::propose(&store, "FL207").unwrap();
    assert_eq!(p, agent::propose(&store, "FL207").unwrap(), "deterministic");
    assert_eq!(p.assignments.len() + p.unassigned.len(), 180);

    let mut per_flight: HashMap<&str, usize> = HashMap::new();
    for a in &p.assignments {
        *per_flight.entry(&a.flight).or_default() += 1;
    }
    assert!(per_flight["FL209"] <= 40 && per_flight.get("FL211").copied().unwrap_or(0) <= 30);

    // parties travel together or not at all
    let parties = select(
        &store,
        &format!("SELECT ?b ?g WHERE {{ ?b <{AIR}party> ?g }}"),
    )
    .unwrap();
    let mut seen: HashMap<String, HashSet<Option<&str>>> = HashMap::new();
    for r in parties {
        let r = row(&r);
        let flight = p
            .assignments
            .iter()
            .find(|a| a.booking == r[0])
            .map(|a| a.flight.as_str());
        seen.entry(r[1].clone()).or_default().insert(flight);
    }
    assert!(seen.values().all(|f| f.len() == 1), "{seen:?}");

    // nobody is moved onto a flight that misses the onward departure
    let times = select(
        &store,
        &format!("SELECT ?b ?d WHERE {{ ?b <{AIR}connectsTo> ?n . ?n <{AIR}departs> ?d }}"),
    )
    .unwrap();
    for r in times {
        let r = row(&r);
        if let Some(a) = p.assignments.iter().find(|a| a.booking == r[0]) {
            let arrives = if a.flight == "FL209" { 795 } else { 1005 };
            assert!(arrives + MCT <= r[1].parse().unwrap());
        }
    }
}

fn with_choice(facts: &[Triple], bookings: &[&str], choice: &str) -> Vec<Triple> {
    let mut out = facts.to_vec();
    for b in bookings {
        out.extend(
            parse(&format!(
                "<{AIR}{b}> <{AIR}passengerChoice> <{AIR}{choice}> ."
            ))
            .unwrap(),
        );
    }
    out
}

fn accept(facts: &[Triple], p: &agent::Proposal, bookings: &[&str]) -> Vec<Triple> {
    let mut out = with_choice(facts, bookings, "Reroute");
    for a in &p.assignments {
        if bookings.contains(&a.booking.as_str()) {
            out.extend(
                parse(&format!(
                    "<{AIR}{}> <{AIR}acceptedFlight> <{AIR}{}> .",
                    a.booking, a.flight
                ))
                .unwrap(),
            );
        }
    }
    out
}

fn plan(facts: &[Triple]) -> agent::Proposal {
    let g = agent::pipeline(&parse(ONTOLOGY).unwrap(), facts).unwrap();
    agent::propose(&agent::export(&g).unwrap(), "FL207").unwrap()
}

#[test]
fn only_accepted_offers_are_committed_and_approval_is_bound_to_the_plan() {
    let onto = parse(ONTOLOGY).unwrap();
    let silent = facts();
    let p = plan(&silent);
    let ok = |p: &agent::Proposal| Approval {
        approver: "ops.lead".into(),
        proposal_id: p.id(),
    };
    assert!(
        agent::commit(&onto, &silent, &p, &ok(&p)).is_err(),
        "nobody chose"
    );

    let group = p
        .assignments
        .iter()
        .map(|a| a.party.clone())
        .find(|g| p.assignments.iter().filter(|a| &a.party == g).count() > 1)
        .unwrap();
    let party: Vec<&str> = p
        .assignments
        .iter()
        .filter(|a| a.party == group)
        .map(|a| a.booking.as_str())
        .collect();
    let two = [party[0], party[1]];
    let partial = accept(&silent, &p, &two);
    assert!(
        agent::commit(&onto, &partial, &plan(&partial), &ok(&plan(&partial))).is_err(),
        "one member of the party has not answered"
    );
    let answered = accept(&silent, &p, &party);
    let p2 = plan(&answered);
    assert!(
        agent::commit(&onto, &answered, &p2, &ok(&p)).is_err(),
        "stale approval"
    );
    let anonymous = Approval {
        approver: " ".into(),
        proposal_id: p2.id(),
    };
    assert!(agent::commit(&onto, &answered, &p2, &anonymous).is_err());
    let mut tampered = p2.clone();
    tampered.assignments[0].flight = "FL211".into();
    assert!(agent::commit(&onto, &answered, &tampered, &ok(&p2)).is_err());

    let after = agent::commit(&onto, &answered, &p2, &ok(&p2)).unwrap();
    assert_eq!(after.len(), answered.len() + party.len());
    assert_eq!(
        affected(&graph(&after)).0,
        "180",
        "rebooking does not rewrite history"
    );
    assert!(
        agent::commit(&onto, &after, &p2, &ok(&p2)).is_err(),
        "facts moved on"
    );
}

#[test]
fn a_refund_choice_gets_no_seat_and_nobody_gets_two() {
    let p = plan(&facts());
    let refund = p.assignments[0].booking.clone();
    let q = plan(&with_choice(&facts(), &[&refund], "Refund"));
    assert!(q.assignments.iter().all(|a| a.booking != refund));
    assert!(q.unassigned.iter().all(|a| a.0 != refund));

    // P1005 already holds a seat on FL209
    let extra = parse(&format!(
        "{}:BKY a :Booking ; :hasPassenger :P1005 ; :onFlight :FL209 ; :bookingStatus :Active ; :statusAtNotice :Active .",
        scenario::HEADER
    ))
    .unwrap();
    let r = plan(&[facts(), extra].concat());
    assert!(
        r.assignments
            .iter()
            .all(|a| !(a.passenger == "P1005" && a.flight == "FL209"))
    );
}

#[test]
fn bad_data_stops_the_planner_instead_of_changing_the_plan() {
    let onto = parse(ONTOLOGY).unwrap();
    for bad in [
        ":FL209 :arrives 796 .",
        ":FL209 :capacity 181 .",
        ":BKX a :Booking ; :hasPassenger \"P118\" .",
        ":FL207 a :Passenger .",
        ":BKX a :Booking ; :hasPassenger :P9001 ; :onFlight :FL207 ; :bookingStatus :Active ; :statusAtNotice :Active ; :acceptedFlight :FL209 , :FL211 .",
    ] {
        let extra = parse(&format!("{}{bad}", scenario::HEADER)).unwrap();
        assert!(
            agent::pipeline(&onto, &[facts(), extra].concat()).is_err(),
            "{bad}"
        );
    }
}

#[test]
fn unlisted_predicates_and_rules_fail_closed() {
    let extra = parse(&format!(
        "{}:P118 :passportNumber \"X1\" . :FL207 :crewNote \"medical\" .",
        scenario::HEADER
    ))
    .unwrap();
    let g = graph(&[facts(), extra].concat());
    for role in [Label::Public, Label::Operations, Label::Personal] {
        for t in view(&g, role).unwrap() {
            let p = t.predicate.as_str();
            assert!(
                !p.ends_with("passportNumber") && !p.ends_with("crewNote"),
                "{role:?}: {t}"
            );
        }
    }
}

#[test]
fn cross_holdings_and_duplicates_do_not_hide_or_invent_control() {
    let ring = format!(
        "{}\n:H9 a :Holding ; :owner :Beta ; :owned :Alpha ; :basisPoints 6000 .",
        finance::FACTS
    );
    let (_, rows) = finance::exposures_of(&ring, 1000, 25).unwrap();
    assert_eq!((rows[0].1, rows[0].2), (280, true), "{rows:?}");
    let twice = format!(
        "{}\n:H5b a :Holding ; :owner :Alpha ; :owned :Gamma ; :basisPoints 4000 .",
        finance::FACTS
    );
    let (g, _) = finance::exposures_of(&twice, 1000, 25).unwrap();
    assert!(
        !g.triples_named("controls")
            .contains(&"Alpha controls Gamma".to_owned())
    );
}

#[test]
fn missing_values_are_not_agreement() {
    let mut r = identity::sample();
    r[0].email = "";
    r[0].born = "";
    let blank = r[0].clone();
    assert_ne!(identity::decide(&blank, &blank), Decision::Merge);
}

#[test]
fn tool_arguments_are_validated() {
    let store = agent::export(&graph(&facts())).unwrap();
    for bad in [
        r#"{"tool":"affected_passengers","flight":"FL207> ?p ?o } #"}"#,
        r#"{"tool":"affected_passengers","flight":"207"}"#,
        r#"{"tool":"drop_everything","flight":"FL207"}"#,
        r#"{"tool":"propose_rebooking","flight":"FL209"}"#,
        r#"{"tool":"affected_passengers","flight":"FL1234"}"#,
        r#"{"tool":"propose_rebooking","flight":"FL207","approve":true}"#,
    ] {
        assert!(agent::call_tool(&store, bad).is_err(), "{bad}");
    }
}

#[test]
fn lower_clearance_never_sees_a_person() {
    let lonely = parse(&format!("{}:P9999 a :GoldMember .", scenario::HEADER)).unwrap();
    let g = graph(&[facts(), lonely].concat());
    for role in [Label::Public, Label::Operations] {
        for t in view(&g, role).unwrap() {
            let text = t.to_string();
            let person = text.split(['#', '>']).any(|s| {
                s.len() > 1 && s.starts_with('P') && s[1..].bytes().all(|b| b.is_ascii_digit())
            });
            assert!(!person, "{role:?} sees {text}");
            assert!(
                !text.contains("needsAssistance>")
                    || t.subject.to_string().ends_with("needsAssistance>")
            );
        }
    }
    let personal = store_of(&view(&g, Label::Personal).unwrap()).unwrap();
    let q = format!("SELECT ?p WHERE {{ ?p <{AIR}needsAssistance> true }}");
    assert!(select(&personal, &q).unwrap().is_empty());
}

#[test]
fn identity_resolution_is_conservative() {
    let r = identity::sample();
    assert_eq!(identity::decide(&r[0], &r[1]), Decision::Merge);
    assert_eq!(
        identity::decide(&r[0], &r[2]),
        Decision::Distinct,
        "shared family mailbox"
    );
    assert_eq!(identity::decide(&r[3], &r[4]), Decision::Review, "twins");
    assert_eq!(
        identity::decide(&r[5], &r[6]),
        Decision::Review,
        "new email"
    );
}

#[test]
fn control_is_found_through_joint_holdings() {
    let (g, rows) = finance::exposures(1000, 25).unwrap();
    assert!(
        g.triples_named("controls")
            .contains(&"Alpha controls Delta".to_owned())
    );
    assert!(
        !g.triples_named("controls")
            .contains(&"Alpha controls Gamma".to_owned())
    );
    assert_eq!(rows[0], ("Alpha".to_owned(), 280, true));
    // without grouping no single issuer breaches
    assert!(rows.iter().skip(1).all(|r| !r.2));
}

#[test]
fn consent_is_for_one_flight_and_survives_a_change_only_as_a_new_offer() {
    let p = plan(&facts());
    let lone = p
        .assignments
        .iter()
        .rfind(|a| a.flight == "FL209" && a.party == a.booking)
        .unwrap()
        .clone();
    let answered = accept(&facts(), &p, &[&lone.booking]);
    let held = plan(&answered);
    let mine = |q: &agent::Proposal| {
        q.assignments
            .iter()
            .find(|a| a.booking == lone.booking)
            .cloned()
    };
    assert!(mine(&held).unwrap().accepted);
    // the accepted flight is gone: whatever is offered instead is not accepted
    let without: Vec<Triple> = answered
        .iter()
        .filter(|t| {
            !t.to_string()
                .contains("FL209> <https://xcoreng.com/kg/air#flightStatus>")
        })
        .cloned()
        .collect();
    let cancelled = parse(&format!(
        "{}:FL209 :flightStatus :Cancelled .",
        scenario::HEADER
    ))
    .unwrap();
    let q = plan(&[without, cancelled].concat());
    assert!(q.assignments.iter().all(|a| !a.accepted));
    assert!(mine(&q).is_none_or(|a| a.flight != "FL209"));
}

#[test]
fn a_booking_voided_after_the_notice_gets_no_seat() {
    let p = plan(&facts());
    let gone = p.assignments[0].booking.clone();
    let status = format!("{gone}> <{AIR}bookingStatus>");
    let mut after: Vec<Triple> = facts()
        .into_iter()
        .filter(|t| !t.to_string().contains(&status))
        .collect();
    after.extend(
        parse(&format!(
            "<{AIR}{gone}> <{AIR}bookingStatus> <{AIR}Voided> ."
        ))
        .unwrap(),
    );
    let q = plan(&after);
    assert!(q.assignments.iter().all(|a| a.booking != gone));
    assert!(q.unassigned.iter().any(|u| u.0 == gone));
}

#[test]
fn untyped_bookings_and_doubled_passengers_are_rejected() {
    let onto = parse(ONTOLOGY).unwrap();
    for bad in [
        ":BKZ :hasPassenger :P9001 , :P9002 ; :onFlight :FL207 ; :bookingStatus :Active ; :statusAtNotice :Active .",
        ":BKZ :hasPassenger :P9001 ; :onFlight :FL207 , :FL209 ; :bookingStatus :Active , :Voided ; :statusAtNotice :Active .",
    ] {
        let extra = parse(&format!("{}{bad}", scenario::HEADER)).unwrap();
        assert!(
            agent::pipeline(&onto, &[facts(), extra].concat()).is_err(),
            "{bad}"
        );
    }
    let twice = parse(&format!(
        "{}:BKW a :Booking ; :hasPassenger :P1005 ; :onFlight :FL207 ; :bookingStatus :Active ; :statusAtNotice :Active .",
        scenario::HEADER
    ))
    .unwrap();
    let g = agent::pipeline(&onto, &[facts(), twice].concat()).unwrap();
    assert!(agent::propose(&agent::export(&g).unwrap(), "FL207").is_err());
}

#[test]
fn other_vocabularies_are_sensitive() {
    let extra = parse(&format!(
        "{}@prefix vcard: <http://www.w3.org/2006/vcard/ns#> .\n@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n\
         :FL207 vcard:fn \"Maria\" ; rdfs:comment \"epilepsy\" ; <urn:crm#to> \"+55\" .",
        scenario::HEADER
    ))
    .unwrap();
    let g = graph(&[facts(), extra].concat());
    for role in [Label::Public, Label::Operations, Label::Personal] {
        for t in view(&g, role).unwrap() {
            let text = t.to_string();
            for secret in ["Maria", "epilepsy", "+55"] {
                assert!(!text.contains(secret), "{role:?}: {text}");
            }
        }
    }
}

#[test]
fn inferred_and_untyped_facts_are_validated_too() {
    let onto = parse(ONTOLOGY).unwrap();
    let booking = plan(&facts()).assignments[0].booking.clone();
    for bad in [
        format!(":P9002 :holds :{booking} ."),
        ":FL215 :from :GRU ; :to :BSB ; :departs 650 ; :arrives 700 ; :capacity 500 ; :flightStatus :Scheduled , :Delayed .".to_owned(),
    ] {
        let extra = parse(&format!("{}{bad}", scenario::HEADER)).unwrap();
        assert!(agent::pipeline(&onto, &[facts(), extra].concat()).is_err(), "{bad}");
    }
}

#[test]
fn consent_for_a_lost_flight_does_not_outrank_assistance() {
    let p = plan(&facts());
    let late: Vec<&str> = p
        .assignments
        .iter()
        .filter(|a| a.flight == "FL209" && a.party == a.booking)
        .rev()
        .take(30)
        .map(|a| a.booking.as_str())
        .collect();
    let mut answered: Vec<Triple> = accept(&facts(), &p, &late)
        .into_iter()
        .filter(|t| {
            !t.to_string()
                .contains("FL209> <https://xcoreng.com/kg/air#flightStatus>")
        })
        .collect();
    answered.extend(
        parse(&format!(
            "{}:FL209 :flightStatus :Cancelled .",
            scenario::HEADER
        ))
        .unwrap(),
    );
    let q = plan(&answered);
    assert!(q.assignments.iter().any(|a| a.passenger == "P1077"));
}

#[test]
fn a_voided_second_booking_does_not_block_the_flight() {
    let extra = parse(&format!(
        "{}:BKW a :Booking ; :hasPassenger :P1005 ; :onFlight :FL207 ; :bookingStatus :Voided ; :statusAtNotice :Active .",
        scenario::HEADER
    ))
    .unwrap();
    plan(&[facts(), extra].concat());
}

#[test]
fn accepted_seats_that_no_longer_fit_do_not_push_assistance_off() {
    let p = plan(&facts());
    let late: Vec<&str> = p
        .assignments
        .iter()
        .filter(|a| a.flight == "FL209" && a.party == a.booking)
        .rev()
        .take(30)
        .map(|a| a.booking.as_str())
        .collect();
    let mut answered: Vec<Triple> = accept(&facts(), &p, &late)
        .into_iter()
        .filter(|t| {
            let t = t.to_string();
            !t.contains("FL209> <https://xcoreng.com/kg/air#capacity>")
                && !t.contains("FL211> <https://xcoreng.com/kg/air#capacity>")
        })
        .collect();
    answered.extend(
        parse(&format!(
            "{}:FL209 :capacity 141 . :FL211 :capacity 160 .",
            scenario::HEADER
        ))
        .unwrap(),
    );
    let q = plan(&answered);
    assert!(q.assignments.iter().any(|a| a.passenger == "P1077"));
}

#[test]
fn a_rebooked_passenger_is_not_seated_twice() {
    let p = plan(&facts());
    let first = p
        .assignments
        .iter()
        .find(|a| a.passenger == "P1077")
        .unwrap();
    let extra = parse(&format!(
        "{}:{} :rebookedOn :{} . :BKW a :Booking ; :hasPassenger :P1077 ; :onFlight :FL207 ; :bookingStatus :Active ; :statusAtNotice :Active .",
        scenario::HEADER, first.booking, first.flight
    ))
    .unwrap();
    let g = agent::pipeline(&parse(ONTOLOGY).unwrap(), &[facts(), extra].concat()).unwrap();
    assert!(agent::propose(&agent::export(&g).unwrap(), "FL207").is_err());
}

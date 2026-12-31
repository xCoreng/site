//! Second domain: ownership, control and concentration of exposure.
use crate::access::Label;
use crate::agent::{export, infer};
use crate::reason::Graph;
use crate::store::{parse, row, select};
use anyhow::Result;

pub const ONTOLOGY: &str = include_str!("../ontology/finance.ttl");
pub const CONTROL: &str = include_str!("../rules/control.rq");
pub const EXPOSURE: &str = include_str!("../queries/exposure.rq");

/// Synthetic group. Alpha holds 25% of Delta directly and 30% through Beta: together, control.
pub const FACTS: &str = r#"
@prefix : <https://xcoreng.com/kg/fin#> .
:Alpha a :LegalEntity . :Beta a :LegalEntity . :Gamma a :LegalEntity .
:Delta a :LegalEntity . :Epsilon a :LegalEntity . :Zeta a :LegalEntity .
:H1 a :Holding ; :owner :Alpha ; :owned :Beta    ; :basisPoints 6000 .
:H2 a :Holding ; :owner :Beta  ; :owned :Delta   ; :basisPoints 3000 .
:H3 a :Holding ; :owner :Alpha ; :owned :Delta   ; :basisPoints 2500 .
:H4 a :Holding ; :owner :Delta ; :owned :Epsilon ; :basisPoints 7000 .
:H5 a :Holding ; :owner :Alpha ; :owned :Gamma   ; :basisPoints 4000 .
:H6 a :Holding ; :owner :Zeta  ; :owned :Gamma   ; :basisPoints 3500 .
:BOND-BETA a :Bond ; :issuedBy :Beta .     :BOND-EPS a :Bond ; :issuedBy :Epsilon .
:SHR-DELTA a :Share ; :issuedBy :Delta .   :SHR-GAMMA a :Share ; :issuedBy :Gamma .
:P1 a :Position ; :inInstrument :BOND-BETA ; :amount 90 .
:P2 a :Position ; :inInstrument :SHR-DELTA ; :amount 80 .
:P3 a :Position ; :inInstrument :BOND-EPS  ; :amount 110 .
:P4 a :Position ; :inInstrument :SHR-GAMMA ; :amount 70 .
"#;

/// (group, exposure, breaches limit)
pub type Exposure = (String, i64, bool);

/// Returns one `Exposure` per group. `tier1` and `limit_pct` use the same money unit.
pub fn exposures(tier1: i64, limit_pct: i64) -> Result<(Graph, Vec<Exposure>)> {
    exposures_of(FACTS, tier1, limit_pct)
}

pub fn exposures_of(facts: &str, tier1: i64, limit_pct: i64) -> Result<(Graph, Vec<Exposure>)> {
    let mut g = Graph::new(&parse(ONTOLOGY)?)?;
    g.assert(&parse(facts)?);
    infer(&mut g, &[(CONTROL, Label::Public)])?;
    let rows = select(&export(&g)?, EXPOSURE)?
        .iter()
        .map(|r| {
            let r = row(r);
            let amount: i64 = r[1].parse()?;
            Ok((r[0].clone(), amount, amount * 100 > tier1 * limit_pct))
        })
        .collect::<Result<_>>()?;
    Ok((g, rows))
}

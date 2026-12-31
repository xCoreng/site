//! SHACL validation: closed-world checks over asserted data.
use anyhow::Result;
use oxigraph::model::Triple;
use rudof_rdf::rdf_core::RDFFormat;
use shacl::validator::processor::{GraphValidation, ShaclProcessor};
use shacl::validator::store::{Graph, ShaclDataManager};
use shacl::validator::{ShaclConfig, ShaclValidationMode};
use std::io::{Cursor, Write};
use std::sync::atomic::{AtomicU64, Ordering};

#[derive(Debug)]
pub struct Violation {
    pub focus: String,
    pub path: String,
    pub constraint: String,
}

pub fn validate(shapes: &str, data: &[Triple]) -> Result<Vec<Violation>> {
    let schema =
        ShaclDataManager::load(&mut Cursor::new(shapes), "shapes", &RDFFormat::Turtle, None)?;
    static RUN: AtomicU64 = AtomicU64::new(0);
    let path = std::env::temp_dir().join(format!(
        "kg-lab-{}-{}.nt",
        std::process::id(),
        RUN.fetch_add(1, Ordering::Relaxed)
    ));
    {
        let mut f = std::io::BufWriter::new(std::fs::File::create(&path)?);
        for t in data {
            writeln!(f, "{t} .")?;
        }
    }
    let graph = Graph::from_path(&path, &RDFFormat::NTriples, None);
    std::fs::remove_file(&path)?;
    let mut processor = GraphValidation::new(graph?);
    let report = ShaclProcessor::validate(
        &mut processor,
        &schema,
        &ShaclValidationMode::Native,
        &ShaclConfig::default(),
    )?;
    let local = |s: String| {
        s.trim_end_matches('>')
            .rsplit(['#', '/'])
            .next()
            .unwrap_or_default()
            .to_owned()
    };
    let mut out: Vec<Violation> = report
        .results()
        .iter()
        .map(|r| Violation {
            focus: local(r.focus_node().to_string()),
            path: r.path().map(|p| local(p.to_string())).unwrap_or_default(),
            constraint: local(r.constraint_component().to_string()),
        })
        .collect();
    out.sort_by(|a, b| (&a.focus, &a.path, &a.constraint).cmp(&(&b.focus, &b.path, &b.constraint)));
    Ok(out)
}

//! What are the agents doing? Polls the Orca CLI and the CRM, serves
//! Prometheus metrics on /metrics and a self-refreshing page on /.
use axum::{Router, extract::State, response::Html, routing::get};
use orca_crm::{orca::Orca, sign};
use serde_json::{Value, json};
use std::{collections::BTreeMap, sync::Arc, sync::Mutex, time::Duration};

#[derive(Default)]
struct Snapshot {
    metrics: String,
    page: String,
}

type Shared = Arc<Mutex<Snapshot>>;

fn secs(name: &str, default: u64) -> u64 {
    std::env::var(name)
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(default)
}

/// Orca prints "YYYY-MM-DD HH:MM:SS" (UTC) and, for heartbeats, RFC 3339.
fn unix(ts: &str) -> Option<u64> {
    let n: Vec<u64> = ts
        .split(|c: char| !c.is_ascii_digit())
        .filter_map(|p| p.parse().ok())
        .take(6)
        .collect();
    let [y, m, d, h, mi, s] = n[..] else {
        return None;
    };
    // Days from civil date (Howard Hinnant's algorithm).
    let y = if m <= 2 { y - 1 } else { y };
    let (era, yoe) = (y / 400, y % 400);
    let doy = (153 * ((m + 9) % 12) + 2) / 5 + d - 1;
    let days = era * 146_097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719_468;
    Some(days * 86_400 + h * 3_600 + mi * 60 + s)
}

fn escape(s: &str) -> String {
    s.replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
}

fn list(v: &Value) -> impl Iterator<Item = &Value> {
    v.as_array().into_iter().flatten()
}

fn text(v: &Value) -> &str {
    v.as_str().unwrap_or("")
}

fn crm(path: &str) -> Value {
    let base = std::env::var("CRM_URL").unwrap_or_else(|_| "http://127.0.0.1:8080".into());
    ureq::get(&format!("{base}{path}"))
        .call()
        .ok()
        .and_then(|mut r| r.body_mut().read_json().ok())
        .unwrap_or(Value::Null)
}

fn collect(orca: &Orca, stale: u64, gate_sla: u64) -> Snapshot {
    let now = sign::now();
    let mut gauges: BTreeMap<String, u64> = BTreeMap::new();
    let mut alerts: Vec<String> = vec![];
    let (mut agents, mut work) = (String::new(), String::new());

    let terminals = orca.call(&["terminal", "list"]);
    gauges.insert("orca_up".into(), u64::from(terminals.is_ok()));
    if terminals.is_err() {
        alerts.push("the Orca runtime is unreachable".into());
    }
    for t in list(&terminals.unwrap_or_default()["terminals"]) {
        let title = text(&t["title"]);
        if !title.starts_with("agent-") {
            continue;
        }
        *gauges
            .entry(format!(
                "orca_agent_terminals{{verdict=\"{}\"}}",
                text(&t["verdict"])
            ))
            .or_default() += 1;
        let last = text(&t["preview"])
            .lines()
            .rev()
            .find(|l| !l.trim().is_empty())
            .unwrap_or("");
        agents += &format!(
            "<tr><td>{}</td><td>{}</td><td><code>{}</code></td></tr>",
            escape(title),
            escape(text(&t["verdict"])),
            escape(last)
        );
    }

    for run in list(
        &orca
            .call(&["orchestration", "run-list"])
            .unwrap_or_default()["runs"],
    ) {
        if run["legacy"] == json!(true) {
            continue;
        }
        let id = text(&run["id"]);
        let tasks = orca
            .call(&["orchestration", "task-list", "--run", id, "--full"])
            .unwrap_or_default();
        for t in list(&tasks["tasks"]) {
            let (task, status, title) =
                (text(&t["id"]), text(&t["status"]), text(&t["task_title"]));
            *gauges
                .entry(format!("orca_tasks{{status=\"{status}\"}}"))
                .or_default() += 1;
            let mut detail = String::new();
            if status == "dispatched" {
                let d = orca
                    .call(&["orchestration", "dispatch-show", "--task", task])
                    .unwrap_or_default();
                let d = &d["dispatch"];
                let seen = d["last_heartbeat_at"]
                    .as_str()
                    .or(d["dispatched_at"].as_str())
                    .and_then(unix);
                let age = seen.map_or(0, |s| now.saturating_sub(s));
                detail = format!("last signal {age}s ago");
                if age > stale {
                    alerts.push(format!("no signal for {age}s: {title}"));
                }
            }
            if status == "failed" {
                let r: Value = serde_json::from_str(text(&t["result"])).unwrap_or_default();
                detail = text(&r["body"]).to_owned();
                alerts.push(format!("failed: {title}: {detail}"));
            }
            work += &format!(
                "<tr><td>{}</td><td>{}</td><td>{}</td></tr>",
                escape(title),
                status,
                escape(&detail)
            );
        }
        let gates = orca
            .call(&["orchestration", "gate-list", "--run", id, "--full"])
            .unwrap_or_default();
        for g in list(&gates["gates"]).filter(|g| g["status"] == json!("pending")) {
            let age = unix(text(&g["created_at"])).map_or(0, |s| now.saturating_sub(s));
            *gauges.entry("orca_gates_pending".into()).or_default() += 1;
            let oldest = gauges.entry("orca_gate_oldest_seconds".into()).or_default();
            *oldest = (*oldest).max(age);
            if age > gate_sla {
                alerts.push(format!(
                    "waiting {age}s for a person: {}",
                    text(&g["question"])
                ));
            }
        }
    }

    let inbox = orca
        .call(&["orchestration", "inbox", "--limit", "200"])
        .unwrap_or_default();
    let lost = list(&inbox["messages"])
        .filter(|m| m["type"] == json!("escalation"))
        .count();
    gauges.insert("orca_escalations".into(), lost as u64);

    for l in list(&crm("/leads")) {
        *gauges
            .entry(format!("crm_leads{{stage=\"{}\"}}", text(&l["stage"])))
            .or_default() += 1;
    }
    for a in list(&crm("/audit")) {
        if let Some(reason) = text(&a["outcome"]).strip_prefix("refused:") {
            *gauges
                .entry(format!("crm_refusals_total{{reason=\"{reason}\"}}"))
                .or_default() += 1;
        }
    }
    gauges.insert("monitor_alerts".into(), alerts.len() as u64);

    let metrics: String = gauges.iter().map(|(k, v)| format!("{k} {v}\n")).collect();
    let alert_list: String = alerts
        .iter()
        .map(|a| format!("<li>{}</li>", escape(a)))
        .collect();
    let page = format!(
        "<!doctype html><meta charset=utf-8><meta http-equiv=refresh content=2><title>orca monitor</title>\
<style>body{{background:#050A1C;color:#F4F8FF;font:14px/1.5 system-ui;margin:24px}}h2{{color:#4FD8FF;font-size:15px}}\
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #2A3B7A;padding:4px 10px;text-align:left}}\
li{{color:#FFC857}}pre{{color:#8FA3CF}}</style><h1>Orca monitor</h1><h2>Alerts</h2><ul>{alert_list}</ul>\
<h2>Agents</h2><table><tr><th>terminal<th>state<th>last line</tr>{agents}</table>\
<h2>Tasks</h2><table><tr><th>task<th>status<th>detail</tr>{work}</table><h2>Metrics</h2><pre>{}</pre>",
        escape(&metrics)
    );
    Snapshot { metrics, page }
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let shared = Shared::default();
    let writer = shared.clone();
    std::thread::spawn(move || {
        let orca = Orca::default();
        let (stale, gate_sla) = (secs("STALE_SECS", 60), secs("GATE_SLA_SECS", 900));
        loop {
            let fresh = collect(&orca, stale, gate_sla);
            *writer.lock().expect("snapshot") = fresh;
            std::thread::sleep(Duration::from_secs(2));
        }
    });
    let app =
        Router::new()
            .route(
                "/",
                get(|State(s): State<Shared>| async move {
                    Html(s.lock().expect("snapshot").page.clone())
                }),
            )
            .route(
                "/metrics",
                get(|State(s): State<Shared>| async move {
                    s.lock().expect("snapshot").metrics.clone()
                }),
            )
            .with_state(shared);
    let listener = tokio::net::TcpListener::bind("127.0.0.1:9100").await?;
    axum::serve(listener, app).await?;
    Ok(())
}

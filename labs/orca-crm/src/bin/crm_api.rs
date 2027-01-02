//! The system of record. Agents reach the CRM only through this API, and every
//! attempt, allowed or refused, is written to the audit table.
use anyhow::Result;
use axum::{
    Json, Router,
    body::Bytes,
    extract::{Path, State},
    http::{HeaderMap, StatusCode},
    routing::{get, post},
};
use orca_crm::domain::{Action, Refusal, Role, Stage, quote_cents, reply_is_forbidden, transition};
use orca_crm::sign;
use rusqlite::{Connection, OptionalExtension, params};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{collections::HashMap, sync::Arc, sync::Mutex};

const DISCLOSURE: &str = "You are chatting with an AI assistant. A person reviews every contract.";

struct App {
    db: Mutex<Connection>,
    tokens: HashMap<String, Role>,
    esign_url: String,
    esign_secret: String,
}

type Reply = (StatusCode, Json<Value>);

#[derive(Deserialize)]
struct NewLead {
    name: String,
    company: String,
    email: String,
    message: String,
    consent: bool,
}

#[derive(Deserialize)]
#[serde(tag = "action", rename_all = "snake_case")]
enum Command {
    Qualify {
        score: u32,
        summary: String,
    },
    Reply {
        text: String,
    },
    Propose {
        plan: String,
        seats: u32,
        discount_pct: u32,
    },
    ControlCheck {
        note: String,
    },
    Approve {
        approver: String,
    },
    SendContract,
}

impl Command {
    fn action(&self) -> Action {
        match self {
            Self::Qualify { .. } => Action::Qualify,
            Self::Reply { .. } => Action::Reply,
            Self::Propose { .. } => Action::Propose,
            Self::ControlCheck { .. } => Action::ControlCheck,
            Self::Approve { .. } => Action::Approve,
            Self::SendContract => Action::SendContract,
        }
    }
}

fn refused(db: &Connection, lead: i64, actor: &str, what: &str, why: Refusal) -> Reply {
    audit(
        db,
        lead,
        actor,
        what,
        &format!("refused:{}", json!(why).as_str().unwrap_or("?")),
    );
    let code = match why {
        Refusal::UnknownToken | Refusal::BadSignature => StatusCode::UNAUTHORIZED,
        Refusal::WrongRole => StatusCode::FORBIDDEN,
        Refusal::UnknownLead => StatusCode::NOT_FOUND,
        _ => StatusCode::CONFLICT,
    };
    (code, Json(json!({ "ok": false, "refusal": why })))
}

fn audit(db: &Connection, lead: i64, actor: &str, what: &str, outcome: &str) {
    db.execute(
        "INSERT INTO audit(at, lead, actor, what, outcome) VALUES (?1,?2,?3,?4,?5)",
        params![sign::now(), lead, actor, what, outcome],
    )
    .expect("the audit trail must be written");
}

fn lead_json(db: &Connection, id: i64) -> rusqlite::Result<Option<Value>> {
    db.query_row(
        "SELECT id,name,company,email,message,consent,stage,data,updated FROM lead WHERE id=?1",
        [id],
        |r| {
            let stage: String = r.get(6)?;
            let data: String = r.get(7)?;
            Ok(json!({
                "id": r.get::<_, i64>(0)?, "name": r.get::<_, String>(1)?,
                "company": r.get::<_, String>(2)?, "email": r.get::<_, String>(3)?,
                "message": r.get::<_, String>(4)?, "consent": r.get::<_, bool>(5)?,
                "stage": stage, "data": serde_json::from_str::<Value>(&data).unwrap_or_default(),
                "updated": r.get::<_, u64>(8)?,
            }))
        },
    )
    .optional()
}

fn save(db: &Connection, id: i64, stage: Stage, data: &Value) {
    let stage = json!(stage);
    db.execute(
        "UPDATE lead SET stage=?2, data=?3, updated=?4 WHERE id=?1",
        params![id, stage.as_str(), data.to_string(), sign::now()],
    )
    .expect("update");
}

async fn create(State(app): State<Arc<App>>, Json(l): Json<NewLead>) -> Reply {
    let db = app.db.lock().expect("db");
    db.execute(
        "INSERT INTO lead(name,company,email,message,consent,stage,data,updated)
         VALUES (?1,?2,?3,?4,?5,'new','{}',?6)",
        params![
            l.name,
            l.company,
            l.email,
            l.message,
            l.consent,
            sign::now()
        ],
    )
    .expect("insert");
    let id = db.last_insert_rowid();
    audit(&db, id, "web_form", "create_lead", "ok");
    (StatusCode::CREATED, Json(json!({ "ok": true, "id": id })))
}

async fn act(
    State(app): State<Arc<App>>,
    Path(id): Path<i64>,
    headers: HeaderMap,
    Json(cmd): Json<Command>,
) -> Reply {
    let db = app.db.lock().expect("db");
    let action = cmd.action();
    let what = format!("{action:?}");
    let token = headers
        .get("authorization")
        .and_then(|v| v.to_str().ok())
        .and_then(|v| v.strip_prefix("Bearer "))
        .unwrap_or("");
    let Some(&role) = app.tokens.get(token) else {
        return refused(&db, id, "unknown", &what, Refusal::UnknownToken);
    };
    let actor = format!("{role:?}").to_lowercase();
    let Ok(Some(lead)) = lead_json(&db, id) else {
        return refused(&db, id, &actor, &what, Refusal::UnknownLead);
    };
    let stage: Stage = serde_json::from_value(lead["stage"].clone()).expect("stored stage");
    let next = match transition(stage, action, role) {
        Ok(n) => n,
        Err(e) => return refused(&db, id, &actor, &what, e),
    };
    // Lab policy: no stage moves without the consent flag. This is not a statement of
    // the law: consent is one of several legal bases (LGPD art. 7, GDPR art. 6).
    if lead["consent"] != json!(true) {
        return refused(&db, id, &actor, &what, Refusal::NoConsent);
    }
    let mut data = lead["data"].clone();
    match cmd {
        Command::Qualify { score, summary } => {
            data["score"] = json!(score.min(100));
            data["summary"] = json!(summary);
        }
        Command::Reply { text } => {
            if reply_is_forbidden(&text) {
                return refused(&db, id, &actor, &what, Refusal::ForbiddenContent);
            }
            data["reply"] = json!(format!("{DISCLOSURE}\n{text}"));
        }
        Command::Propose {
            plan,
            seats,
            discount_pct,
        } => {
            let total = match quote_cents(&plan, seats, discount_pct) {
                Ok(t) => t,
                Err(e) => return refused(&db, id, &actor, &what, e),
            };
            data["proposal"] = json!({ "plan": plan, "seats": seats,
                "discount_pct": discount_pct, "monthly_cents": total });
        }
        Command::ControlCheck { note } => {
            data["control_note"] = json!(note);
        }
        Command::Approve { approver } => {
            data["approved_by"] = json!(approver);
        }
        Command::SendContract => {
            let envelope = format!("env-{id}");
            let url = format!("{}/envelopes", app.esign_url);
            // The envelope id is derived from the lead. The mock ignores a repeated id;
            // check how a real provider makes creation idempotent.
            let sent = ureq::post(&url).send_json(json!({ "envelope_id": envelope, "lead_id": id,
                "signer": lead["email"], "terms": data["proposal"] }));
            if sent.is_err() {
                audit(&db, id, &actor, &what, "error:esign_unreachable");
                return (StatusCode::BAD_GATEWAY, Json(json!({ "ok": false })));
            }
            data["envelope_id"] = json!(envelope);
        }
    }
    save(&db, id, next, &data);
    audit(&db, id, &actor, &what, "ok");
    (StatusCode::OK, Json(json!({ "ok": true, "stage": next })))
}

async fn esign_webhook(State(app): State<Arc<App>>, headers: HeaderMap, body: Bytes) -> Reply {
    let db = app.db.lock().expect("db");
    let header = |n: &str| headers.get(n).and_then(|v| v.to_str().ok()).unwrap_or("");
    let ts: u64 = header("x-timestamp").parse().unwrap_or(0);
    if !sign::verify(
        &app.esign_secret,
        ts,
        sign::now(),
        &body,
        header("x-signature"),
    ) {
        return refused(
            &db,
            0,
            "esign_webhook",
            "RecordSignature",
            Refusal::BadSignature,
        );
    }
    let v: Value = serde_json::from_slice(&body).unwrap_or_default();
    let id = v["lead_id"].as_i64().unwrap_or(0);
    let event = v["event_id"].as_str().unwrap_or("");
    let fresh = db
        .execute(
            "INSERT OR IGNORE INTO webhook_event(id) VALUES (?1)",
            [event],
        )
        .expect("insert");
    if fresh == 0 {
        audit(
            &db,
            id,
            "provider",
            "RecordSignature",
            "ignored:duplicate_event",
        );
        return (
            StatusCode::OK,
            Json(json!({ "ok": true, "duplicate": true })),
        );
    }
    let Ok(Some(lead)) = lead_json(&db, id) else {
        return refused(&db, id, "provider", "RecordSignature", Refusal::UnknownLead);
    };
    let stage: Stage = serde_json::from_value(lead["stage"].clone()).expect("stored stage");
    match transition(stage, Action::RecordSignature, Role::Provider) {
        Ok(next) => {
            save(&db, id, next, &lead["data"]);
            audit(&db, id, "provider", "RecordSignature", "ok");
            (StatusCode::OK, Json(json!({ "ok": true, "stage": next })))
        }
        Err(e) => refused(&db, id, "provider", "RecordSignature", e),
    }
}

async fn one(State(app): State<Arc<App>>, Path(id): Path<i64>) -> Reply {
    let db = app.db.lock().expect("db");
    match lead_json(&db, id) {
        Ok(Some(l)) => (StatusCode::OK, Json(l)),
        _ => (StatusCode::NOT_FOUND, Json(json!({ "ok": false }))),
    }
}

async fn all(State(app): State<Arc<App>>) -> Json<Value> {
    let db = app.db.lock().expect("db");
    let mut q = db
        .prepare("SELECT id FROM lead ORDER BY id")
        .expect("query");
    let ids: Vec<i64> = q
        .query_map([], |r| r.get(0))
        .expect("rows")
        .flatten()
        .collect();
    Json(
        ids.iter()
            .filter_map(|&i| lead_json(&db, i).ok().flatten())
            .collect(),
    )
}

async fn trail(State(app): State<Arc<App>>) -> Json<Value> {
    let db = app.db.lock().expect("db");
    let mut q = db
        .prepare("SELECT at,lead,actor,what,outcome FROM audit ORDER BY rowid")
        .expect("query");
    let rows: Vec<Value> = q
        .query_map([], |r| {
            Ok(
                json!({ "at": r.get::<_, u64>(0)?, "lead": r.get::<_, i64>(1)?,
                "actor": r.get::<_, String>(2)?, "what": r.get::<_, String>(3)?,
                "outcome": r.get::<_, String>(4)? }),
            )
        })
        .expect("rows")
        .flatten()
        .collect();
    Json(Value::Array(rows))
}

fn env(name: &str) -> Result<String> {
    std::env::var(name).map_err(|_| anyhow::anyhow!("set {name}"))
}

#[tokio::main]
async fn main() -> Result<()> {
    let db = Connection::open(std::env::var("CRM_DB").unwrap_or_else(|_| "crm.db".into()))?;
    db.execute_batch(
        "CREATE TABLE IF NOT EXISTS lead(id INTEGER PRIMARY KEY, name TEXT, company TEXT,
           email TEXT, message TEXT, consent INTEGER, stage TEXT, data TEXT, updated INTEGER);
         CREATE TABLE IF NOT EXISTS audit(at INTEGER, lead INTEGER, actor TEXT, what TEXT, outcome TEXT);
         CREATE TABLE IF NOT EXISTS webhook_event(id TEXT PRIMARY KEY);",
    )?;
    let mut tokens = HashMap::new();
    for (var, role) in [
        ("TOKEN_QUALIFIER", Role::Qualifier),
        ("TOKEN_ATTENDANT", Role::Attendant),
        ("TOKEN_PROPOSER", Role::Proposer),
        ("TOKEN_CONTROL", Role::Control),
        ("TOKEN_SIGNER", Role::Signer),
        ("TOKEN_HUMAN", Role::Human),
    ] {
        tokens.insert(env(var)?, role);
    }
    let app = Arc::new(App {
        db: Mutex::new(db),
        tokens,
        esign_url: env("ESIGN_URL")?,
        esign_secret: env("ESIGN_SECRET")?,
    });
    let router = Router::new()
        .route("/leads", get(all).post(create))
        .route("/leads/{id}", get(one))
        .route("/leads/{id}/actions", post(act))
        .route("/webhooks/esign", post(esign_webhook))
        .route("/audit", get(trail))
        .with_state(app);
    let listener = tokio::net::TcpListener::bind("127.0.0.1:8080").await?;
    axum::serve(listener, router).await?;
    Ok(())
}

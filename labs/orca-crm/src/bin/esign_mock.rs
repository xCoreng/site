//! A stand-in for the e-signature provider. It signs nothing legally: it stores
//! envelopes and, when asked to "sign", calls the CRM webhook with an HMAC.
use axum::{
    Json, Router,
    extract::{Path, State},
    http::StatusCode,
    routing::{get, post},
};
use orca_crm::sign;
use serde_json::{Value, json};
use std::{collections::BTreeMap, sync::Arc, sync::Mutex};

type Store = Arc<Mutex<BTreeMap<String, Value>>>;

async fn create(State(s): State<Store>, Json(v): Json<Value>) -> (StatusCode, Json<Value>) {
    let id = v["envelope_id"].as_str().unwrap_or_default().to_owned();
    s.lock().expect("store").entry(id).or_insert(v);
    (StatusCode::CREATED, Json(json!({ "ok": true })))
}

async fn list(State(s): State<Store>) -> Json<Value> {
    Json(s.lock().expect("store").values().cloned().collect())
}

async fn customer_signs(
    State(s): State<Store>,
    Path(id): Path<String>,
) -> (StatusCode, Json<Value>) {
    let Some(env) = s.lock().expect("store").get(&id).cloned() else {
        return (StatusCode::NOT_FOUND, Json(json!({ "ok": false })));
    };
    let body =
        json!({ "event_id": format!("evt-{id}"), "envelope_id": id, "lead_id": env["lead_id"] })
            .to_string();
    let secret = std::env::var("ESIGN_SECRET").unwrap_or_default();
    let ts = sign::now();
    let sig = sign::sign(&secret, ts, body.as_bytes());
    let status = tokio::task::spawn_blocking(move || {
        ureq::post("http://127.0.0.1:8080/webhooks/esign")
            .header("x-timestamp", &ts.to_string())
            .header("x-signature", &sig)
            .header("content-type", "application/json")
            .send(body.as_str())
            .map(|r| r.status().as_u16())
            .unwrap_or(0)
    })
    .await
    .unwrap_or(0);
    (
        StatusCode::OK,
        Json(json!({ "ok": status == 200, "webhook_status": status })),
    )
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let app = Router::new()
        .route("/envelopes", get(list).post(create))
        .route("/envelopes/{id}/sign", post(customer_signs))
        .with_state(Store::default());
    let listener = tokio::net::TcpListener::bind("127.0.0.1:8081").await?;
    axum::serve(listener, app).await?;
    Ok(())
}

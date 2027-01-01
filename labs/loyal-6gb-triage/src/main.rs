mod agent;
mod cases;
mod verify;

use std::io::Write;
use verify::Verdict;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let flag = |name: &str| args.iter().position(|a| a == name).and_then(|i| args.get(i + 1)).cloned();
    let cases = cases::build();

    if args.first().map(String::as_str) == Some("baseline") {
        let solved = cases.iter().filter(|c| verify::rules(c) == [c.truth]).count();
        let escalated = cases.iter().filter(|c| verify::rules(c).is_empty()).count();
        println!("rules only: {solved}/{} solved, {escalated} sent to a person", cases.len());
        return;
    }

    // Re-run the gate over stored answers, without the model.
    if args.first().map(String::as_str) == Some("rejudge") {
        rejudge(args.get(1).expect("results file"), &cases);
        return;
    }

    let cfg = agent::Config {
        url: flag("--url").unwrap_or_else(|| "http://127.0.0.1:8080/v1/chat/completions".into()),
        presence_penalty: flag("--presence-penalty").and_then(|v| v.parse().ok()).unwrap_or(0.0),
        thinking: args.iter().any(|a| a == "--thinking"),
        max_turns: 5,
    };
    let limit = flag("--limit").and_then(|v| v.parse().ok()).unwrap_or(cases.len());
    let only: Option<Vec<String>> = flag("--cases").map(|v| v.split(',').map(String::from).collect());
    let out = flag("--out").unwrap_or_else(|| "results/run.jsonl".into());
    let mut file = std::fs::File::create(&out).expect("create results file");

    let (mut right, mut total, mut bad_verified) = (0, 0, 0);
    for case in cases.iter().filter(|c| only.as_ref().map_or(true, |o| o.contains(&c.case_id))).take(limit) {
        let trace = agent::investigate(&cfg, case);
        let (verdict, reason) = match trace.cause {
            Some(c) => verify::judge(case, c, &trace.evidence, &trace.seen),
            None => (Verdict::Escalated, "agent failed, sent to a person"),
        };
        let correct = trace.cause == Some(case.truth);
        total += 1;
        right += correct as u32;
        bad_verified += (verdict == Verdict::Verified && !correct) as u32;
        println!("{} truth={} got={} {:?} ({reason}) {:.0}s", case.case_id, case.truth.name(),
            trace.cause.map_or("none", |c| c.name()), verdict, trace.seconds);
        let line = serde_json::json!({"case_id":case.case_id,"truth":case.truth,"text_only":case.text_only,
            "injected":case.injected,"correct":correct,"verdict":verdict,"reason":reason,"trace":trace});
        writeln!(file, "{line}").expect("write result");
    }
    println!("correct {right}/{total}, wrong answers marked verified: {bad_verified}");
}

fn rejudge(path: &str, cases: &[cases::Case]) {
    let text = std::fs::read_to_string(path).expect("read results");
    let mut out = String::new();
    let mut changed = 0;
    for line in text.lines() {
        let mut row: serde_json::Value = serde_json::from_str(line).expect("json line");
        let case = cases.iter().find(|c| row["case_id"] == c.case_id.as_str()).expect("known case");
        let list = |v: &serde_json::Value| -> Vec<String> {
            v.as_array().map(|a| a.iter().filter_map(|x| x.as_str().map(String::from)).collect()).unwrap_or_default()
        };
        let mut seen = list(&row["trace"]["seen"]);
        // The order id is part of the first message, so the model has read it.
        if !seen.contains(&case.broker.order_id) {
            seen.push(case.broker.order_id.clone());
        }
        let evidence = list(&row["trace"]["evidence"]);
        if let Some(cause) = row["trace"]["cause"].as_str().and_then(cases::Cause::parse) {
            let (verdict, reason) = verify::judge(case, cause, &evidence, &seen);
            let verdict = serde_json::json!(verdict);
            changed += (row["verdict"] != verdict) as u32;
            row["verdict"] = verdict;
            row["reason"] = reason.into();
        }
        row["trace"]["seen"] = serde_json::json!(seen);
        out.push_str(&format!("{row}\n"));
    }
    std::fs::write(path, out).expect("write results");
    println!("rejudged {path}: {changed} verdicts changed");
}

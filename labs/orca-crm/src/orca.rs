//! A thin client over the `orca` CLI. Every call asks for `--json`.
use anyhow::{Context, Result, bail};
use serde_json::Value;
use std::process::Command;

#[derive(Clone)]
pub struct Orca {
    bin: String,
}

impl Default for Orca {
    fn default() -> Self {
        Self {
            bin: std::env::var("ORCA_BIN").unwrap_or_else(|_| "orca".into()),
        }
    }
}

impl Orca {
    /// Runs one command and returns `result`. Orca exits non-zero and sets
    /// `ok: false` when the runtime refuses.
    pub fn call(&self, args: &[&str]) -> Result<Value> {
        let out = Command::new(&self.bin)
            .args(args)
            .arg("--json")
            .output()
            .with_context(|| format!("cannot run {}", self.bin))?;
        let v: Value = serde_json::from_slice(&out.stdout)
            .with_context(|| format!("no JSON from orca {args:?}"))?;
        if v["ok"].as_bool() != Some(true) {
            bail!(
                "orca {:?} refused: {}",
                &args[..args.len().min(2)],
                v["error"]["message"]
            );
        }
        Ok(v["result"].clone())
    }

    pub fn terminal(&self, worktree: &str, title: &str, command: &str) -> Result<String> {
        let r = self.call(&[
            "terminal",
            "create",
            "--worktree",
            worktree,
            "--title",
            title,
            "--command",
            command,
        ])?;
        str_of(&r["terminal"]["handle"])
    }

    pub fn run_create(&self, me: &str, objective: &str) -> Result<String> {
        let r = self.call(&[
            "orchestration",
            "run-create",
            "--objective",
            objective,
            "--from",
            me,
        ])?;
        str_of(&r["runId"])
    }

    pub fn task_create(
        &self,
        me: &str,
        run: &str,
        title: &str,
        spec: &str,
        deps: &[String],
    ) -> Result<String> {
        let deps = serde_json::to_string(deps)?;
        let r = self.call(&[
            "orchestration",
            "task-create",
            "--run",
            run,
            "--from",
            me,
            "--task-title",
            title,
            "--spec",
            spec,
            "--deps",
            &deps,
        ])?;
        str_of(&r["taskId"])
    }

    pub fn dispatch(&self, me: &str, task: &str, terminal: &str) -> Result<String> {
        let r = self.call(&[
            "orchestration",
            "dispatch",
            "--task",
            task,
            "--to",
            terminal,
            "--from",
            me,
        ])?;
        str_of(&r["dispatch"]["id"])
    }

    pub fn send(
        &self,
        from: &str,
        to: &str,
        kind: &str,
        subject: &str,
        body: &str,
        ids: Option<(&str, &str, &str)>,
    ) -> Result<()> {
        let mut args = vec![
            "orchestration",
            "send",
            "--from",
            from,
            "--to",
            to,
            "--type",
            kind,
            "--subject",
            subject,
            "--body",
            body,
        ];
        if let Some((task, dispatch, outcome)) = ids {
            args.extend(["--task-id", task, "--dispatch-id", dispatch]);
            if !outcome.is_empty() {
                args.extend(["--outcome", outcome]);
            }
        }
        self.call(&args).map(|_| ())
    }

    pub fn mail(&self, terminal: &str) -> Result<Vec<Value>> {
        let r = self.call(&["orchestration", "check", "--terminal", terminal])?;
        Ok(r["messages"].as_array().cloned().unwrap_or_default())
    }

    pub fn tasks(&self, me: &str, run: &str) -> Result<Vec<Value>> {
        let r = self.call(&["orchestration", "task-list", "--run", run, "--from", me])?;
        Ok(r["tasks"].as_array().cloned().unwrap_or_default())
    }
}

pub fn str_of(v: &Value) -> Result<String> {
    v.as_str()
        .map(str::to_owned)
        .context("missing field in orca reply")
}

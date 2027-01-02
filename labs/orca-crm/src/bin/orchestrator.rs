//! Backend process that turns one lead into one Orca Run: a task per step,
//! dependencies between them, and a decision gate before the contract goes out.
use anyhow::{Context, Result, bail};
use orca_crm::orca::{Orca, str_of};
use serde_json::{Value, json};
use std::time::{Duration, Instant};

const STEPS: [(&str, &str); 4] = [
    ("qualify", "qualifier"),
    ("attend", "attendant"),
    ("propose", "proposer"),
    ("control", "control"),
];
const STEP_TIMEOUT: Duration = Duration::from_secs(600);
const MAX_ATTEMPTS: u32 = 2;

struct Flow {
    orca: Orca,
    me: String,
    worktree: String,
    run: String,
    lead: i64,
}

impl Flow {
    /// Starts the terminal of a role and waits until the agent says it is ready.
    fn agent(&self, role: &str) -> Result<String> {
        let title = format!("agent-{role}");
        let listed = self.orca.call(&["terminal", "list"])?;
        if let Some(t) = listed["terminals"]
            .as_array()
            .into_iter()
            .flatten()
            .find(|t| t["title"] == json!(title) && t["verdict"] == json!("live"))
        {
            return str_of(&t["handle"]);
        }
        let dir = std::env::var("LAB_RUN").context("set LAB_RUN")?;
        let cmd = format!("set -a; . {dir}/{role}.env; set +a; exec {dir}/crm_agent {role}");
        let handle = self.orca.terminal(&self.worktree, &title, &cmd)?;
        let begun = Instant::now();
        while begun.elapsed() < Duration::from_secs(30) {
            let r = self
                .orca
                .call(&["terminal", "read", "--terminal", &handle])?;
            if r.to_string().contains(&format!("{role} ready in")) {
                return Ok(handle);
            }
            std::thread::sleep(Duration::from_millis(300));
        }
        bail!("agent {role} did not start")
    }

    fn task(&self, id: &str) -> Result<Value> {
        self.orca
            .tasks(&self.me, &self.run)?
            .into_iter()
            .find(|t| t["id"] == json!(id))
            .context("task disappeared")
    }

    /// Dispatches one task and waits for its outcome. A lost terminal returns
    /// the task to `ready`, and we try again with a new one.
    fn step(&self, task: &str, role: &str) -> Result<bool> {
        for attempt in 1..=MAX_ATTEMPTS {
            let terminal = self.agent(role)?;
            let dispatch = self.orca.dispatch(&self.me, task, &terminal)?;
            let job =
                json!({ "task": task, "dispatch": dispatch, "run": self.run, "lead": self.lead });
            self.orca.send(
                &self.me,
                &format!("dispatch:{dispatch}"),
                "status",
                "job",
                &job.to_string(),
                None,
            )?;
            let begun = Instant::now();
            loop {
                let t = self.task(task)?;
                match t["status"].as_str() {
                    Some("completed") => return Ok(true),
                    Some("failed") => return Ok(false),
                    Some("ready") if t["lastAttempt"] == json!("failed") => {
                        println!("  attempt {attempt} lost: {}", t["lastFailure"]);
                        break;
                    }
                    _ => {}
                }
                if begun.elapsed() > STEP_TIMEOUT {
                    bail!("step timed out for task {task}");
                }
                std::thread::sleep(Duration::from_millis(500));
            }
        }
        Ok(false)
    }

    /// The gate records a person's answer. It does not enforce it: Orca unblocks
    /// the task on "yes" and on "no" alike, so we read the resolution ourselves.
    fn gate(&self, task: &str) -> Result<bool> {
        let question = format!("Lead {}: send the contract?", self.lead);
        let created = self.orca.call(&[
            "orchestration",
            "gate-create",
            "--task",
            task,
            "--question",
            &question,
            "--options",
            "[\"yes\",\"no\"]",
            "--from",
            &self.me,
        ])?;
        let gate = str_of(&created["gateId"])?;
        println!(
            "  waiting for a person: lead={} run={} gate={gate}",
            self.lead, self.run
        );
        loop {
            let r = self.orca.call(&[
                "orchestration",
                "gate-list",
                "--run",
                &self.run,
                "--from",
                &self.me,
                "--full",
            ])?;
            let g = r["gates"]
                .as_array()
                .into_iter()
                .flatten()
                .find(|g| g["id"] == json!(gate));
            if let Some(g) = g.filter(|g| g["status"] == json!("resolved")) {
                return Ok(g["resolution"] == json!("yes"));
            }
            std::thread::sleep(Duration::from_millis(500));
        }
    }

    fn close(&self, task: &str, status: &str) -> Result<()> {
        self.orca
            .call(&[
                "orchestration",
                "task-update",
                "--id",
                task,
                "--status",
                status,
                "--run",
                &self.run,
                "--from",
                &self.me,
            ])
            .map(|_| ())
    }
}

fn main() -> Result<()> {
    let lead: i64 = std::env::args()
        .nth(1)
        .context("usage: orchestrator <lead id>")?
        .parse()?;
    let orca = Orca::default();
    let worktree = format!(
        "path:{}",
        std::env::var("LAB_REPO").context("set LAB_REPO")?
    );
    let me = orca.terminal(&worktree, &format!("coordinator-{lead}"), "sleep infinity")?;
    let run = orca.run_create(
        &me,
        &format!("lead {lead}: from first contact to signature"),
    )?;
    let flow = Flow {
        orca,
        me,
        worktree,
        run,
        lead,
    };

    let mut previous: Vec<String> = vec![];
    let mut tasks = vec![];
    for name in ["qualify", "attend", "propose", "control", "approve", "send"] {
        let spec = json!({ "lead": lead, "step": name }).to_string();
        let id = flow.orca.task_create(
            &flow.me,
            &flow.run,
            &format!("{name} lead {lead}"),
            &spec,
            &previous,
        )?;
        previous = vec![id.clone()];
        tasks.push(id);
    }
    println!("run {} for lead {lead}", flow.run);

    for ((name, role), task) in STEPS.iter().zip(&tasks) {
        let begun = Instant::now();
        let ok = flow.step(task, role)?;
        println!(
            "  {name}: {} ({} ms)",
            if ok { "done" } else { "FAILED" },
            begun.elapsed().as_millis()
        );
        if !ok {
            println!("stopped at {name}; the Run keeps the reason");
            return Ok(());
        }
    }
    if !flow.gate(&tasks[4])? {
        println!("a person said no; the contract is not sent");
        flow.close(&tasks[4], "failed")?;
        return Ok(());
    }
    flow.close(&tasks[4], "completed")?;
    let ok = flow.step(&tasks[5], "signer")?;
    println!("  send: {}", if ok { "done" } else { "FAILED" });
    Ok(())
}

"""GitOps with Argo CD: first sync, a commit, manual drift, and rollback with git revert."""
import json, shutil, subprocess, tempfile, time
from lab import *

FILES = ("10-config.yaml", "20-deployment.yaml", "21-deployment-canary.yaml", "30-service.yaml", "40-gateway.yaml")


def sh(*a, **kw):
    return subprocess.run(a, check=True, capture_output=True, text=True, **kw).stdout


def app():
    return kjson("-n", "argocd", "get", "application", "llm")


def wait(cond, limit=300):
    t0 = time.time()
    while not cond():
        if time.time() - t0 > limit:
            raise TimeoutError("condition not met")
        time.sleep(1)
    return round(time.time() - t0, 1)


def canary_replicas():
    return kjson("-n", "llm", "get", "deploy", "llm-canary")["spec"]["replicas"]


def synced(rev=None):
    s = app().get("status", {})
    return s.get("sync", {}).get("status") == "Synced" and (rev is None or s["sync"].get("revision") == rev)


def main():
    root = pathlib.Path(tempfile.mkdtemp(prefix="llmops-git-"))
    work = root / "repo"
    work.mkdir()
    for f in FILES:
        shutil.copy(LAB / "manifests" / f, work / f)
    git = lambda *a: sh("git", "-C", str(work), "-c", "user.name=lab", "-c", "user.email=lab@example.invalid", *a)
    git("init", "-q", "-b", "main")
    git("add", ".")
    git("commit", "-qm", "initial state")
    gateway = sh("docker", "network", "inspect", "kind", "-f",
                 "{{range .IPAM.Config}}{{.Gateway}} {{end}}").split()
    ip = next(a for a in gateway if "." in a)
    daemon = subprocess.Popen(["git", "daemon", "--reuseaddr", "--export-all", f"--base-path={root}",
                               f"--listen={ip}", "--port=9418", str(root)])
    out = {}
    try:
        manifest = (LAB / "gitops" / "application.yaml").read_text().replace("REPO_URL", f"git://{ip}/repo")
        subprocess.run(["kubectl", "--context", "kind-llmops", "apply", "-f", "-"], input=manifest, text=True, check=True)
        out["first_sync_s"] = wait(synced)
        # 1. a change made in Git reaches the cluster
        f = work / "21-deployment-canary.yaml"
        f.write_text(f.read_text().replace("replicas: 0", "replicas: 1"))
        git("commit", "-qam", "canary: one replica")
        out["commit_to_cluster_s"] = wait(lambda: canary_replicas() == 1)
        # 2. a change made by hand is undone (selfHeal)
        time.sleep(15)
        kubectl("-n", "llm", "scale", "deploy/llm-canary", "--replicas=2")
        out["manual_scale_reverted_s"] = wait(lambda: canary_replicas() == 1)
        # 3. rollback is a new commit
        git("revert", "--no-edit", "HEAD")
        rev = git("rev-parse", "HEAD").strip()
        out["revert_to_cluster_s"] = wait(lambda: canary_replicas() == 0 and synced(rev))
        # 4. the replica count of the stable Deployment is not in Git, so it is left alone
        kubectl("-n", "llm", "scale", "deploy/llm", "--replicas=2")
        time.sleep(45)
        out["stable_replicas_45s_after_manual_scale"] = kjson("-n", "llm", "get", "deploy", "llm")["spec"]["replicas"]
        s = app()["status"]
        out["final"] = {"sync": s["sync"]["status"], "health": s["health"]["status"]}
    finally:
        kubectl("-n", "argocd", "delete", "application", "llm", "--wait=false", check=False)
        daemon.terminate()
        daemon.wait()
        shutil.rmtree(root)
    print(out)
    save("gitops.json", out)


main()

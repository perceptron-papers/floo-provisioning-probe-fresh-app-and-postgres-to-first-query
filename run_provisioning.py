"""Measure Floo fresh-app Postgres provisioning, 3 fresh probe apps.

Per run: scaffold a minimal Python app declaring managed Postgres and a
migrate_command, `floo deploy --hosted`, then first successful query via
`floo db query` against the migrated table. Delete the app after.
Org must be floo-org (verified before each run). Zero model calls.
"""
import json, os, shutil, statistics, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).parent
ENV = {**os.environ, "PATH": os.path.expanduser("~/.local/bin") + ":" + os.environ["PATH"]}

APP_PY = '''
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
import psycopg

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            n = conn.execute("SELECT count(*) FROM probe_tasks").fetchone()[0]
        body = f"probe_tasks={n}".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass

HTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), H).serve_forever()
'''

MIGRATE_PY = '''
import os
import psycopg

with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS probe_tasks (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            label text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        )""")
    conn.execute("INSERT INTO probe_tasks (label) VALUES ('provisioning-probe')")
print("migration ok")
'''

TOML = '''
[app]
name = "{name}"
access_mode = "public"

[services.web]
type = "web"
path = "."
port = 8080
ingress = "public"
command = "python3 app.py"
migrate_command = "python3 migrate.py"

[services.web.env]
managed = ["postgres"]

[managed.default]
type = "postgres"
'''

def run(cmd, cwd=None, timeout=900):
    return subprocess.run(cmd, cwd=cwd, env=ENV, capture_output=True, text=True, timeout=timeout)

def floo_json(*args, cwd=None, timeout=900):
    r = run(["floo", "--org", "floo-org", "--json", *args], cwd=cwd, timeout=timeout)
    return r

def one(i):
    name = f"pp-prov-1219-{i}-{int(time.time()) % 100000}"
    d = ROOT / f"probe-{i}"
    if d.exists():
        shutil.rmtree(d)
    result = {"run": i, "app": name}
    t0 = time.perf_counter()
    # scaffold
    d.mkdir(parents=True)
    (d / "floo.app.toml").write_text(TOML.format(name=name))
    (d / "app.py").write_text(APP_PY)
    (d / "migrate.py").write_text(MIGRATE_PY)
    (d / "requirements.txt").write_text("psycopg[binary]==3.2.9\n")
    (d / "Procfile").write_text("web: python3 app.py\n")
    run(["git", "init", "-q", str(d)])
    run(["git", "-C", str(d), "config", "user.email", "desk@example.com"])
    run(["git", "-C", str(d), "config", "user.name", "Desk"])
    run(["git", "-C", str(d), "add", "-A"])
    run(["git", "-C", str(d), "commit", "-qm", "probe"])
    result["scaffold_s"] = round(time.perf_counter() - t0, 3)
    # deploy (provisions Postgres, runs migration)
    td = time.perf_counter()
    r = floo_json("deploy", "--hosted", str(d))
    result["deploy_s"] = round(time.perf_counter() - td, 3)
    result["deploy_rc"] = r.returncode
    (ROOT / f"deploy-{i}.log").write_text(r.stdout + "\n---STDERR---\n" + r.stderr)
    if r.returncode != 0:
        result["error"] = (r.stdout + r.stderr)[-2000:]
        return result
    # first successful Postgres query against migrated table
    tq = time.perf_counter()
    q = floo_json("db", "query", "--app", name,
                  "SELECT count(*) AS n, max(label) AS label FROM probe_tasks")
    result["query_s"] = round(time.perf_counter() - tq, 3)
    result["query_rc"] = q.returncode
    result["query_out"] = (q.stdout + q.stderr)[-1000:]
    result["total_s"] = round(time.perf_counter() - t0, 3)
    return result

def delete(name):
    r = run(["floo", "--org", "floo-org", "apps", "delete", name,
             "--yes-i-know-this-destroys-data"], timeout=300)
    return r.returncode, (r.stdout + r.stderr)[-500:]

def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    start = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    # verify org
    r = run(["floo", "orgs", "list"])
    print(r.stdout + r.stderr)
    assert "Current org: floo-org" in (r.stdout + r.stderr), "active org is not floo-org"
    results = []
    for i in range(start, start + n):
        res = one(i)
        print(json.dumps(res), flush=True)
        if res.get("deploy_rc") == 0:
            rc, out = delete(res["app"])
            res["delete_rc"] = rc
            res["delete_out"] = out
            print(f"deleted {res['app']} rc={rc}", flush=True)
        results.append(res)
        (ROOT / "results.json").write_text(json.dumps(results, indent=2))
    ok = [r["total_s"] for r in results if r.get("query_rc") == 0]
    if ok:
        print("totals", ok, "median", statistics.median(ok))

if __name__ == "__main__":
    main()

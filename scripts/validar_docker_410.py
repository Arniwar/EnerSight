"""Run a disposable HTTPS stack with a fresh demo or the read-only QA 3.7 snapshot."""
import argparse
import base64
import http.client
import json
import os
from pathlib import Path
import secrets
import shutil
import ssl
import subprocess
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parents[1]
OPENSSL = shutil.which("openssl") or r"C:\Program Files\Git\usr\bin\openssl.exe"


def run(work, snapshot):
    mode = "helsinki" if snapshot else "demo"
    key = secrets.token_hex(32)
    password = secrets.token_hex(20)
    certs = work / "docker/nginx/certs"
    certs.mkdir(parents=True)
    crt = certs / "enersight.crt"
    subprocess.run([OPENSSL, "req", "-x509", "-nodes", "-newkey", "rsa:2048", "-days", "1",
                    "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1",
                    "-keyout", certs / "enersight.key", "-out", crt], check=True, stderr=subprocess.PIPE)
    hashed = subprocess.check_output([OPENSSL, "passwd", "-apr1", "-stdin"],
                                     input=password.encode() + b"\n").decode()
    (certs.parent / ".htpasswd").write_bytes(("qa:" + hashed.strip() + "\n").encode())
    (work / ".env").write_text(f"ENERSIGHT_MODE={mode}\nENERSIGHT_API_KEY={key}\n")
    (work / "logs/nginx").mkdir(parents=True)
    (work / "data").mkdir()
    if snapshot:
        for path in (snapshot / "logs").rglob("darrera_execucio.json"):
            dest = work / path.relative_to(snapshot)
            dest.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(path, dest)
    # Override only read mounts. The pipeline can never write to the snapshot.
    override = {"services": {name: {"image": "enersight-qa410:local"}
                              for name in ("api", "dashboard", "pipeline")}}
    # Keep temporary bind mounts writable and removable on Linux CI runners.
    if os.name == "posix" and os.getuid() not in (0, 1000):
        override["services"]["pipeline"].update(
            user=f"{os.getuid()}:{os.getgid()}", environment={"HOME": "/tmp"})
    if snapshot:
        for name in ("api", "dashboard"):
            override["services"][name]["volumes"] = [
                dict(type="bind", source=str(snapshot / "data"), target="/app/data", read_only=True)]
    override["services"]["proxy"] = {"image": "enersight-qa410:web"}
    # Compose's !override avoids publishing the standard ports from the base file.
    (work / "qa.yml").write_text(
        "services:\n  proxy:\n    ports: !override\n"
        '      - "127.0.0.1::443"\n      - "127.0.0.1::80"\n')
    (work / "images.json").write_text(json.dumps(override))
    env = dict(os.environ, ENERSIGHT_API_KEY=key, ENERSIGHT_MODE=mode)
    cmd = ["docker", "compose", "-p", "es410-" + secrets.token_hex(4),
           "--project-directory", str(work), "--env-file", str(work / ".env"),
           "-f", str(ROOT / "docker-compose.yml"), "-f", str(work / "images.json"),
           "-f", str(work / "qa.yml")]

    def compose(*args, capture=False):
        return subprocess.run(cmd + list(args), cwd=work, env=env, check=True, text=True,
                              stdout=subprocess.PIPE if capture else None).stdout

    try:
        compose("config", "--quiet")
        if not snapshot:
            compose("run", "--rm", "--no-deps", "pipeline")
        compose("up", "-d", "--no-build", "--wait", "--wait-timeout", "130")
        port = int(compose("port", "proxy", "443", capture=True).strip().split(":")[-1])
        http_port = int(compose("port", "proxy", "80", capture=True).strip().split(":")[-1])
        plain = http.client.HTTPConnection("127.0.0.1", http_port, timeout=5)
        plain.request("GET", "/")
        assert plain.getresponse().status == 301
        plain.close()
        ctx = ssl.create_default_context(cafile=str(crt))
        basic = {"Authorization": "Basic " + base64.b64encode(f"qa:{password}".encode()).decode()}
        client = http.client.HTTPSConnection("127.0.0.1", port, context=ctx, timeout=60)

        def get(path, headers=basic, status=200):
            client.request("GET", path, headers=headers)
            response = client.getresponse()
            body = response.read()
            assert response.status == status, (path, response.status)
            assert key.encode() not in body
            return body

        for path in ("/", "/legacy/", "/web/v2/sources", "/api/v2/sources", "/api/edificis"):
            get(path, {}, 401)
        assert get("/legacy/_stcore/health").strip() == b"ok"
        assert len(json.loads(get("/api/edificis", {"X-API-Key": key}))) == (40 if snapshot else 6)
        catalog = json.loads(get("/web/v2/sources"))
        assert {s["source"] for s in catalog["sources"]} == (
            {"demo", "helsinki", "bdg2"} if snapshot else {"demo"})
        root = "/web/v2/sources/demo/"
        before = get(root + "overview")
        assert json.loads(before)["alerts"] == 12
        get(root + "overview?run_id=stale", status=409)
        log = work / "logs/darrera_execucio.json"
        original = log.read_bytes()
        failed = json.loads(original)
        failed["etapes"][-1]["estat"] = "error"
        log.write_text(json.dumps(failed))
        assert json.loads(get(root + "runs"))["status"] == "failed"
        assert json.loads(get(root + "overview")) == json.loads(before)
        log.write_bytes(original)
        assert json.loads(get(root + "runs"))["status"] == "complete"
        client.close()
        print("TLS, authentication, API v1/v2, stale revision and failed log recovery OK", flush=True)
        time.sleep(1)
        subprocess.run(["node", "tests/docker.mjs"], cwd=ROOT / "frontend", check=True,
                       env=dict(os.environ, QA_PASSWORD=password, QA_PORT=str(port), QA_MODE=mode))
    finally:
        compose("down", "--timeout", "5")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    args = parser.parse_args()
    (ROOT / "reports").mkdir(exist_ok=True)
    with TemporaryDirectory(dir=ROOT / "reports") as temporary:
        run(Path(temporary), args.snapshot.resolve(strict=True) if args.snapshot else None)

"""Local-only preview of the built web client and v2 API, without a public port."""

import argparse
import os
from pathlib import Path
import re
import secrets

import uvicorn
from starlette.responses import Response
from starlette.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[1]
ROUTE = re.compile(r"/web/v2/sources(?:/(?:helsinki|bdg2|demo)/(?:overview|alerts|models|drift|quality|runs|buildings(?:/ED-[0-9]{3}/(?:series|explanations))?))?")
SIM = re.compile(r"/web/v2/sources/(?:helsinki|bdg2|demo)/alert-simulations")


def preview(port):
    from enersight.api.app import app

    files = StaticFiles(directory=ROOT / "frontend/dist", html=True)
    key = secrets.token_hex(32)
    os.environ["ENERSIGHT_API_KEY"] = key
    host = f"127.0.0.1:{port}".encode()

    async def serve(scope, receive, send):
        headers = dict(scope["headers"])
        simulation = SIM.fullmatch(scope["path"])
        if (scope["method"] != ("POST" if simulation else "GET") or headers.get(b"host") != host
                or headers.get(b"origin", b"http://" + host) != b"http://" + host
                or (scope["path"].startswith("/web/") and
                    headers.get(b"sec-fetch-site", b"none") not in (b"none", b"same-origin"))):
            return await Response(status_code=403)(scope, receive, send)
        if simulation and (headers.get(b"content-type") != b"application/json"
                           or int(headers.get(b"content-length", b"9999")) > 1024):
            return await Response(status_code=400)(scope, receive, send)
        if simulation or ROUTE.fullmatch(scope["path"]):
            path = scope["path"][4:]
            private = dict(scope, path=path, raw_path=path.encode(),
                           headers=[(b"host", host), (b"x-api-key", key.encode()),
                                    (b"content-type", b"application/json")])
            return await app(private, receive, send)
        return await files(scope, receive, send)

    from starlette.applications import Starlette
    from starlette.routing import Mount
    return Starlette(routes=[Mount("/", app=serve)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8544)
    args = parser.parse_args()
    os.environ["ENERSIGHT_CONFIG"] = str(args.config.resolve(strict=True))
    uvicorn.run(preview(args.port), host="127.0.0.1", port=args.port, proxy_headers=False)

# Copyright 2026 OVH SAS
# SPDX-License-Identifier: Apache-2.0
"""Hello world for OVHcloud Serverless containers.

The platform starts the image, tells it which port to listen on through the
PORT environment variable, and routes traffic to it once it accepts
connections. A browser gets a small page, anything else gets JSON.
"""

import html
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

STARTED = time.time()
REQUESTS = 0

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hello from OVHcloud Serverless</title><link rel="icon" href="data:,">
<style>body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#000e9c;color:#fff;font-family:system-ui,sans-serif}}
main{{max-width:36rem;padding:2rem;text-align:center}}h1{{font-size:2rem;margin:0 0 1rem}}p{{font-size:1.2rem;margin:.5rem 0}}small{{opacity:.75}}</style>
</head><body><main><h1>Hello from OVHcloud Serverless</h1><p>{message}</p><small>{instance}</small></main></body></html>
"""


def answer(query):
    global REQUESTS
    REQUESTS += 1
    name = query.get("name", ["world"])[0]
    return {
        "message": f"{os.environ.get('GREETING', 'Hello')}, {name}!",
        "instance": {
            "startedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(STARTED)),
            "uptimeSeconds": round(time.time() - STARTED),
            "requests": REQUESTS,
            "coldStart": REQUESTS == 1,
        },
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/healthz":
            return self.send(200, "text/plain", "ok\n")
        data = answer(parse_qs(url.query))
        if "text/html" in self.headers.get("Accept", ""):
            i = data["instance"]
            line = f"Instance up for {i['uptimeSeconds']} s, request #{i['requests']}"
            line += " (cold start)" if i["coldStart"] else ""
            body = PAGE.format(message=html.escape(data["message"]), instance=line)
            return self.send(200, "text/html; charset=utf-8", body)
        self.send(200, "application/json", json.dumps(data) + "\n")

    def send(self, status, content_type, body):
        raw = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, fmt, *args):
        print(f"{self.command} {self.path} {args[1] if len(args) > 1 else ''}", flush=True)


if __name__ == "__main__":
    # PORT is set by the platform: read it, never hard-code it.
    port = int(os.environ.get("PORT", "8080"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()

# Copyright 2026 OVH SAS
# SPDX-License-Identifier: Apache-2.0
"""Hello world for OVHcloud Serverless functions, python3.12 runtime.

The contract: this file is the entry file (user.py), the handler `main` takes
no argument, reads the request from `flask.request`, and returns anything
Flask can send (a string, a dict, a (body, status, headers) tuple). A browser
gets a small page, anything else gets JSON.
"""

import html
import os
import time

from flask import request

STARTED = time.time()
REQUESTS = 0

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hello from OVHcloud Serverless</title><link rel="icon" href="data:,">
<style>body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#000e9c;color:#fff;font-family:system-ui,sans-serif}}
main{{max-width:36rem;padding:2rem;text-align:center}}h1{{font-size:2rem;margin:0 0 1rem}}p{{font-size:1.2rem;margin:.5rem 0}}small{{opacity:.75}}</style>
</head><body><main><h1>Hello from OVHcloud Serverless</h1><p>{message}</p><small>{instance}</small></main></body></html>
"""


def main():
    global REQUESTS
    REQUESTS += 1
    data = {
        "message": f"{os.environ.get('GREETING', 'Hello')}, {request.args.get('name', 'world')}!",
        "instance": {
            "startedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(STARTED)),
            "uptimeSeconds": round(time.time() - STARTED),
            "requests": REQUESTS,
            "coldStart": REQUESTS == 1,
        },
    }
    if "text/html" in request.headers.get("Accept", ""):
        i = data["instance"]
        line = f"Instance up for {i['uptimeSeconds']} s, request #{i['requests']}"
        line += " (cold start)" if i["coldStart"] else ""
        body = PAGE.format(message=html.escape(data["message"]), instance=line)
        return body, 200, {"Content-Type": "text/html; charset=utf-8"}
    return data

// Copyright 2026 OVH SAS
// SPDX-License-Identifier: Apache-2.0
//
// Hello world for OVHcloud Serverless functions, node20 runtime.
//
// The contract: this file is the entry module (index.js), the handler is its
// default export, it takes the runtime `context`, reads the request from
// `context.request` and returns { status, headers, body } (or a string, or an
// object sent as JSON). A browser gets a small page, anything else gets JSON.
'use strict';

const STARTED = Date.now();
let requests = 0;

const escape = (s) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

const page = (message, instance) => `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hello from OVHcloud Serverless</title><link rel="icon" href="data:,">
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#000e9c;color:#fff;font-family:system-ui,sans-serif}
main{max-width:36rem;padding:2rem;text-align:center}h1{font-size:2rem;margin:0 0 1rem}p{font-size:1.2rem;margin:.5rem 0}small{opacity:.75}</style>
</head><body><main><h1>Hello from OVHcloud Serverless</h1><p>${escape(message)}</p><small>${instance}</small></main></body></html>
`;

module.exports = async function (context) {
  const { query = {}, headers = {} } = context.request;
  requests += 1;
  const data = {
    message: `${process.env.GREETING || 'Hello'}, ${query.name || 'world'}!`,
    instance: {
      startedAt: new Date(STARTED).toISOString().replace(/\.\d+Z$/, 'Z'),
      uptimeSeconds: Math.round((Date.now() - STARTED) / 1000),
      requests,
      coldStart: requests === 1,
    },
  };
  if ((headers.accept || '').includes('text/html')) {
    const i = data.instance;
    const line = `Instance up for ${i.uptimeSeconds} s, request #${i.requests}${i.coldStart ? ' (cold start)' : ''}`;
    return { status: 200, headers: { 'Content-Type': 'text/html; charset=utf-8' }, body: page(data.message, line) };
  }
  return { status: 200, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) + '\n' };
};

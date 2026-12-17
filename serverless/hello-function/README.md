# Hello world: OVHcloud Serverless function

The smallest useful function for [OVHcloud Serverless](https://www.ovhcloud.com/en/public-cloud/), in two managed runtimes. No image to build, no port to choose: you ship the code, the platform runs it.

| Runtime | Entry file | Handler (`entrypoint`) |
|---|---|---|
| [`node20`](./node20) | `index.js` | default export (`index`) |
| [`python3.12`](./python3.12) | `user.py` | `main` |

Both answer the same way. Open the URL in a browser and you get a small page; call it with `curl` and you get JSON:

```console
$ curl "https://<your function URL>/?name=OVHcloud"
{"message": "Hello, OVHcloud!", "instance": {"startedAt": "2026-12-04T13:25:37Z", "uptimeSeconds": 0, "requests": 1, "coldStart": true}}
```

`instance` tells you which instance answered and since when: the first request after a scale to zero is the `coldStart` one. Set the `GREETING` environment variable to change the greeting.

## Deploy

- **Console**: Public Cloud > Serverless > Functions > **Create a function**, pick the runtime, choose the code editor as the source, paste the file, create.
- **CLI** ([ovhcloud-cli](https://github.com/ovh/ovhcloud-cli)), from the runtime folder; `--source .` uploads the folder:

  ```bash
  cd node20
  ovhcloud cloud serverless function deploy --name hello --runtime node20 --source . --env GREETING=Bonjour

  cd ../python3.12
  ovhcloud cloud serverless function deploy --name hello-py --runtime python3.12 --entrypoint main --source .
  ```

A function built from a Git repository uses the code at the root of the repository: copy a runtime folder into a repository of its own to deploy it from Git.

## What the platform expects from a function

| | `node20` | `python3.12` |
|---|---|---|
| The handler | `module.exports = async function (context)` | `def main():`, no argument |
| The request | `context.request`: `method`, `path`, `headers`, `query`, `body` | `flask.request` |
| The response | `{ status, headers, body }`, a string, or an object sent as JSON | a string, a dict sent as JSON, or `(body, status, headers)` |
| Dependencies | `package.json` beside `index.js`, installed at build time | `requirements.txt` beside `user.py`, installed at build time |
| Configuration | `process.env` | `os.environ` |

`PORT` belongs to the platform: the runtime already listens, do not set it.

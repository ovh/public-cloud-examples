# Hello world: OVHcloud Serverless container

The smallest useful container for [OVHcloud Serverless](https://www.ovhcloud.com/en/public-cloud/): one Python file, no dependency.
Open its URL in a browser and you get a small page; call it with `curl` and you get JSON.

```console
$ curl "https://<your service URL>/?name=OVHcloud"
{"message": "Hello, OVHcloud!", "instance": {"startedAt": "2026-12-04T13:25:04Z", "uptimeSeconds": 0, "requests": 1, "coldStart": true}}
```

`instance` tells you which instance answered and since when: the first request after a scale to zero is the `coldStart` one.

## Deploy the published image

The image is public, built from this folder for `linux/amd64`:

```text
i89n3905.eu-west-par.container-registry.ovh.net/serverless-examples/hello:1.0.0
```

The same image is also tagged `50afb784`, the commit it was built from.

- **Console**: Public Cloud > Serverless > Containers > **Create a container**, paste the image as the container image, keep the port on automatic (the image exposes 8080), create.
- **CLI** ([ovhcloud-cli](https://github.com/ovh/ovhcloud-cli)):

  ```bash
  ovhcloud cloud serverless container deploy --name hello \
    --image i89n3905.eu-west-par.container-registry.ovh.net/serverless-examples/hello:1.0.0 --env GREETING=Bonjour
  ```

## Build your own

```bash
docker build --platform linux/amd64 -t <your registry>/hello:1.0.0 .
docker push <your registry>/hello:1.0.0
```

The platform runs `linux/amd64` images only: keep `--platform linux/amd64` when you build on an ARM laptop.

Run it locally:

```bash
docker run --rm -p 8080:8080 <your registry>/hello:1.0.0
curl localhost:8080
```

## What the platform expects from a container

| | |
|---|---|
| Port | Listen on `$PORT`, set by the platform. `EXPOSE` tells the platform which port to use when the service does not declare one (8080 otherwise) |
| Bind address | `0.0.0.0`, not `127.0.0.1` |
| Ready | The instance gets traffic once it accepts TCP connections on that port. `/healthz` is here for an optional HTTP probe |
| Logs | Write to stdout and stderr |
| Configuration | Environment variables of the service, here `GREETING` |
| Architecture | `linux/amd64` |

## Maintainers: publish a new version

```bash
docker buildx build --platform linux/amd64 \
  -t i89n3905.eu-west-par.container-registry.ovh.net/serverless-examples/hello:<version> \
  -t i89n3905.eu-west-par.container-registry.ovh.net/serverless-examples/hello:$(git rev-parse --short=8 HEAD) --push .
```

Each image carries a version and the short commit it was built from. Tags are never overwritten: publish a new version instead. The console prefill and the documentation point at a fixed version: update them when you publish a new one.

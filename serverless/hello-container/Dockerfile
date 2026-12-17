# Copyright 2026 OVH SAS
# SPDX-License-Identifier: Apache-2.0
FROM python:3.12-slim

LABEL org.opencontainers.image.source="https://github.com/ovh/public-cloud-examples/tree/main/serverless/hello-container" \
      org.opencontainers.image.description="Hello world for OVHcloud Serverless containers" \
      org.opencontainers.image.licenses="Apache-2.0"

WORKDIR /app
COPY app.py .

# Run as an unprivileged user: the app needs no root.
USER 65534

# The platform injects PORT and the container must listen on it. EXPOSE is read
# when the port is left unset in the service, so 8080 is used without asking.
ENV PORT=8080 PYTHONUNBUFFERED=1
EXPOSE 8080

CMD ["python", "app.py"]

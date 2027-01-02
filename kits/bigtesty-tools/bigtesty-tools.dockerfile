# syntax=docker/dockerfile:1
ARG DEBIAN=debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979
ARG UV=ghcr.io/astral-sh/uv:0.12.19@sha256:04d046b13e60d6bcec73cbc5e1cad25d680dea90c8573340950a0ac2d1aef424

FROM ${UV} AS uv

# BigTesty in its own venv, on a Python of its own: the kit does not depend on the python3 of the workload.
# requirements.txt pins bigtesty and every dependency with their hashes, for both architectures.
FROM ${DEBIAN} AS install
ARG PYTHON_VERSION=3.13.15
ENV UV_PYTHON_INSTALL_DIR=/opt/bigtesty/python UV_PYTHON_PREFERENCE=only-managed UV_NO_CACHE=1 UV_COMPILE_BYTECODE=1
COPY --from=uv /uv /usr/local/bin/uv
COPY requirements.txt /tmp/requirements.txt
RUN uv venv --python "${PYTHON_VERSION}" /opt/bigtesty/venv \
 && uv pip install --python /opt/bigtesty/venv/bin/python --require-hashes -r /tmp/requirements.txt

# The final stage is the diff base: the overlay is /opt/bigtesty and its launcher.
FROM ${DEBIAN}
COPY --from=install /opt/bigtesty /opt/bigtesty
COPY --chmod=755 <<'EOF' /usr/local/bin/bigtesty
#!/bin/sh
exec /opt/bigtesty/venv/bin/bigtesty "$@"
EOF

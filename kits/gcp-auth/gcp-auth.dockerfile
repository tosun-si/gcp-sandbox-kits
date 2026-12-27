# syntax=docker/dockerfile:1
# The final stage is the diff base: the overlay is only the fake metadata server, run with the python3 of the
# workload. debian:trixie-slim matches the glibc of the sbx workloads and needs no authenticated pull.
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979
COPY --chmod=755 fake_metadata.py /usr/local/lib/gsk/fake_metadata.py

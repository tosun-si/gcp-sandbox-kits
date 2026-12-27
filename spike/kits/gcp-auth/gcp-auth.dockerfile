# syntax=docker/dockerfile:1
# The final stage is the diff base: the overlay is only the fake metadata server.
FROM debian:trixie-slim
COPY --chmod=755 fake_metadata.py /usr/local/lib/gsk/fake_metadata.py

# Reproducible replay environment; live inference is a separate local Ollama run.
# Image version tag pinned; the earlier local build digest is recorded in the engineering log.
FROM python:3.12.10-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /build
COPY pyproject.toml README.md PACKAGE.md LICENSE MANIFEST.in requirements-api.lock.txt requirements-build.lock.txt ./
COPY evidenarc ./evidenarc
COPY tests ./tests
COPY examples/helpdesk/app.py examples/helpdesk/run.py ./examples/helpdesk/
COPY scripts/agentdojo_expanded_protocol.py scripts/agentdojo_expanded_protocol_v2.py scripts/agentdojo_expanded_host.py scripts/agentdojo_live_host.py ./scripts/
RUN python -m pip install --no-cache-dir --upgrade pip==26.3.1 \
    && python -m pip install --no-cache-dir -r requirements-build.lock.txt -r requirements-api.lock.txt \
    && python -m pip install --no-build-isolation --no-deps . \
    && python -m pip check
RUN useradd --create-home --uid 10001 labuser && mkdir -p /results && chown labuser /results
USER 10001
WORKDIR /results
ENTRYPOINT ["evidenarc"]
CMD ["lab", "--mode", "replay"]

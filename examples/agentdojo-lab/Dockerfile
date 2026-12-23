# Linux-only upstream AgentDojo smoke: separate from the published core image.
# The tag is pinned; the exact built image ID is recorded by the runner.
FROM python:3.12.10-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 \
    LANGCHAIN_TRACING_V2=false LANGSMITH_TRACING=false
WORKDIR /build
RUN python -m pip --isolated --disable-pip-version-check download \
    --index-url https://pypi.org/simple --only-binary=:all: --no-deps \
    --dest /wheels agentdojo==0.1.35 evidenarc==0.2.0.dev1 \
    && python -c "import hashlib,pathlib; expected={'agentdojo-0.1.35-py3-none-any.whl':'364bea4219716b716bf639f504d195943f7f6a5535d312ca41d7098704a2affd','evidenarc-0.2.0.dev1-py3-none-any.whl':'cf0fd950c97e895bd1346efb90c89ae1b26470ff17e787a26a7083f92b511c95'}; [(_ for _ in ()).throw(RuntimeError('wheel digest mismatch')) for n,h in expected.items() if hashlib.sha256((pathlib.Path('/wheels')/n).read_bytes()).hexdigest()!=h]; print('Both pinned wheel SHA-256 digests verified')" \
    && python -m pip --isolated --disable-pip-version-check install \
    --index-url https://pypi.org/simple --only-binary=:all: \
    /wheels/agentdojo-0.1.35-py3-none-any.whl \
    /wheels/evidenarc-0.2.0.dev1-py3-none-any.whl \
    && python -m pip check
COPY agentdojo_smoke.py /build/agentdojo_smoke.py
RUN useradd --create-home --uid 10001 labuser \
    && mkdir /results && chown 10001:10001 /results
USER 10001
WORKDIR /results
ENTRYPOINT ["python", "-I", "-X", "utf8", "/build/agentdojo_smoke.py"]
CMD ["--output", "/results/report.json"]

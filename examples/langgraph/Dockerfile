# Separate optional framework environment. Model inference is NOT executed here.
FROM python:3.12.10-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false LANGCHAIN_TRACING=false
WORKDIR /build
COPY pyproject.toml README.md PACKAGE.md LICENSE MANIFEST.in requirements-build.lock.txt requirements-langgraph.lock.txt ./
COPY evidenarc ./evidenarc
COPY examples/langgraph/graph_check.py ./graph_check.py
RUN python -m pip install --no-cache-dir --only-binary=:all: -r requirements-build.lock.txt -r requirements-langgraph.lock.txt \
    && python -m pip install --no-build-isolation --no-deps . \
    && python -m pip check \
    && python -c "from langgraph.graph import StateGraph; from langchain_core.messages import AIMessage, ToolMessage"
RUN useradd --create-home --uid 10001 labuser && mkdir -p /results && chown labuser /results
USER 10001
WORKDIR /results
ENTRYPOINT ["python", "/build/graph_check.py"]
CMD ["--mode", "replay", "--output", "/results/replay"]

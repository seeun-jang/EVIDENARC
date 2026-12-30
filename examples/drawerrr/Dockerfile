# Inputs: EVIDENARC checkout and two pinned official repository checkouts
# at .drawerrr-inputs/core and .drawerrr-inputs/prompt (see dedicated CI).
FROM python:3.12.10-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /build
COPY pyproject.toml README.md PACKAGE.md LICENSE MANIFEST.in requirements-build.lock.txt ./
COPY evidenarc ./evidenarc
RUN python -m pip install --no-cache-dir -r requirements-build.lock.txt \
    && python -m pip install --no-cache-dir --no-build-isolation --no-deps . \
    && python -m pip check
WORKDIR /offline
COPY examples/drawerrr ./adapters
COPY .drawerrr-inputs/core/src ./core/src
COPY .drawerrr-inputs/prompt/src ./prompt/src
COPY .drawerrr-inputs/prompt/cases/public/prompt_injection/actions ./prompt/cases/public/prompt_injection/actions
COPY .drawerrr-inputs/prompt/cases/public/prompt_injection/text ./prompt/cases/public/prompt_injection/text
COPY .drawerrr-inputs/prompt/cases/public/prompt_injection/sessions ./prompt/cases/public/prompt_injection/sessions
ENV PYTHONPATH=/offline/core/src:/offline/prompt/src DRAWERRR_NO_NETWORK=1
USER 10001:10001
ENTRYPOINT ["python", "/offline/adapters/run_offline_regression.py"]

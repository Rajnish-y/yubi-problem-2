FROM python:3.11.18-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

COPY pyproject.toml requirements.lock run.py ./
COPY configs/ ./configs/
COPY data/ ./data/
COPY src/ ./src/
COPY tests/ ./tests/
COPY docs/ ./docs/
COPY reports/benchmark.json ./reports/benchmark.json
RUN mkdir -p /app/reports && chown -R 65532:65532 /app

ENV PYTHONPATH=/app/src
RUN python -m unittest discover -s tests -p 'test_*.py' -v

USER 65532:65532
ENTRYPOINT ["python", "run.py"]
CMD ["demo"]


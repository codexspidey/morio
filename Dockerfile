FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY ruff.toml .
COPY morio morio
COPY migrations migrations
COPY docs/sample docs/sample
COPY tests tests
COPY evals evals
USER 10001
CMD ["uvicorn","morio.main:app","--host","0.0.0.0","--no-access-log"]

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

RUN useradd --create-home appuser

COPY garita/ ./garita/
COPY comun/ ./comun/

USER appuser

CMD ["python", "-m", "garita.simulador"]

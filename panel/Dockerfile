FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

RUN useradd --create-home appuser

COPY panel/ ./panel/
COPY comun/ ./comun/

USER appuser

CMD ["python", "-m", "panel.cliente_panel"]

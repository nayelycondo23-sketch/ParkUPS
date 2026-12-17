CREATE TABLE IF NOT EXISTS eventos (
    id BIGSERIAL PRIMARY KEY,
    garita VARCHAR(50),
    zona VARCHAR(10),
    movimiento VARCHAR(20),
    placa VARCHAR(20),
    fecha TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resultado VARCHAR(20) NOT NULL,
    motivo TEXT
);
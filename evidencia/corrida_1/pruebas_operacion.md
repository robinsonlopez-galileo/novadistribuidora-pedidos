# Prueba de operación

Fecha: 2026-11-28 21:45 · API `http://localhost:8000` · extractor `llm:google/gemini-3.5-flash-lite:v2` · `scripts/prueba_operacion.py`

## 1. Estado inicial

```json
{
  "estado": "ok",
  "motivo": null,
  "dependencias": {
    "mlflow": true,
    "datos": true,
    "modelo_lenguaje": true
  },
  "extractor": "llm:google/gemini-3.5-flash-lite:v2",
  "version": "1.0.0"
}
```

## 2. Casos por HTTP

| Conjunto | Casos | HTTP 200 | Correctos* | Latencia media | p50 | p95 | máx |
|---|---|---|---|---|---|---|---|
| `mensajes_dev.jsonl` | 84 | 84 | 82 | 1.35 s | 1.15 s | 1.58 s | 13.49 s |
| ↳ con diferencias | D001, D057 | | | | | | |
| `casos_propios.jsonl` | 44 | 44 | 42 | 1.10 s | 1.06 s | 1.70 s | 1.75 s |
| ↳ con diferencias | P012, P025 | | | | | | |

\* Estado, líneas, total, fecha de entrega y motivos de revisión iguales a la respuesta esperada. El detalle por criterio está en `comparacion.md`.

## 3. Solicitudes inválidas

| Caso | Esperado | Obtenido | Motivo devuelto |
|---|---|---|---|
| falta cliente_id | 422 | 422 ✓ | Solicitud inválida: falta el campo obligatorio 'cliente_id' |
| falta mensajes | 422 | 422 ✓ | Solicitud inválida: falta el campo obligatorio 'mensajes' |
| mensajes vacía | 422 | 422 ✓ | Solicitud inválida: mensajes no puede estar vacía |
| mensajes solo con espacios | 422 | 422 ✓ | Solicitud inválida: mensajes: los mensajes están vacíos |
| fecha mal formada | 422 | 422 ✓ | Solicitud inválida: fecha_hora debe tener el formato AAAA-MM-DDTHH:MM, por ejemplo 2026-11-23T15:20 |
| fecha sin hora | 422 | 422 ✓ | Solicitud inválida: fecha_hora debe tener el formato AAAA-MM-DDTHH:MM, por ejemplo 2026-11-23T15:20 |
| fecha imposible | 422 | 422 ✓ | Solicitud inválida: fecha_hora no es una fecha y hora válida: '2026-02-30T10:00' |
| mensajes no es lista | 422 | 422 ✓ | Solicitud inválida: mensajes debe ser una lista de textos |
| cliente inexistente | 404 | 404 ✓ | El cliente C999 no existe |
| JSON mal formado | 422 | 422 ✓ | Solicitud inválida: el cuerpo no es un JSON válido |

## 4. Caída y regreso de MLflow

- `docker compose stop mlflow`: /health pasó a `degradado` en 8 s.
- Motivo informado: «MLflow no disponible: MLflow no responde en http://mlflow:5000 (ConnectError); las solicitudes se atienden y sus trazas quedan en cola hasta que vuelva»
- 5 pedidos con MLflow detenido: todos 200, latencia media 1.33 s.

- `docker compose start mlflow`: /health volvió a ver MLflow en 10 s.
- Trazas en MLflow: 129 antes de la caída y 135 después del regreso (5 solicitudes atendidas durante la caída y 1 después). Las trazas de la caída llegaron 1 s después del regreso (quedaron en cola).

Latencia de todas las solicitudes de la sección 2: p50 1.11 s, p95 1.69 s.

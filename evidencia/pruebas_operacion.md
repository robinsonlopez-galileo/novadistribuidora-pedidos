# Prueba de operación

Fecha: 2026-11-28 20:15 · API `http://localhost:8000` · extractor `reglas` · `scripts/prueba_operacion.py`

## 1. Estado inicial

```json
{
  "estado": "degradado",
  "motivo": "Sin modelo de lenguaje configurado (falta OPENROUTER_API_KEY o EXTRACTOR=reglas): se usa el extractor por reglas",
  "dependencias": {
    "mlflow": true,
    "datos": true,
    "modelo_lenguaje": false
  },
  "extractor": "reglas",
  "version": "1.0.0"
}
```

## 2. Casos por HTTP

| Conjunto | Casos | HTTP 200 | Correctos* | Latencia media | p50 | p95 | máx |
|---|---|---|---|---|---|---|---|
| `mensajes_dev.jsonl` | 84 | 84 | 84 | 0.00 s | 0.00 s | 0.01 s | 0.02 s |
| `casos_propios.jsonl` | 44 | 44 | 33 | 0.00 s | 0.00 s | 0.01 s | 0.01 s |
| ↳ con diferencias | P001, P002, P003, P009, P016, P025, P028, P037, P038, P040, P041 | | | | | | |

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

- `docker compose stop mlflow`: /health pasó a `degradado` en 4 s.
- Motivo informado: «MLflow no disponible: MLflow no responde en http://127.0.0.1:5000 (ConnectError); las solicitudes se atienden y sus trazas quedan en cola hasta que vuelva | Sin modelo de lenguaje configurado (falta OPENROUTER_API_KEY o EXTRACTOR=reglas): se usa el extractor por reglas»
- 5 pedidos con MLflow detenido: todos 200, latencia media 0.01 s.

- `docker compose start mlflow`: /health volvió a ver MLflow en 10 s.
- Trazas en MLflow: 129 antes de la caída y 135 después del regreso (5 solicitudes atendidas durante la caída y 1 después). Las trazas de la caída llegaron 2 s después del regreso (quedaron en cola).

Latencia de todas las solicitudes de la sección 2: p50 0.00 s, p95 0.01 s.

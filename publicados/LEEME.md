# publicados/

Aquí van los archivos que el equipo docente publica en el GES, **descomprimidos tal cual**:

```
publicados/
├── LEEME.md                 (este archivo; ya viene en el repositorio)
├── politicas.md
├── catalogo_problemas.md
├── datos/
│   ├── productos.parquet
│   ├── sinonimos.parquet
│   ├── precios_escala.parquet
│   ├── clientes.parquet
│   └── historial_pedidos.parquet
└── ejemplos/
    └── mensajes_dev.jsonl
```

La API lee `datos/*.parquet` (montado en solo lectura en `/publicados`). La evaluación lee además
`ejemplos/mensajes_dev.jsonl`. Nada de esta carpeta se sube a Git ni entra en las imágenes.

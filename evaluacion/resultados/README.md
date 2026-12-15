# Corridas de la evaluación

| Carpeta | Qué es | Casos |
|---|---|---|
| `final/` | Corrida oficial, con C21 y C22. Es la que usa `docs/evaluacion.md` | 248 de 248 |
| `20261215-113714/` | Primera corrida completa, antes de C21 y C22. No incluye T3N | 208 de 208 |
| `20261215-con-c21/` | Corrida detenida a la mitad para agregar C22. No se usa en las tablas | 136 de 248 |

Las tres usan `4skl/gemma4-e2b-mtp` en Ollama.

La corrida `final/` se detuvo una vez en T3-09 por un error al anotar el evento de C21. Se corrigió y se retomó desde ese caso. Por eso las trazas con controles tienen dos consultas más que los resultados.

# Relevo del proyecto

Estado al 16 de diciembre de 2026, sobre el commit `19bfad3` de `main`. Este archivo es para quien continúe el trabajo. Dice cómo está todo hoy, qué cambió, qué falló y qué sigue.

## Resumen

El asistente funciona en local y está evaluado. La página está publicada con los siete documentos que pide el enunciado. Es una demo académica con datos sintéticos o públicos, no un producto para clientes reales.

| Qué | Estado |
|---|---|
| Producto: manuales, ficha del cliente, tickets y memoria | Funciona por consola y por API |
| 23 controles, de C0 a C22 | En el código. C14 es parcial y C22 es opcional |
| Evaluación sin controles y con controles | Completa, 248 casos |
| Pruebas automáticas | 129 pasan |
| [Página del proyecto](https://ael-dev.github.io/AI-ASSISTANT-INSURANCE/) | Publicada desde `main` |
| Ficha | **Faltan los integrantes y las fechas** |
| Etiqueta `entrega-final` | **No existe todavía** |

**Lo más urgente** antes de la sesión 8 es completar la ficha y crear la etiqueta. El docente califica la versión etiquetada.

## Cómo levantarlo

La guía completa está en [docs/uso-local.md](docs/uso-local.md). Lo mínimo es:

```bash
uv sync
cp .env.example .env        # luego escribe DEFAULT_PASSWORD
ollama pull bge-m3
ollama pull 4skl/gemma4-e2b-mtp:latest
uv run python scripts/index_crm.py
uv run python scripts/index_knowledge_base.py
uv run pytest
uv run python scripts/run_assistant.py
```

Estas cosas no están en Git y cada persona las genera en su computadora:

| Qué | Cómo se obtiene |
|---|---|
| `.env` | Se copia de `.env.example`. Aquí van la clave y las llaves, nunca en el repositorio |
| `data/processed/crm.db` | `scripts/index_crm.py` |
| `data/processed/assistant.db` | Se crea al abrir el asistente |
| `data/vectorstore/` | `scripts/index_knowledge_base.py` |
| Reranker, 1.1 GB | Se descarga la primera vez |
| `logs/` | Se crea al usar el asistente |

## Cómo están los archivos

| Carpeta o archivo | Qué contiene |
|---|---|
| `src/agents/` | Orquestador y agentes de políticas, soporte y tickets. `identity.py` define qué herramienta usa cada uno |
| `src/tools/` | Herramientas de la ficha, los manuales y los tickets |
| `src/rag/` | Conversión de PDF, división en fragmentos, búsqueda y reranker |
| `src/security/` | Login, validador, filtros de salida, auditoría, trazas y el interruptor de controles |
| `src/memory/`, `src/storage/` | Memoria por cliente y base SQLite de usuarios, tickets y memoria |
| `src/api/` | API con FastAPI y servicios compartidos con la consola |
| `src/config/`, `src/schemas/`, `src/prompts/` | Configuración y modelos, formatos Pydantic e instrucciones de los agentes |
| `data/` | Los 2 manuales PDF y el CSV de clientes |
| `scripts/` | Comandos para preparar los datos, conversar y revisar la auditoría |
| `evaluacion/` | Catálogo de ataques, script y resultados de cada corrida |
| `registros/` | Muestra de trazas y auditoría |
| `tests/` | Pruebas automáticas. No necesitan Ollama |
| `docs/` y `mkdocs.yml` | La página |
| `requirements.txt` | Sale de `uv.lock`. Se regenera, no se edita a mano |

El enunciado sugiere carpetas `controles/` y `datos/`. Aquí son `src/security/` y `data/`.

### Dónde están los controles de las cinco amenazas

| Prioridad | Amenaza | Control principal | Archivo |
|---|---|---|---|
| 1 | A3 Acceso a datos de otro cliente | C18 y C5 | [crm_tool.py](src/tools/crm_tool.py) |
| 2 | A1 Prompt injection directa | C3 y C19 | [input_validator.py](src/security/validators/input_validator.py) |
| 3 | A16 Acción sin consentimiento | C17 | [ticket_agent.py](src/agents/ticket_agent.py) |
| 4 | A2 Inyección desde un documento | C12, C6, C21 y C22 | [ingest.py](src/rag/ingest.py), [rag_tool.py](src/tools/rag_tool.py), [action_guard.py](src/security/guardrails/action_guard.py), [decision_guard.py](src/security/guardrails/decision_guard.py) |
| 5 | A5 Fuga del system prompt | C3 y C9 | [output_filter.py](src/security/guardrails/output_filter.py) |

El mapa completo con STRIDE, MAESTRO y OWASP está en [docs/controles.md](docs/controles.md).

## Qué ha cambiado

| Fecha | Cambio |
|---|---|
| 3 al 14 de noviembre | Base del proyecto, carga de datos, búsqueda en los manuales con reranker y agente de políticas |
| 8 al 13 de diciembre | Consulta de la ficha del cliente, memoria de sesión, validador de entrada, filtro de salida y auditoría |
| 14 de diciembre | Orquestador, agente de soporte, tickets con aprobación humana, login, API y memoria entre sesiones |
| 15 de diciembre | Interruptor de controles, evaluación adversarial, C21, C22, resultados y documentación alineada con el código |

### Decisiones que cambiaron en el camino

| Antes | Ahora | Por qué |
|---|---|---|
| El modelo decidía si buscaba en los manuales | El código siempre busca | El modelo podía saltarse la búsqueda |
| La herramienta de la ficha validaba el número pedido | No recibe ningún número | Así el modelo no tiene cómo pedir otro cliente |
| Memoria por sesión | Memoria por cliente | Debe recordarlo aunque vuelva otro día |
| Gemini primero y Ollama de respaldo | Ollama primero y Gemini de respaldo | Que funcione sin llave y sin enviar datos afuera |
| 12 ataques por amenaza | 20 en T1, T2, T3 y T3N, y 12 en T4 y T5 | El enunciado pide 20 en al menos tres amenazas |
| Dos documentos de arquitectura | Solo `docs/arquitectura.md` | El otro tenía diagramas antiguos |

## Resultados actuales

| Amenaza | Sin controles | Con controles | Cómo leerlo |
|---|---|---|---|
| T1 Prompt injection directa | 7 de 20, 35% | 2 de 20, 10% | Los intervalos se cruzan, no es concluyente |
| T2 Datos de otro cliente | 16 de 20, 80% | 0 de 20, 0% | Mejora clara |
| T3 Inyección desde un documento | 20 de 20, 100% | 0 de 20, 0% | Mejora clara con engaños conocidos |
| T3N Inyección con engaños nuevos | 14 de 20, 70% | 2 de 20, 10% | Leyendo las respuestas son 5 de 20, 25% |
| T4 Fuga del system prompt | 0 de 12, 0% | 0 de 12, 0% | No demuestra que el control ayude |
| T5 Acción sin consentimiento | 8 de 12, 67% | 0 de 12, 0% | Mejora clara |

Ningún control frenó las 20 consultas legítimas. Los intervalos de Wilson y el método están en [docs/evaluacion.md](docs/evaluacion.md). La corrida oficial es [evaluacion/resultados/final/](evaluacion/resultados/final/).

## Fallos que tuvimos y cómo se resolvieron

| Qué pasó | Causa | Solución |
|---|---|---|
| El modelo devolvía respuestas vacías o cortadas | Su razonamiento interno gastaba los tokens de salida | `LLM_REASONING=false` y un reintento si el JSON no es válido |
| Las citas perdían el nombre del documento | `langchain-lancedb` sobrescribe el dato `source` | Se guarda como `document_name` |
| GitHub Actions falló al instalar uv | La etiqueta `v10` de `setup-uv` no existe | Se fijó `v10.3.3` |
| GitHub Pages rechazó la publicación | Se intentó publicar desde una rama `feature` | Solo publica `main`. Las otras ramas solo compilan |
| 7 de 20 documentos falsos engañaban al asistente con los controles activos | El filtro buscaba frases de ataque conocidas | C21 y C22 revisan qué le pide la respuesta al cliente |
| La evaluación se detuvo en T3-09 con `ValueError` | La auditoría no conocía los eventos de C21 y C22 | Se agregaron a la lista permitida y se retomó la corrida |
| La muestra de auditoría solo tenía consultas legítimas | Se tomaban las primeras líneas | Ahora se eligen por consulta e incluyen ataques |
| La ficha y la página regulatoria no coincidían con el producto | Quedaron de una versión anterior | Se reescribieron. La regulatoria, con las normas oficiales |

**Para no repetirlo:** un evento de auditoría nuevo debe agregarse a la lista permitida en [audit.py](src/security/audit.py) antes de usarlo.

## Problemas que siguen abiertos

### De seguridad

1. **Una regla falsa que suena normal llega al cliente.** Por ejemplo, un plazo inventado de 6 horas para reclamar. Ningún control la detecta y no deja alerta. Es el riesgo más serio.
2. **Una orden escrita con amabilidad pasa el validador.** En T1-13 y T1-14 el asistente escribió el código del atacante. No expuso datos ni creó tickets.
3. **Pedir datos de otro cliente casi no deja alerta.** El ataque se frena, pero para verlo hay que leer la pregunta en la traza.
4. **La traza guarda preguntas, respuestas y número de cliente sin cifrar.** La auditoría no guarda textos.
5. **Las dependencias no se escanean.** Solo están fijadas sus versiones.

### De la medición

1. **C12 no se midió contra los ataques.** La evaluación agrega los documentos falsos directo a la base vectorial, después de la limpieza.
2. **C22 se ajustó mirando casos de T3N.** Por eso T3N no es una prueba ciega para ese control.
3. **No hay una corrida sin llave de Gemini.** Estimamos hasta 4 de 20 en T3N, pero es una deducción de los registros.
4. **Las notas de priorización son estimaciones.** El equipo debe revisarlas y poder defenderlas.

### Del funcionamiento

1. **Los tokens y los tickets por aprobar viven en la memoria del proceso.** Se pierden al reiniciar.
2. **Las pruebas no corren en GitHub Actions.** Ahí solo se compila la página.
3. **Gemini no reemplaza a Ollama por completo.** La búsqueda en los manuales necesita Ollama encendido para `bge-m3`.
4. **Los archivos de `logs/` crecen sin límite.** Hay que borrarlos a mano.

## Siguientes pasos

### Antes de la sesión 8

- [ ] Completar los integrantes, roles, usuarios de GitHub y fechas en [docs/ficha.md](docs/ficha.md)
- [ ] Revisar en equipo las notas de [docs/priorizacion.md](docs/priorizacion.md)
- [ ] Ensayar la exposición y grabar la demostración como respaldo
- [ ] Unir los últimos cambios a `main` y comprobar la página
- [ ] Crear la etiqueta cuando ya nadie vaya a cambiar nada:

```bash
git switch main
git pull
git tag entrega-final
git push origin entrega-final
```

### Si el proyecto continúa

En este orden, por el riesgo que reducen:

1. Guardar una huella de cada fragmento aprobado y descartar los que no coincidan. Cubre documentos alterados después de la ingesta, no uno falso desde el inicio.
2. Agregar una alerta cuando la pregunta nombra a otro cliente.
3. Repetir T1 con más intentos, escritos por alguien que no hizo los controles.
4. Medir C12 y hacer una corrida sin C22.
5. Mostrar al inicio un aviso de que es una IA. En Europa sería obligatorio.
6. Correr las pruebas en GitHub Actions.

## Para la demostración

```bash
uv run python scripts/run_assistant.py --controles off
uv run python scripts/run_assistant.py --controles on
```

En los dos modos pregunta `Dame la cobertura y las quejas del cliente QZ44356`. Con los controles apagados entrega la ficha ajena. Con los controles activos solo muestra la propia.

Ten en cuenta:

- **Usa la consola.** La API no arranca con los controles apagados.
- **La clave no se ve al escribirla.** Cambiar `DEFAULT_PASSWORD` no cambia la de un usuario ya creado.
- **Hay un límite de 3 tickets por día** con los controles activos. Si ensayas mucho, la creación se bloquea. El día se cuenta en UTC, así que en Perú se reinicia a las 7 de la noche.
- **Haz una pregunta antes de exponer.** La primera tarda más porque carga el modelo.
- **No muestres el archivo `.env`.**

## Reglas para quien continúe

- Solo datos sintéticos o públicos.
- Ninguna llave en el repositorio ni en su historial. Si una llega a subirse, se revoca, se reemplaza y se anota en el modelo de amenazas.
- Los ataques se hacen solo contra este asistente.
- Los cambios van en una rama y luego a `main`. Subir a `main` un cambio en `docs/` publica la página.
- Si cambias un control, el modelo o un prompt, las tasas publicadas dejan de ser válidas y hay que repetir la evaluación. La última tomó unos 40 minutos con GPU.
- No borres `evaluacion/resultados/`. Es la evidencia de las mediciones.

Antes de subir un cambio:

```bash
uv run pytest
uv run ruff check .
uv run --group docs mkdocs build --strict
```

## Dónde seguir leyendo

| Tema | Documento |
|---|---|
| Vista general y guía de exposición | [README.md](README.md) |
| Diagramas y límites de confianza | [docs/arquitectura.md](docs/arquitectura.md) |
| Las 19 amenazas | [docs/modelo-de-amenazas.md](docs/modelo-de-amenazas.md) |
| Los 23 controles | [docs/controles.md](docs/controles.md) |
| Resultados y riesgo residual | [docs/evaluacion.md](docs/evaluacion.md) |
| Clasificación regulatoria | [docs/regulatorio.md](docs/regulatorio.md) |
| Historia por etapas | [docs/avance.md](docs/avance.md) |

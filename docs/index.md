# AI Assistant Insurance: Documentación

Bienvenido a la documentación del proyecto **AI Assistant Insurance**, un asistente inteligente para el sector seguros construido sobre arquitectura **Agentic RAG** con LangChain y LangGraph.

---

## Entregables académicos

| # | Documento | Descripción |
|---|---|---|
| 1 | [Ficha del proyecto](ficha.md) | Datos del equipo, objetivo, alcance y cronograma |
| 2 | [Arquitectura](arquitectura.md) | Diagrama Mermaid del sistema completo |
| 3 | [Modelo de amenazas](modelo-de-amenazas.md) | Identificación y análisis de amenazas |
| 4 | [Priorización de controles](priorizacion.md) | Matriz de riesgo y prioridad |
| 5 | [Controles implementados](controles.md) | 21 controles mapeados a STRIDE, MAESTRO y OWASP, con sus técnicas y librerías |
| 6 | [Evaluación del sistema](evaluacion.md) | Métricas, datasets y resultados |
| 7 | [Marco regulatorio](regulatorio.md) | Normativa aplicable al sector seguros y AI |
| 8 | [La seguridad en palabras simples](seguridad-en-simple.md) | Cómo protegemos al asistente, explicado sin tecnicismos |
| 9 | [Uso local](uso-local.md) | Cómo levantarlo y probarlo en la consola o con la API |

---

## Diseño técnico completo

Ver [`AI-ASSISTANT-INSURANCE-Agentic-RAG-Architecture.md`](https://github.com/Ael-Dev/AI-ASSISTANT-INSURANCE/blob/main/AI-ASSISTANT-INSURANCE-Agentic-RAG-Architecture.md) para la arquitectura detallada del sistema, incluyendo:

- Flujo multiagente con LangGraph
- Pipeline RAG híbrido (dense + sparse)
- Datos sintéticos y esquemas
- Tools por agente
- Guardrails y controles de seguridad
- Orden de implementación recomendado
- Criterios de aceptación del MVP

---

## Avance

Ver [Avance](avance.md) para el estado de cada etapa.

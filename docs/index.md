# AI Assistant Insurance: Documentación

Bienvenido a la documentación del proyecto **AI Assistant Insurance**, un asistente inteligente para el sector seguros construido sobre arquitectura **Agentic RAG** con LangChain y LangGraph.

Es una demo académica que corre en local con datos sintéticos o públicos. No es un producto listo para clientes reales.

---

## Recorrido de la sustentación

| Paso | Qué mostrar | Dónde |
|---|---|---|
| 1 | El producto y a quién sirve | [Ficha](ficha.md) |
| 2 | Cómo está armado y sus límites de confianza | [Arquitectura](arquitectura.md) |
| 3 | Las cinco amenazas prioritarias | [Priorización](priorizacion.md) |
| 4 | El mismo ataque sin controles y con controles | [Demostración](evaluacion.md#demostracion-el-mismo-ataque-en-los-dos-modos) |
| 5 | Los resultados medidos | [Evaluación](evaluacion.md) |
| 6 | Lo que todavía queda abierto | [Riesgo residual](evaluacion.md#riesgo-residual) |

![Tasa de éxito de cada ataque sin controles y con controles](img/tasa_ataques.png)

Los controles bajaron el éxito de los ataques en cuatro de las cinco amenazas. En prompt injection directa la baja todavía no es concluyente. En la fuga del prompt el modelo resistió incluso sin controles, así que no hay mejora que mostrar.

---

## Entregables académicos

| # | Documento | Descripción |
|---|---|---|
| 1 | [Ficha del sistema](ficha.md) | Para qué sirve, componentes, datos, usuarios y permisos |
| 2 | [Arquitectura](arquitectura.md) | Diagrama Mermaid del sistema completo |
| 3 | [Modelo de amenazas](modelo-de-amenazas.md) | Identificación y análisis de amenazas |
| 4 | [Priorización](priorizacion.md) | Las cinco amenazas prioritarias y su justificación |
| 5 | [Controles implementados](controles.md) | 23 controles mapeados a STRIDE, MAESTRO y OWASP, con sus técnicas y librerías |
| 6 | [Evaluación del sistema](evaluacion.md) | Ataques sin control y con control, resultados medidos y riesgo residual |
| 7 | [Clasificación regulatoria](regulatorio.md) | Nivel de riesgo en Perú y en la Unión Europea, y dónde divergen |
| 8 | [Uso local](uso-local.md) | Cómo levantarlo y probarlo en la consola o con la API |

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

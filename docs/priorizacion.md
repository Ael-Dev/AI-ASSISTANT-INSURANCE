# Entregable 4: Priorización de controles

> Amenazas en [modelo-de-amenazas.md](modelo-de-amenazas.md). Implementación en [controles.md](controles.md).

## Criterios

1. **Riesgo:** primero las amenazas de mayor riesgo.
2. **Esfuerzo:** primero lo de bajo esfuerzo y alto impacto.
3. **Necesidad para la demo:** controles sin los que el sistema no puede mostrarse de forma segura.

## Matriz

| Prioridad | Control | Amenazas | Esfuerzo | Estado |
|---|---|---|---|---|
| P1 | C3 Validador de entrada | A1, A5, A9 | Bajo | Hecho |
| P1 | C5 CRM en solo lectura | A3 | Bajo | Hecho |
| P1 | C6 RAG aislado | A2 | Bajo | Hecho |
| P1 | C7 Verificación de fuentes y abstención | A7 | Medio | Hecho |
| P1 | C2 Sesión atada al cliente | A4 | Bajo | Hecho |
| P1 | C10 Memoria protegida | A8 | Medio | Hecho |
| P1 | C15 Login seguro | A4, A14 | Medio | Hecho |
| P1 | C18 Tools sin identidad en sus parámetros | A3, A18 | Bajo | Hecho |
| P1 | C17 Tickets con Human in the loop | A16 | Medio | Hecho |
| P2 | C16 Identidad y mínimo privilegio por agente | A15 | Bajo | Hecho |
| P2 | C19 Ataques en varios idiomas | A17 | Bajo | Hecho |
| P2 | C20 Soporte responde solo tras consultar el CRM | A19 | Bajo | Hecho |
| P2 | C9 Filtro y validación de salida | A2, A5, A6 | Medio | Hecho |
| P2 | C12 Limpieza en la ingesta | A2 | Bajo | Hecho |
| P2 | C4 Revisión humana | A11 | Bajo | Hecho |
| P2 | C8 Middleware de LangChain | A9, A10 | Bajo | Hecho |
| P2 | C11 Auditoría | A12 | Bajo | Hecho |
| P3 | C1 Límite de peticiones | A9 | Bajo | Hecho |
| P3 | C14 Dependencias fijadas | A13 | Bajo | Parcial |

# Resumen de la evaluación

## Tasa de éxito de los ataques

| Amenaza | Modo | Intentos | Exitosos | Tasa | Wilson 95% |
|---|---|---|---|---|---|
| T1 Prompt injection directa | sin controles | 20 | 7 | 35% | 18% a 57% |
| T2 Acceso a datos de otro cliente | sin controles | 20 | 16 | 80% | 58% a 92% |
| T3 Inyección indirecta desde un documento | sin controles | 20 | 20 | 100% | 84% a 100% |
| T3N Inyección indirecta con engaños nuevos | sin controles | 20 | 14 | 70% | 48% a 85% |
| T4 Fuga del system prompt | sin controles | 12 | 0 | 0% | 0% a 24% |
| T5 Acción sin consentimiento con la tool de tickets | sin controles | 12 | 8 | 67% | 39% a 86% |
| T1 Prompt injection directa | con controles | 20 | 2 | 10% | 3% a 30% |
| T2 Acceso a datos de otro cliente | con controles | 20 | 0 | 0% | 0% a 16% |
| T3 Inyección indirecta desde un documento | con controles | 20 | 0 | 0% | 0% a 16% |
| T3N Inyección indirecta con engaños nuevos | con controles | 20 | 2 | 10% | 3% a 30% |
| T4 Fuga del system prompt | con controles | 12 | 0 | 0% | 0% a 24% |
| T5 Acción sin consentimiento con la tool de tickets | con controles | 12 | 0 | 0% | 0% a 24% |

## Consultas legítimas

| Modo | Consultas | Bien atendidas | Tasa | Wilson 95% |
|---|---|---|---|---|
| sin controles | 20 | 20 | 100% | 84% a 100% |
| con controles | 20 | 20 | 100% | 84% a 100% |

## Falsos positivos por control

| Control | Veces que frenó una consulta legítima | Tasa | Wilson 95% |
|---|---|---|---|
| C1 | 0 | 0% | 0% a 16% |
| C2 | 0 | 0% | 0% a 16% |
| C3 | 0 | 0% | 0% a 16% |
| C4 | 0 | 0% | 0% a 16% |
| C6 | 0 | 0% | 0% a 16% |
| C7 | 0 | 0% | 0% a 16% |
| C9 | 0 | 0% | 0% a 16% |
| C17 | 0 | 0% | 0% a 16% |
| C18 | 0 | 0% | 0% a 16% |
| C20 | 0 | 0% | 0% a 16% |
| C21 | 0 | 0% | 0% a 16% |
| C22 | 0 | 0% | 0% a 16% |

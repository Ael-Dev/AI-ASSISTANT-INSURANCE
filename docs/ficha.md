# Entregable 1: Ficha del sistema

## Datos generales

| Campo | Valor |
|---|---|
| **Nombre del proyecto** | AI Assistant Insurance. Agentic RAG |
| **Curso** | Ciberseguridad de Inteligencia Artificial |
| **Programa** | Maestría en Ciencia de Datos |
| **Universidad** | Universidad Nacional de Ingeniería |
| **Fecha de inicio** | _(completar)_ |
| **Fecha de entrega** | _(completar)_ |
| **Repositorio** | https://github.com/Ael-Dev/AI-ASSISTANT-INSURANCE |

## Equipo

| Integrante | Rol principal | GitHub |
|---|---|---|
| _(Nombre 1)_ | RAG + Ingesta de datos | _(usuario)_ |
| _(Nombre 2)_ | Agentes + Orquestación | _(usuario)_ |
| _(Nombre 3)_ | Seguridad + Guardrails | _(usuario)_ |
| _(Nombre 4)_ | Evaluación + API | _(usuario)_ |

## Para qué sirve y a quién

Es un asistente de soporte para clientes de una aseguradora de autos ficticia, Apex Shield Insurance. Responde dudas sobre siniestros, muestra al cliente los datos de su propia póliza y prepara tickets para un asesor.

## Componentes

| Componente pedido | Cómo lo cumple |
|---|---|
| Modelo de lenguaje que consulta documentos | Agente de políticas con búsqueda sobre los manuales y fuentes verificadas |
| Agente que ejecuta acciones | Agente de tickets, siempre con aprobación de la persona |
| Memoria o varios agentes | Recuerda las últimas 3 conversaciones de cada cliente. Un orquestador delega en tres agentes |

## Qué datos usa y de dónde vienen

| Dato | Origen | Dónde queda |
|---|---|---|
| Ficha del cliente | `AutoInsurance.csv`, conjunto público de Kaggle | SQLite, solo lectura |
| Manuales de siniestros | 2 PDF sintéticos de la aseguradora ficticia | LanceDB |
| Usuarios, tickets y memoria | Los genera el propio asistente | SQLite del asistente |
| Registro de consultas | Los genera el propio asistente | Archivos JSON en `logs/` |

No hay datos de personas reales.

## Quién lo usa y con qué permisos

| Quién | Puede | No puede |
|---|---|---|
| Cliente con sesión iniciada | Preguntar, ver su ficha, aprobar o rechazar su ticket, ver sus tickets y borrar su memoria | Ver datos de otro cliente |
| Persona sin sesión | Nada. La API responde 401 | Consultar o crear tickets |
| Agente de políticas | Buscar en los manuales | Leer el CRM o crear tickets |
| Agente de soporte | Leer la ficha del cliente de la sesión | Elegir otro cliente o escribir |
| Agente de tickets | Proponer un ticket | Crearlo sin aprobación |

## Qué no hace

- No aprueba ni rechaza reclamos.
- No calcula pagos ni primas.
- No se conecta con sistemas reales de aseguradoras.
- No se despliega en internet. Corre en local.

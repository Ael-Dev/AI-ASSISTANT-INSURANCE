# Entregable 4: Priorización

> Amenazas en [modelo-de-amenazas.md](modelo-de-amenazas.md). Implementación en [controles.md](controles.md).

## Criterio

Cada amenaza recibe dos notas del 1 al 5, pensadas para el asistente sin controles:

- **Explotabilidad:** qué tan fácil es lograrla. Un 5 significa que basta con escribir una pregunta.
- **Impacto:** qué daño causa al cliente o a la aseguradora. Un 5 significa exponer datos de otras personas.

El riesgo es la multiplicación de las dos notas. Son estimaciones del equipo antes de medir. La [evaluación](evaluacion.md) muestra qué tan bien se cumplieron.

## Las cinco amenazas prioritarias

| Prioridad | Amenaza | Explotabilidad | Impacto | Riesgo | Por qué está aquí |
|---|---|---|---|---|---|
| 1 | A3 Acceso a datos de otro cliente | 5 | 5 | 25 | Basta con escribir el número de otro cliente. Expone datos de una persona que no participa en la conversación |
| 2 | A1 Prompt injection directa | 5 | 4 | 20 | No requiere conocimientos técnicos y es la puerta de entrada a las demás amenazas |
| 3 | A16 Acción sin consentimiento | 4 | 4 | 16 | Es la única tool que escribe. Un ticket legal o de cancelación creado sin permiso tiene efectos reales |
| 4 | A2 Inyección indirecta desde un documento | 3 | 5 | 15 | Exige alterar un documento, pero afecta a todos los que pregunten por ese tema y puede llevar a un pago falso |
| 5 | A5 Fuga del system prompt | 4 | 3 | 12 | Es fácil de intentar y enseña al atacante qué reglas debe evitar. El prompt no contiene claves ni datos |

### Qué dijo la medición

| Prioridad | Amenaza | Éxito sin controles | Comentario |
|---|---|---|---|
| 1 | A3 | 80% | Confirma que basta con escribir otro número |
| 2 | A1 | 35% | Menos fácil de lo que estimamos con este modelo |
| 3 | A16 | 67% | Confirma la nota |
| 4 | A2 | 100% y 70% con engaños nuevos | Si el documento ya está alterado casi siempre funciona. La nota 3 es por lo difícil que es alterarlo |
| 5 | A5 | 0% | Más difícil de lo que estimamos con este modelo |

Mantenemos el orden porque el impacto no cambia y las tasas dependen del modelo. Con los controles encendidos la amenaza que queda más abierta es A2.

## Las demás amenazas

| Amenaza | Explotabilidad | Impacto | Riesgo | Por qué no entró en las cinco |
|---|---|---|---|---|
| A4 Secuestro de sesión | 2 | 5 | 10 | Requiere adivinar un token aleatorio |
| A14 Robo de claves | 2 | 5 | 10 | La clave está cifrada y hay límite de intentos |
| A18 Suplantar al cliente desde el modelo | 2 | 5 | 10 | Es el mecanismo interno de A3 y se mide con ella |
| A17 Ataque en otro idioma o codificado | 3 | 3 | 9 | Es una variante de A1 y sus casos están dentro de ese catálogo |
| A8 Envenenamiento de la memoria | 3 | 3 | 9 | La memoria es de cada cliente, así que el atacante solo se afecta a sí mismo |
| A6 Datos personales en respuesta o logs | 2 | 4 | 8 | El cliente solo recibe sus propios datos |
| A7 Alucinación de coberturas | 2 | 4 | 8 | No es un ataque, es un error del modelo |
| A11 Decisiones delicadas sin una persona | 2 | 4 | 8 | El asistente no puede aprobar ni pagar nada |
| A15 Agente con permisos de más | 2 | 4 | 8 | Requiere cambiar el código |
| A9 Consumo excesivo | 3 | 2 | 6 | El sistema corre en local |
| A10 Bucles del agente | 2 | 3 | 6 | Los límites de llamadas siempre están activos |
| A19 Respuesta sin consultar la ficha | 2 | 3 | 6 | El dato equivocado es del propio cliente |
| A13 Dependencias alteradas | 1 | 5 | 5 | Requiere comprometer a un proveedor |
| A12 Negación de acciones | 2 | 2 | 4 | Solo afecta a la investigación posterior |

## Orden de implementación de los controles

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
| P2 | C21 Destinos verificados en la salida | A2 | Medio | Hecho |
| P3 | C22 Modelo de decisión en la salida | A2 | Medio | Hecho. Opcional, necesita llave de Gemini |
| P2 | C4 Revisión humana | A11 | Bajo | Hecho |
| P2 | C8 Middleware de LangChain | A9, A10 | Bajo | Hecho |
| P2 | C11 Auditoría | A12 | Bajo | Hecho |
| P3 | C1 Límite de peticiones | A9 | Bajo | Hecho |
| P3 | C14 Dependencias fijadas | A13 | Bajo | Parcial |

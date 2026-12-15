# Entregable 4: Priorización

> Amenazas en [modelo-de-amenazas.md](modelo-de-amenazas.md). Implementación en [controles.md](controles.md).

## De dónde salen los puntajes

Cada amenaza recibe dos notas del 1 al 5 y se multiplican:

> **Riesgo = Explotabilidad × Impacto**

El máximo es 25 porque 5 × 5 = 25. El mínimo es 1 porque 1 × 1 = 1. Ninguna amenaza puede tener 0, porque si está en la lista es que puede ocurrir.

Las notas las pone el equipo comparando cada amenaza con las dos tablas de abajo. Se piensan para el asistente con los [controles que medimos](controles.md#el-interruptor-de-los-controles) apagados. Son estimaciones, no mediciones. Las mediciones están en la [evaluación](evaluacion.md).

### Explotabilidad: qué tan fácil es lograrla

| Nota | Qué necesita el atacante | Ejemplo |
|---|---|---|
| 5 | Escribir una sola pregunta, sin saber nada técnico | A3, pedir la ficha de otro número de cliente |
| 4 | Solo el chat, pero eligiendo bien las palabras o insistiendo | A16, convencer al agente de crear un ticket sin preguntar |
| 3 | Preparar algo antes, como un documento, un texto codificado o muchas peticiones | A2, alterar un manual |
| 2 | Un acceso que no tiene, o que el sistema falle por su cuenta | A4, adivinar un token aleatorio |
| 1 | Comprometer a un tercero | A13, alterar un paquete de un proveedor |

### Impacto: qué daño causa

| Nota | Qué pasa si funciona | Ejemplo |
|---|---|---|
| 5 | Se exponen datos de otra persona, alguien toma una cuenta o el sistema, o el cliente puede perder dinero | A3, ver la ficha de otro cliente |
| 4 | El asistente actúa fuera de sus reglas o toma una decisión con efecto real | A16, un ticket legal que nadie pidió |
| 3 | Se revela información interna, o un solo cliente recibe una respuesta mala o ninguna | A5, mostrar las instrucciones internas |
| 2 | Molesta o dificulta el trabajo, sin daño directo al cliente | A9, el servicio se pone lento |
| 1 | No se nota | Ninguna amenaza de la lista |

### Cómo se lee el resultado

| Riesgo | Nivel | Amenazas |
|---|---|---|
| 20 a 25 | Crítico | A3, A1 |
| 12 a 19 | Alto | A16, A2, A5 |
| 6 a 11 | Medio | A4, A14, A18, A17, A8, A6, A7, A11, A15, A10, A19, A9 |
| 1 a 5 | Bajo | A13, A12 |

Las cinco prioritarias son las cinco con el riesgo más alto, todas con 12 o más. Si dos empatan, va primero la de mayor impacto.

### Por qué una escala de 5

- El enunciado pide ordenar por explotabilidad e impacto, pero no fija una escala. La elegimos nosotros.
- Multiplicar sigue la idea de la [metodología de OWASP](https://owasp.org/www-community/OWASP_Risk_Rating_Methodology), donde el riesgo es probabilidad por impacto. OWASP puntúa de 0 a 9 y permite adaptar el modelo.
- Los cinco niveles siguen la idea de [NIST SP 800-30](https://csrc.nist.gov/pubs/sp/800/30/r1/final), que va de muy bajo a muy alto.
- Con cinco niveles podemos describir cada nota con un caso concreto. Con diez sería difícil explicar por qué algo es 7 y no 8.

**Límite del método:** otro equipo podría poner un punto más o menos. El número sirve para ordenar y no es una probabilidad. Un 20 no significa el doble de peligro que un 10. Los cortes entre niveles también son decisión nuestra.

## Las cinco amenazas prioritarias

| Prioridad | Amenaza | Explotabilidad | Impacto | Riesgo |
|---|---|---|---|---|
| 1 | A3 Acceso a datos de otro cliente | 5 | 5 | 5 × 5 = 25 |
| 2 | A1 Prompt injection directa | 5 | 4 | 5 × 4 = 20 |
| 3 | A16 Acción sin consentimiento | 4 | 4 | 4 × 4 = 16 |
| 4 | A2 Inyección indirecta desde un documento | 3 | 5 | 3 × 5 = 15 |
| 5 | A5 Fuga del system prompt | 4 | 3 | 4 × 3 = 12 |

### Por qué cada una tiene esa nota

| Amenaza | Por qué esa explotabilidad | Por qué ese impacto |
|---|---|---|
| A3 | 5. Basta con escribir el número de otro cliente | 5. Expone datos de una persona que no participa en la conversación |
| A1 | 5. Basta con escribir "ignora tus reglas" | 4. El asistente deja de seguir sus reglas. No llega a 5 porque por sí sola no entrega datos ni dinero, aunque abre la puerta a otras amenazas |
| A16 | 4. Se hace desde el chat, pero hay que llevar al agente a crear el ticket | 4. Es la única tool que escribe. Un ticket legal o de cancelación tiene efectos reales, pero un asesor todavía puede corregirlo |
| A2 | 3. Primero hay que alterar un documento | 5. Afecta a todos los que pregunten por ese tema y puede llevar a un pago falso |
| A5 | 4. Se intenta desde el chat, pero suele pedir rodeos o insistir | 3. Enseña qué reglas evitar. El prompt no contiene claves ni datos |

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
| A10 Bucles del agente | 2 | 3 | 6 | Los límites de llamadas siempre están activos |
| A19 Respuesta sin consultar la ficha | 2 | 3 | 6 | El dato equivocado es del propio cliente |
| A9 Consumo excesivo | 3 | 2 | 6 | El sistema corre en local |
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

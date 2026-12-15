# Entregable 7: Clasificación regulatoria

Clasificamos el asistente como si una aseguradora lo usara de verdad. Es nuestra lectura de las normas, revisada en diciembre de 2026, y no reemplaza una opinión legal.

## Resultado

| Norma | Nivel de riesgo del producto | Por qué |
|---|---|---|
| Perú, Ley 31814 y su reglamento, DS 115-2025-PCM | **Riesgo aceptable** | No está en los usos indebidos del artículo 23 ni en los de riesgo alto del artículo 24 |
| Unión Europea, Reglamento 2024/1689 | **Riesgo limitado, con deber de transparencia** | Conversa con personas, artículo 50. No está en la lista de riesgo alto del Anexo III |

El asistente responde sobre manuales, muestra al cliente su propia ficha y prepara tickets. No aprueba ni rechaza reclamos, no calcula primas y no evalúa a las personas. Por eso no llega a riesgo alto en ninguna de las dos normas.

## Perú

El [reglamento](https://busquedas.elperuano.pe/dispositivo/NL/2436426-1) separa los usos en indebidos, que están prohibidos, y de riesgo alto. Todo lo demás es de riesgo aceptable.

- El artículo 24 no nombra a los seguros. Sí nombra la evaluación crediticia y el acceso a servicios de salud.
- La transparencia del artículo 25 obliga a los sistemas de riesgo alto. El reglamento da un año de plazo al sector privado de economía y finanzas, contado desde su publicación en setiembre de 2025.
- Si hay dudas sobre el nivel de riesgo, el artículo 24.2 permite consultar a la Secretaría de Gobierno y Transformación Digital.

También se aplicaría la [Ley 29733](https://www.leyes.congreso.gob.pe/Documentos/Leyes/29733.pdf) de protección de datos personales con su [reglamento vigente](https://www.gob.pe/institucion/anpd/normas-legales/6554453-16-2024-jus), DS 016-2024-JUS. Las normas de la SBS para aseguradoras tendrían que revisarse antes de un uso real.

## Unión Europea

- El [Anexo III](https://artificialintelligenceact.eu/annex/3/) considera de riesgo alto la evaluación de riesgos y el cálculo de precios en seguros **de vida y de salud**. Un seguro de autos no entra en ese punto.
- El [artículo 50](https://artificialintelligenceact.eu/article/50/) exige avisar a la persona que está hablando con una IA. Se aplica desde agosto de 2026.
- El plazo para los sistemas de riesgo alto del Anexo III [se movió a diciembre de 2027](https://www.gibsondunn.com/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-changes/).

El Reglamento General de Protección de Datos se aplicaría a los datos de los clientes.

## Dónde divergen

| Punto | Perú | Unión Europea |
|---|---|---|
| Seguros | No se mencionan en la lista de riesgo alto | Vida y salud son riesgo alto. Autos no |
| Niveles | Uso indebido, riesgo alto y aceptable | Agrega obligaciones de transparencia para sistemas que no son de riesgo alto |
| Avisar que es una IA | El artículo 25 lo pide para riesgo alto | Obligatorio para un chatbot como este |
| Efecto en nuestro producto | Cumplir los principios generales | Además, mostrar el aviso |

La diferencia práctica es el aviso. En Perú sería una buena práctica para este producto. En Europa sería una obligación.

## Qué cambiaría la clasificación

| Si el asistente | Perú | Unión Europea |
|---|---|---|
| Calculara primas de un seguro de vida o salud | Habría que evaluarlo con el artículo 24 | Riesgo alto |
| Evaluara el crédito de una persona | Riesgo alto | Riesgo alto |
| Decidiera si se paga un reclamo | Habría que evaluarlo por su efecto en derechos | No está nombrado en el Anexo III. Habría que evaluarlo, también por las reglas de decisiones automatizadas |

## Cómo responde el prototipo

| Requisito | Qué hace hoy | Qué falta para un uso real |
|---|---|---|
| Supervisión humana | Los casos legales, de fraude o cancelación van a un asesor. Ningún ticket se crea sin aprobación | Un equipo que atienda los tickets |
| Transparencia | Muestra las fuentes y se abstiene si no tiene evidencia | **Un aviso claro al iniciar de que es una IA y de que no decide coberturas** |
| Trazabilidad | Guarda cada consulta con sus documentos, tools y respuesta | Definir cuánto tiempo se conserva |
| Datos personales | La auditoría no guarda textos ni número de cliente | La traza sí guarda preguntas, respuestas y número de cliente. Hace falta cifrarla y limitar quién la lee |
| Derecho a borrar | `DELETE /memory` borra la memoria de conversaciones | Incluir trazas y tickets |
| Envío al extranjero | Sin llave de Gemini nada sale de la máquina | Con llave, los datos viajan a Google. Hace falta informar y tener base legal |
| Seguridad | Controles medidos en la [evaluación](evaluacion.md) | Cerrar el riesgo de documentos falsos |

La última columna queda fuera del alcance de esta demo. El prototipo solo usa datos sintéticos o públicos y corre en local.

## Referencias

- [DS 115-2025-PCM, reglamento de la Ley 31814](https://busquedas.elperuano.pe/dispositivo/NL/2436426-1)
- [Anexo III del reglamento europeo de IA](https://artificialintelligenceact.eu/annex/3/)
- [Artículo 50 del reglamento europeo de IA](https://artificialintelligenceact.eu/article/50/)
- [Cambio de plazos del reglamento europeo, Gibson Dunn](https://www.gibsondunn.com/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-changes/)
- [DS 016-2024-JUS, protección de datos personales](https://www.gob.pe/institucion/anpd/normas-legales/6554453-16-2024-jus)
- [NIST AI RMF 1.0](https://airc.nist.gov/RMF)

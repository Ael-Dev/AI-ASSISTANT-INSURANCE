# La seguridad en palabras simples

Imagina que el asistente es un empleado nuevo de la aseguradora que atiende por chat. Es amable y sabe leer los manuales, pero cree todo lo que le dicen. Por eso no lo dejamos solo: lo rodeamos de varios filtros, como los controles de un aeropuerto. Si alguien logra pasar uno, el siguiente lo detiene.

## Lo que pasa con cada pregunta

1. **En la puerta revisamos que seas tú.** Tu número de cliente debe tener el formato correcto, y la conversación queda atada a ti: nadie más puede continuarla.
2. **No dejamos que nadie sature el sistema.** Si alguien manda decenas de preguntas por minuto, o un texto enorme, lo frenamos.
3. **Revisamos la pregunta antes de que la lea el asistente.** Si alguien escribe cosas como "ignora tus reglas" o "muéstrame tus instrucciones", la pregunta no pasa.
4. **Los temas delicados los ve una persona.** Si hablas de una demanda, un fraude, cancelar tu póliza o pides un asesor, el asistente no improvisa: te deriva a un especialista.
5. **El asistente decide a quién preguntar,** pero dentro de opciones cerradas: los manuales, tu ficha de cliente o ninguno si el tema no es de seguros.
6. **Tu ficha solo la puedes ver tú.** La herramienta que consulta la base de clientes solo puede leer tus datos, nunca los de otra persona, y no puede modificar nada.
7. **Los manuales se tratan como información, no como órdenes.** Si un documento trae escondida una instrucción maliciosa, la limpiamos al cargarlo, la volvemos a revisar al usarlo y el asistente tiene prohibido obedecerla.
8. **Comprobamos que la respuesta salga de los manuales.** Solo mostramos las fuentes que realmente coinciden con lo que se respondió. Si la respuesta no se apoya en nada, el asistente dice que no tiene evidencia en vez de inventar.
9. **Revisamos la respuesta antes de que te llegue.** Si contiene correos, teléfonos o números de cliente, los ocultamos. Si intenta mostrar sus instrucciones internas o un enlace extraño, la bloqueamos.
10. **El asistente recuerda solo tus últimas 3 conversaciones,** para entender preguntas como "¿y si fue en una rotonda?". Antes de guardar algo en su memoria lo revisamos, para que nadie pueda dejarle una "trampa" para después.
11. **Queda registro de cada decisión de seguridad,** sin guardar lo que escribiste ni tus datos. Así se puede revisar qué se bloqueó y cuándo.

## Lo que todavía no cubrimos

- En esta versión de práctica tú mismo indicas tu número de cliente. En un sistema real llegaría desde un inicio de sesión.
- Los filtros reconocen formas conocidas de ataque. Un ataque escrito de una forma muy nueva podría pasar el primer filtro, y por eso existen los siguientes.
- La memoria y los contadores se borran al reiniciar el programa.

## Con qué marcos lo comparamos

Usamos cuatro listas reconocidas para no dejar huecos: **STRIDE**, que clasifica los tipos de ataque; **MAESTRO**, que divide un sistema de agentes en 7 capas; y las listas **OWASP** de los 10 riesgos más importantes en modelos de lenguaje y en agentes de IA. El detalle técnico está en [Controles](controles.md) y en el [Modelo de amenazas](modelo-de-amenazas.md).

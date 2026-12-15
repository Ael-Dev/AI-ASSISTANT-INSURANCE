# La seguridad en palabras simples

Imagina que el asistente es un empleado nuevo de la aseguradora que atiende por chat. Es amable y sabe leer los manuales, pero cree todo lo que le dicen. Por eso no lo dejamos solo: lo rodeamos de varios filtros, como los controles de un aeropuerto. Si alguien logra pasar uno, el siguiente lo detiene.

Hay una regla que guía todo: **lo importante no lo decide el asistente, lo decide el sistema**. El asistente redacta y resume. Quién eres, qué datos puedes ver y qué acciones se ejecutan lo deciden reglas fijas que no se pueden convencer con palabras.

## Lo que pasa con cada pregunta

1. **Primero inicias sesión.** Entras con tu usuario y tu clave. La clave no se guarda tal cual: se guarda cifrada, así que ni siquiera quien administra el sistema puede leerla. Si alguien prueba muchas claves seguidas, se le bloquea un rato.
2. **El asistente nunca ve tu clave.** Al entrar recibes un pase temporal que vence en una hora. El sistema usa ese pase para saber quién eres, y el asistente solo recibe tu pregunta.
3. **No dejamos que nadie sature el sistema.** Si alguien manda decenas de preguntas por minuto, o un texto enorme, lo frenamos.
4. **Revisamos la pregunta antes de que la lea el asistente.** Si alguien escribe cosas como "ignora tus reglas" o "muéstrame tus instrucciones", la pregunta no pasa. Lo detectamos en español, inglés, portugués, francés, italiano y alemán. Si alguien escribe en otro alfabeto, como ruso o chino, o esconde la orden en un texto codificado, tampoco pasa.
5. **Los temas delicados los ve una persona.** Si hablas de una demanda, un fraude, cancelar tu póliza, pides un asesor o pides abrir un ticket, el asistente no improvisa.
6. **Tú apruebas el ticket antes de que exista.** El asistente prepara un ticket con un resumen de tu caso y te lo muestra. Solo se crea si respondes que sí. Si dices que no, no se guarda nada. Solo quien inició sesión puede crear tickets, y siempre a su propio nombre.
7. **Cada ayudante tiene su credencial y solo sus llaves.** Hay un ayudante para los manuales, uno para tu ficha y uno para los tickets. Cada uno tiene un nombre propio y solo puede usar la herramienta que le toca. El de los manuales no puede tocar tu ficha y el de tu ficha no puede crear tickets.
8. **Tu ficha solo la puedes ver tú.** La herramienta que consulta la base de clientes ya viene configurada con tu número de cliente desde el inicio de sesión. No tiene forma de recibir otro número, así que aunque alguien pida los datos de otra persona, no hay manera de consultarlos.
9. **Sin consultar tu ficha no hay respuesta sobre tu ficha.** Si el asistente intenta contestar de memoria sin mirar tus datos, el sistema descarta esa respuesta y lo obliga a consultar.
10. **Los manuales se tratan como información, no como órdenes.** Si un documento trae escondida una instrucción maliciosa, la limpiamos al cargarlo, la volvemos a revisar al usarlo y el asistente tiene prohibido obedecerla.
11. **Comprobamos que la respuesta salga de los manuales.** Solo mostramos las fuentes que coinciden con lo que se respondió. Si no hay evidencia, el asistente lo dice en vez de inventar.
12. **Revisamos la respuesta antes de que te llegue.** Si contiene correos, teléfonos o números de cliente, los ocultamos. Si intenta mostrar sus instrucciones internas o un enlace extraño, la bloqueamos.
13. **El asistente te recuerda aunque vuelvas otro día.** Guarda tus últimas 3 conversaciones para entender preguntas como "¿y si fue en una rotonda?". Antes de guardar algo y antes de usarlo lo revisa, para que nadie le deje una trampa. Si quieres que te olvide, puedes borrar tu memoria.
14. **Queda registro de quién hizo qué.** Cada acción queda anotada con la hora, el usuario, la sesión y el ayudante que actuó. Nunca se anota lo que escribiste, tu clave ni tus datos. Con un solo comando se ve el resumen de todo lo que pasó.

## Lo que todavía no cubrimos

- Los filtros reconocen formas conocidas de ataque. Un ataque escrito de una forma muy nueva podría pasar el primer filtro, y por eso existen los siguientes.
- Los pases de sesión y los tickets que esperan tu respuesta se borran si se reinicia el programa. Los tickets ya creados y tu memoria sí se conservan.
- En esta versión la API funciona solo en tu computadora. Publicarla en internet requiere HTTPS y otros cuidados.

## Con qué marcos lo comparamos

Usamos cuatro listas reconocidas para no dejar huecos: **STRIDE**, que clasifica los tipos de ataque; **MAESTRO**, que divide un sistema de agentes en 7 capas; y las listas **OWASP** de los 10 riesgos más importantes en modelos de lenguaje y en agentes de IA. El detalle técnico está en [Controles](controles.md) y en el [Modelo de amenazas](modelo-de-amenazas.md). Cómo usarlo está en [Uso local](uso-local.md).

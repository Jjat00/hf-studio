# Más de 45 s: un episodio o una serie

Un clip llega a 45 s y admite muchas tomas: no partas una escena que cabe en uno. Usa varios cuando la historia
cambia de lugar o de tiempo, o cuando no cabe. Si el chat no tiene proyecto, pide al usuario abrir uno: ahí se guardan
el plan, los elementos y las tomas.

## 1. La historia en una página

Escribe primero la última escena y la decisión que la gana (paso 4 de la skill). Luego, escena por escena: qué quiere
alguien, qué lo impide y qué cambia. Entre dos escenas tiene que caber un "por eso" o un "pero"; si solo cabe un "y
luego", falta una causa. Guárdalo con `save_document` y enséñale un resumen al usuario antes de seguir.

## 2. Reparto, lugares y objetos

Haz la lista más corta de lo que se repite en varios clips. Reutiliza lo que ya exista (`list_elements`). De lo que
falte, propón una imagen por cosa, todas con el mismo bloque STYLE:
- **Personaje:** /character-sheet, pidiendo el estilo de dibujo elegido.
- **Lugar:** plano abierto y **vacío**, con la entrada, la salida y el punto de referencia bien visibles.
- **Objeto:** uno solo, entero, sobre fondo liso, sin manos.

Un cambio que dura (ropa rota, pelo cortado, objeto quebrado) es otra imagen hecha a partir de la aprobada: di qué
cambia y qué se queda igual. Cuando el usuario las apruebe, ofrécele guardarlas con `create_element_from_generation`.

## 3. La tabla de continuidad

Una fila por clip, en orden. Guárdala en el documento del plan y llévala a `upsert_shots`:

| Clip | Segundos | Qué pasa | Empieza con | Termina con | Necesita |
| --- | --- | --- | --- | --- | --- |
| 1 | 30 | Se rompe el bastón | IRIA a la izquierda, bastón entero | bastón roto, mano derecha herida | nada |
| 2 | 25 | El taller, años antes | taller de día | bastón recién hecho | nada |
| 3 | 40 | Decide luchar sin él | bastón roto, mano derecha herida | bastón en el suelo | último fotograma del 1 |

"Empieza con" de un clip es igual a "Termina con" del anterior en la misma línea de tiempo: lado de la pantalla, hacia
dónde va, qué lleva en cada mano, heridas, ropa, luz y clima.

## 4. Qué se genera a la vez

- **Independientes (lo normal):** si el clip empieza con un corte a otro ángulo, otra distancia u otro lugar, basta con
  copiar los mismos bloques CHARACTERS, LOCATION MAP y STYLE y describir el estado de entrada. Se proponen juntos.
- **Encadenados:** solo si la acción sigue sin corte. Espera al clip anterior, saca su último fotograma con `chain_shot`
  y úsalo como `image_url` en `kling-video/v4.5-preview/image-to-video`. El formato sale de esa imagen.

En la unión, cambia de ángulo o de tamaño de plano y muestra la acción **una sola vez**. Evita que todos los clips
empiecen con un plano general y acaben en una pausa.

## 5. Costo y borradores

1. Cotiza el plan entero con `estimate_shot_list`, más las imágenes que falten, y di el total antes de proponer nada.
2. Propón todos los clips en borrador (`resolution: "480p"`).
3. Mira cada uno con `review_generation` y anota lo que **se ve**, no lo que pedía el prompt. Si el bastón acabó en la
   otra mano, corrige el estado de entrada de los clips siguientes antes de generarlos.
4. Pasa a 1080p con `kling-video/v4.5-preview/finalize-draft` solo los aprobados, dentro de los 7 días.

Si un clip falla, repite ese y no los vecinos. Antes de repetir, mira si se arregla recortando o usando otra toma.

## 6. Repaso del montaje

Mira los clips en orden y sin leer el plan:
- ¿Se entiende la causa de cada cambio solo con las imágenes?
- ¿Alguna acción se repite o falta en una unión? ¿Alguien salta de lado?
- ¿Cambia de golpe la luz, el sonido de fondo o el color de la ropa?
- ¿La última reacción dura lo suficiente?

## Serie de varios episodios

Todos en el mismo proyecto, con los mismos elementos y los mismos bloques. Escribe para cada episodio qué sabe y qué le
falta a cada personaje al empezar y al terminar, para que el siguiente arranque de ahí.

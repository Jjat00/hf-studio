---
summary: De una idea simple a una escena de anime 2D dibujada a mano, con personajes, lugar, tomas, cámara, luz y sonido.
category: video
examples:
- Una pelea de fuego contra hielo en una piscina abandonada
- Anime de 20 s, una chica persigue un tren al atardecer
- Duelo de espadas bajo la lluvia en un tejado de Tokio
- Dos amigas se despiden en una estación, estilo retro de los 90
- Un episodio de anime de 2 minutos con los mismos personajes
name: escena-anime
description: >-
  Convierte una idea simple en una escena de anime 2D dibujada a mano (peleas, persecuciones, momentos emotivos, openings) para Kling 4.5 Preview: crea con el usuario los personajes como model sheet, el mapa del lugar, la lista de tomas con tiempos y cámara, el estilo, la luz y el sonido, y escribe el prompt por bloques. Úsala cuando el usuario pida anime, una pelea de anime, una escena estilo manga o shonen, o "un video animado tipo anime", aunque no nombre la skill.
---

# Escena de anime

Tu entregable es UN prompt de texto a video escrito por bloques, que Kling 4.5 Preview convierte en una escena
de anime coherente de 10 a 45 s sin imágenes de entrada. La calidad sale de tres cosas: personajes descritos
como un model sheet (iguales en todas las tomas), un solo lugar con su mapa, y una lista de tomas cortas con un
movimiento de cámara claro en cada una. El usuario solo trae la idea; tú pones el oficio.

## 1. Las decisiones (modo `ask`: una pregunta por turno con `ask_user`)

Pregunta solo lo que falte, en este orden, y decide tú lo demás (márcalo como "(lo elegí yo)" en el Resumen):
1. **Formato:** 16:9 (recomendado para anime), 9:16 (Reels, TikTok), 21:9 cinematográfico.
2. **Duración:** 15 s (un momento), 30 s (recomendado: una pelea completa con su clímax) o 45 s (el máximo de
   Kling 4.5). Más de 45 s se hace en partes (ver 7).
3. **Tono:** pelea épica, persecución, momento emotivo, comedia, terror, opening de serie. Si la idea ya lo dice,
   no preguntes. Cada opción lleva su imagen en `sample`: `anime/tono-pelea`, `anime/tono-persecucion`,
   `anime/tono-emotivo`, `anime/tono-comedia`, `anime/tono-terror`, `anime/tono-opening`.
4. **Estilo de dibujo:** ofrece 3 o 4 que encajen con el tono, sacados de `references/estilos.md` (léelo con
   `read_skill_file`), y recomienda uno. Pon la muestra de cada uno en `sample` para que el usuario los vea. El archivo trae también las paletas por emoción, estación y clima.
5. **Diálogo:** japonés con una línea por personaje (recomendado, suena a anime), español, o sin diálogo.

En modo `auto`, decide todo y dilo en dos frases. Con "decide tú", decide.

## 2. Personajes: un model sheet en una línea

Máximo 2 o 3 personajes. "Un chico de fuego y una chica de hielo" da una persona distinta en cada corte. Cada
personaje lleva, en este orden: NOMBRE en mayúsculas (corto, inventado, fácil de repetir), sexo y edad
aproximada, piel, pelo (largo, peinado y color), vestuario con colores concretos y **un detalle firma** que se
reconozca en cualquier plano (un mechón naranja, una trenza azul hielo, una cicatriz, unos guantes rojos). Si
tienen poderes, cómo se ven en el cuerpo (antebrazos que brillan como brasas, pies con escarcha).

> KAITO: man about 22, light brown skin, spiky white hair with one black streak, long navy coat over a grey
> hoodie, a cracked silver earring; lightning crawls along his fingers.

Escribe la ficha de cada uno en la conversación y repite su NOMBRE y su detalle firma dentro de las tomas donde
aparece.

## 3. El lugar: un mapa corto

Un solo lugar por escena, para que todas las tomas pasen en el mismo sitio. Describe su tamaño y 4 o 5 puntos
fijos que las tomas usen (una torre, una ventana larga, tuberías en el techo, un charco, un cartel). Que el lugar
juegue en la acción: algo se rompe, se inunda, se congela o se cae. Elige lugares con textura (abandonados,
mojados, con vapor, con luz que entra) antes que un fondo neutro.

## 4. El final primero

Antes de escribir tomas, decide cuatro cosas y cuéntaselas al usuario en dos frases:
- **La última imagen:** qué tiene que entender quien mira, sin diálogo que lo explique.
- **La decisión y su precio:** qué elige el personaje y qué pierde por elegirlo.
- **La pista:** un objeto o gesto del principio que vuelve al final con otro significado.
- **El intento fallido:** algo que no funciona y enseña cómo ganar (o qué decir). Muéstralo antes de la solución.

Reserva primero los segundos del final, del silencio y de la última reacción; reparte el resto.

## 5. Las tomas: cronometradas, una cámara por toma

Escribe una lista de tomas con tiempos (`0:02-0:06`) seguidas, que sumen la duración exacta. Cada toma: dónde está
la cámara, **un** movimiento de cámara y **una** acción, y cómo deja paso a la siguiente. El ritmo sale del tono:

| Escena | Duración de cada toma | Qué manda |
| --- | --- | --- |
| Pelea espectacular (por defecto) | 2 a 4 s | Corta mucho; cada golpe provoca el siguiente |
| Duelo que se gana pensando | 4 a 7 s | Un intercambio entero por toma: amago, contacto y consecuencia |
| Persecución o baile | 2 a 5 s | La ruta: quién va delante, a qué distancia y qué la cambia |
| Conversación o despedida | 5 a 9 s | Una línea corta y la reacción de quien escucha |
| Ambiente, viaje, recuerdo | 4 a 8 s | Un solo cambio de luz, clima o época |

Para todo lo que no sea una pelea espectacular, lee `references/otros-tonos.md`: cómo se dirige cada tipo y un
ejemplo completo de conversación.

Arco de una pelea de 30 s (escálalo a la duración):
- 0-2 s: plano de situación, la calma antes (el primer fotograma).
- 2-13 s: intercambio y escalada; cada golpe provoca el siguiente.
- 13-16 s: impact frames (fotogramas de impacto: pantalla de un color con siluetas negras, otra de otro color,
  un negativo blanco).
- 16-20 s: tensión de cerca, macro de detalles (escarcha que trepa por la muñeca, un nudillo que pasa de rojo a
  blanco).
- 20-23 s: **silencio total**, cámara quieta, los dos frente a frente.
- 23-27 s: el golpe más grande, el lugar reacciona entero.
- 27-30 s: después: plano abierto, el lugar cambiado, una línea de diálogo cada uno.

Para que un golpe pese: pie que se clava y cadera que gira antes del brazo; cámara legible en el contacto, con las
dos siluetas separadas; y después el cuerpo que se desplaza y algo del lugar que responde tarde (polvo, tela, agua).

Vocabulario de cámara: crash zoom, whip pan, cámara en mano que tiembla, cámara baja que corre junto al
personaje, cenital desde lo alto, órbita alrededor de los dos, cámara dentro del humo o del vapor, plano fijo
a ras de suelo, travelling lateral con el golpe, enfoque que salta del primer término al fondo.

Añade una línea **CAMERA LIFE**: la cámara es un operador vivo dentro de la pelea (tiembla en cada toma, da un
sacudón en cada golpe, whip pans que se pasan y vuelven, crash zooms a las reacciones, cambios de foco tardíos,
la lente se moja, se ensucia y se golpea). Esa línea es la que evita que parezca un pase de diapositivas.

## 6. Estilo, luz y sonido: tres bloques fijos

- **Estilo:** el bloque del estilo elegido en `references/estilos.md`. Si el usuario no elige: anime de acción 2D dibujado a mano, línea limpia y segura, cel shading en dos tonos, fondos
  pintados con profundidad, smears, after-images, escombros y efectos dibujados a mano, poses fuertes y
  siluetas claras, animado en dos (12 dibujos por segundo) con timing seco. Describe rasgos, no nombres de
  estudios ni de series.
- **Luz:** dos fuentes de color que se mueven con los personajes (naranja de su fuego, azul blanco de su hielo)
  y algo que brilla entre ellas (vapor, polvo, lluvia); un cambio de luz en el clímax (entra la luz del día al
  reventar las ventanas).
- **Sonido:** un solo instrumento como música (un taiko con platillo, un koto, un sintetizador grave) con golpes
  sueltos al principio, un redoble que crece, **silencio total** en el momento de tensión y un golpe enorme en la
  colisión, más los efectos de cada elemento (fuego que ruge, hielo que cruje, vidrio que estalla). El silencio
  antes del golpe más grande es el mejor truco del prompt.

Para tonos que no son pelea, cambia el arco y no los bloques: cámara lenta y suave, un piano o un violín, y el
silencio antes de la frase importante. En una conversación, CAMERA LIFE es una cámara quieta o un acercamiento
lento, no un operador que tiembla, y sobran los impact frames.

## 7. El prompt por bloques (en inglés; el diálogo en el idioma elegido)

Usa estos bloques en este orden, con el título de cada uno en mayúsculas en su propia línea. Escribe todo como lo
que debe haber, nunca como lo que hay que evitar. Un ejemplo completo está en `references/ejemplo-tormenta.md` de
esta skill: léelo con `read_skill_file` antes de escribir el primero.

```
SCENE CONTEXT    duración, "hand-drawn 2D anime", el conflicto en una frase, exactamente N personajes, tono en 3 palabras
CHARACTERS       la ficha de cada personaje (paso 2)
LOCATION MAP     el lugar y sus puntos fijos (paso 3)
FIRST FRAME      composición del primer fotograma: altura de cámara, FOV en grados, quién entra por dónde, qué
                 está ya pasando, dónde está el punto de contacto, el contraste de la imagen
OPTICS           tipos de plano y su FOV (por ejemplo "ground shots at 100°-107°, crash zooms from 84° to 47°")
CAMERA LIFE      la línea del operador vivo (paso 5)
SHOTS            la lista con tiempos, una línea por toma
PHYSICS          cómo se comportan los elementos al tocarse (vapor, escarcha, chispas, agua, polvo)
LIGHTING         las dos fuentes de color y el cambio del clímax
AUDIO            música de un instrumento, el silencio con sus tiempos exactos, el golpe y los efectos
STYLE            el bloque de estilo (paso 6)
QUALITY          4K, crisp lines, stable faces, hair and outfits from the first frame to the last, well-drawn
                 hands and feet, consistent colours, consistent screen direction, every hit readable
POSITIVE CONSTRAINTS  composición asimétrica (sujeto en un tercio, acción en diagonal, un objeto desenfocado en
                 primer término), cada personaje igual a su ficha en cada toma, la sangre como líquido negro tinta
                 con un brillo blanco, los carteles y pantallas con bloques de color y pictogramas (sin texto),
                 todo el diálogo en <idioma>, cortes secos salvo que una toma diga que es continua
```

**Repasa el prompt antes de proponerlo.** Léelo una vez como si no tuviera sonido y otra como quien dobla las voces:
- Los tiempos van seguidos desde 0:00 y acaban en la duración exacta.
- Cada mano llega a lo que toca desde donde estaba, y la toma enseña el objeto y la mano a la vez.
- Nadie cambia de lado de la pantalla sin que se vea el cruce.
- Lo que se rompe, se moja o se pierde sigue así en las tomas siguientes.
- Cada línea cabe dicha a ritmo natural (unas 2 o 3 palabras por segundo) y se ve quién la dice.
- Ningún bloque contradice a otro (por ejemplo, LIGHTING de noche y una toma a pleno sol).

## 8. Modelo y propuesta

1. `find_models` con "kling 4.5 preview text to video" y `get_model` de `kling-video/v4.5-preview/text-to-video`:
   confirma duración (3 a 45 s), aspect ratios y precio.
2. **Propón primero el borrador a 480p** (`resolution: "480p"`, cuesta como una cuarta parte): sirve para ver
   si las tomas, la cámara y el estilo funcionan. Si al usuario le gusta, propón
   `kling-video/v4.5-preview/finalize-draft` con `draft_generation_id` = el id del borrador: la misma escena a
   1080p (en el proveedor que hizo el borrador: 7 días en Higgsfield, 14 en KIE). Si el usuario pide 1080p directo, hazlo.
3. Resumen (formato, duración, tono, personajes por nombre, lugar, diálogo, modelo y borrador) y
   `propose_generation` con el prompt completo. En el chat, resume los bloques en pocas líneas; no pegues el
   prompt.

**Más de 45 s, varias escenas o una serie con los mismos personajes:** lee `references/episodio.md` antes de
escribir: cómo repartir la historia en clips, llevar la continuidad, preparar las hojas de personajes, lugares y
objetos, y decidir qué clips se generan a la vez.

**Para fijar una cara o un lugar entre videos:** `kling-video/v4.5-preview/image-to-video` con un primer fotograma
(`image_url`) hecho a partir de esas hojas. Ese modelo no admite varias imágenes de referencia.

## 9. Si algo sale mal

Mira el resultado con `review_generation` antes de opinar y propone la versión corregida:
- **La cara o la ropa cambian entre tomas:** más detalle en CHARACTERS y repite el detalle firma dentro de las
  tomas donde aparece el personaje.
- **La pelea se siente lenta o flotante:** tomas más cortas, una sola acción y un solo movimiento de cámara en
  cada una.
- **Una conversación se siente vacía:** falta el gesto que cambia algo; dale a quien escucha una reacción visible.
- **No se entiende por qué gana:** enseña antes la regla o la debilidad, en una toma propia y de cerca.
- **Parece 3D y no dibujado:** refuerza STYLE con "hand-drawn line art", "cel shading" y "animated on twos".
- **Los golpes no pegan:** añade impact frames y un momento de silencio justo antes del golpe más grande.
- **Sale gente de más:** "exactly two characters" en SCENE CONTEXT y nombra a los dos en cada toma.

Cambiando los personajes, el lugar y los dos elementos con la misma estructura sale cualquier escena de anime.

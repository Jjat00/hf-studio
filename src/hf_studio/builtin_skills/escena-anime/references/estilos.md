# Estilos de dibujo y paletas

Elige **un** estilo y **como mucho una** paleta por escena. El texto en inglés va tal cual al bloque STYLE del prompt; la
paleta, a LIGHTING. Son rasgos de dibujo, no nombres de estudios ni de series: no los añadas.

En varios clips de la misma historia, repite el bloque STYLE palabra por palabra. Cambia la luz con la historia, no
la línea ni los colores de la ropa.

## Estilos

Al preguntar por el estilo, pon en el campo `sample` de cada opción de `ask_user` el id de su muestra, tal cual: el
usuario ve la misma escena dibujada en cada estilo y elige mirando. Describe además en `detail`, en pocas palabras, cómo
se ve (línea, sombra y color), por si la imagen no carga.

| Estilo | Muestra (`sample`) | Va bien para | Bloque STYLE |
| --- | --- | --- | --- |
| Acción moderna | `anime/accion-moderna` | Peleas, persecuciones | Hand-drawn 2D anime action, bold outer contours, two-tone cel shading with wedge-shaped shadows, painted backgrounds, smears and after-images on fast limbs, animated on twos |
| TV actual | `anime/tv-actual` | Escolar, comedia, aventura | Clean modern TV anime, thin even line art, crisp two-tone shading, separated hair locks with sharp highlights, soft painted interiors |
| Retro de los 90 | `anime/retro-90` | Drama, policial, nostalgia | 1990s cel animation, tapered ink lines, one hard shadow per form, muted teal and warm skin tones, light film grain, gouache backgrounds |
| Ciencia ficción de los 80 | `anime/ciencia-ficcion-80` | Naves, ciudades, robots | 1980s sci-fi anime cel, broad silhouettes, precise panel seams, small airbrushed metal glints, amber instrument light against cool blue shadow |
| Seinen realista | `anime/seinen-realista` | Suspense, crimen, drama adulto | Realistic seinen anime, natural proportions, individual noses and jawlines, true cloth folds, subdued colours, practical light sources |
| Romance delicado | `anime/romance-delicado` | Amor, confesiones | Delicate romantic anime, fine lashes, layered translucent irises, soft blush, pale light, small floating points of colour |
| Película pintada | `anime/pelicula-pintada` | Naturaleza, viajes, infancia | Hand-painted anime feature look, simple expressive faces, warm grey line, broad flat colour on figures, richly painted foliage and skies |
| Tinta oscura | `anime/tinta-oscura` | Duelos duros, terror | Dark inked anime, heavy black shadow shapes, rough dry-brush edges, few desaturated colours, one saturated accent |
| Lápiz independiente | `anime/lapiz-independiente` | Íntimo, onírico | Independent animation, loose pencil outlines, transparent washes with paper grain showing, empty space left around the figures |
| Mecha | `anime/mecha` | Robots gigantes | Mecha anime, separate armour plates with visible joint gaps, hard reflections between plates, people and buildings in frame for scale |
| Chibi | `anime/chibi` | Humor, mascotas | Chibi anime, oversized heads, compact bodies, one clear costume detail per character, simple flat colour backgrounds |
| Opening a dos tintas | `anime/dos-tintas` | Títulos, teasers | Graphic two-colour anime opening, flat silhouettes, strong negative space, hard graphic cuts, one colour swap at the climax |
| Papel recortado | `anime/papel-recortado` | Cuentos, leyendas | Layered cut-paper animation, visible paper edges and small cast shadows between layers, limited palette, stepped movement |
| Píxel | `anime/pixel` | Videojuego | Pixel art animation, strict pixel grid, limited palette, readable sprites, parallax background layers |

## Movimiento

Se escribe dentro de STYLE y es independiente de lo rápido que cortes:
- `animated on twos, 12 drawings per second`: anime tradicional, el valor por defecto.
- `animated on threes, 8 drawings per second`: más seco y limitado; comedia, papel recortado, píxel.
- `fluid full animation`: baile, agua, tela.

## Paletas

| Por | Paleta | Texto para LIGHTING |
| --- | --- | --- |
| Emoción | Alegría | warm yellow key light, clear turquoise shadows, coral accents |
| Emoción | Tristeza | grey-blue light, low contrast, one faded warm accent |
| Emoción | Calma | soft green and cream, long gentle shadows |
| Emoción | Rabia | deep red light, black shadows, orange rims |
| Emoción | Miedo | sickly green-grey light, faces half in shadow, one hard light source |
| Emoción | Romance | rose and peach light, lilac shadows |
| Emoción | Nostalgia | amber light, faded blacks, slightly washed colours |
| Emoción | Misterio | indigo and violet haze, a narrow cold beam |
| Emoción | Esperanza | cool dawn blue opening to pale gold on the horizon |
| Emoción | Soledad | wide cold blue space, one small warm window |
| Estación | Primavera | fresh green and pale pink, bright soft daylight |
| Estación | Verano | high white sun, saturated blue sky, short hard shadows |
| Estación | Otoño | low golden sun, rust and ochre, long shadows |
| Estación | Invierno | pale blue snow light, visible breath, weak sun |
| Clima | Lluvia | cool grey-green light, wet reflections, blurred highlights |
| Clima | Tormenta | dark slate sky, brief white flashes that freeze the shapes |
| Clima | Niebla | milky light, layers that fade with distance, muted colours |
| Clima | Ventisca | white-out background, dark silhouettes, snow streaking sideways |
| Clima | Ola de calor | bleached yellow light, heat shimmer near the ground |
| Clima | Cielo despejado | even clean daylight, blue ambient shadows |

Si los personajes ya tienen colores fijos, nómbralos junto a la paleta ("KAITO's coat stays navy") para que la luz no
los cambie.

# Assets de "Historias animadas"

Si un archivo existe aquí se usa; si no, el worker lo dibuja por código.
Solo PNG o JPG (no SVG). Personajes y objetos van en PNG con fondo transparente.

| Carpeta | Nombre | Tamaño recomendado |
|---|---|---|
| fondos/ | calle_noche, habitacion, cielo, bosque, ciudad, infierno (.png o .jpg) | 1242x2208 |
| personajes/ | protagonista_neutral, _feliz, _triste, _asustado, _enojado (.png) | 640x1000 |
| objetos/ | contrato, reloj, fuego, puerta, dinero, telefono, corona (.png) | 360x360 |

El contenedor copia el código al construirse: tras cambiar un asset, reconstruye la imagen.

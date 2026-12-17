"""Referencias cortas de las salidas, para elegir una de palabra: «me quedo con la a3f2c1-2».

Una generación se identifica por los 6 primeros caracteres de su id (UUID) y cada salida por su número, desde 1:
`a3f2c1-2` es la segunda salida de la generación cuyo id empieza por `a3f2c1`. La UI las muestra sobre cada imagen
o video y la API las acepta donde se pide un id de generación (`service.get_owned_job`).
"""

from __future__ import annotations

import re

PREFIX_LEN = 6
# `#` opcional delante; prefijo de 4 a 12 hexadecimales (sin guiones del UUID) y, opcional, el número de salida.
REF_RE = re.compile(r"^#?([0-9a-f]{4,12})(?:-(\d{1,3}))?$", re.IGNORECASE)


def generation_ref(job_id: str) -> str:
    return job_id.replace("-", "")[:PREFIX_LEN].lower()


def output_ref(job_id: str, index: int) -> str:
    return f"{generation_ref(job_id)}-{index + 1}"


def parse(text: str) -> tuple[str, int | None] | None:
    """`(prefijo, índice de salida o None)` de una referencia, o None si no lo es. El índice empieza en 0."""
    match = REF_RE.match((text or "").strip())
    if not match:
        return None
    number = match.group(2)
    return match.group(1).lower(), (int(number) - 1 if number else None)


def id_pattern(prefix: str) -> str:
    """Patrón LIKE sobre el id con guiones: los 8 primeros caracteres del UUID no llevan guion."""
    if len(prefix) <= 8:
        return f"{prefix}%"
    return f"{prefix[:8]}-{prefix[8:]}%"

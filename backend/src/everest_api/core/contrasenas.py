"""Política de contraseñas (RF-008), siguiendo NIST SP 800-63B.

Largo antes que complejo: mínimo 10 caracteres y sin reglas de composición (obligar a
mayúsculas y símbolos produce «Everest2026!», que se adivina fácil). En cambio se
rechazan las contraseñas más usadas del mundo y las que contienen datos de la persona.
"""

from functools import cache
from pathlib import Path

from everest_api.core.busqueda import normalizar

LARGO_MINIMO = 10
LARGO_MAXIMO = 128
_LISTA = Path(__file__).parent / "datos" / "contrasenas_comunes.txt"


@cache
def _comunes() -> frozenset[str]:
    return frozenset(_LISTA.read_text(encoding="utf-8").split())


class ContrasenaDebil(ValueError):
    pass


def validar(contrasena: str, *, correo: str = "", nombre: str = "") -> None:
    if len(contrasena) < LARGO_MINIMO:
        raise ContrasenaDebil(f"La contraseña debe tener al menos {LARGO_MINIMO} caracteres")
    if len(contrasena) > LARGO_MAXIMO:
        raise ContrasenaDebil(f"La contraseña no puede pasar de {LARGO_MAXIMO} caracteres")

    simple = normalizar(contrasena)
    if simple in _comunes():
        raise ContrasenaDebil("Esa contraseña es de las más usadas y se adivina fácil")
    if len(set(simple)) <= 2:
        raise ContrasenaDebil("La contraseña no puede repetir uno o dos caracteres")

    personales = {"everest", normalizar(correo.split("@")[0]), *normalizar(nombre).split()}
    if any(len(dato) >= 4 and dato in simple for dato in personales):
        raise ContrasenaDebil("La contraseña no puede contener tu nombre, tu correo ni «Everest»")

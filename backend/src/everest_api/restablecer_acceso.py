"""Recupera el acceso desde la consola cuando nadie recuerda la contraseña de administración.

Uso, desde backend: uv run python -m everest_api.restablecer_acceso

Muestra los correos de quienes tienen el rol Administrador y deja poner una contraseña nueva.
La contraseña se escribe sin que se vea y no queda en ningún archivo. Solo funciona con acceso
a la base de datos (el .env del servidor), así que no abre ninguna puerta nueva.
"""

import sys
from datetime import UTC, datetime
from getpass import getpass

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from everest_api.core import contrasenas
from everest_api.core.base_datos import SesionLocal
from everest_api.core.seguridad import hashear_contrasena
from everest_api.modulos.auth.servicio import revocar_sesiones
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.modelos import Rol, Usuario

ROL_ADMINISTRADOR = "Administrador"


def administradores(sesion: Session) -> list[Usuario]:
    return list(
        sesion.scalars(
            select(Usuario)
            .join(Usuario.roles)
            .where(Rol.nombre == ROL_ADMINISTRADOR, Usuario.activo)
            .options(selectinload(Usuario.roles))
            .order_by(Usuario.correo)
        ).unique()
    )


def restablecer(sesion: Session, correo: str, nueva: str) -> Usuario:
    """Pone la contraseña, desbloquea la cuenta y cierra todas sus sesiones."""
    usuario = sesion.scalars(
        select(Usuario).where(Usuario.correo == correo.strip().lower(), Usuario.activo)
    ).one_or_none()
    if usuario is None:
        raise LookupError(f"No hay un usuario activo con el correo {correo}")
    contrasenas.validar(nueva, correo=usuario.correo, nombre=usuario.nombre)

    usuario.hash_contrasena = hashear_contrasena(nueva)
    usuario.debe_cambiar_contrasena = False
    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    usuario.version_token += 1
    revocar_sesiones(sesion, usuario.id, datetime.now(UTC))
    auditoria.registrar(
        sesion,
        entidad="Usuario",
        entidad_id=usuario.id,
        accion="RESTABLECER_DESDE_CONSOLA",
        usuario_correo=usuario.correo,
    )
    return usuario


def main() -> None:
    with SesionLocal.begin() as sesion:
        admins = administradores(sesion)
        if not admins:
            sys.exit("No hay administradores activos. Cargue primero la semilla.")
        print("Administradores:")
        for admin in admins:
            print(f"  - {admin.correo}  ({admin.nombre})")

        correo = admins[0].correo if len(admins) == 1 else input("\nCorreo a restablecer: ")
        print(f"\nNueva contraseña para {correo}. Mínimo 10 caracteres.")
        nueva = getpass("Contraseña (no se muestra al escribir): ")
        if getpass("Confirme la contraseña: ") != nueva:
            sys.exit("Las contraseñas no coinciden. No se cambió nada.")
        try:
            restablecer(sesion, correo, nueva)
        except (LookupError, contrasenas.ContrasenaDebil) as error:
            sys.exit(f"{error}. No se cambió nada.")
    print("Contraseña actualizada. Ya es posible ingresar con la nueva contraseña.")


if __name__ == "__main__":
    main()

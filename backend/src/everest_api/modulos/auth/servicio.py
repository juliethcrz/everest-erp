import secrets
import uuid
from datetime import UTC, datetime, timedelta
from html import escape

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from everest_api.core import contrasenas
from everest_api.core.config import obtener_configuracion
from everest_api.core.correo import Correo
from everest_api.core.seguridad import (
    crear_token_acceso,
    generar_token_refresco,
    hashear_contrasena,
    hashear_token_refresco,
    verificar_contrasena,
)
from everest_api.modulos.auth.esquemas import Sesion, UsuarioActual
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.modelos import (
    RegistroAuditoria,
    Rol,
    TokenRecuperacion,
    TokenRefresco,
    Usuario,
)

# Se verifica contra este hash aunque el correo no exista, para que el tiempo
# de respuesta no revele qué correos están registrados
_HASH_SENUELO = hashear_contrasena(secrets.token_urlsafe(32))


class CredencialesInvalidas(Exception):
    pass


class UsuarioBloqueado(Exception):
    def __init__(self, hasta: datetime) -> None:
        self.hasta = hasta


class DemasiadosIntentos(Exception):
    """Muchos fallos desde la misma dirección, aunque sean contra cuentas distintas."""


class SesionInvalida(Exception):
    pass


def _cargar_usuario(sesion: Session, **filtro: object) -> Usuario | None:
    consulta = (
        select(Usuario)
        .options(selectinload(Usuario.roles).selectinload(Rol.permisos))
        .filter_by(**filtro)
    )
    return sesion.scalars(consulta).one_or_none()


def describir_usuario(usuario: Usuario) -> UsuarioActual:
    permisos = sorted({p.codigo for rol in usuario.roles for p in rol.permisos})
    return UsuarioActual(
        id=usuario.id,
        nombre=usuario.nombre,
        correo=usuario.correo,
        sede_id=usuario.sede_id,
        roles=[rol.nombre for rol in usuario.roles],
        permisos=permisos,
        debe_cambiar_contrasena=usuario.debe_cambiar_contrasena,
    )


def _emitir(sesion: Session, usuario: Usuario, recordar: bool) -> tuple[Sesion, str]:
    config = obtener_configuracion()
    token_refresco, hash_refresco = generar_token_refresco()
    vigencia = (
        timedelta(days=config.dias_token_refresco)
        if recordar
        else timedelta(hours=config.horas_sesion_sin_recordar)
    )
    registro = TokenRefresco(
        usuario_id=usuario.id,
        hash_token=hash_refresco,
        expira_en=datetime.now(UTC) + vigencia,
        recordar=recordar,
    )
    sesion.add(registro)
    sesion.flush()
    respuesta = Sesion(
        token_acceso=crear_token_acceso(usuario.id, usuario.version_token),
        expira_en_segundos=config.minutos_token_acceso * 60,
        usuario=describir_usuario(usuario),
    )
    return respuesta, token_refresco


def _revisar_ip(sesion: Session, ip: str | None, accion: str, maximo: int, minutos: int) -> None:
    """Cuenta en la auditoría lo que hizo esta dirección: funciona igual con una o con
    varias copias del servidor, porque todas escriben en la misma base."""
    if ip is None:
        return
    desde = datetime.now(UTC) - timedelta(minutes=minutos)
    cuantos = sesion.scalar(
        select(func.count()).where(
            RegistroAuditoria.ip == ip,
            RegistroAuditoria.accion == accion,
            RegistroAuditoria.creado_en >= desde,
        )
    )
    if (cuantos or 0) >= maximo:
        raise DemasiadosIntentos


def _registrar_desconocido(sesion: Session, accion: str, correo: str, ip: str | None) -> None:
    """Deja rastro también de lo que se intenta contra correos que no existen."""
    auditoria.registrar(
        sesion,
        entidad="Usuario",
        entidad_id="desconocido",
        accion=accion,
        usuario_correo=correo[:120],
        ip=ip,
    )
    sesion.commit()


def ingresar(
    sesion: Session, correo: str, contrasena: str, ip: str | None, recordar: bool = True
) -> tuple[Sesion, str]:
    config = obtener_configuracion()
    ahora = datetime.now(UTC)
    _revisar_ip(sesion, ip, "INGRESO_FALLIDO", config.max_fallos_por_ip, config.minutos_ventana_ip)
    correo = correo.strip().lower()
    usuario = _cargar_usuario(sesion, correo=correo, activo=True)

    if usuario is None:
        verificar_contrasena(contrasena, _HASH_SENUELO)
        _registrar_desconocido(sesion, "INGRESO_FALLIDO", correo, ip)
        raise CredencialesInvalidas

    if usuario.bloqueado_hasta and usuario.bloqueado_hasta > ahora:
        raise UsuarioBloqueado(usuario.bloqueado_hasta)

    if not verificar_contrasena(contrasena, usuario.hash_contrasena):
        usuario.intentos_fallidos += 1
        if usuario.intentos_fallidos >= config.max_intentos_ingreso:
            usuario.bloqueado_hasta = ahora + timedelta(minutes=config.minutos_bloqueo)
            usuario.intentos_fallidos = 0
        auditoria.registrar(
            sesion,
            entidad="Usuario",
            entidad_id=usuario.id,
            accion="INGRESO_FALLIDO",
            usuario_correo=usuario.correo,
            ip=ip,
        )
        sesion.commit()
        raise CredencialesInvalidas

    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    usuario.ultimo_acceso = ahora
    respuesta, token_refresco = _emitir(sesion, usuario, recordar)
    auditoria.registrar(
        sesion,
        entidad="Usuario",
        entidad_id=usuario.id,
        accion="INGRESO",
        usuario_id=usuario.id,
        usuario_correo=usuario.correo,
        ip=ip,
    )
    sesion.commit()
    return respuesta, token_refresco


def renovar(sesion: Session, token_refresco: str) -> tuple[Sesion, str, bool]:
    """Rota el token: el usado se revoca y se entrega uno nuevo."""
    ahora = datetime.now(UTC)
    registro = sesion.scalars(
        select(TokenRefresco)
        .where(TokenRefresco.hash_token == hashear_token_refresco(token_refresco))
        .with_for_update()
    ).one_or_none()
    if registro is None:
        raise SesionInvalida

    if registro.revocado_en is not None:
        # Alguien reutilizó un token ya rotado: posible robo. Se cierran todas sus sesiones.
        revocar_sesiones(sesion, registro.usuario_id, ahora)
        sesion.commit()
        raise SesionInvalida

    usuario = _cargar_usuario(sesion, id=registro.usuario_id, activo=True)
    if registro.expira_en <= ahora or usuario is None:
        raise SesionInvalida

    respuesta, nuevo_token = _emitir(sesion, usuario, registro.recordar)
    registro.revocado_en = ahora
    registro.reemplazado_por = sesion.scalars(
        select(TokenRefresco.id).where(
            TokenRefresco.hash_token == hashear_token_refresco(nuevo_token)
        )
    ).one()
    sesion.commit()
    return respuesta, nuevo_token, registro.recordar


def salir(sesion: Session, token_refresco: str | None) -> None:
    if token_refresco is None:
        return
    sesion.execute(
        update(TokenRefresco)
        .where(
            TokenRefresco.hash_token == hashear_token_refresco(token_refresco),
            TokenRefresco.revocado_en.is_(None),
        )
        .values(revocado_en=datetime.now(UTC))
    )
    sesion.commit()


def revocar_sesiones(sesion: Session, usuario_id: uuid.UUID, ahora: datetime) -> None:
    sesion.execute(
        update(TokenRefresco)
        .where(TokenRefresco.usuario_id == usuario_id, TokenRefresco.revocado_en.is_(None))
        .values(revocado_en=ahora)
    )


def obtener_usuario_activo(sesion: Session, usuario_id: uuid.UUID) -> Usuario | None:
    return _cargar_usuario(sesion, id=usuario_id, activo=True)


def cambiar_contrasena(
    sesion: Session, usuario_id: uuid.UUID, actual: str, nueva: str, ip: str | None
) -> None:
    """Cambia la propia contraseña y cierra todas las sesiones, incluida la actual."""
    usuario = _cargar_usuario(sesion, id=usuario_id, activo=True)
    if usuario is None or not verificar_contrasena(actual, usuario.hash_contrasena):
        raise CredencialesInvalidas
    if actual == nueva:
        raise contrasenas.ContrasenaDebil("La nueva contraseña debe ser distinta de la actual")
    contrasenas.validar(nueva, correo=usuario.correo, nombre=usuario.nombre)

    usuario.hash_contrasena = hashear_contrasena(nueva)
    usuario.debe_cambiar_contrasena = False
    usuario.version_token += 1
    revocar_sesiones(sesion, usuario.id, datetime.now(UTC))
    auditoria.registrar(
        sesion,
        entidad="Usuario",
        entidad_id=usuario.id,
        accion="CAMBIAR_CONTRASENA",
        usuario_id=usuario.id,
        usuario_correo=usuario.correo,
        ip=ip,
    )
    sesion.commit()


# --- Recuperar la contraseña por correo (RF-007) -----------------------------------


class EnlaceInvalido(Exception):
    """El enlace no existe, ya se usó o venció: los tres casos se responden igual."""


def _correo_de_recuperacion(usuario: Usuario, enlace: str, minutos: int) -> Correo:
    nombre = usuario.nombre.split()[0]
    texto = (
        f"Hola {nombre}:\n\n"
        "Se solicitó restablecer la contraseña de su cuenta en Everest ERP. Abra este enlace "
        f"para definir una nueva. Es de un solo uso y vence en {minutos} minutos.\n\n{enlace}\n\n"
        "Si usted no hizo esta solicitud, ignore este correo: la contraseña no ha cambiado."
    )
    html = (
        f"<p>Hola {escape(nombre)}:</p>"
        "<p>Se solicitó restablecer la contraseña de su cuenta en Everest ERP. El enlace es de "
        f"un solo uso y vence en {minutos} minutos.</p>"
        f'<p><a href="{escape(enlace)}" style="background:#2E7CF6;color:#fff;padding:10px 18px;'
        'border-radius:6px;text-decoration:none">Definir nueva contraseña</a></p>'
        '<p style="color:#646E82">Si usted no hizo esta solicitud, ignore este correo: la '
        "contraseña no ha cambiado.</p>"
    )
    return Correo(usuario.correo, "Restablecimiento de contraseña de Everest ERP", texto, html)


def solicitar_recuperacion(sesion: Session, correo: str, ip: str | None) -> Correo | None:
    """Prepara el correo con el enlace, si corresponde. Quien llama responde siempre lo
    mismo, exista o no la cuenta: así nadie averigua qué correos tienen usuario."""
    config = obtener_configuracion()
    _revisar_ip(sesion, ip, "SOLICITAR_RECUPERACION", config.max_recuperaciones_por_ip, 60)
    correo = correo.strip().lower()
    usuario = _cargar_usuario(sesion, correo=correo, activo=True)
    if usuario is None:
        _registrar_desconocido(sesion, "SOLICITAR_RECUPERACION", correo, ip)
        return None
    ahora = datetime.now(UTC)
    recientes = sesion.scalar(
        select(func.count()).where(
            TokenRecuperacion.usuario_id == usuario.id,
            TokenRecuperacion.creado_en >= ahora - timedelta(hours=1),
        )
    )
    if (recientes or 0) >= config.max_recuperaciones_por_hora:
        # Alguien insiste: no se le llena la bandeja a la usuaria
        return None
    # Un enlace nuevo deja sin efecto los anteriores que no se usaron
    sesion.execute(
        update(TokenRecuperacion)
        .where(TokenRecuperacion.usuario_id == usuario.id, TokenRecuperacion.usado_en.is_(None))
        .values(expira_en=ahora)
    )
    token = secrets.token_urlsafe(32)
    sesion.add(
        TokenRecuperacion(
            usuario_id=usuario.id,
            hash_token=hashear_token_refresco(token),
            expira_en=ahora + timedelta(minutes=config.minutos_enlace_recuperacion),
            ip=ip,
        )
    )
    auditoria.registrar(
        sesion,
        entidad="Usuario",
        entidad_id=usuario.id,
        accion="SOLICITAR_RECUPERACION",
        usuario_id=usuario.id,
        usuario_correo=usuario.correo,
        ip=ip,
    )
    sesion.commit()
    enlace = f"{config.url_frontend.rstrip('/')}/restablecer?token={token}"
    return _correo_de_recuperacion(usuario, enlace, config.minutos_enlace_recuperacion)


def restablecer_contrasena(sesion: Session, token: str, nueva: str, ip: str | None) -> None:
    """Usa el enlace una sola vez: cambia la contraseña, desbloquea la cuenta y cierra
    todas las sesiones abiertas, por si alguien más la estaba usando."""
    ahora = datetime.now(UTC)
    registro = sesion.scalars(
        select(TokenRecuperacion)
        .where(
            TokenRecuperacion.hash_token == hashear_token_refresco(token),
            TokenRecuperacion.usado_en.is_(None),
            TokenRecuperacion.expira_en > ahora,
        )
        .with_for_update()
    ).one_or_none()
    if registro is None:
        raise EnlaceInvalido
    usuario = _cargar_usuario(sesion, id=registro.usuario_id, activo=True)
    if usuario is None:
        raise EnlaceInvalido
    contrasenas.validar(nueva, correo=usuario.correo, nombre=usuario.nombre)

    registro.usado_en = ahora
    usuario.hash_contrasena = hashear_contrasena(nueva)
    usuario.debe_cambiar_contrasena = False
    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    usuario.version_token += 1
    revocar_sesiones(sesion, usuario.id, ahora)
    auditoria.registrar(
        sesion,
        entidad="Usuario",
        entidad_id=usuario.id,
        accion="RESTABLECER_CONTRASENA",
        usuario_id=usuario.id,
        usuario_correo=usuario.correo,
        ip=ip,
    )
    sesion.commit()

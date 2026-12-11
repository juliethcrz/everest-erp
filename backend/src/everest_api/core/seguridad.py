import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from everest_api.core.config import obtener_configuracion

# Argon2id con los parámetros recomendados por la librería (ADR 007)
_hasheador = PasswordHash.recommended()
_ALGORITMO = "HS256"


def hashear_contrasena(contrasena: str) -> str:
    return _hasheador.hash(contrasena)


def verificar_contrasena(contrasena: str, hash_guardado: str) -> bool:
    return _hasheador.verify(contrasena, hash_guardado)


class TokenInvalido(Exception):
    pass


@dataclass(frozen=True)
class DatosToken:
    usuario_id: uuid.UUID
    version: int


def crear_token_acceso(usuario_id: uuid.UUID, version: int) -> str:
    """Token corto: solo lleva el id y la versión. Los permisos se leen de la base."""
    config = obtener_configuracion()
    ahora = datetime.now(UTC)
    contenido = {
        "sub": str(usuario_id),
        "ver": version,
        "tipo": "acceso",
        "iat": ahora,
        "exp": ahora + timedelta(minutes=config.minutos_token_acceso),
    }
    return jwt.encode(contenido, config.jwt_secreto, algorithm=_ALGORITMO)


def leer_token_acceso(token: str) -> DatosToken:
    try:
        contenido = jwt.decode(token, obtener_configuracion().jwt_secreto, algorithms=[_ALGORITMO])
        if contenido.get("tipo") != "acceso":
            raise TokenInvalido
        return DatosToken(usuario_id=uuid.UUID(contenido["sub"]), version=int(contenido["ver"]))
    except (jwt.PyJWTError, KeyError, ValueError) as error:
        raise TokenInvalido from error


def generar_token_refresco() -> tuple[str, str]:
    """Devuelve el token para la cookie y su hash para la base: el token nunca se guarda."""
    token = secrets.token_urlsafe(48)
    return token, hashear_token_refresco(token)


def hashear_token_refresco(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

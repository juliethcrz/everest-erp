from pwdlib import PasswordHash

# Argon2id con los parámetros recomendados por la librería (ADR 007)
_hasheador = PasswordHash.recommended()


def hashear_contrasena(contrasena: str) -> str:
    return _hasheador.hash(contrasena)


def verificar_contrasena(contrasena: str, hash_guardado: str) -> bool:
    return _hasheador.verify(contrasena, hash_guardado)

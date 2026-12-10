# ADR 007. Sesión con JWT corto, refresh rotativo y permisos leídos de la base

**Estado:** aceptada · diciembre de 2026

## Contexto

Hay que poder expulsar a un usuario o cambiar su rol de inmediato, sin agregar Redis.

## Decisión

Token de acceso de 15 minutos con el id del usuario y su `token_version`. Refresh token rotativo guardado en la base y enviado en una cookie `httpOnly`, `Secure` y `SameSite`. Los permisos se consultan en cada petición. Contraseñas con Argon2.

## Consecuencias

Cambiar `token_version` o desactivar al usuario corta el acceso en la siguiente petición. Cuesta una consulta adicional de milisegundos por petición.

## Alternativas descartadas

Token en localStorage: lo puede leer un script inyectado. Lista de revocación en Redis: un servicio más para el mismo resultado.

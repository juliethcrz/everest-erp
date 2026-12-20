"""Escribe el contrato OpenAPI de la API en un archivo, para generar el cliente del frontend.

Uso, desde backend: uv run python -m everest_api.exportar_openapi ../frontend/openapi.json
"""

import json
import sys
from pathlib import Path

from everest_api.core.config import obtener_configuracion
from everest_api.main import crear_app


def main() -> None:
    destino = Path(sys.argv[1] if len(sys.argv) > 1 else "openapi.json")
    # Siempre con la configuración de desarrollo: en producción el contrato no se publica
    config = obtener_configuracion().model_copy(update={"entorno": "desarrollo"})
    contrato = crear_app(config).openapi()
    destino.write_text(json.dumps(contrato, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Contrato escrito en {destino} ({len(contrato['paths'])} rutas)")


if __name__ == "__main__":
    main()

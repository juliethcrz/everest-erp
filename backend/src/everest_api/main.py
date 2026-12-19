from collections.abc import Awaitable, Callable
from importlib.metadata import version

from fastapi import Depends, FastAPI, Request, Response

from everest_api.core.config import Configuracion, obtener_configuracion
from everest_api.core.errores import registrar_manejadores
from everest_api.modulos.adjuntos.rutas import router as router_adjuntos
from everest_api.modulos.auth.rutas import router as router_auth
from everest_api.modulos.bitacora.rutas import router as router_bitacora
from everest_api.modulos.cartera.rutas import router as router_cartera
from everest_api.modulos.catalogo.rutas import router as router_catalogo
from everest_api.modulos.clientes.rutas import router as router_clientes
from everest_api.modulos.compras.rutas import router as router_compras
from everest_api.modulos.compras.rutas import router_por_pagar, router_saldos
from everest_api.modulos.compras.rutas_ordenes import router as router_ordenes
from everest_api.modulos.configuracion.rutas import router as router_configuracion
from everest_api.modulos.documentos.rutas import router as router_documentos
from everest_api.modulos.estadisticas.rutas import router as router_estadisticas
from everest_api.modulos.gastos.rutas import router as router_gastos
from everest_api.modulos.importacion.rutas import router as router_importacion
from everest_api.modulos.inteligencia.rutas import router as router_inteligencia
from everest_api.modulos.inventario.rutas import router as router_inventario
from everest_api.modulos.proyecciones.rutas import router as router_proyecciones
from everest_api.modulos.reportes.rutas import router as router_reportes
from everest_api.modulos.sistema.modelos import CodigoModulo
from everest_api.modulos.sistema.modulos import requiere_modulo
from everest_api.modulos.sistema.rutas import router as router_sistema
from everest_api.modulos.tablero.rutas import router as router_tablero
from everest_api.modulos.terceros.rutas import router as router_proveedores
from everest_api.modulos.territorio.rutas import router as router_territorio
from everest_api.modulos.usuarios.rutas import router as router_usuarios
from everest_api.modulos.ventas.rutas import router as router_ventas

ENCABEZADOS_DE_SEGURIDAD = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    # Dos años, y los subdominios también: el navegador nunca vuelve a intentar HTTP
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
}
# Las respuestas de la API son datos del negocio: ningún navegador ni proxy las guarda
ENCABEZADOS_DE_LA_API = {"Cache-Control": "no-store"}
# Un JSON no carga scripts, estilos ni marcos de nadie. Los PDF quedan por fuera para que
# el visor del navegador los pueda abrir
CSP_DE_DATOS = "default-src 'none'; frame-ancestors 'none'"


def crear_app(config: Configuracion) -> FastAPI:
    produccion = config.entorno == "produccion"
    app = FastAPI(
        title="Everest ERP",
        version=version("everest-api"),
        # El mapa completo de la API solo se publica fuera de producción
        docs_url=None if produccion else "/docs",
        redoc_url=None if produccion else "/redoc",
        openapi_url=None if produccion else "/openapi.json",
        max_body_size=config.max_bytes_peticion,
    )
    registrar_manejadores(app)

    @app.middleware("http")
    async def poner_encabezados(
        request: Request, siguiente: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        respuesta = await siguiente(request)
        encabezados = dict(ENCABEZADOS_DE_SEGURIDAD)
        if request.url.path.startswith("/api/"):
            encabezados |= ENCABEZADOS_DE_LA_API
            if respuesta.headers.get("content-type", "").startswith("application/json"):
                encabezados["Content-Security-Policy"] = CSP_DE_DATOS
        for nombre, valor in encabezados.items():
            # setdefault: una ruta que ya puso los suyos (las descargas) los conserva
            respuesta.headers.setdefault(nombre, valor)
        return respuesta

    for router in (
        router_auth,
        router_usuarios,
        router_catalogo,
        router_inventario,
        router_proveedores,
        router_clientes,
        router_ordenes,
        router_por_pagar,
        router_compras,
        router_saldos,
        router_ventas,
        router_territorio,
        router_configuracion,
        router_gastos,
        router_tablero,
        router_reportes,
        router_bitacora,
        router_importacion,
        router_adjuntos,
        router_sistema,
    ):
        app.include_router(router)

    # Routers de los módulos activables (RF-004): si el módulo está apagado, responden 403
    activables = {
        CodigoModulo.CARTERA: router_cartera,
        CodigoModulo.ANALITICA: router_estadisticas,
        CodigoModulo.PLANEACION: router_proyecciones,
        CodigoModulo.DOCUMENTOS: router_documentos,
        CodigoModulo.INTELIGENCIA: router_inteligencia,
    }
    for codigo, router in activables.items():
        app.include_router(router, dependencies=[Depends(requiere_modulo(codigo))])

    @app.get("/salud", tags=["sistema"])
    def revisar_salud() -> dict[str, str]:
        return {"estado": "ok"}

    return app


app = crear_app(obtener_configuracion())

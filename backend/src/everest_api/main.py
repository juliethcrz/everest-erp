from fastapi import FastAPI

from everest_api.core.errores import registrar_manejadores
from everest_api.modulos.auth.rutas import router as router_auth
from everest_api.modulos.catalogo.rutas import router as router_catalogo
from everest_api.modulos.clientes.rutas import router as router_clientes
from everest_api.modulos.compras.rutas import router as router_compras
from everest_api.modulos.compras.rutas import router_saldos
from everest_api.modulos.inventario.rutas import router as router_inventario
from everest_api.modulos.terceros.rutas import router as router_proveedores
from everest_api.modulos.usuarios.rutas import router as router_usuarios

app = FastAPI(title="Everest ERP", version="0.1.0")
registrar_manejadores(app)

for router in (
    router_auth,
    router_usuarios,
    router_catalogo,
    router_inventario,
    router_proveedores,
    router_clientes,
    router_compras,
    router_saldos,
):
    app.include_router(router)


@app.get("/salud", tags=["sistema"])
def revisar_salud() -> dict[str, str]:
    return {"estado": "ok"}

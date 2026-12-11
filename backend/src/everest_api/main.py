from fastapi import FastAPI

from everest_api.modulos.auth.rutas import router as router_auth

app = FastAPI(title="Everest ERP", version="0.1.0")
app.include_router(router_auth)


@app.get("/salud", tags=["sistema"])
def revisar_salud() -> dict[str, str]:
    return {"estado": "ok"}

from fastapi import FastAPI

app = FastAPI(title="Everest ERP", version="0.1.0")


@app.get("/salud", tags=["sistema"])
def revisar_salud() -> dict[str, str]:
    return {"estado": "ok"}

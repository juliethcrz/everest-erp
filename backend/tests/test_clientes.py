import itertools
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from everest_api.modulos.cartera.modelos import CuentaPorCobrar
from everest_api.modulos.catalogo.modelos import Categoria, Producto, Variante
from everest_api.modulos.finanzas.resultado import BOGOTA
from everest_api.modulos.nucleo.modelos import Sede
from everest_api.modulos.terceros.modelos import Tercero, TipoDocumento
from everest_api.modulos.ventas.modelos import (
    EstadoVenta,
    FormaPago,
    ItemVenta,
    MedioPago,
    PagoVenta,
    Venta,
)
from tests.conftest import Encabezados

GESTOR = ("terceros.ver", "terceros.gestionar")
DUENA = ("terceros.ver", "costos.ver")
_consecutivo = itertools.count(1)
MARTA = {"nombre": "Marta Gómez", "celular": "310 456 7890", "municipio_codigo": "15180"}


@dataclass
class Tienda:
    sesion: Session
    sede: Sede
    edredon: Variante
    sabana: Variante

    def cliente(self, nombre: str = "Marta Gómez", **extra: Any) -> Tercero:
        cliente = Tercero(nombre=nombre, es_cliente=True, **extra)
        self.sesion.add(cliente)
        self.sesion.flush()
        return cliente

    def vender(
        self,
        cliente: Tercero,
        hace_dias: int,
        total: int,
        costo: int,
        variante: Variante | None = None,
        estado: EstadoVenta = EstadoVenta.CONFIRMADA,
        credito: bool = False,
    ) -> Venta:
        variante = variante or self.edredon
        n = next(_consecutivo)
        venta = Venta(
            numero=f"VTA-{n:06d}",
            fecha=datetime.now(UTC) - timedelta(days=hace_dias),
            cliente_id=cliente.id,
            sede_id=self.sede.id,
            forma_pago=FormaPago.CREDITO if credito else FormaPago.CONTADO,
            pagos=[] if credito else [PagoVenta(medio_pago=MedioPago.EFECTIVO, valor=total)],
            estado=estado,
            subtotal=Decimal(total),
            total=Decimal(total),
            costo_total=Decimal(costo),
            clave_idempotencia=f"prueba-{n}",
            cliente_tipo_documento=cliente.tipo_documento,
            cliente_nombre=cliente.nombre,
            items=[
                ItemVenta(
                    variante_id=variante.id,
                    sku=variante.sku,
                    descripcion="Producto de prueba",
                    cantidad=1,
                    precio_unitario=Decimal(total),
                    total=Decimal(total),
                    costo_total=Decimal(costo),
                )
            ],
        )
        self.sesion.add(venta)
        self.sesion.flush()
        return venta


@pytest.fixture
def tienda(sesion: Session) -> Tienda:
    categoria = Categoria(nombre="Hogar", prefijo="HOG")
    producto = Producto(codigo="EDR-001", nombre="Edredón", categoria=categoria)
    edredon = Variante(producto=producto, sku="EDR-001-01", precio_venta=Decimal(200000))
    sabana = Variante(producto=producto, sku="EDR-001-02", precio_venta=Decimal(80000))
    sede = Sede(nombre="Chiscas", ciudad="Chiscas")
    sesion.add_all([sede, edredon, sabana])
    sesion.flush()
    return Tienda(sesion, sede, edredon, sabana)


def _ficha(cliente: TestClient, cabecera: dict[str, str], persona: Tercero) -> Any:
    return cliente.get(f"/api/clientes/{persona.id}", headers=cabecera).json()


def test_crear_cliente_guarda_cuando_autorizo_sus_datos(
    cliente: TestClient, encabezados: Encabezados
) -> None:
    cabecera = encabezados(*GESTOR)
    datos = MARTA | {"numero_documento": "1052345678"}

    creado = cliente.post(
        "/api/clientes", json=datos | {"autoriza_tratamiento_datos": True}, headers=cabecera
    ).json()
    retirado = cliente.patch(
        f"/api/clientes/{creado['id']}",
        json={"autoriza_tratamiento_datos": False},
        headers=cabecera,
    ).json()

    assert creado["fecha_autorizacion"] is not None
    assert retirado["fecha_autorizacion"] is None


def test_un_proveedor_que_compra_se_marca_como_cliente(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda
) -> None:
    proveedor = Tercero(
        nombre="Samytex",
        es_proveedor=True,
        tipo_documento=TipoDocumento.NIT,
        numero_documento="900123456-1",
    )
    tienda.sesion.add(proveedor)
    tienda.sesion.flush()
    datos = MARTA | {
        "nombre": "Samytex",
        "tipo_documento": "NIT",
        "numero_documento": "900123456-1",
    }

    primero = cliente.post("/api/clientes", json=datos, headers=encabezados(*GESTOR))
    repetido = cliente.post("/api/clientes", json=datos, headers=encabezados(*GESTOR))

    assert primero.json()["id"] == str(proveedor.id)
    assert repetido.status_code == 409


def test_ficha_resume_compras_y_ganancia(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda
) -> None:
    marta = tienda.cliente()
    tienda.vender(marta, 100, 100000, 60000)
    tienda.vender(marta, 40, 200000, 120000)
    tienda.vender(marta, 10, 300000, 150000, variante=tienda.sabana)
    tienda.vender(marta, 5, 999000, 1000, estado=EstadoVenta.ANULADA)

    ficha = _ficha(cliente, encabezados(*DUENA), marta)

    compras = ficha["compras"]
    assert compras["total_comprado"] == "600000.00"
    assert compras["numero_compras"] == 3
    assert compras["ticket_promedio"] == "200000.00"
    assert compras["ganancia"] == "270000.00"
    assert compras["margen_pct"] == "45.00"
    assert compras["dias_desde_ultima"] == 10
    assert compras["cada_cuantos_dias"] == 45
    assert ficha["segmento"] == "LEALES"
    assert len(ficha["facturacion_mensual"]) == 12
    assert sum(Decimal(m["total"]) for m in ficha["facturacion_mensual"]) == 600000
    assert ficha["productos_favoritos"][0]["sku"] == "EDR-001-01"


def test_la_ganancia_solo_la_ve_quien_ve_costos(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda
) -> None:
    marta = tienda.cliente()
    tienda.vender(marta, 10, 100000, 60000)

    ficha = _ficha(cliente, encabezados("terceros.ver"), marta)

    assert ficha["compras"]["ganancia"] is None
    assert ficha["compras"]["margen_pct"] is None
    assert all(m["ganancia"] is None for m in ficha["facturacion_mensual"])


def test_cartera_muestra_deuda_cupo_y_mora(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda
) -> None:
    marta = tienda.cliente(cupo_credito=Decimal(500000))
    venta = tienda.vender(marta, 35, 150000, 90000, credito=True)
    tienda.sesion.add(
        CuentaPorCobrar(
            venta_id=venta.id,
            cliente_id=marta.id,
            valor_inicial=Decimal(150000),
            saldo=Decimal(150000),
            fecha_vencimiento=datetime.now(BOGOTA).date() - timedelta(days=5),
        )
    )
    tienda.sesion.flush()

    ficha = _ficha(cliente, encabezados(*DUENA), marta)
    historial = cliente.get(f"/api/clientes/{marta.id}/compras", headers=encabezados(*DUENA)).json()

    assert ficha["cartera"]["deuda"] == "150000.00"
    assert ficha["cartera"]["cupo_disponible"] == "350000.00"
    assert ficha["cartera"]["cuentas_vencidas"] == 1
    assert ficha["cartera"]["mayor_mora_dias"] >= 4
    assert ficha["cartera"]["puntualidad_pct"] == 0
    assert historial["elementos"][0]["saldo_pendiente"] == "150000.00"


def test_directorio_e_indicadores(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda
) -> None:
    fiel = tienda.cliente("Rosa Pinzón")
    for dias in (5, 20, 35, 50):
        tienda.vender(fiel, dias, 100000, 50000)
    olvidada = tienda.cliente("Luis Carreño")
    tienda.vender(olvidada, 90, 80000, 40000)
    tienda.cliente("Andrea Suárez")
    cabecera = encabezados("terceros.ver")

    directorio = cliente.get("/api/clientes", headers=cabecera).json()
    indicadores = cliente.get("/api/clientes/indicadores", headers=cabecera).json()

    assert [c["nombre"] for c in directorio["elementos"]] == [
        "Rosa Pinzón",
        "Luis Carreño",
        "Andrea Suárez",
    ]
    assert directorio["elementos"][0]["segmento"] == "CAMPEONES"
    assert indicadores["total_activos"] == 3
    assert indicadores["en_riesgo"] == 1
    assert indicadores["retencion_pct"] == 50
    assert indicadores["valor_promedio"] == "240000.00"
    assert indicadores["por_segmento"]["SIN_COMPRAS"] == 1
    assert indicadores["top_10"][0]["nombre"] == "Rosa Pinzón"


def test_el_directorio_se_filtra_por_segmento(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda
) -> None:
    fiel = tienda.cliente("Rosa Pinzón")
    for dias in (5, 20, 35, 50):
        tienda.vender(fiel, dias, 100000, 50000)
    tienda.cliente("Andrea Suárez")
    tienda.cliente("Beatriz Ochoa")
    cabecera = encabezados("terceros.ver")

    campeones = cliente.get("/api/clientes?segmento=CAMPEONES", headers=cabecera).json()
    sin_compras = cliente.get(
        "/api/clientes?segmento=SIN_COMPRAS&limite=1&desplazamiento=1", headers=cabecera
    ).json()

    assert [c["nombre"] for c in campeones["elementos"]] == ["Rosa Pinzón"]
    assert campeones["total"] == 1
    # Se pagina después de filtrar: la segunda de las dos que no han comprado
    assert sin_compras["total"] == 2
    assert [c["nombre"] for c in sin_compras["elementos"]] == ["Beatriz Ochoa"]


def test_sin_permiso_no_se_crean_clientes(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = cliente.post("/api/clientes", json=MARTA, headers=encabezados("terceros.ver"))

    assert respuesta.status_code == 403


@pytest.mark.parametrize(
    "falta", ["celular", "municipio_codigo"], ids=["sin celular", "sin municipio"]
)
def test_celular_y_municipio_son_obligatorios(
    cliente: TestClient, encabezados: Encabezados, falta: str
) -> None:
    datos = {k: v for k, v in MARTA.items() if k != falta}

    respuesta = cliente.post("/api/clientes", json=datos, headers=encabezados(*GESTOR))

    assert respuesta.status_code == 422


def test_normaliza_el_celular_y_muestra_la_ubicacion(
    cliente: TestClient, encabezados: Encabezados
) -> None:
    datos = MARTA | {"celular": "+57 310-456-7890"}

    creado = cliente.post("/api/clientes", json=datos, headers=encabezados(*GESTOR)).json()

    assert creado["celular"] == "3104567890"
    assert creado["ubicacion"] == {
        "municipio_codigo": "15180",
        "municipio": "Chiscas",
        "departamento_codigo": "15",
        "departamento": "Boyacá",
    }


def test_rechaza_municipios_que_no_existen(cliente: TestClient, encabezados: Encabezados) -> None:
    datos = MARTA | {"municipio_codigo": "99999"}

    assert (
        cliente.post("/api/clientes", json=datos, headers=encabezados(*GESTOR)).status_code == 422
    )


def test_el_celular_puede_repetirse(cliente: TestClient, encabezados: Encabezados) -> None:
    cabecera = encabezados(*GESTOR)
    cliente.post("/api/clientes", json=MARTA, headers=cabecera)

    hija = cliente.post("/api/clientes", json=MARTA | {"nombre": "Laura Gómez"}, headers=cabecera)

    assert hija.status_code == 201


def test_la_busqueda_ignora_tildes(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda
) -> None:
    tienda.cliente("Rosa Pinzón")

    encontrados = cliente.get(
        "/api/clientes?buscar=PINZON", headers=encabezados("terceros.ver")
    ).json()

    assert [c["nombre"] for c in encontrados["elementos"]] == ["Rosa Pinzón"]


def test_las_notas_guardan_fecha_y_autor(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda
) -> None:
    marta = tienda.cliente()
    cabecera = encabezados(*GESTOR)

    cliente.post(
        f"/api/clientes/{marta.id}/notas",
        json={"texto": "Prefiere colores claros"},
        headers=cabecera,
    )
    notas = cliente.get(f"/api/clientes/{marta.id}/notas", headers=cabecera).json()

    assert notas[0]["texto"] == "Prefiere colores claros"
    assert notas[0]["autor_nombre"] == "Usuaria de prueba"
    assert notas[0]["creado_en"]


def test_el_cupo_de_credito_lo_asigna_un_administrador(
    cliente: TestClient, encabezados: Encabezados
) -> None:
    vendedor = encabezados(*GESTOR)
    admin = encabezados(*GESTOR, "cartera.exceder_cupo")

    con_cupo = cliente.post(
        "/api/clientes", json=MARTA | {"cupo_credito": "500000"}, headers=vendedor
    )
    creado = cliente.post("/api/clientes", json=MARTA, headers=vendedor).json()
    subir = cliente.patch(
        f"/api/clientes/{creado['id']}", json={"cupo_credito": "900000"}, headers=vendedor
    )
    plazo = cliente.patch(
        f"/api/clientes/{creado['id']}", json={"dias_credito": 90}, headers=vendedor
    )
    contacto = cliente.patch(
        f"/api/clientes/{creado['id']}", json={"correo": "marta@correo.co"}, headers=vendedor
    )
    asignado = cliente.patch(
        f"/api/clientes/{creado['id']}", json={"cupo_credito": "900000"}, headers=admin
    )

    assert con_cupo.status_code == subir.status_code == plazo.status_code == 422
    assert "administrador" in subir.json()["detail"]
    assert contacto.status_code == 200
    assert asignado.json()["cupo_credito"] == "900000.00"

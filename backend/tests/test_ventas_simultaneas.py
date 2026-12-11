"""Dos ventas de la última unidad al mismo tiempo, con conexiones reales.

Las demás pruebas corren dentro de una transacción que se deshace al final; esta no
puede, porque necesita dos transacciones de verdad compitiendo por el mismo lote. Por eso
usa sus propias sesiones y deja las tablas vacías al terminar.
"""

import threading
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from everest_api.core.errores import ErrorDeNegocio
from everest_api.core.modelo_base import Base
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.catalogo.modelos import Categoria, Producto, Variante
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.nucleo.modelos import Secuencia, Sede
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.ventas.esquemas import ItemVentaCrear, VentaCrear
from everest_api.modulos.ventas.modelos import MedioPago
from everest_api.modulos.ventas.servicio import registrar_venta

VENDEDORA = UsuarioActual(
    id=uuid.uuid4(),
    nombre="Vendedora",
    correo="vendedora@everest.test",
    sede_id=None,
    roles=[],
    permisos=["ventas.crear"],
)


@pytest.fixture
def ultima_unidad(motor: Engine) -> Iterator[tuple[uuid.UUID, uuid.UUID, uuid.UUID]]:
    with Session(motor) as sesion:
        sede = Sede(nombre="Chiscas", ciudad="Chiscas")
        variante = Variante(
            producto=Producto(
                codigo="EDR-001",
                nombre="Edredón",
                categoria=Categoria(nombre="Hogar", prefijo="HOG"),
            ),
            sku="EDR-001-01",
            precio_venta=Decimal(200000),
        )
        cliente = Tercero(
            nombre="Ana Rodríguez", es_cliente=True, celular="3001112233", municipio_codigo="15180"
        )
        sesion.add_all([sede, cliente, variante, Secuencia(codigo="VENTA", prefijo="VTA")])
        sesion.flush()
        sesion.add(
            Lote(
                variante_id=variante.id,
                sede_id=sede.id,
                fecha_entrada=datetime.now(UTC),
                costo_unitario=Decimal(100000),
                cantidad_inicial=1,
                cantidad_disponible=1,
                origen_tipo="PRUEBA",
            )
        )
        sesion.commit()
        ids = (sede.id, variante.id, cliente.id)
    try:
        yield ids
    finally:
        # El catálogo DANE se conserva: las demás pruebas lo necesitan
        catalogo = {"departamentos", "municipios", "empresa"}
        tablas = ", ".join(t.name for t in Base.metadata.sorted_tables if t.name not in catalogo)
        with motor.begin() as conexion:
            conexion.execute(text(f"TRUNCATE {tablas} CASCADE"))


def test_solo_una_venta_se_lleva_la_ultima_unidad(
    motor: Engine, ultima_unidad: tuple[uuid.UUID, uuid.UUID, uuid.UUID]
) -> None:
    sede_id, variante_id, cliente_id = ultima_unidad
    datos = VentaCrear(
        sede_id=sede_id,
        cliente_id=cliente_id,
        medio_pago=MedioPago.EFECTIVO,
        items=[ItemVentaCrear(variante_id=variante_id, cantidad=1)],
    )
    salida = threading.Barrier(2)
    resultados: list[str] = []

    def vender() -> None:
        with Session(motor, expire_on_commit=False) as sesion:
            salida.wait()  # las dos arrancan exactamente a la vez
            try:
                registrar_venta(sesion, datos, str(uuid.uuid4()), VENDEDORA)
                resultados.append("vendida")
            except ErrorDeNegocio:
                resultados.append("sin stock")

    hilos = [threading.Thread(target=vender) for _ in range(2)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=30)

    assert sorted(resultados) == ["sin stock", "vendida"]
    with Session(motor) as sesion:
        assert sesion.scalar(text("SELECT cantidad_disponible FROM lotes")) == 0
        assert sesion.scalar(text("SELECT count(*) FROM ventas")) == 1

import itertools
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from everest_api.modulos.cartera.modelos import Abono, CuentaPorCobrar, ReciboPago
from everest_api.modulos.catalogo.modelos import Categoria, Producto, Variante
from everest_api.modulos.estadisticas import periodo as modulo_periodo
from everest_api.modulos.estadisticas.periodo import Vista, resolver, sumar_meses
from everest_api.modulos.finanzas.resultado import BOGOTA, Periodo
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.ventas.modelos import (
    FormaPago,
    ItemVenta,
    MedioPago,
    PagoVenta,
    Venta,
)
from tests.conftest import Encabezados
from tests.test_clientes import Tienda
from tests.test_clientes import tienda as tienda  # noqa: F401  (fixture)

DUENA = ("estadisticas.ver", "costos.ver")
_numero = itertools.count(1)


@dataclass
class Linea:
    variante: Variante
    total: int
    costo: int
    cantidad: int = 1
    descuento: int = 0


@dataclass
class Negocio:
    """La tienda de pruebas con dos categorías: cobijas dejan más que edredones."""

    tienda: Tienda
    cobija: Variante

    @property
    def edredon(self) -> Variante:
        return self.tienda.edredon

    def vender(
        self, cliente: Tercero, lineas: list[Linea], hace_dias: int = 0, credito: bool = False
    ) -> Venta:
        n = next(_numero)
        total = sum(linea.total for linea in lineas)
        venta = Venta(
            numero=f"EST-{n:06d}",
            fecha=datetime.now(UTC) - timedelta(days=hace_dias),
            cliente_id=cliente.id,
            sede_id=self.tienda.sede.id,
            forma_pago=FormaPago.CREDITO if credito else FormaPago.CONTADO,
            pagos=[] if credito else [PagoVenta(medio_pago=MedioPago.NEQUI, valor=total)],
            subtotal=Decimal(total),
            total=Decimal(total),
            costo_total=Decimal(sum(linea.costo for linea in lineas)),
            clave_idempotencia=f"estadisticas-{n}",
            cliente_tipo_documento=cliente.tipo_documento,
            cliente_nombre=cliente.nombre,
            items=[
                ItemVenta(
                    variante_id=linea.variante.id,
                    sku=linea.variante.sku,
                    descripcion="Producto de prueba",
                    cantidad=linea.cantidad,
                    precio_unitario=Decimal((linea.total + linea.descuento) // linea.cantidad),
                    descuento=Decimal(linea.descuento),
                    total=Decimal(linea.total),
                    costo_total=Decimal(linea.costo),
                )
                for linea in lineas
            ],
        )
        self.tienda.sesion.add(venta)
        self.tienda.sesion.flush()
        return venta

    def fiar(self, venta: Venta, abono: int, dias_despues: int) -> None:
        sesion = self.tienda.sesion
        cuenta = CuentaPorCobrar(
            venta_id=venta.id,
            cliente_id=venta.cliente_id,
            valor_inicial=venta.total,
            saldo=venta.total - abono,
            fecha_vencimiento=datetime.now(BOGOTA).date() + timedelta(days=30),
        )
        n = next(_numero)
        fecha = venta.fecha + timedelta(days=dias_despues)
        recibo = ReciboPago(
            numero=f"RC-{n:06d}",
            cliente_id=venta.cliente_id,
            fecha=fecha,
            valor=Decimal(abono),
            medio_pago=MedioPago.EFECTIVO,
            clave_idempotencia=f"abono-{n}",
        )
        sesion.add_all([cuenta, recibo])
        sesion.flush()
        sesion.add(
            Abono(recibo_id=recibo.id, cuenta_id=cuenta.id, fecha=fecha, valor=Decimal(abono))
        )
        sesion.flush()


@pytest.fixture
def negocio(tienda: Tienda) -> Negocio:
    cobijas = Categoria(nombre="Cobijas", prefijo="COB")
    producto = Producto(codigo="COB-001", nombre="Cobija Burbuja", categoria=cobijas)
    cobija = Variante(producto=producto, sku="COB-001-01", precio_venta=Decimal(95000))
    tienda.sesion.add(cobija)
    tienda.sesion.flush()
    return Negocio(tienda, cobija)


def _get(cliente: TestClient, cabecera: dict[str, str], ruta: str) -> Any:
    respuesta = cliente.get(f"/api/estadisticas/{ruta}", headers=cabecera)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def _dias_al_primero_del_mes() -> int:
    return datetime.now(BOGOTA).day - 1


# --- Período ---------------------------------------------------------------------


@pytest.fixture
def es_15_de_diciembre(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(modulo_periodo, "hoy", lambda: date(2026, 12, 15))


def test_el_mes_en_curso_se_compara_con_el_mismo_tramo(
    sesion: Session, es_15_de_diciembre: None
) -> None:
    rango = resolver(sesion, Vista.MES, None)

    assert rango.periodo == Periodo(date(2026, 12, 1), date(2026, 12, 15))
    assert rango.comparable == Periodo(date(2026, 11, 1), date(2026, 11, 15))
    assert rango.en_curso
    assert rango.etiqueta == "Diciembre de 2026 (en curso)"


def test_un_mes_cerrado_se_compara_con_el_mes_completo_anterior(
    sesion: Session, es_15_de_diciembre: None
) -> None:
    rango = resolver(sesion, Vista.MES, "2026-10")

    assert rango.periodo == Periodo(date(2026, 10, 1), date(2026, 10, 31))
    assert rango.comparable == Periodo(date(2026, 9, 1), date(2026, 9, 30))
    assert not rango.en_curso


def test_trimestre_y_anio_en_curso(sesion: Session, es_15_de_diciembre: None) -> None:
    trimestre = resolver(sesion, Vista.TRIMESTRE, None)
    anio = resolver(sesion, Vista.ANIO, None)

    assert trimestre.periodo == Periodo(date(2026, 10, 1), date(2026, 12, 15))
    assert trimestre.comparable == Periodo(date(2026, 7, 1), date(2026, 9, 14))
    assert trimestre.etiqueta == "Trimestre 4 de 2026 (en curso)"
    assert anio.comparable == Periodo(date(2025, 1, 1), date(2025, 12, 15))


def test_el_31_menos_un_mes_es_fin_de_febrero() -> None:
    assert sumar_meses(date(2026, 3, 31), -1) == date(2026, 2, 28)
    assert sumar_meses(date(2026, 11, 30), 3) == date(2027, 2, 28)


@pytest.mark.parametrize("mes", ["2099-01", "2026-13", "diciembre"])
def test_mes_invalido(cliente: TestClient, encabezados: Encabezados, mes: str) -> None:
    respuesta = cliente.get(f"/api/estadisticas/pulso?mes={mes}", headers=encabezados(*DUENA))

    assert respuesta.status_code == 422


@pytest.mark.parametrize("permisos", [("estadisticas.ver",), ("costos.ver",)])
def test_se_necesitan_los_dos_permisos(
    cliente: TestClient, encabezados: Encabezados, permisos: tuple[str, ...]
) -> None:
    respuesta = cliente.get("/api/estadisticas/pulso", headers=encabezados(*permisos))

    assert respuesta.status_code == 403


# --- Ventas ----------------------------------------------------------------------


def test_pulso_del_mes(cliente: TestClient, encabezados: Encabezados, negocio: Negocio) -> None:
    marta = negocio.tienda.cliente()
    negocio.vender(marta, [Linea(negocio.edredon, 300000, 180000, cantidad=2)])
    negocio.vender(marta, [Linea(negocio.cobija, 100000, 30000)])

    pulso = _get(cliente, encabezados(*DUENA), "pulso")

    assert pulso["periodo"]["vista"] == "MES"
    assert pulso["ventas"]["actual"] == "400000.00"
    assert pulso["ganancia_bruta"]["actual"] == "190000.00"
    assert pulso["margen_bruto_pct"]["actual"] == "47.5"
    assert pulso["ticket_promedio"]["actual"] == "200000"
    assert (pulso["unidades"], pulso["unidades_por_venta"]) == (3, "1.5")
    assert pulso["clientes"]["actual"] == "1"


def test_meses_disponibles(cliente: TestClient, encabezados: Encabezados, negocio: Negocio) -> None:
    negocio.vender(negocio.tienda.cliente(), [Linea(negocio.cobija, 95000, 30000)], hace_dias=70)

    meses = _get(cliente, encabezados(*DUENA), "meses")

    hoy = datetime.now(BOGOTA).date()
    assert meses[0] == hoy.strftime("%Y-%m")
    assert len(meses) >= 3
    assert meses == sorted(meses, reverse=True)


def test_evolucion_de_doce_meses(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    negocio.vender(negocio.tienda.cliente(), [Linea(negocio.cobija, 700000, 300000)])

    evolucion = _get(cliente, encabezados(*DUENA), "evolucion")

    assert len(evolucion["meses"]) == 12
    actual = evolucion["meses"][-1]
    assert actual["en_curso"] is True
    assert actual["ventas"] == "700000.00"
    assert actual["cumplimiento_pct"] == "10.0"  # la meta de ejemplo es $7.000.000
    assert evolucion["cierre"]["acumulado"] == "700000.00"
    assert evolucion["cierre"]["con_temporada"] is None  # no hay año anterior


def test_estacionalidad_por_categoria(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    marta = negocio.tienda.cliente()
    negocio.vender(marta, [Linea(negocio.cobija, 300000, 100000)])
    negocio.vender(marta, [Linea(negocio.cobija, 100000, 30000)], hace_dias=62)

    estacionalidad = _get(cliente, encabezados(*DUENA), "estacionalidad")

    cobijas = next(c for c in estacionalidad["categorias"] if c["categoria"] == "Cobijas")
    mes_actual = datetime.now(BOGOTA).month
    assert cobijas["mes_pico"] == mes_actual
    assert cobijas["indices"][mes_actual - 1] == 100
    assert cobijas["pedir_en"] == (mes_actual - 3) % 12 + 1
    assert estacionalidad["confiable"] is False


# --- Productos -------------------------------------------------------------------


def test_el_orden_por_ganancia_no_es_el_de_ventas(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    marta = negocio.tienda.cliente()
    negocio.vender(marta, [Linea(negocio.edredon, 400000, 300000)])
    negocio.vender(marta, [Linea(negocio.cobija, 200000, 50000)])
    cabecera = encabezados(*DUENA)

    por_ganancia = _get(cliente, cabecera, "productos")
    por_ventas = _get(cliente, cabecera, "productos?orden=VENTAS")

    assert [p["nombre"] for p in por_ganancia["productos"]] == ["Cobija Burbuja", "Edredón"]
    assert [p["nombre"] for p in por_ventas["productos"]] == ["Edredón", "Cobija Burbuja"]
    assert por_ganancia["productos"][0]["margen_pct"] == "75.0"
    assert por_ganancia["categorias"][0]["categoria"] == "Cobijas"


def test_cuanto_margen_se_va_en_descuentos(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    negocio.vender(negocio.tienda.cliente(), [Linea(negocio.cobija, 80000, 50000, descuento=20000)])

    margen = _get(cliente, encabezados(*DUENA), "productos")["margen"]

    assert margen["margen_catalogo_pct"] == "50.0"
    assert margen["margen_real_pct"] == "37.5"
    assert margen["diferencia_puntos"] == "-12.5"
    assert margen["descuentos"] == "20000"
    assert margen["por_categoria"] == [{"categoria": "Cobijas", "descuentos": "20000"}]


def test_rotacion_y_inventario_inmovilizado(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    ahora = datetime.now(UTC)
    sede = negocio.tienda.sede.id
    negocio.tienda.sesion.add_all(
        [
            Lote(
                variante_id=negocio.edredon.id,
                sede_id=sede,
                fecha_entrada=ahora - timedelta(days=120),
                costo_unitario=Decimal(10000),
                cantidad_inicial=5,
                cantidad_disponible=5,
                origen_tipo="COMPRA",
            ),
            Lote(
                variante_id=negocio.cobija.id,
                sede_id=sede,
                fecha_entrada=ahora - timedelta(days=5),
                costo_unitario=Decimal(30000),
                cantidad_inicial=12,
                cantidad_disponible=3,
                origen_tipo="COMPRA",
            ),
        ]
    )
    negocio.vender(
        negocio.tienda.cliente(), [Linea(negocio.cobija, 855000, 270000, cantidad=9)], hace_dias=3
    )

    inventario = _get(cliente, encabezados(*DUENA), "inventario")

    assert inventario["valor_total"] == "140000.00"
    tramos = {t["tramo"]: t["valor"] for t in inventario["por_antiguedad"]}
    assert tramos == {"MENOS_DE_30": "90000.00", "DE_30_A_90": "0.00", "MAS_DE_90": "50000.00"}
    edredon, cobija = inventario["productos"]
    assert (edredon["estado"], edredon["inventario_inmovilizado"]) == ("SIN_ROTACION", "50000.00")
    assert edredon["dias_de_inventario"] is None
    # 3 en bodega y salen 9 cada 90 días: alcanzan para 30 días
    assert (cobija["estado"], cobija["dias_de_inventario"]) == ("MEDIA", 30)
    assert inventario["productos_que_no_rotan"] == 1


def test_que_se_vende_junto_y_con_que_entran(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    tienda = negocio.tienda
    fiel = tienda.cliente("Susana Rincón")
    negocio.vender(
        fiel, [Linea(negocio.cobija, 95000, 30000), Linea(negocio.edredon, 200000, 120000)]
    )
    negocio.vender(fiel, [Linea(negocio.cobija, 95000, 30000)])
    negocio.vender(tienda.cliente("Nubia Cely"), [Linea(negocio.cobija, 95000, 30000)])

    datos = _get(cliente, encabezados(*DUENA), "como-compran")

    assert datos["ventas_analizadas"] == 3
    cobija = datos["canastas"][0]
    assert (cobija["producto"], cobija["ventas"]) == ("Cobija Burbuja", 3)
    assert cobija["va_solo_pct"] == "66.7"
    assert cobija["acompanantes"] == [{"producto": "Edredón", "veces": 1, "porcentaje": "33.3"}]
    entrada = {e["producto"]: e for e in datos["entrada"]}
    # Susana entró por el edredón (la línea de mayor valor) y volvió; Nubia no
    assert entrada["Edredón"]["volvieron_pct"] == "100.0"
    assert entrada["Cobija Burbuja"]["volvieron"] == 0


# --- Clientes, territorio y plata ------------------------------------------------


def test_movimiento_grupos_y_cohortes(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    tienda = negocio.tienda
    nueva = tienda.cliente("Ana Ruiz")
    negocio.vender(nueva, [Linea(negocio.cobija, 95000, 30000)])
    fiel = tienda.cliente("Blanca Cely")
    negocio.vender(fiel, [Linea(negocio.edredon, 200000, 120000)], hace_dias=200)
    negocio.vender(fiel, [Linea(negocio.cobija, 95000, 30000)])
    # Cumple los 90 días sin volver dentro de este mes, sea el día que sea
    perdida = tienda.cliente("Carmen Díaz")
    negocio.vender(
        perdida,
        [Linea(negocio.edredon, 150000, 90000)],
        hace_dias=90 + _dias_al_primero_del_mes() // 2,
    )

    datos = _get(cliente, encabezados(*DUENA), "clientes")

    movimiento = datos["movimiento"]
    assert (movimiento["nuevos"], movimiento["recurrentes"], movimiento["perdidos"]) == (1, 1, 1)
    assert movimiento["valor_historico_perdidos"] == "150000.00"
    assert movimiento["balance"] == 0
    grupos = {g["segmento"]: g for g in datos["grupos"]}
    assert set(grupos) == {"LEALES", "POTENCIALES", "EN_RIESGO"}
    assert grupos["LEALES"]["vuelven_cada_dias"] == 200
    assert grupos["EN_RIESGO"]["accion"] == "Contacto prioritario esta semana"
    actual = datos["cohortes"][-1]
    assert actual["mes"] == datetime.now(BOGOTA).strftime("%Y-%m")
    assert actual["retencion_pct"][0] == "100.0"
    assert actual["retencion_pct"][1] is None
    assert datos["valor_de_vida"]["clientes_con_compras"] == 3
    assert datos["concentracion"]["top_5_pct"] == "100.0"


def test_detalle_por_cliente_ordenado_por_dias_de_pago(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    tienda = negocio.tienda
    puntual = tienda.cliente("Nubia Sorely", municipio_codigo="15180")
    negocio.fiar(
        negocio.vender(puntual, [Linea(negocio.cobija, 100000, 30000)], 40, True), 100000, 8
    )
    lenta = tienda.cliente("Aracely Pérez")
    negocio.fiar(
        negocio.vender(lenta, [Linea(negocio.edredon, 400000, 300000)], 60, True), 400000, 41
    )

    pagina = _get(cliente, encabezados(*DUENA), "clientes/detalle?orden=DIAS_DE_PAGO")

    assert pagina["total"] == 2
    primera, segunda = pagina["elementos"]
    assert (primera["nombre"], primera["paga_en_dias"]) == ("Aracely Pérez", 41)
    assert (segunda["paga_en_dias"], segunda["municipio"]) == (8, "Chiscas")
    assert segunda["margen_pct"] == "70.0"


def test_territorio_con_vecinos_sin_tocar(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    tienda = negocio.tienda
    negocio.vender(
        tienda.cliente("Ana", municipio_codigo="15180"), [Linea(negocio.cobija, 300000, 90000)]
    )
    tunja = tienda.cliente("Rosa", municipio_codigo="15001")
    negocio.vender(tunja, [Linea(negocio.edredon, 500000, 300000)])
    negocio.vender(tunja, [Linea(negocio.cobija, 100000, 30000)])

    mapa = _get(cliente, encabezados(*DUENA), "territorio")

    boyaca = mapa["departamentos"][0]
    assert (boyaca["nombre"], boyaca["municipios_con_ventas"], boyaca["total_municipios"]) == (
        "Boyacá",
        2,
        123,
    )
    tunja_fila = mapa["municipios"][0]
    assert (tunja_fila["nombre"], tunja_fila["ticket_promedio"]) == ("Tunja", "300000")
    assert tunja_fila["participacion_pct"] == "66.7"
    vecinos = mapa["vecinos_sin_tocar"]
    assert vecinos
    assert all(float(v["distancia_km"]) <= 60 for v in vecinos)
    distancias = [float(v["distancia_km"]) for v in vecinos]
    assert distancias == sorted(distancias)
    assert not {v["codigo"] for v in vecinos} & {"15180", "15001"}


def test_recaudo_y_cartera_sobre_ventas(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    marta = negocio.tienda.cliente()
    negocio.vender(marta, [Linea(negocio.cobija, 100000, 30000)])
    negocio.fiar(
        negocio.vender(marta, [Linea(negocio.edredon, 300000, 180000)], credito=True), 100000, 0
    )

    recaudo = _get(cliente, encabezados(*DUENA), "recaudo")

    assert (recaudo["vendido"], recaudo["vendido_a_credito"], recaudo["credito_pct"]) == (
        "400000.00",
        "300000.00",
        "75.0",
    )
    medios = {m["medio"]: m["valor"] for m in recaudo["por_medio"]}
    assert medios == {"NEQUI": "100000.00", "EFECTIVO": "100000.00"}
    assert recaudo["dias_promedio_cobro"] == 0
    assert recaudo["clientes_por_velocidad"]["menos_de_15_dias"] == 1
    este_mes = recaudo["cartera_sobre_ventas"][-1]
    assert (este_mes["cartera_al_cierre"], este_mes["cartera_sobre_ventas_pct"]) == (
        "200000.00",
        "50.0",
    )

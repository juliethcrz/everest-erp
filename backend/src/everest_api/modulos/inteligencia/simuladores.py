"""Las cuentas de los simuladores, sin base de datos: reciben números y devuelven números.

Así cada fórmula se prueba con casos hechos a mano, y el servicio solo se encarga de
traer los datos reales.
"""

import math
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal

from everest_api.modulos.inteligencia.esquemas import (
    ClientasNecesarias,
    CompararProveedor,
    OpcionProveedor,
    PedirPrestado,
    RecuperarDormidas,
    SubenLosCostos,
    Veredicto,
)

UNO = Decimal(1)
CIEN = Decimal(100)
SEMANAS_POR_MES = Decimal("4.345")
DIAS_POR_MES = 30
PORCION_PARA_RECUPERAR = Decimal("0.30")
MESES_MAXIMOS_PARA_RECUPERAR = 6
HOLGURA_EXIGENTE = Decimal("1.2")


def pesos(valor: Decimal | float) -> Decimal:
    return Decimal(valor).quantize(UNO, ROUND_HALF_UP)


def un_decimal(valor: Decimal | float) -> Decimal:
    return Decimal(valor).quantize(Decimal("0.1"), ROUND_HALF_UP)


def ganancia_de(vendido: Decimal, margen_pct: Decimal, proporcion_sin_iva: Decimal) -> Decimal:
    """La ganancia bruta de unas ventas con IVA incluido."""
    return vendido * proporcion_sin_iva * margen_pct / CIEN


def clientas_necesarias(
    meta: Decimal,
    ticket: Decimal,
    compras_por_clienta: Decimal,
    dias_que_abre: Decimal,
    mejor_mes: Decimal,
) -> ClientasNecesarias:
    ventas = math.ceil(meta / ticket) if ticket > 0 else 0
    clientas = math.ceil(ventas / compras_por_clienta) if compras_por_clienta > 0 else ventas
    if meta <= mejor_mes:
        veredicto = Veredicto.ALCANZABLE
        explicacion = "Ya lo lograste antes: tu mejor mes vendió más que esto."
    elif meta <= mejor_mes * HOLGURA_EXIGENTE:
        veredicto = Veredicto.EXIGENTE
        explicacion = "Es hasta un 20 % más que tu mejor mes: se puede, pero con un plan."
    else:
        veredicto = Veredicto.FUERA_DE_ALCANCE
        explicacion = (
            "Supera en más de un 20 % tu mejor mes. Para llegar hay que cambiar algo: más "
            "clientas, ventas más grandes o una temporada fuerte."
        )
    return ClientasNecesarias(
        meta=meta,
        ventas_necesarias=ventas,
        clientas_necesarias=clientas,
        ventas_por_semana=un_decimal(ventas / SEMANAS_POR_MES),
        ventas_por_dia=un_decimal(ventas / dias_que_abre) if dias_que_abre > 0 else Decimal(ventas),
        ticket_promedio=ticket,
        mejor_mes=mejor_mes,
        veredicto=veredicto,
        explicacion=explicacion,
    )


def recuperar_dormidas(
    dormidas: int,
    vuelven: int,
    compra_mensual_promedio: Decimal,
    margen_pct: Decimal,
    proporcion_sin_iva: Decimal,
) -> RecuperarDormidas:
    vuelven = min(vuelven, dormidas)
    al_mes = pesos(compra_mensual_promedio * vuelven)
    ganancia = pesos(ganancia_de(al_mes * 12, margen_pct, proporcion_sin_iva))
    return RecuperarDormidas(
        dormidas=dormidas,
        vuelven=vuelven,
        venden_al_mes=al_mes,
        venden_al_anio=al_mes * 12,
        ganancia_al_anio=ganancia,
        puedes_gastar_hasta=pesos(ganancia * PORCION_PARA_RECUPERAR),
    )


def _opcion(nombre: str, pedido: Decimal, flete_pct: Decimal, dias: int) -> OpcionProveedor:
    costo = pesos(pedido * (1 + flete_pct / CIEN))
    # Mientras llega el pedido se sigue vendiendo: hay que tener comprado lo de esos días
    seguridad = pesos(pedido / DIAS_POR_MES * dias)
    return OpcionProveedor(
        nombre=nombre,
        costo_con_flete=costo,
        dias_entrega=dias,
        stock_de_seguridad=seguridad,
        costo_real=costo + seguridad,
    )


def comparar_proveedor(
    pedido_mensual: Decimal,
    actual_nombre: str,
    actual_flete_pct: Decimal,
    actual_dias: int,
    descuento_pct: Decimal,
    otro_flete_pct: Decimal,
    otro_dias: int,
) -> CompararProveedor:
    actual = _opcion(actual_nombre, pedido_mensual, actual_flete_pct, actual_dias)
    otro = _opcion(
        "El otro", pedido_mensual * (1 - descuento_pct / CIEN), otro_flete_pct, otro_dias
    )
    ahorro = actual.costo_con_flete - otro.costo_con_flete
    capital = otro.stock_de_seguridad - actual.stock_de_seguridad
    meses = un_decimal(capital / ahorro) if ahorro > 0 and capital > 0 else None
    if ahorro <= 0:
        veredicto = Veredicto.NO_CONVIENE
        explicacion = "Con el flete incluido no sale más barato."
    elif capital <= 0:
        veredicto = Veredicto.CONVIENE
        explicacion = "Es más barato y no obliga a tener más mercancía parada."
    elif meses is not None and meses <= MESES_MAXIMOS_PARA_RECUPERAR:
        veredicto = Veredicto.CONVIENE
        explicacion = f"El ahorro paga la mercancía extra que hay que tener en {meses} meses."
    else:
        veredicto = Veredicto.NO_CONVIENE
        explicacion = (
            f"Ahorras {pesos(ahorro)} al mes, pero por demorarse hay que tener "
            f"{pesos(capital)} más de mercancía parada: tardarías {meses} meses en recuperarlo."
        )
    return CompararProveedor(
        pedido_mensual_al_costo=pesos(pedido_mensual),
        actual=actual,
        otro=otro,
        ahorro_mensual=ahorro,
        capital_extra=capital,
        meses_para_recuperar=meses,
        veredicto=veredicto,
        explicacion=explicacion,
    )


def suben_los_costos(
    aumento_pct: Decimal, margen_pct: Decimal, venta_mensual: Decimal, proporcion_sin_iva: Decimal
) -> SubenLosCostos:
    """Si el costo sube p, la parte del precio que era costo (1 - margen) sube p.

    Para ganar los mismos pesos basta subir el precio en (1 - margen) * p; para mantener
    el mismo porcentaje de margen hay que subirlo p completo.
    """
    m = margen_pct / CIEN
    p = aumento_pct / CIEN
    nuevo = 1 - (1 - m) * (1 + p)
    base = venta_mensual * proporcion_sin_iva
    actual_ganancia = pesos(base * m)
    nueva_ganancia = pesos(base * nuevo)
    return SubenLosCostos(
        aumento_pct=aumento_pct,
        margen_actual_pct=margen_pct,
        margen_nuevo_pct=un_decimal(nuevo * CIEN),
        ganancia_mes_actual=actual_ganancia,
        ganancia_mes_nueva=nueva_ganancia,
        pierdes_al_mes=actual_ganancia - nueva_ganancia,
        subir_para_misma_ganancia_pct=un_decimal((1 - m) * p * CIEN),
        subir_para_mismo_margen_pct=un_decimal(aumento_pct),
    )


def cuota_fija(monto: Decimal, interes_mensual_pct: Decimal, meses: int) -> Decimal:
    """Cuota de un crédito con cuotas iguales (sistema francés, el de los bancos)."""
    i = float(interes_mensual_pct / CIEN)
    if i == 0:
        return pesos(monto / meses)
    return pesos(float(monto) * i / (1 - (1 + i) ** -meses))


def pedir_prestado(
    monto: Decimal,
    interes_mensual_pct: Decimal,
    meses: int,
    margen_pct: Decimal,
    vueltas: int = 1,
) -> PedirPrestado:
    """Lo que deja prestar para comprar mercancía.

    El préstamo compra mercancía al costo: cada peso de costo se vende a 1 / (1 - margen),
    así que deja margen / (1 - margen) de ganancia por cada vez que esa mercancía se vende.
    """
    m = margen_pct / CIEN
    genera = pesos(monto * m / (1 - m) * vueltas) if m < 1 else Decimal(0)
    cuota = cuota_fija(monto, interes_mensual_pct, meses)
    intereses = cuota * meses - monto
    te_queda = genera - intereses
    return PedirPrestado(
        monto=monto,
        interes_mensual_pct=interes_mensual_pct,
        meses=meses,
        cuota=cuota,
        intereses=intereses,
        genera=genera,
        te_queda=te_queda,
        interes_maximo_pct=_interes_maximo(monto, meses, genera),
        veredicto=Veredicto.CONVIENE if te_queda > 0 else Veredicto.NO_CONVIENE,
    )


def _interes_maximo(monto: Decimal, meses: int, genera: Decimal) -> Decimal | None:
    """El interés con el que los intereses se comen toda la ganancia (por bisección)."""
    if genera <= 0:
        return None
    bajo, alto = Decimal(0), Decimal(100)
    if cuota_fija(monto, alto, meses) * meses - monto < genera:
        return None
    for _ in range(40):
        medio = (bajo + alto) / 2
        if cuota_fija(monto, medio, meses) * meses - monto < genera:
            bajo = medio
        else:
            alto = medio
    return bajo.quantize(Decimal("0.01"), ROUND_FLOOR)

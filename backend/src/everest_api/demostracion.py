"""Negocio de demostración completo: unos 14 meses de operación de Everest.

Uso, desde `backend` y sobre una base vacía (por ejemplo, una rama «demo» de Neon):

    uv run python -m everest_api.demostracion             # carga el archivo ya simulado
    uv run python -m everest_api.demostracion --simular   # simula contra la base (lento)

La simulación pasa por los mismos servicios que usa la aplicación (ventas, abonos,
compras, pagos, gastos, devoluciones, ajustes), así el costo PEPS, el kardex, la cartera y
la bitácora cuadran como en la operación real. Para fechar el pasado se congela el reloj en
cada momento simulado. Son unas 26.000 consultas: contra una base en la nube toma más de
media hora, así que el resultado se guarda en `demostracion.json.gz` y se carga con COPY en
segundos. Los nombres, documentos y celulares son ficticios.
"""

import base64
import gzip
import heapq
import json
import math
import random
import sys
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from functools import partial
from getpass import getpass
from pathlib import Path
from typing import Any, cast
from zoneinfo import ZoneInfo

from freezegun import freeze_time
from freezegun.api import FrozenDateTimeFactory
from pydantic import ValidationError
from sqlalchemy import DateTime, event, func, inspect, select, text
from sqlalchemy.orm import Session

from everest_api.core import contrasenas
from everest_api.core.base_datos import SesionLocal
from everest_api.core.errores import ErrorDeNegocio
from everest_api.core.seguridad import hashear_contrasena
from everest_api.core.tipos import MedioPago
from everest_api.modelos import Base
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.cartera import servicio as cartera
from everest_api.modulos.cartera.esquemas import AbonoCrear
from everest_api.modulos.catalogo import servicio as catalogo
from everest_api.modulos.catalogo.esquemas import (
    CategoriaCrear,
    ProductoCrear,
    VarianteActualizar,
    VarianteCrear,
)
from everest_api.modulos.catalogo.modelos import Variante
from everest_api.modulos.clientes import servicio as clientes
from everest_api.modulos.clientes.esquemas import ClienteCrear
from everest_api.modulos.compras import ordenes, pagar
from everest_api.modulos.compras import servicio as compras
from everest_api.modulos.compras.esquemas import (
    CompraCrear,
    ItemCompraCrear,
    ItemOrdenCrear,
    ItemRecibido,
    OrdenCrear,
    PagoProveedorCrear,
    RecepcionCrear,
)
from everest_api.modulos.compras.modelos import FormaPagoCompra
from everest_api.modulos.gastos import servicio as gastos
from everest_api.modulos.gastos.esquemas import (
    CategoriaGastoCrear,
    GastoCrear,
    GastoFijoCrear,
    LineaPresupuesto,
    PresupuestoMes,
)
from everest_api.modulos.gastos.modelos import GrupoGasto
from everest_api.modulos.inventario.ajustes import registrar_ajuste
from everest_api.modulos.inventario.esquemas import AjusteCrear, TipoAjuste
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.nucleo.modelos import Empresa, Permiso, Rol, Usuario
from everest_api.modulos.nucleo.permisos import PERMISOS
from everest_api.modulos.proyecciones import modelo as proyecciones
from everest_api.modulos.proyecciones.esquemas import SupuestosActualizar
from everest_api.modulos.terceros import servicio as terceros
from everest_api.modulos.terceros.esquemas import NotaCrear, ProveedorCrear
from everest_api.modulos.terceros.modelos import TipoDocumento
from everest_api.modulos.ventas import devoluciones
from everest_api.modulos.ventas import servicio as ventas
from everest_api.modulos.ventas.esquemas import (
    DevolucionVentaCrear,
    ItemDevolucionVentaCrear,
    ItemVentaCrear,
    PagoCrear,
    Reintegro,
    VentaCrear,
)
from everest_api.modulos.ventas.modelos import FormaPago
from everest_api.semilla import crear_base

BOGOTA = ZoneInfo("America/Bogota")
ARCHIVO = Path(__file__).parent / "core" / "datos" / "demostracion.json.gz"
# Quien opera la simulación; al cargar se cambia por el correo del administrador real
CORREO_SIMULADO = "administracion@everest.demo"
# Las migraciones ya los traen completos y no cambian
SIN_EXPORTAR = {"departamentos", "municipios"}
MESES_DE_HISTORIA = 14
# Comercio textil del hogar: bajo en enero, picos en mayo y diciembre
TEMPORADA = (0.67, 0.77, 0.93, 0.77, 1.03, 0.98, 0.87, 1.03, 1.05, 1.13, 1.23, 1.54)
VENTAS_POR_DIA = 1.55
CRECIMIENTO_MENSUAL = 0.018

# --- Catálogo ---------------------------------------------------------------------

CATEGORIAS = [
    ("Sábanas", "SAB"),
    ("Edredones y duvets", "EDR"),
    ("Cobijas", "COB"),
    ("Almohadas y protectores", "ALM"),
    ("Toallas", "TOA"),
    ("Decoración", "DEC"),
]

# (categoría, código, nombre, proveedor, popularidad, [(atributos, precio, costo)])
PRODUCTOS: list[tuple[str, str, str, str, float, list[tuple[dict[str, str], int, int]]]] = [
    ("SAB", "SAB-001", "Juego de sábanas 180 hilos", "Samytex", 9, [
        ({"tamano": "Doble", "color": "Azul"}, 89000, 52000),
        ({"tamano": "Doble", "color": "Blanco"}, 89000, 52000),
        ({"tamano": "Doble", "color": "Gris"}, 89000, 52000),
        ({"tamano": "Queen", "color": "Gris"}, 109000, 64000),
        ({"tamano": "Queen", "color": "Blanco"}, 109000, 64000),
    ]),
    ("SAB", "SAB-002", "Juego de sábanas algodón premium", "Cannon", 4, [
        ({"tamano": "Queen", "color": "Beige"}, 189000, 118000),
        ({"tamano": "King", "color": "Blanco"}, 219000, 137000),
    ]),
    ("SAB", "SAB-003", "Sábanas infantiles estampadas", "Samytex", 3, [
        ({"tamano": "Sencilla", "estampado": "Unicornios"}, 69000, 39000),
        ({"tamano": "Sencilla", "estampado": "Carros"}, 69000, 39000),
    ]),
    ("EDR", "EDR-001", "Edredón doble faz", "Edredona", 7, [
        ({"tamano": "Doble", "color": "Vino"}, 159000, 95000),
        ({"tamano": "Doble", "color": "Gris"}, 159000, 95000),
        ({"tamano": "Queen", "color": "Azul"}, 179000, 108000),
    ]),
    ("EDR", "EDR-002", "Duvet de plumón sintético", "Edredona", 4, [
        ({"tamano": "Doble", "color": "Blanco"}, 239000, 150000),
        ({"tamano": "King", "color": "Blanco"}, 289000, 182000),
    ]),
    ("EDR", "EDR-003", "Cubrelecho acolchado", "Samytex", 4, [
        ({"tamano": "Doble", "color": "Beige"}, 129000, 76000),
        ({"tamano": "Doble", "color": "Terracota"}, 129000, 76000),
    ]),
    ("COB", "COB-001", "Cobija ovejera", "Samytex", 8, [
        ({"tamano": "Doble", "color": "Café"}, 99000, 58000),
        ({"tamano": "Doble", "color": "Gris"}, 99000, 58000),
        ({"tamano": "Queen", "color": "Café"}, 119000, 70000),
    ]),
    ("COB", "COB-002", "Cobija flannel", "Samytex", 6, [
        ({"tamano": "Sencilla", "color": "Azul"}, 49000, 27000),
        ({"tamano": "Sencilla", "color": "Rosa"}, 49000, 27000),
        ({"tamano": "Doble", "color": "Gris"}, 65000, 37000),
    ]),
    ("COB", "COB-003", "Cobija térmica premium", "Edredona", 3, [
        ({"tamano": "Queen", "color": "Vino"}, 169000, 101000),
    ]),
    ("ALM", "ALM-001", "Almohada fibra siliconada", "Samytex", 8, [
        ({"tamano": "Estándar"}, 35000, 18000),
        ({"tamano": "Queen"}, 45000, 24000),
    ]),
    ("ALM", "ALM-002", "Almohada viscoelástica", "Cannon", 3, [
        ({"tamano": "Estándar"}, 89000, 53000),
    ]),
    ("ALM", "ALM-003", "Protector de colchón impermeable", "Edredona", 4, [
        ({"tamano": "Doble"}, 79000, 45000),
        ({"tamano": "Queen"}, 89000, 52000),
    ]),
    ("TOA", "TOA-001", "Toalla de baño", "Cannon", 6, [
        ({"color": "Blanco"}, 45000, 26000),
        ({"color": "Azul"}, 45000, 26000),
        ({"color": "Gris"}, 45000, 26000),
    ]),
    ("TOA", "TOA-002", "Juego de toallas x3", "Cannon", 3, [
        ({"color": "Blanco"}, 119000, 71000),
    ]),
    ("DEC", "DEC-001", "Cojín decorativo", "Samytex", 3, [
        ({"color": "Mostaza"}, 29000, 15000),
        ({"color": "Verde oliva"}, 29000, 15000),
    ]),
    ("DEC", "DEC-002", "Cortina blackout 1,40 x 2,20", "Samytex", 2, [
        ({"color": "Gris"}, 99000, 59000),
        ({"color": "Beige"}, 99000, 59000),
    ]),
]  # fmt: skip

# Lo que más se vende en frío y en diciembre: cobijas y edredones
CATEGORIAS_DE_FRIO = {"COB", "EDR"}

# (nombre, NIT, celular, dirección, días de crédito, forma de compra, días de entrega)
PROVEEDORES = [
    ("Samytex", "900481236-5", "3105551234", "Cra. 10 # 10-20, San Victorino", 15, "ORDEN", 6),
    ("Edredona", "901377842-1", "3124449876", "Calle 22 Sur # 68-15, Normandía", 0, "DIRECTA", 0),
    ("Cannon", "860002578-3", "3016667788", "Av. Américas # 50-12", 30, "DIRECTA", 0),
]

# --- Clientes ---------------------------------------------------------------------

NOMBRES = (
    "Marta Lucía", "Luz Dary", "Carmen Rosa", "Blanca Inés", "Gloria Esperanza", "Rosa Elena",
    "Ana María", "Patricia", "Yaneth", "Sandra Milena", "Claudia Patricia", "Diana Marcela",
    "Martha Cecilia", "Luz Marina", "Nubia", "Flor Alba", "María Teresa", "Edilma", "Olga Lucía",
    "Aura Rosa", "Leidy Johana", "Yolanda", "Carolina", "Andrea", "Marleny", "Gladys",
    "José Antonio", "Luis Eduardo", "Carlos Arturo", "Jorge Enrique", "Pedro Pablo", "Fabio",
    "Hernando", "Wilson", "Édgar", "Germán", "Ricardo", "Álvaro", "Nelson", "Orlando",
)  # fmt: skip
APELLIDOS = (
    "Gómez", "Rodríguez", "Pérez", "Suárez", "Cárdenas", "Barrera", "Niño", "Ochoa", "Leal",
    "Carreño", "Pinzón", "Rincón", "Torres", "Ramírez", "Vargas", "Castellanos", "Bautista",
    "Sandoval", "Cely", "Mojica", "Rojas", "Duarte", "Vega", "Correa", "Puentes", "Ibáñez",
    "Galvis", "Arenas", "Montañez", "Corredor", "Fonseca", "Salcedo", "Moreno", "Parra",
)  # fmt: skip
# (municipio, peso): la mayoría de Chiscas y la provincia de Norte y Gutiérrez
MUNICIPIOS = [
    ("15180", 52), ("15248", 6), ("15317", 5), ("15522", 4), ("15244", 5), ("15332", 4),
    ("15673", 3), ("15183", 3), ("15403", 2), ("68147", 3), ("15753", 3), ("15238", 2),
    ("15001", 4), ("11001", 3), ("68432", 1),
]  # fmt: skip
CANALES = [("Local", 55), ("WhatsApp", 20), ("Referido", 15), ("Instagram", 10)]


@dataclass
class Cliente:
    id: uuid.UUID
    perfil: str  # PUNTUAL, NORMAL, LENTO, MOROSO
    peso: float
    cupo: int
    activo_desde: datetime
    abandona: datetime | None


# --- Gastos -----------------------------------------------------------------------

# Las ocho primeras las crean las migraciones; se agregan las que faltan
CATEGORIAS_GASTO = [
    ("Arriendo del local", GrupoGasto.ADMINISTRATIVO),
    ("Servicios", GrupoGasto.ADMINISTRATIVO),
    ("Sueldos", GrupoGasto.ADMINISTRATIVO),
    ("Transporte y domicilios", GrupoGasto.OPERATIVO),
    ("Empaques y bolsas", GrupoGasto.OPERATIVO),
    ("Publicidad", GrupoGasto.MARKETING),
    ("Bancarios", GrupoGasto.FINANCIERO),
    ("Otros", GrupoGasto.EXTRAORDINARIO),
    ("Internet y telefonía", GrupoGasto.ADMINISTRATIVO),
    ("Papelería y oficina", GrupoGasto.ADMINISTRATIVO),
]
# (descripción, categoría, beneficiario, valor, día, medio)
FIJOS = [
    (
        "Arriendo del local",
        "Arriendo del local",
        "Inmobiliaria Chiscas",
        450000,
        5,
        "TRANSFERENCIA",
    ),
    ("Sueldo de la vendedora", "Sueldos", "Camila Torres", 900000, 28, "NEQUI"),
    ("Energía, agua y aseo", "Servicios", "EBSA y EMSOCHISCAS", 168000, 15, "EFECTIVO"),
    ("Plan de internet y celular", "Internet y telefonía", "Claro", 75000, 10, "TRANSFERENCIA"),
    ("Campaña mensual en Meta Ads", "Publicidad", "Meta Platforms", 100000, 2, "TRANSFERENCIA"),
]
# (descripción, categoría, beneficiario, mínimo, máximo, veces al mes)
VARIABLES = [
    ("Bolsas y papel de seda", "Empaques y bolsas", "Distribuidora El Cocuy", 35000, 70000, 1.0),
    (
        "Envío de mercancía a clientes",
        "Transporte y domicilios",
        "Cootransboyacá",
        18000,
        45000,
        2.0,
    ),
    ("Papelería y tinta", "Papelería y oficina", "Papelería Central", 15000, 40000, 0.6),
    ("Cuota de manejo y transferencias", "Bancarios", "Bancolombia", 12000, 22000, 1.0),
    ("Volantes y tarjetas", "Publicidad", "Litografía Soatá", 60000, 120000, 0.25),
    (
        "Arreglo de vitrina",
        "Otros",
        "Ferretería Chiscas",
        40000,
        150000,
        0.15,
    ),
]


# --- Reloj y utilidades -----------------------------------------------------------


def _local(dia: date, hora: float) -> datetime:
    h = int(hora)
    m = int((hora - h) * 60)
    return datetime.combine(dia, time(h, m), tzinfo=BOGOTA).astimezone(UTC)


def _poisson(azar: random.Random, media: float) -> int:
    limite, k, p = math.exp(-media), 0, 1.0
    while True:
        p *= azar.random()
        if p <= limite:
            return k
        k += 1


def _elegir[T](azar: random.Random, opciones: list[tuple[T, float]]) -> T:
    return azar.choices([o for o, _ in opciones], weights=[p for _, p in opciones])[0]


def _fechar_lo_nuevo(sesion: Session) -> None:
    """Las columnas que llena la base (creado_en, generado_en...) toman la hora simulada."""

    @event.listens_for(sesion, "before_flush")
    def _antes(s: Session, *_: object) -> None:
        ahora = datetime.now(UTC)
        for objeto in s.new:
            for propiedad in inspect(objeto).mapper.column_attrs:
                columna = propiedad.columns[0]
                if (
                    columna.server_default is not None
                    and isinstance(columna.type, DateTime)
                    and getattr(objeto, propiedad.key, None) is None
                ):
                    setattr(objeto, propiedad.key, ahora)


@dataclass(order=True)
class Evento:
    momento: datetime
    orden: int
    accion: Callable[[], None] = field(compare=False)


@dataclass
class Simulacion:
    sesion: Session
    reloj: FrozenDateTimeFactory
    azar: random.Random
    sede: uuid.UUID
    admin: UsuarioActual
    vendedora: UsuarioActual
    proveedores: dict[str, uuid.UUID] = field(default_factory=dict)
    variantes: dict[str, list[tuple[uuid.UUID, int, int]]] = field(default_factory=dict)
    producto_proveedor: dict[str, str] = field(default_factory=dict)
    producto_categoria: dict[str, str] = field(default_factory=dict)
    popularidad: dict[str, float] = field(default_factory=dict)
    costos: dict[uuid.UUID, int] = field(default_factory=dict)
    clientes: list[Cliente] = field(default_factory=list)
    categorias_gasto: dict[str, uuid.UUID] = field(default_factory=dict)
    fijos: dict[str, uuid.UUID] = field(default_factory=dict)
    pendientes: list[Evento] = field(default_factory=list)
    en_camino: dict[uuid.UUID, int] = field(default_factory=dict)
    contador: Iterator[int] = field(default_factory=lambda: iter(range(10**9)))
    cuentas: dict[str, int] = field(default_factory=dict)

    # --- Infraestructura ----------------------------------------------------------

    def ir_a(self, momento: datetime) -> None:
        self.reloj.move_to(momento.astimezone(UTC).replace(tzinfo=None))

    def hacer(self, nombre: str, funcion: Callable[[], Any]) -> Any:
        try:
            resultado = funcion()
        except ErrorDeNegocio, ValidationError:
            self.sesion.rollback()
            self.cuentas[f"{nombre} rechazadas"] = self.cuentas.get(f"{nombre} rechazadas", 0) + 1
            return None
        self.cuentas[nombre] = self.cuentas.get(nombre, 0) + 1
        return resultado

    def programar(self, momento: datetime, accion: Callable[[], None]) -> None:
        heapq.heappush(self.pendientes, Evento(momento, next(self.contador), accion))

    def correr_pendientes(self, hasta: datetime) -> None:
        while self.pendientes and self.pendientes[0].momento <= hasta:
            evento = heapq.heappop(self.pendientes)
            self.ir_a(evento.momento)
            evento.accion()

    def existencias(self) -> dict[uuid.UUID, int]:
        filas = self.sesion.execute(
            select(Lote.variante_id, func.sum(Lote.cantidad_disponible))
            .where(Lote.sede_id == self.sede)
            .group_by(Lote.variante_id)
        ).all()
        return {v: int(c or 0) for v, c in filas}

    # --- Catálogo, terceros y gastos ----------------------------------------------

    def montar(self) -> None:
        empresa = self.sesion.scalars(select(Empresa)).one()
        empresa.nit = "1052381234-5"
        empresa.direccion = "Calle 4 # 3-15, Barrio Centro"
        empresa.ciudad = "Chiscas, Boyacá"
        empresa.telefono = "3105550000"
        empresa.correo = "everest.dhome@gmail.com"
        empresa.correo_contador = "contadora.demo@estudio.co"
        empresa.meta_ventas_mensual = Decimal(10_000_000)
        self.sesion.commit()

        categorias = {}
        for nombre, prefijo in CATEGORIAS:
            c = catalogo.crear_categoria(
                self.sesion, CategoriaCrear(nombre=nombre, prefijo=prefijo)
            )
            categorias[prefijo] = c.id
        for nombre, nit, celular, direccion, dias, _, _ in PROVEEDORES:
            p = terceros.crear_proveedor(
                self.sesion,
                ProveedorCrear(
                    nombre=nombre,
                    tipo_documento=TipoDocumento.NIT,
                    numero_documento=nit,
                    celular=celular,
                    direccion=direccion,
                    municipio_codigo="11001",
                    dias_credito=dias,
                ),
                self.admin,
            )
            self.proveedores[nombre] = p.id
        terceros.agregar_nota(
            self.sesion,
            terceros.obtener_proveedor(self.sesion, self.proveedores["Samytex"]),
            NotaCrear(texto="Despacha martes y viernes por Cootransboyacá. Cobra 50 % al envío."),
            self.admin,
        )
        for prefijo, codigo, nombre, proveedor, popularidad, variantes in PRODUCTOS:
            producto = catalogo.crear_producto(
                self.sesion,
                ProductoCrear(
                    codigo=codigo,
                    nombre=nombre,
                    categoria_id=categorias[prefijo],
                    marca=proveedor,
                    variantes=[
                        VarianteCrear(atributos=a, precio_venta=Decimal(p), stock_minimo=3)
                        for a, p, _ in variantes
                    ],
                ),
                self.admin,
            )
            ids = sorted(
                self.sesion.scalars(select(Variante).where(Variante.producto_id == producto.id)),
                key=lambda v: v.sku,
            )
            self.variantes[codigo] = [
                (v.id, precio, costo) for v, (_, precio, costo) in zip(ids, variantes, strict=True)
            ]
            for v, (_, _, costo) in zip(ids, variantes, strict=True):
                self.costos[v.id] = costo
            self.producto_proveedor[codigo] = proveedor
            self.producto_categoria[codigo] = prefijo
            self.popularidad[codigo] = popularidad

        # Las migraciones traen categorías de gasto: se usan y se agregan las que falten
        existentes = {c.nombre: c.id for c in gastos.listar_categorias(self.sesion)}
        for nombre, grupo in CATEGORIAS_GASTO:
            if nombre not in existentes:
                del_gasto = gastos.crear_categoria(
                    self.sesion, CategoriaGastoCrear(nombre=nombre, grupo=grupo)
                )
                existentes[nombre] = del_gasto.id
            self.categorias_gasto[nombre] = existentes[nombre]
        for descripcion, categoria, beneficiario, valor, dia, medio in FIJOS:
            f = gastos.crear_fijo(
                self.sesion,
                GastoFijoCrear(
                    descripcion=descripcion,
                    categoria_id=self.categorias_gasto[categoria],
                    beneficiario=beneficiario,
                    valor=Decimal(valor),
                    dia_del_mes=dia,
                    medio_pago=MedioPago(medio),
                ),
                self.admin,
            )
            self.fijos[descripcion] = f.id

    def saldo_inicial(self) -> None:
        for codigo, variantes in self.variantes.items():
            for variante, _, costo in variantes:
                cantidad = int(self.popularidad[codigo] * 1.2) + self.azar.randint(2, 6)
                datos = AjusteCrear(
                    sede_id=self.sede,
                    variante_id=variante,
                    tipo=TipoAjuste.SALDO_INICIAL,
                    cantidad=cantidad,
                    costo_unitario=Decimal(costo),
                    motivo="Inventario inicial contado al empezar a usar el sistema",
                )
                self.hacer(
                    "Ajustes de inventario",
                    partial(registrar_ajuste, self.sesion, datos, self.admin),
                )

    # --- Clientes -----------------------------------------------------------------

    def cliente_nuevo(self) -> Cliente | None:
        a = self.azar
        nombre = f"{a.choice(NOMBRES)} {a.choice(APELLIDOS)} {a.choice(APELLIDOS)}"
        perfil = _elegir(a, [("PUNTUAL", 45), ("NORMAL", 30), ("LENTO", 17), ("MOROSO", 8)])
        cupo = _elegir(a, [(0, 35), (300000, 25), (500000, 25), (800000, 10), (1200000, 5)])
        datos = ClienteCrear(
            nombre=nombre,
            celular=f"3{a.choice('012')}{a.randint(10_000_000, 99_999_999)}",
            municipio_codigo=_elegir(a, [(m, float(p)) for m, p in MUNICIPIOS]),
            tipo_documento=TipoDocumento.CC,
            numero_documento=str(a.randint(1_000_000, 1_099_999_999)),
            canal_origen=_elegir(a, [(c, float(p)) for c, p in CANALES]),
            autoriza_tratamiento_datos=a.random() < 0.85,
            cupo_credito=Decimal(cupo) if cupo else None,
            dias_credito=30,
        )
        tercero = self.hacer(
            "Clientes", lambda: clientes.crear_cliente(self.sesion, datos, self.vendedora)
        )
        if tercero is None:
            return None
        ahora = datetime.now(UTC).replace(tzinfo=UTC)
        cliente = Cliente(
            id=tercero.id,
            perfil=perfil,
            peso=a.choice([0.4, 0.7, 1.0, 1.0, 1.6, 2.5]),
            cupo=cupo,
            activo_desde=ahora,
            # Algunos dejan de comprar: así aparecen clientes en riesgo y perdidos
            abandona=ahora + timedelta(days=a.randint(60, 300)) if a.random() < 0.3 else None,
        )
        self.clientes.append(cliente)
        return cliente

    def elegir_cliente(self, momento: datetime, nuevos: float) -> Cliente | None:
        vigentes = [c for c in self.clientes if c.abandona is None or c.abandona > momento]
        if not vigentes or self.azar.random() < nuevos:
            return self.cliente_nuevo()
        return self.azar.choices(vigentes, weights=[c.peso for c in vigentes])[0]

    # --- Ventas, abonos y devoluciones --------------------------------------------

    def productos_del_mes(self, mes: int) -> list[tuple[str, float]]:
        frio = 1.6 if mes in (6, 7, 11, 12) else 1.0
        return [
            (c, p * (frio if self.producto_categoria[c] in CATEGORIAS_DE_FRIO else 1.0))
            for c, p in self.popularidad.items()
        ]

    def vender(self, momento: datetime, nuevos: float) -> None:
        a = self.azar
        cliente = self.elegir_cliente(momento, nuevos)
        if cliente is None:
            return
        stock = self.existencias()
        lineas: dict[uuid.UUID, int] = {}
        for _ in range(_elegir(a, [(1, 62), (2, 27), (3, 11)])):
            codigo = _elegir(a, self.productos_del_mes(momento.astimezone(BOGOTA).month))
            con_stock = [(v, p) for v, p, _ in self.variantes[codigo] if stock.get(v, 0) > 0]
            if not con_stock:
                continue
            variante, _ = a.choice(con_stock)
            cantidad = 2 if codigo.startswith(("ALM", "TOA", "DEC")) and a.random() < 0.3 else 1
            lineas[variante] = min(lineas.get(variante, 0) + cantidad, stock[variante])
        if not lineas:
            self.cuentas["Ventas sin existencias"] = (
                self.cuentas.get("Ventas sin existencias", 0) + 1
            )
            return
        descuento = a.choice([5, 10]) if a.random() < 0.15 else 0
        items = [
            ItemVentaCrear(variante_id=v, cantidad=c, descuento_pct=Decimal(descuento))
            for v, c in lineas.items()
        ]
        precios = {v: p for vs in self.variantes.values() for v, p, _ in vs}
        total = sum(precios[v] * c for v, c in lineas.items()) * (100 - descuento) // 100
        credito = cliente.cupo > 0 and a.random() < 0.38
        if credito:
            abono_inicial = round(total * a.choice([0.3, 0.4, 0.5]), -3) if a.random() < 0.4 else 0
            datos = VentaCrear(
                sede_id=self.sede,
                cliente_id=cliente.id,
                forma_pago=FormaPago.CREDITO,
                pagos=[PagoCrear(medio_pago=MedioPago.EFECTIVO, valor=Decimal(abono_inicial))]
                if abono_inicial
                else None,
                items=items,
            )
        else:
            medio = _elegir(
                a,
                [("EFECTIVO", 45.0), ("NEQUI", 30.0), ("DAVIPLATA", 15.0), ("TRANSFERENCIA", 10.0)],
            )
            dividido = a.random() < 0.08 and total > 60000
            datos = VentaCrear(
                sede_id=self.sede,
                cliente_id=cliente.id,
                forma_pago=FormaPago.CONTADO,
                medio_pago=None if dividido else MedioPago(medio),
                pagos=[
                    PagoCrear(medio_pago=MedioPago.EFECTIVO, valor=Decimal(total // 2)),
                    PagoCrear(medio_pago=MedioPago.NEQUI, valor=Decimal(total - total // 2)),
                ]
                if dividido
                else None,
                items=items,
            )
        actor = self.vendedora if a.random() < 0.7 else self.admin
        resultado = self.hacer(
            "Ventas", lambda: ventas.registrar_venta(self.sesion, datos, str(uuid.uuid4()), actor)
        )
        if resultado is None:
            return
        venta, _ = resultado
        if credito:
            self.planear_abonos(cliente, momento, int(venta.total))
        elif a.random() < 0.004:
            self.programar(momento + timedelta(minutes=50), partial(self.anular, venta.id))
        if a.random() < 0.012:
            dias = a.randint(2, 8)
            variante = next(iter(lineas))
            self.programar(
                momento + timedelta(days=dias, hours=1),
                partial(self.devolver, venta.id, variante, credito),
            )

    def planear_abonos(self, cliente: Cliente, momento: datetime, total: int) -> None:
        a = self.azar
        plan = {
            "PUNTUAL": (a.randint(1, 2), 6, 16, 1.0),
            "NORMAL": (a.randint(2, 3), 12, 40, 1.0),
            "LENTO": (a.randint(2, 4), 25, 80, 1.0),
            "MOROSO": (1, 20, 45, a.choice([0.2, 0.3, 0.4])),
        }[cliente.perfil]
        partes, desde, hasta, fraccion = plan
        por_pagar = int(total * fraccion)
        dias = sorted(a.randint(desde, hasta) for _ in range(partes))
        for i, d in enumerate(dias):
            valor = por_pagar // partes if i < partes - 1 else por_pagar - por_pagar // partes * i
            cuando = momento + timedelta(days=d, hours=a.uniform(-3, 3))
            self.programar(cuando, partial(self.abonar, cliente.id, valor))

    def abonar(self, cliente: uuid.UUID, valor: int) -> None:
        debe = int(cartera.deuda(self.sesion, cliente))
        # Los clientes abonan en miles redondos y no dejan saldos menores a $5.000.
        valor = min(round(valor, -3), debe)
        if debe - valor < 5000:
            valor = debe
        if valor <= 0:
            return
        datos = AbonoCrear(
            cliente_id=cliente,
            valor=Decimal(valor),
            medio_pago=MedioPago(
                _elegir(self.azar, [("EFECTIVO", 50.0), ("NEQUI", 35.0), ("DAVIPLATA", 15.0)])
            ),
        )
        actor = self.vendedora if self.azar.random() < 0.6 else self.admin
        self.hacer(
            "Abonos", lambda: cartera.registrar_abono(self.sesion, datos, str(uuid.uuid4()), actor)
        )

    def devolver(self, venta: uuid.UUID, variante: uuid.UUID, credito: bool) -> None:
        motivo = self.azar.choice(
            [
                "La medida no corresponde a la cama del cliente",
                "Defecto de costura detectado por el cliente",
                "Cambio de color solicitado por el cliente",
            ]
        )
        datos = DevolucionVentaCrear(
            motivo=motivo, items=[ItemDevolucionVentaCrear(variante_id=variante, cantidad=1)]
        )
        self.hacer(
            "Devoluciones", lambda: devoluciones.devolver(self.sesion, venta, datos, self.admin)
        )

    def anular(self, venta: uuid.UUID) -> None:
        datos = Reintegro(motivo="Venta registrada por error: se repitió el registro")
        self.hacer(
            "Anulaciones", lambda: devoluciones.anular(self.sesion, venta, datos, self.admin)
        )

    # --- Compras y pagos a proveedores --------------------------------------------

    def reponer(self, momento: datetime) -> None:
        """Lunes y jueves: lo que está por debajo del objetivo se pide a su proveedor."""
        a = self.azar
        mes = momento.astimezone(BOGOTA).month
        # Se compra pensando en el mes siguiente: antes de diciembre se llena la bodega
        siguiente = TEMPORADA[mes % 12]
        stock = self.existencias()
        por_proveedor: dict[str, list[tuple[uuid.UUID, int]]] = {}
        for codigo, variantes in self.variantes.items():
            objetivo = max(4, round(self.popularidad[codigo] * 0.9 * siguiente * 1.6))
            for variante, _, _ in variantes:
                hay = stock.get(variante, 0) + self.en_camino.get(variante, 0)
                if hay <= objetivo * 0.45:
                    pedir = objetivo - hay + a.randint(0, 2)
                    por_proveedor.setdefault(self.producto_proveedor[codigo], []).append(
                        (variante, pedir)
                    )
        for nombre, lineas in por_proveedor.items():
            _, _, _, _, dias, forma, entrega = next(p for p in PROVEEDORES if p[0] == nombre)
            if forma == "ORDEN":
                self.pedir_por_orden(nombre, lineas, momento, entrega)
            else:
                self.comprar_directo(nombre, lineas, dias)

    def _costo(self, variante: uuid.UUID) -> Decimal:
        base = self.costos[variante]
        # Los proveedores suben los precios a mitad de año
        if datetime.now(UTC) >= datetime(2026, 7, 1, tzinfo=UTC):
            base = int(round(base * 1.04, -2))
        return Decimal(base)

    def _flete(self, lineas: list[tuple[uuid.UUID, int]]) -> Decimal:
        mercancia = sum(float(self._costo(v)) * c for v, c in lineas)
        return Decimal(round(mercancia * self.azar.uniform(0.04, 0.08), -3))

    def pedir_por_orden(
        self, nombre: str, lineas: list[tuple[uuid.UUID, int]], momento: datetime, entrega: int
    ) -> None:
        datos = OrdenCrear(
            proveedor_id=self.proveedores[nombre],
            sede_id=self.sede,
            forma_pago=FormaPagoCompra.CREDITO,
            llegada_esperada=(momento + timedelta(days=entrega)).date(),
            items=[
                ItemOrdenCrear(variante_id=v, cantidad=c, costo_acordado=self._costo(v))
                for v, c in lineas
            ],
        )
        orden = self.hacer(
            "Órdenes de compra", lambda: ordenes.crear_orden(self.sesion, datos, self.admin)
        )
        if orden is None:
            return
        for v, c in lineas:
            self.en_camino[v] = self.en_camino.get(v, 0) + c
        llegada = momento + timedelta(days=entrega + self.azar.randint(-1, 2), hours=2)
        # Si la llegada cae en el futuro, la orden queda abierta: así se ve lo que está en camino
        self.programar(llegada, partial(self.recibir, orden.id, lineas))

    def recibir(self, orden: uuid.UUID, lineas: list[tuple[uuid.UUID, int]]) -> None:
        a = self.azar
        # A veces llega incompleto: la orden queda parcial
        recibidas = [(v, c if a.random() > 0.08 else max(1, c - 1)) for v, c in lineas]
        datos = RecepcionCrear(
            factura_proveedor=f"FV-{a.randint(10000, 99999)}",
            transportadora="Cootransboyacá",
            transporte=self._flete(recibidas),
            items=[
                ItemRecibido(variante_id=v, cantidad=c, costo_unitario=self._costo(v))
                for v, c in recibidas
            ],
        )
        compra = self.hacer(
            "Recepciones", lambda: ordenes.recibir(self.sesion, orden, datos, self.admin)
        )
        for v, c in lineas:
            self.en_camino[v] = max(0, self.en_camino.get(v, 0) - c)
        if compra is not None:
            self.programar_pago(compra.id, 15)
            if recibidas != lineas:
                # El faltante no llega: a los días se cierra la orden, como en la práctica
                cuando = datetime.now(UTC) + timedelta(days=a.randint(4, 8), hours=1)
                self.programar(cuando, partial(self.cerrar_orden, orden))

    def cerrar_orden(self, orden: uuid.UUID) -> None:
        motivo = "El proveedor confirmó que no despachará las unidades faltantes"
        self.hacer(
            "Órdenes cerradas", lambda: ordenes.cerrar(self.sesion, orden, motivo, self.admin)
        )

    def comprar_directo(self, nombre: str, lineas: list[tuple[uuid.UUID, int]], dias: int) -> None:
        credito = dias > 0
        datos = CompraCrear(
            proveedor_id=self.proveedores[nombre],
            sede_id=self.sede,
            forma_pago=FormaPagoCompra.CREDITO if credito else FormaPagoCompra.CONTADO,
            transporte=self._flete(lineas),
            factura_proveedor=f"FE-{self.azar.randint(1000, 9999)}",
            transportadora="Servientrega",
            items=[
                ItemCompraCrear(variante_id=v, cantidad=c, costo_unitario=self._costo(v))
                for v, c in lineas
            ],
            medio_pago_inicial=None if credito else MedioPago.TRANSFERENCIA,
        )
        compra = self.hacer(
            "Compras directas", lambda: compras.registrar_compra(self.sesion, datos, self.admin)
        )
        if compra is not None and credito:
            self.programar_pago(compra.id, dias)

    def programar_pago(self, compra: uuid.UUID, dias: int) -> None:
        retraso = self.azar.choice([0, 0, 0, 1, 3, 7])
        cuando = datetime.now(UTC).replace(tzinfo=UTC) + timedelta(days=dias + retraso, hours=1)
        self.programar(cuando, partial(self.pagar, compra))

    def pagar(self, compra: uuid.UUID) -> None:
        cuenta = pagar.cuenta_de(self.sesion, compra)
        if cuenta is None or cuenta.saldo <= 0:
            self.sesion.rollback()
            return
        datos = PagoProveedorCrear(valor=cuenta.saldo, medio_pago=MedioPago.TRANSFERENCIA)
        self.hacer(
            "Pagos a proveedores",
            lambda: pagar.registrar_pago(
                self.sesion, cuenta.id, datos, str(uuid.uuid4()), self.admin
            ),
        )

    # --- Gastos -------------------------------------------------------------------

    def gastos_del_dia(self, dia: date) -> None:
        a = self.azar
        for descripcion, categoria, beneficiario, valor, dia_fijo, medio in FIJOS:
            if dia.day != dia_fijo:
                continue
            if descripcion.startswith("Energía"):
                valor = int(round(valor * a.uniform(0.88, 1.15), -3))
            self.registrar_gasto(
                dia, descripcion, categoria, beneficiario, valor, medio, self.fijos[descripcion]
            )
        for descripcion, categoria, beneficiario, minimo, maximo, veces in VARIABLES:
            if a.random() < veces / 30:
                valor = int(round(a.uniform(minimo, maximo), -3))
                self.registrar_gasto(
                    dia, descripcion, categoria, beneficiario, valor, "EFECTIVO", None
                )

    def registrar_gasto(
        self,
        dia: date,
        descripcion: str,
        categoria: str,
        beneficiario: str,
        valor: float,
        medio: str,
        fijo: uuid.UUID | None,
    ) -> None:
        datos = GastoCrear(
            fecha=dia,
            categoria_id=self.categorias_gasto[categoria],
            sede_id=self.sede,
            descripcion=descripcion,
            beneficiario=beneficiario,
            medio_pago=MedioPago(medio),
            valor=Decimal(int(valor)),
            gasto_fijo_id=fijo,
        )
        self.hacer("Gastos", lambda: gastos.registrar(self.sesion, datos, self.admin))

    def presupuesto(self, dia: date) -> None:
        valores = {
            "Arriendo del local": 450000,
            "Sueldos": 900000,
            "Servicios": 180000,
            "Internet y telefonía": 75000,
            "Publicidad": 130000,
            "Empaques y bolsas": 60000,
            "Transporte y domicilios": 70000,
            "Papelería y oficina": 25000,
            "Bancarios": 20000,
        }
        datos = PresupuestoMes(
            lineas=[
                LineaPresupuesto(categoria_id=self.categorias_gasto[n], valor=Decimal(v))
                for n, v in valores.items()
            ]
        )
        self.hacer(
            "Presupuestos",
            lambda: gastos.guardar_presupuesto(
                self.sesion, dia.strftime("%Y-%m"), datos, self.admin
            ),
        )

    # --- Otros movimientos --------------------------------------------------------

    def averia(self) -> None:
        stock = self.existencias()
        candidatas = [v for v, c in stock.items() if c > 2]
        if not candidatas:
            return
        datos = AjusteCrear(
            sede_id=self.sede,
            variante_id=self.azar.choice(candidatas),
            tipo=TipoAjuste.SALIDA,
            cantidad=1,
            motivo="Producto averiado en exhibición: mancha de humedad",
        )
        self.hacer(
            "Ajustes de inventario", lambda: registrar_ajuste(self.sesion, datos, self.admin)
        )

    def cambiar_precio(self, codigo: str, factor: float) -> None:
        for variante, precio, _ in self.variantes[codigo]:
            datos = VarianteActualizar(precio_venta=Decimal(int(round(precio * factor, -3))))
            self.hacer(
                "Cambios de precio",
                partial(catalogo.actualizar_variante, self.sesion, variante, datos, self.admin),
            )
        self.variantes[codigo] = [
            (v, int(round(p * factor, -3)), c) for v, p, c in self.variantes[codigo]
        ]


# --- Orquestación -----------------------------------------------------------------


def _actor(usuario: Usuario, permisos: list[str]) -> UsuarioActual:
    return UsuarioActual(
        id=usuario.id,
        nombre=usuario.nombre,
        correo=usuario.correo,
        sede_id=usuario.sede_id,
        roles=[r.nombre for r in usuario.roles],
        permisos=permisos,
    )


def _usuarios(sesion: Session, sede: uuid.UUID, clave: str) -> tuple[Usuario, Usuario]:
    roles = {r.nombre: r for r in sesion.scalars(select(Rol))}
    permisos = {p.codigo: p for p in sesion.scalars(select(Permiso))}
    contador = Rol(
        nombre="Contador",
        descripcion="Informes, costos y estados financieros",
        es_del_sistema=False,
        permisos=[
            permisos[c]
            for c in (
                "dashboard.ver",
                "reportes.generar",
                "costos.ver",
                "proyecciones.ver",
                "estadisticas.ver",
                "cartera.ver",
                "gastos.ver",
            )
            if c in permisos
        ],
    )
    sesion.add(contador)
    vendedora = Usuario(
        correo="camila.torres@everest.demo",
        hash_contrasena=hashear_contrasena(clave),
        nombre="Camila Torres",
        sede_id=sede,
        roles=[roles["Vendedor"]],
    )
    contadora = Usuario(
        correo="marcela.rincon@estudio.demo",
        hash_contrasena=hashear_contrasena(clave),
        nombre="Marcela Rincón",
        sede_id=None,
        roles=[contador],
    )
    sesion.add_all([vendedora, contadora])
    sesion.commit()
    return vendedora, contadora


def cargar(
    sesion: Session, correo: str, contrasena: str, clave_demo: str, hasta: datetime
) -> dict[str, int]:
    """Arma el negocio y simula día por día hasta `hasta`."""
    azar = random.Random(2026)
    inicio_mes = hasta.astimezone(BOGOTA).date().replace(day=1)
    for _ in range(MESES_DE_HISTORIA - 1):
        inicio_mes = (inicio_mes - timedelta(days=1)).replace(day=1)
    # El negocio empieza a usar el sistema a mitad de mes: el primer mes queda incompleto
    primer_dia = inicio_mes + timedelta(days=9)
    with freeze_time(
        _local(primer_dia, 8).replace(tzinfo=None), ignore=["psycopg", "sqlalchemy"]
    ) as reloj:
        _fechar_lo_nuevo(sesion)
        sede, admin = crear_base(sesion, correo, contrasena)
        sesion.commit()
        vendedora, _ = _usuarios(sesion, sede.id, clave_demo)
        sim = Simulacion(
            sesion=sesion,
            reloj=cast(FrozenDateTimeFactory, reloj),
            azar=azar,
            sede=sede.id,
            admin=_actor(admin, list(PERMISOS)),
            vendedora=_actor(vendedora, list(PERMISOS)),
        )
        sim.montar()
        sim.saldo_inicial()
        # Clientes que ya compraban antes del sistema
        for _ in range(35):
            sim.cliente_nuevo()

        dia = primer_dia
        cambios = {
            date(2026, 3, 2): ("SAB-001", 1.07),
            date(2026, 8, 18): ("COB-001", 1.10),
            date(2026, 10, 5): ("TOA-001", 0.93),
        }
        final = hasta.astimezone(BOGOTA)
        while dia <= final.date():
            meses = (dia.year - primer_dia.year) * 12 + dia.month - primer_dia.month
            sim.correr_pendientes(_local(dia, 7.5))
            sim.ir_a(_local(dia, 7.5))
            if dia.day == 1:
                sim.presupuesto(dia)
            sim.gastos_del_dia(dia)
            if dia in cambios:
                sim.cambiar_precio(*cambios[dia])
            if dia.weekday() in (0, 3):
                sim.reponer(_local(dia, 8))
            if dia.day == 20:
                sim.averia()
            media = VENTAS_POR_DIA * TEMPORADA[dia.month - 1] * (1 + CRECIMIENTO_MENSUAL) ** meses
            if dia.weekday() == 6:
                media *= 0.55
            nuevos = 0.22 if meses < 2 else 0.09
            horas = sorted(azar.uniform(8.5, 19.5) for _ in range(_poisson(azar, media)))
            for hora in horas:
                momento = _local(dia, hora)
                if momento > final:
                    break
                sim.correr_pendientes(momento)
                sim.ir_a(momento)
                sim.vender(momento, nuevos)
            sim.correr_pendientes(min(_local(dia, 23.9), final))
            dia += timedelta(days=1)

        # Decisiones de la administración: la caja se contó hace dos semanas
        sim.ir_a(final - timedelta(days=14))
        proyecciones.guardar_supuestos(
            sesion,
            SupuestosActualizar(
                caja_contada=Decimal(3850000),
                retiro_mensual=Decimal(1500000),
                reinversion_mensual=Decimal(300000),
            ),
            sim.admin,
        )
        sim.ir_a(final)
        for u in sesion.scalars(select(Usuario)):
            u.ultimo_acceso = final - timedelta(hours=azar.randint(1, 72))
        sesion.commit()
        return sim.cuentas


# --- Exportar e importar ---------------------------------------------------------


def exportar(sesion: Session, ruta: Path = ARCHIVO) -> int:
    """Guarda cada tabla con COPY: la carga en otra base toma segundos, no media hora."""
    conexion = sesion.connection().connection.driver_connection
    assert conexion is not None
    tablas = []
    for tabla in Base.metadata.sorted_tables:
        if tabla.name in SIN_EXPORTAR:
            continue
        columnas = [c.name for c in tabla.columns]
        lista = ", ".join(f'"{c}"' for c in columnas)
        datos = bytearray()
        with conexion.cursor().copy(f'COPY "{tabla.name}" ({lista}) TO STDOUT') as copia:
            for bloque in copia:
                datos += bytes(bloque)
        tablas.append(
            {
                "tabla": tabla.name,
                "columnas": columnas,
                "datos": base64.b64encode(bytes(datos)).decode(),
            }
        )
    contenido = json.dumps({"version": 1, "tablas": tablas}).encode()
    ruta.write_bytes(gzip.compress(contenido, mtime=0))
    return len(contenido)


def importar(
    sesion: Session, correo: str, contrasena: str, clave_demo: str, ruta: Path = ARCHIVO
) -> int:
    """Carga el negocio simulado en una base vacía y le pone las credenciales reales."""
    paquete = json.loads(gzip.decompress(ruta.read_bytes()))
    conexion = sesion.connection().connection.driver_connection
    assert conexion is not None
    tablas = paquete["tablas"]
    with conexion.cursor() as cursor:
        # Las migraciones dejan algunos registros (consecutivos, categorías de gasto, permisos):
        # se reemplazan por los de la simulación, de la tabla hija a la madre
        for t in reversed(tablas):
            cursor.execute(f'SELECT 1 FROM "{t["tabla"]}" LIMIT 1')
            if cursor.fetchone():
                cursor.execute(f'DELETE FROM "{t["tabla"]}"')
        filas = 0
        for t in tablas:
            datos = base64.b64decode(t["datos"]).replace(CORREO_SIMULADO.encode(), correo.encode())
            if not datos:
                continue
            lista = ", ".join(f'"{c}"' for c in t["columnas"])
            with cursor.copy(f'COPY "{t["tabla"]}" ({lista}) FROM STDIN') as copia:
                copia.write(datos)
            filas += datos.count(b"\n")
        # Los identificadores numéricos siguen desde el último cargado
        for t in tablas:
            if "id" in t["columnas"]:
                cursor.execute(
                    "SELECT pg_get_serial_sequence(%s, 'id')", (f'public."{t["tabla"]}"',)
                )
                secuencia = cursor.fetchone()
                if secuencia and secuencia[0]:
                    cursor.execute(
                        f'SELECT setval(%s, COALESCE((SELECT MAX(id) FROM "{t["tabla"]}"), 1))',
                        (secuencia[0],),
                    )
    admin = sesion.scalars(select(Usuario).where(Usuario.correo == correo)).one()
    admin.hash_contrasena = hashear_contrasena(contrasena)
    for usuario in sesion.scalars(select(Usuario).where(Usuario.correo != correo)):
        usuario.hash_contrasena = hashear_contrasena(clave_demo)
    sesion.execute(text("SELECT 1"))
    sesion.commit()
    return filas


def _pedir_credenciales() -> tuple[str, str, str]:
    correo = input("Correo del administrador: ").strip().lower()
    contrasena = getpass("Contraseña (no se muestra al escribir): ")
    if getpass("Confirme la contraseña: ") != contrasena:
        sys.exit("Las contraseñas no coinciden.")
    try:
        contrasenas.validar(contrasena, correo=correo, nombre="Administradora")
    except contrasenas.ContrasenaDebil as error:
        sys.exit(str(error))
    clave_demo = getpass("Contraseña para la vendedora y la contadora de demostración: ")
    try:
        contrasenas.validar(clave_demo)
    except contrasenas.ContrasenaDebil as error:
        sys.exit(str(error))
    return correo, contrasena, clave_demo


def main() -> None:
    simular = "--simular" in sys.argv
    exportar_al_final = "--exportar" in sys.argv
    with SesionLocal() as sesion:
        if sesion.scalar(select(Empresa)) is not None:
            sys.exit("La base ya tiene datos: la demostración solo se carga en una base vacía.")
    correo, contrasena, clave_demo = _pedir_credenciales()
    with SesionLocal() as sesion:
        if simular or exportar_al_final:
            print("Simulando 14 meses de operación…")
            cuentas = cargar(sesion, CORREO_SIMULADO, contrasena, clave_demo, datetime.now(UTC))
            if exportar_al_final:
                exportar(sesion)
                print(f"Simulación guardada en {ARCHIVO}")
            sesion.execute(
                text("UPDATE usuarios SET correo = :c WHERE correo = :s"),
                {"c": correo, "s": CORREO_SIMULADO},
            )
            sesion.commit()
            for nombre, cantidad in sorted(cuentas.items()):
                print(f"  {nombre}: {cantidad}")
        else:
            print("Cargando el negocio de demostración…")
            filas = importar(sesion, correo, contrasena, clave_demo)
            print(f"  {filas} registros cargados.")
    print("Listo. Usuarios de demostración, con la segunda contraseña:")
    print("  camila.torres@everest.demo (vendedora)")
    print("  marcela.rincon@estudio.demo (contadora)")


if __name__ == "__main__":
    main()

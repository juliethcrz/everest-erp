"""Productos, clientes y ventas: qué columnas se aceptan, cómo se validan y cómo se guardan.

Cada importador hace dos pasos separados. `analizar` lee y valida sin escribir nada: es la
vista previa (RF-064). `guardar` escribe todo en una sola transacción: o entra el archivo
completo, o no entra nada.
"""

import hashlib
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session, selectinload

from everest_api.core.tipos import MedioPago
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.cartera import servicio as cartera
from everest_api.modulos.catalogo.esquemas import ProductoCrear, VarianteCrear
from everest_api.modulos.catalogo.modelos import Categoria, Producto, Variante
from everest_api.modulos.catalogo.servicio import registrar_precio
from everest_api.modulos.clientes.esquemas import ClienteCrear
from everest_api.modulos.documentos.pdf import pesos as en_pesos
from everest_api.modulos.finanzas.resultado import BOGOTA
from everest_api.modulos.importacion.campos import Campo, Lectura
from everest_api.modulos.importacion.lectura import (
    entero,
    fecha,
    normalizar,
    pesos,
    porcentaje,
    si_o_no,
    texto,
)
from everest_api.modulos.inventario.modelos import Lote, Movimiento, MovimientoLote, TipoMovimiento
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.secuencias import siguiente_numero
from everest_api.modulos.terceros.modelos import Tercero, TipoDocumento
from everest_api.modulos.territorio.modelos import Departamento, Municipio
from everest_api.modulos.ventas.liquidacion import liquidar
from everest_api.modulos.ventas.modelos import (
    EstadoVenta,
    FormaPago,
    ItemVenta,
    PagoVenta,
    Venta,
)

CERO = Decimal(0)
SALDO_INICIAL = "SALDO_INICIAL"


@dataclass
class Analisis:
    lectura: Lectura
    registros: list[Any] = field(default_factory=list)
    resumen: dict[str, str] = field(default_factory=dict)
    muestra: list[dict[str, str]] = field(default_factory=list)


def _mensaje_de_validacion(error: ValidationError) -> str:
    """El primer problema, en una frase: sin «Value error» ni rutas internas."""
    primero = error.errors()[0]
    mensaje = str(primero["msg"]).removeprefix("Value error, ")
    if "pattern" in mensaje and "celular" in str(primero["loc"]):
        return "El celular debe tener 10 dígitos y empezar por 3"
    campo = ".".join(str(p) for p in primero["loc"])
    return f"{campo}: {mensaje}" if campo else mensaje


# --- Productos ---------------------------------------------------------------------


def _codigo(valor: object) -> str:
    plano = normalizar(valor).upper().replace(" ", "-")
    return plano[:20]


PRODUCTOS = [
    Campo(
        "codigo",
        "Código",
        ("codigo prod", "sku", "referencia", "ref"),
        ayuda="Letras, números y guiones. Si se deja vacío, el sistema lo genera",
        ejemplo="COB-001",
        convertir=_codigo,
    ),
    Campo(
        "nombre",
        "Nombre",
        ("producto", "nombre prod", "descripcion"),
        True,
        "Nombre comercial del producto",
        "Cobija Burbuja doble",
        convertir=texto,
    ),
    Campo(
        "categoria",
        "Categoría",
        ("linea", "familia"),
        True,
        "Si no existe, se crea",
        "Cobijas",
        convertir=texto,
    ),
    Campo(
        "precio",
        "Precio de venta",
        ("precio", "precio venta", "precio unit", "pvp", "precio actual"),
        True,
        "Con IVA incluido, en pesos",
        95000,
        convertir=pesos,
    ),
    Campo(
        "costo",
        "Costo unitario",
        ("costo", "costo unit", "costo unitario"),
        ayuda="Costo por unidad con flete incluido. Obligatorio si hay existencias",
        ejemplo=30000,
        convertir=pesos,
    ),
    Campo(
        "existencias",
        "Existencias",
        ("stock", "stock actual", "cantidad", "cant inv", "inventario", "unidades"),
        ayuda="Existencias actuales",
        ejemplo=12,
        convertir=entero,
    ),
    Campo(
        "stock_minimo",
        "Stock mínimo",
        ("minimo", "stock min"),
        ayuda="Nivel que activa la alerta de reposición",
        ejemplo=3,
        convertir=entero,
    ),
    Campo(
        "iva",
        "IVA %",
        ("iva", "iva pct"),
        ayuda="0 si el producto no tiene IVA",
        ejemplo=0,
        convertir=porcentaje,
    ),
]


def analizar_productos(sesion: Session, lectura: Lectura) -> Analisis:
    analisis = Analisis(lectura)
    existentes = set(sesion.scalars(select(Producto.codigo))) | set(
        sesion.scalars(select(Variante.sku))
    )
    categorias = {normalizar(c.nombre): c.nombre for c in sesion.scalars(select(Categoria))}
    nuevas: set[str] = set()
    vistos: dict[str, int] = {}
    unidades = 0
    valor = CERO
    for fila in lectura.filas:
        v = fila.valores
        if fila.numero in lectura.filas_con_error:
            continue
        codigo = v.get("codigo")
        if codigo:
            if codigo in existentes:
                lectura.error(fila.numero, "Código", f"El código {codigo} ya existe en el catálogo")
                continue
            if codigo in vistos:
                lectura.error(
                    fila.numero, "Código", f"Repetido: ya está en la fila {vistos[codigo]}"
                )
                continue
            vistos[codigo] = fila.numero
        existencias = v.get("existencias") or 0
        costo = v.get("costo") or CERO
        if existencias < 0:
            lectura.error(fila.numero, "Existencias", "No puede ser negativa")
            continue
        if existencias and costo <= 0:
            lectura.error(fila.numero, "Costo unitario", "Si hay existencias, hace falta el costo")
            continue
        try:
            ProductoCrear(
                codigo=codigo or "TEMP-001",
                nombre=v["nombre"],
                categoria_id=uuid.uuid4(),
                iva_pct=v.get("iva") or CERO,
                variantes=[
                    VarianteCrear(precio_venta=v["precio"], stock_minimo=v.get("stock_minimo") or 0)
                ],
            )
        except ValidationError as error:
            lectura.error(fila.numero, None, _mensaje_de_validacion(error))
            continue
        clave_categoria = normalizar(v["categoria"])
        if clave_categoria not in categorias:
            nuevas.add(v["categoria"])
            categorias[clave_categoria] = v["categoria"]
        v["categoria"] = categorias[clave_categoria]
        unidades += existencias
        valor += existencias * costo
        analisis.registros.append(fila)
    analisis.resumen = {
        "Productos nuevos": str(len(analisis.registros)),
        "Categorías nuevas": ", ".join(sorted(nuevas)) or "Ninguna",
        "Unidades que entran al inventario": str(unidades),
        "Valor del inventario inicial": en_pesos(valor),
    }
    analisis.muestra = [
        {
            "Fila": str(f.numero),
            "Código": f.valores.get("codigo") or "(automático)",
            "Nombre": f.valores["nombre"],
            "Categoría": f.valores["categoria"],
            "Precio": en_pesos(f.valores["precio"]),
            "Existencias": str(f.valores.get("existencias") or 0),
        }
        for f in analisis.registros[:10]
    ]
    return analisis


def _prefijo(nombre: str, usados: set[str]) -> str:
    base = (normalizar(nombre).replace(" ", "").upper() + "XXX")[:3]
    prefijo, n = base, 1
    while prefijo in usados:
        prefijo = f"{base[:2]}{n}"
        n += 1
    usados.add(prefijo)
    return prefijo


def guardar_productos(
    sesion: Session, analisis: Analisis, actor: UsuarioActual, sede_id: uuid.UUID
) -> dict[str, str]:
    categorias = {normalizar(c.nombre): c for c in sesion.scalars(select(Categoria))}
    prefijos = {c.prefijo for c in categorias.values()}
    consecutivos: dict[str, int] = defaultdict(int)
    ahora = datetime.now(UTC)
    for fila in analisis.registros:
        v = fila.valores
        clave = normalizar(v["categoria"])
        if clave not in categorias:
            categoria = Categoria(nombre=v["categoria"], prefijo=_prefijo(v["categoria"], prefijos))
            sesion.add(categoria)
            sesion.flush()
            categorias[clave] = categoria
        categoria = categorias[clave]
        codigo = v.get("codigo")
        if not codigo:
            # El mismo formato que usa el catálogo: prefijo de la categoría y consecutivo
            while True:
                consecutivos[categoria.prefijo] += 1
                codigo = f"{categoria.prefijo}-{consecutivos[categoria.prefijo]:03d}"
                if not sesion.scalar(select(Producto.id).where(Producto.codigo == codigo)):
                    break
        producto = Producto(
            codigo=codigo,
            nombre=v["nombre"],
            categoria_id=categoria.id,
            iva_pct=v.get("iva") or CERO,
            creado_por=actor.id,
        )
        sesion.add(producto)
        sesion.flush()
        variante = Variante(
            producto_id=producto.id,
            sku=f"{codigo}-01",
            precio_venta=v["precio"],
            stock_minimo=v.get("stock_minimo") or 0,
            creado_por=actor.id,
        )
        sesion.add(variante)
        sesion.flush()
        registrar_precio(sesion, variante, None, actor)
        existencias = v.get("existencias") or 0
        if existencias:
            costo = v["costo"]
            lote = Lote(
                variante_id=variante.id,
                sede_id=sede_id,
                fecha_entrada=ahora,
                costo_unitario=costo,
                cantidad_inicial=existencias,
                cantidad_disponible=existencias,
                origen_tipo=SALDO_INICIAL,
                creado_por=actor.id,
            )
            sesion.add(lote)
            sesion.flush()
            sesion.add(
                Movimiento(
                    variante_id=variante.id,
                    sede_id=sede_id,
                    tipo=TipoMovimiento.ENTRADA_SALDO_INICIAL,
                    fecha=ahora,
                    cantidad=existencias,
                    costo_total=costo * existencias,
                    documento_tipo=SALDO_INICIAL,
                    observaciones="Importado desde Excel",
                    creado_por=actor.id,
                    lotes=[
                        MovimientoLote(lote_id=lote.id, cantidad=existencias, costo_unitario=costo)
                    ],
                )
            )
    return analisis.resumen


# --- Clientes ----------------------------------------------------------------------


def _tipo_documento(valor: object) -> TipoDocumento:
    plano = normalizar(valor).replace(" ", "")
    for tipo in TipoDocumento:
        if plano in (tipo.value.lower(), normalizar(tipo.value).replace(" ", "")):
            return tipo
    return {"cedula": TipoDocumento.CC, "cc": TipoDocumento.CC}.get(plano, TipoDocumento.CC)


CLIENTES = [
    Campo(
        "nombre",
        "Nombre",
        ("cliente", "cliente", "nombre completo"),
        True,
        "Nombre y apellido",
        "Rosa Pinzón",
        convertir=texto,
    ),
    Campo(
        "celular",
        "Celular",
        ("telefono", "whatsapp", "movil", "cel"),
        True,
        "10 dígitos, con WhatsApp",
        "3112223344",
        convertir=texto,
    ),
    Campo(
        "municipio",
        "Municipio",
        ("ciudad", "poblacion", "municipio dane"),
        True,
        "Como lo escribe el DANE",
        "Chiscas",
        convertir=texto,
    ),
    Campo(
        "departamento",
        "Departamento",
        ("depto", "dpto"),
        ayuda="Solo hace falta si el municipio se repite en otro departamento",
        ejemplo="Boyacá",
        convertir=texto,
    ),
    Campo(
        "tipo_documento",
        "Tipo de documento",
        ("tipo doc", "tipo"),
        ayuda="CC, CE, NIT, PASAPORTE o TI",
        ejemplo="CC",
        lista=tuple(t.value for t in TipoDocumento if t != TipoDocumento.SIN_IDENTIFICAR),
        convertir=_tipo_documento,
    ),
    Campo(
        "numero_documento",
        "Número de documento",
        ("documento", "cedula", "nit", "identificacion", "numero documento"),
        ejemplo="24123456",
        convertir=texto,
    ),
    Campo(
        "correo",
        "Correo",
        ("email", "e mail", "correo electronico"),
        ejemplo="rosa@correo.co",
        convertir=texto,
    ),
    Campo("direccion", "Dirección", ("direccion",), ejemplo="Calle 4 # 3-21", convertir=texto),
    Campo(
        "cupo_credito",
        "Cupo de crédito",
        ("cupo",),
        ayuda="Vacío si no tiene crédito aprobado",
        ejemplo=300000,
        convertir=pesos,
    ),
    Campo("canal_origen", "Canal", ("canal", "origen"), ejemplo="WhatsApp", convertir=texto),
    Campo(
        "autoriza",
        "Autoriza datos",
        ("autoriza tratamiento", "autorizacion", "habeas data"),
        ayuda="«Sí» si autorizó el tratamiento de sus datos (Ley 1581)",
        ejemplo="Sí",
        lista=("Sí", "No"),
        convertir=si_o_no,
    ),
]


def _municipios(sesion: Session) -> dict[str, list[tuple[str, str]]]:
    """Nombre normalizado → [(código, departamento)]. «Bogotá, D.C.» también como «bogota»."""
    indice: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for codigo, nombre, departamento in sesion.execute(
        select(Municipio.codigo, Municipio.nombre, Departamento.nombre).join(
            Departamento, Departamento.codigo == Municipio.departamento_codigo
        )
    ):
        claves = {normalizar(nombre), normalizar(nombre.split(",")[0])}
        for clave in claves:
            indice[clave].append((codigo, departamento))
    return indice


def analizar_clientes(sesion: Session, lectura: Lectura) -> Analisis:
    analisis = Analisis(lectura)
    municipios = _municipios(sesion)
    documentos = set(
        sesion.scalars(
            select(Tercero.numero_documento).where(
                Tercero.es_cliente.is_(True), Tercero.numero_documento.is_not(None)
            )
        )
    )
    vistos: dict[str, int] = {}
    for fila in lectura.filas:
        if fila.numero in lectura.filas_con_error:
            continue
        v = fila.valores
        candidatos = municipios.get(normalizar(v["municipio"]), [])
        if v.get("departamento"):
            depto = normalizar(v["departamento"])
            candidatos = [c for c in candidatos if normalizar(c[1]).startswith(depto[:6])]
        if not candidatos:
            lectura.error(
                fila.numero, "Municipio", f"«{v['municipio']}» no está en el listado del DANE"
            )
            continue
        if len(candidatos) > 1:
            deptos = ", ".join(sorted(c[1] for c in candidatos))
            lectura.error(
                fila.numero,
                "Departamento",
                f"Hay un {v['municipio']} en {deptos}: indique el departamento",
            )
            continue
        documento = v.get("numero_documento")
        if documento:
            if documento in documentos:
                lectura.error(
                    fila.numero,
                    "Número de documento",
                    f"Ya existe un cliente con el documento {documento}",
                )
                continue
            if documento in vistos:
                lectura.error(
                    fila.numero,
                    "Número de documento",
                    f"Repetido: ya está en la fila {vistos[documento]}",
                )
                continue
            vistos[documento] = fila.numero
        try:
            datos = ClienteCrear(
                nombre=v["nombre"],
                celular=v["celular"],
                municipio_codigo=candidatos[0][0],
                # Sin número, el tipo queda «sin identificar»: es la misma regla del formulario
                tipo_documento=(v.get("tipo_documento") or TipoDocumento.CC)
                if documento
                else TipoDocumento.SIN_IDENTIFICAR,
                numero_documento=documento,
                correo=v.get("correo"),
                direccion=v.get("direccion"),
                cupo_credito=v.get("cupo_credito"),
                canal_origen=v.get("canal_origen"),
                autoriza_tratamiento_datos=bool(v.get("autoriza")),
            )
        except ValidationError as error:
            columna = "Celular" if "celular" in str(error.errors()[0]["loc"]) else None
            lectura.error(fila.numero, columna, _mensaje_de_validacion(error))
            continue
        analisis.registros.append((fila, datos, candidatos[0][1]))
    autorizan = sum(1 for _, d, _ in analisis.registros if d.autoriza_tratamiento_datos)
    analisis.resumen = {
        "Clientes nuevos": str(len(analisis.registros)),
        "Autorizaron el tratamiento de datos": str(autorizan),
        "Municipios distintos": str(len({d.municipio_codigo for _, d, _ in analisis.registros})),
    }
    analisis.muestra = [
        {
            "Fila": str(f.numero),
            "Nombre": d.nombre,
            "Celular": d.celular,
            "Municipio": f"{f.valores['municipio']}, {depto}",
            "Documento": d.numero_documento or "—",
        }
        for f, d, depto in analisis.registros[:10]
    ]
    return analisis


def guardar_clientes(
    sesion: Session, analisis: Analisis, actor: UsuarioActual, sede_id: uuid.UUID
) -> dict[str, str]:
    ahora = datetime.now(UTC)
    for _, datos, _ in analisis.registros:
        valores = datos.model_dump(exclude={"autoriza_tratamiento_datos"})
        sesion.add(
            Tercero(
                **valores,
                es_cliente=True,
                autoriza_tratamiento_datos=datos.autoriza_tratamiento_datos,
                fecha_autorizacion=ahora if datos.autoriza_tratamiento_datos else None,
                creado_por=actor.id,
            )
        )
    return analisis.resumen


# --- Ventas ------------------------------------------------------------------------


def _medio(valor: object) -> MedioPago:
    plano = normalizar(valor)
    for medio in MedioPago:
        if plano.startswith(medio.value.lower()[:4]):
            return medio
    if "banc" in plano or "transf" in plano or "consign" in plano:
        return MedioPago.TRANSFERENCIA
    return MedioPago.EFECTIVO


VENTAS = [
    Campo("fecha", "Fecha", ("dia",), True, "Día/mes/año", "15/11/2026", convertir=fecha),
    Campo(
        "cliente",
        "Cliente",
        ("cliente", "nombre cliente"),
        True,
        "Nombre registrado en el sistema",
        "Rosa Pinzón",
        convertir=texto,
    ),
    Campo(
        "celular",
        "Celular",
        ("telefono", "whatsapp"),
        ayuda="Solo si hay dos clientes con el mismo nombre",
        ejemplo="3112223344",
        convertir=texto,
    ),
    Campo(
        "producto",
        "Producto",
        ("codigo prod", "codigo", "sku", "referencia", "nombre prod"),
        True,
        "El código o el nombre exacto",
        "COB-001",
        convertir=texto,
    ),
    Campo("cantidad", "Cantidad", ("qty", "cant", "unidades"), True, ejemplo=2, convertir=entero),
    Campo(
        "precio",
        "Precio unitario",
        ("precio unit", "precio", "valor unitario", "precio venta uni"),
        ayuda="Si se deja vacío, se aplica el precio de lista",
        ejemplo=95000,
        convertir=pesos,
    ),
    Campo(
        "costo",
        "Costo unitario",
        ("costo unit", "costo"),
        ayuda="Si se deja vacío, se aplica el último costo registrado",
        ejemplo=30000,
        convertir=pesos,
    ),
    Campo(
        "descuento",
        "Descuento %",
        ("dcto pct", "dcto", "descuento", "dcto %"),
        ejemplo=0,
        convertir=porcentaje,
    ),
    Campo(
        "medio_pago",
        "Medio de pago",
        ("medio pago", "medio", "forma de pago"),
        ayuda="Efectivo, Nequi, Daviplata, Transferencia o Tarjeta",
        ejemplo="Nequi",
        lista=tuple(m.value.capitalize() for m in MedioPago),
        convertir=_medio,
    ),
    Campo(
        "pendiente",
        "Pendiente",
        ("saldo", "debe", "por cobrar"),
        ayuda="Saldo pendiente de la línea; genera una cuenta por cobrar",
        ejemplo=0,
        convertir=pesos,
    ),
    Campo(
        "estado",
        "Estado",
        (),
        ayuda="Las filas «Anulada» no se importan",
        ejemplo="Pagada",
        convertir=texto,
    ),
]


@dataclass
class _Linea:
    fila: int
    variante: Variante
    cantidad: int
    precio: Decimal
    costo: Decimal
    descuento: Decimal
    medio: MedioPago
    pendiente: Decimal


@dataclass
class _VentaImportada:
    cliente: Tercero
    dia: date
    lineas: list[_Linea] = field(default_factory=list)


@dataclass(frozen=True)
class _Fallo:
    columna: str
    mensaje: str


def _error_de_venta(
    v: dict[str, Any],
    posibles: list[Tercero],
    hoy: date,
    por_codigo: dict[str, Variante],
    por_nombre: dict[str, list[Variante]],
    ultimo_costo: dict[uuid.UUID, Decimal],
) -> _Fallo | tuple[Variante, Decimal]:
    """El primer problema de la fila, o la variante y el costo con que se arma la línea."""
    if v["fecha"] > hoy:
        return _Fallo("Fecha", "Es una fecha futura")
    if not posibles:
        return _Fallo(
            "Cliente", f"«{v['cliente']}» no está registrado. Importe primero los clientes"
        )
    if len(posibles) > 1:
        return _Fallo(
            "Cliente",
            f"Hay {len(posibles)} clientes con el nombre {v['cliente']}: agregue el celular",
        )
    variante = por_codigo.get(normalizar(v["producto"]))
    mismos = por_nombre.get(normalizar(v["producto"]), [])
    if variante is None and len(mismos) == 1:
        variante = mismos[0]
    if variante is None:
        if mismos:
            return _Fallo(
                "Producto", f"«{v['producto']}» tiene {len(mismos)} variantes: utilice el código"
            )
        return _Fallo("Producto", f"«{v['producto']}» no está en el catálogo")
    if v["cantidad"] <= 0:
        return _Fallo("Cantidad", "Debe ser mayor que cero")
    costo = v.get("costo") if v.get("costo") is not None else ultimo_costo.get(variante.id)
    if costo is None:
        return _Fallo("Costo unitario", "No hay costo en el archivo ni en el inventario")
    if not CERO <= (v.get("descuento") or CERO) <= 100:
        return _Fallo("Descuento %", "Debe estar entre 0 y 100")
    return variante, costo


def analizar_ventas(sesion: Session, lectura: Lectura) -> Analisis:
    """Agrupa por cliente y día: ocho filas de Rosa el 15/11 son una venta de ocho líneas
    (RF-063)."""
    analisis = Analisis(lectura)
    clientes: dict[str, list[Tercero]] = defaultdict(list)
    for t in sesion.scalars(select(Tercero).where(Tercero.es_cliente.is_(True))):
        clientes[normalizar(t.nombre)].append(t)
    variantes = list(
        sesion.scalars(
            select(Variante)
            .join(Producto)
            .options(selectinload(Variante.producto))
            .where(Variante.activo.is_(True))
        )
    )
    por_codigo: dict[str, Variante] = {}
    por_nombre: dict[str, list[Variante]] = defaultdict(list)
    for opcion in variantes:
        por_codigo[normalizar(opcion.sku)] = opcion
        por_codigo.setdefault(normalizar(opcion.producto.codigo), opcion)
        por_nombre[normalizar(opcion.producto.nombre)].append(opcion)
    ultimo_costo = dict(
        sesion.execute(
            select(Lote.variante_id, Lote.costo_unitario)
            .order_by(Lote.variante_id, Lote.fecha_entrada.desc())
            .ext(distinct_on(Lote.variante_id))
        ).all()
    )
    hoy = datetime.now(BOGOTA).date()
    grupos: dict[tuple[uuid.UUID, date], _VentaImportada] = {}
    # Las ventas con alguna fila mala no se parten: quedan fuera completas (RF-063)
    malas: set[tuple[uuid.UUID, date]] = set()
    errores_de_lectura = lectura.filas_con_error
    anuladas = 0
    for fila in lectura.filas:
        v = fila.valores
        if normalizar(v.get("estado") or "").startswith("anulad"):
            anuladas += 1
            continue
        posibles: list[Tercero] = []
        if v.get("cliente"):
            posibles = clientes.get(normalizar(v["cliente"]), [])
            if v.get("celular"):
                celular = "".join(c for c in v["celular"] if c.isdigit())[-10:]
                posibles = [c for c in posibles if c.celular == celular] or posibles
        clave = (posibles[0].id, v["fecha"]) if len(posibles) == 1 and v.get("fecha") else None
        if clave is not None and fila.numero in errores_de_lectura:
            malas.add(clave)
        if fila.numero in errores_de_lectura:
            continue
        error = _error_de_venta(v, posibles, hoy, por_codigo, por_nombre, ultimo_costo)
        if isinstance(error, _Fallo):
            lectura.error(fila.numero, error.columna, error.mensaje)
            if clave is not None:
                malas.add(clave)
            continue
        assert clave is not None
        variante, costo = error
        grupo = grupos.setdefault(clave, _VentaImportada(posibles[0], v["fecha"]))
        grupo.lineas.append(
            _Linea(
                fila=fila.numero,
                variante=variante,
                cantidad=v["cantidad"],
                precio=v.get("precio") or variante.precio_venta,
                costo=costo,
                descuento=v.get("descuento") or CERO,
                medio=v.get("medio_pago") or MedioPago.EFECTIVO,
                pendiente=v.get("pendiente") or CERO,
            )
        )
    for clave in malas & grupos.keys():
        for linea in grupos[clave].lineas:
            lectura.error(
                linea.fila,
                None,
                "Su venta tiene otra fila con error: se importa completa o no se importa",
            )
    analisis.registros = sorted(
        (g for clave, g in grupos.items() if clave not in malas),
        key=lambda g: (g.dia, normalizar(g.cliente.nombre)),
    )
    total = sum((_liquidar(linea)[0].total for g in analisis.registros for linea in g.lineas), CERO)
    fiado = sum((linea.pendiente for g in analisis.registros for linea in g.lineas), CERO)
    analisis.resumen = {
        "Ventas que se crean": str(len(analisis.registros)),
        "Filas agrupadas en esas ventas": str(sum(len(g.lineas) for g in analisis.registros)),
        "Total vendido": en_pesos(total),
        "Queda en cartera": en_pesos(fiado),
        "Filas anuladas que no se importan": str(anuladas),
        "Inventario": "No se descuenta: las existencias actuales ya reflejan esas ventas",
    }
    analisis.muestra = [
        {
            "Fecha": g.dia.strftime("%d/%m/%Y"),
            "Cliente": g.cliente.nombre,
            "Líneas": str(len(g.lineas)),
            "Total": en_pesos(sum((_liquidar(linea)[0].total for linea in g.lineas), CERO)),
            "Pendiente": en_pesos(sum((linea.pendiente for linea in g.lineas), CERO)),
        }
        for g in analisis.registros[:10]
    ]
    return analisis


def _liquidar(linea: _Linea) -> tuple[Any, Decimal]:
    iva = linea.variante.producto.iva_pct
    return liquidar(linea.precio, linea.cantidad, linea.descuento, CERO, iva), iva


def guardar_ventas(
    sesion: Session, analisis: Analisis, actor: UsuarioActual, sede_id: uuid.UUID
) -> dict[str, str]:
    huella = hashlib.sha256(str(datetime.now(UTC).timestamp()).encode()).hexdigest()[:12]
    for n, grupo in enumerate(analisis.registros):
        items = []
        subtotal = descuento = iva_total = total = costo_total = pendiente = CERO
        pagos: dict[MedioPago, Decimal] = defaultdict(lambda: CERO)
        for linea in grupo.lineas:
            liquidada, iva_pct = _liquidar(linea)
            costo = linea.costo * linea.cantidad
            items.append(
                ItemVenta(
                    variante_id=linea.variante.id,
                    sku=linea.variante.sku,
                    descripcion=linea.variante.producto.nombre,
                    cantidad=linea.cantidad,
                    precio_unitario=linea.precio,
                    descuento=liquidada.descuento,
                    iva_pct=iva_pct,
                    iva_valor=liquidada.iva_valor,
                    total=liquidada.total,
                    costo_total=costo,
                )
            )
            subtotal += liquidada.bruto
            descuento += liquidada.descuento
            iva_total += liquidada.iva_valor
            total += liquidada.total
            costo_total += costo
            pendiente += min(linea.pendiente, liquidada.total)
            pagado = liquidada.total - min(linea.pendiente, liquidada.total)
            if pagado:
                pagos[linea.medio] += pagado
        cliente = grupo.cliente
        venta = Venta(
            numero=siguiente_numero(sesion, "VENTA"),
            # Sin hora en el archivo: mediodía de Bogotá, para que nunca cambie de día
            fecha=datetime.combine(grupo.dia, time(12), BOGOTA),
            cliente_id=cliente.id,
            sede_id=sede_id,
            forma_pago=FormaPago.CREDITO if pendiente else FormaPago.CONTADO,
            estado=EstadoVenta.CONFIRMADA,
            subtotal=subtotal,
            descuento=descuento,
            iva=iva_total,
            total=total,
            costo_total=costo_total,
            clave_idempotencia=f"importacion-{huella}-{n}",
            cliente_tipo_documento=cliente.tipo_documento,
            cliente_numero_documento=cliente.numero_documento,
            cliente_nombre=cliente.nombre,
            observaciones="Importada desde Excel",
            items=items,
            pagos=[PagoVenta(medio_pago=m, valor=v) for m, v in pagos.items()],
        )
        sesion.add(venta)
        sesion.flush()
        if pendiente:
            cartera.abrir_cuenta(sesion, venta, pendiente, cliente.dias_credito)
    return analisis.resumen


IMPORTADORES = {
    "productos": (PRODUCTOS, analizar_productos, guardar_productos),
    "clientes": (CLIENTES, analizar_clientes, guardar_clientes),
    "ventas": (VENTAS, analizar_ventas, guardar_ventas),
}


def registrar(sesion: Session, tipo: str, archivo: str, creados: int, actor: UsuarioActual) -> None:
    auditoria.registrar(
        sesion,
        entidad="Importacion",
        entidad_id=uuid.uuid4(),
        accion="IMPORTAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={"tipo": tipo, "archivo": archivo, "creados": creados},
    )

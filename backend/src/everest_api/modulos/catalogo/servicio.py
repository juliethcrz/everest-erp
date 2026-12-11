import uuid
from decimal import Decimal

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from everest_api.core.busqueda import contiene
from everest_api.core.errores import Conflicto, NoEncontrado
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.catalogo.esquemas import (
    CategoriaCrear,
    ProductoActualizar,
    ProductoCrear,
    VarianteActualizar,
    VarianteCrear,
)
from everest_api.modulos.catalogo.modelos import Categoria, HistorialPrecio, Producto, Variante
from everest_api.modulos.nucleo import auditoria


def listar_categorias(sesion: Session) -> list[Categoria]:
    return list(sesion.scalars(select(Categoria).order_by(Categoria.nombre)))


def crear_categoria(sesion: Session, datos: CategoriaCrear) -> Categoria:
    repetida = sesion.scalar(
        select(Categoria.id).where(
            or_(Categoria.nombre == datos.nombre, Categoria.prefijo == datos.prefijo)
        )
    )
    if repetida:
        raise Conflicto("Ya existe una categoría con ese nombre o prefijo")
    categoria = Categoria(nombre=datos.nombre, prefijo=datos.prefijo)
    sesion.add(categoria)
    sesion.commit()
    return categoria


def _consulta_productos() -> Select[Producto]:
    # Carga categoría y variantes en consultas aparte: evita una consulta por producto (N+1)
    return select(Producto).options(
        selectinload(Producto.categoria), selectinload(Producto.variantes)
    )


def listar_productos(
    sesion: Session,
    buscar: str | None,
    categoria_id: uuid.UUID | None,
    solo_activos: bool,
    limite: int,
    desplazamiento: int,
) -> tuple[list[Producto], int]:
    filtros = []
    if buscar:
        filtros.append(
            or_(
                contiene(Producto.nombre, buscar),
                contiene(Producto.codigo, buscar),
                contiene(Producto.marca, buscar),
                Producto.variantes.any(contiene(Variante.sku, buscar)),
            )
        )
    if categoria_id:
        filtros.append(Producto.categoria_id == categoria_id)
    if solo_activos:
        filtros.append(Producto.activo.is_(True))

    total = sesion.scalar(select(func.count()).select_from(Producto).where(*filtros)) or 0
    productos = sesion.scalars(
        _consulta_productos()
        .where(*filtros)
        .order_by(Producto.nombre)
        .limit(limite)
        .offset(desplazamiento)
    ).all()
    return list(productos), total


def obtener_producto(sesion: Session, producto_id: uuid.UUID) -> Producto:
    producto = sesion.scalars(_consulta_productos().where(Producto.id == producto_id)).one_or_none()
    if producto is None:
        raise NoEncontrado("Producto no encontrado")
    return producto


def _validar_categoria(sesion: Session, categoria_id: uuid.UUID) -> None:
    if sesion.get(Categoria, categoria_id) is None:
        raise NoEncontrado("La categoría no existe")


def _sku_disponible(sesion: Session, sku: str) -> bool:
    return sesion.scalar(select(Variante.id).where(Variante.sku == sku)) is None


def _nueva_variante(
    sesion: Session, producto: Producto, datos: VarianteCrear, numero: int, autor: uuid.UUID
) -> Variante:
    sku = datos.sku or f"{producto.codigo}-{numero:02d}"
    if not _sku_disponible(sesion, sku):
        raise Conflicto(f"El SKU {sku} ya existe")
    return Variante(
        producto_id=producto.id,
        sku=sku,
        atributos=datos.atributos,
        precio_venta=datos.precio_venta,
        stock_minimo=datos.stock_minimo,
        creado_por=autor,
    )


def crear_producto(sesion: Session, datos: ProductoCrear, usuario: UsuarioActual) -> Producto:
    if sesion.scalar(select(Producto.id).where(Producto.codigo == datos.codigo)):
        raise Conflicto(f"Ya existe un producto con el código {datos.codigo}")
    _validar_categoria(sesion, datos.categoria_id)

    producto = Producto(
        codigo=datos.codigo,
        nombre=datos.nombre,
        descripcion=datos.descripcion,
        categoria_id=datos.categoria_id,
        marca=datos.marca,
        iva_pct=datos.iva_pct,
        creado_por=usuario.id,
    )
    sesion.add(producto)
    sesion.flush()
    for numero, datos_variante in enumerate(datos.variantes, start=1):
        variante = _nueva_variante(sesion, producto, datos_variante, numero, usuario.id)
        sesion.add(variante)
        sesion.flush()
        _registrar_precio(sesion, variante, None, usuario)

    auditoria.registrar(
        sesion,
        entidad="Producto",
        entidad_id=producto.id,
        accion="CREAR",
        usuario_id=usuario.id,
        usuario_correo=usuario.correo,
        despues=datos.model_dump(mode="json"),
    )
    sesion.commit()
    return obtener_producto(sesion, producto.id)


def actualizar_producto(
    sesion: Session, producto_id: uuid.UUID, datos: ProductoActualizar, usuario: UsuarioActual
) -> Producto:
    producto = obtener_producto(sesion, producto_id)
    cambios = datos.model_dump(exclude_unset=True, mode="json")
    if datos.categoria_id:
        _validar_categoria(sesion, datos.categoria_id)

    antes = {campo: _valor_json(getattr(producto, campo)) for campo in cambios}
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(producto, campo, valor)

    auditoria.registrar(
        sesion,
        entidad="Producto",
        entidad_id=producto.id,
        accion="ACTUALIZAR",
        usuario_id=usuario.id,
        usuario_correo=usuario.correo,
        antes=antes,
        despues=cambios,
    )
    sesion.commit()
    return obtener_producto(sesion, producto.id)


def agregar_variante(
    sesion: Session, producto_id: uuid.UUID, datos: VarianteCrear, usuario: UsuarioActual
) -> Producto:
    producto = obtener_producto(sesion, producto_id)
    variante = _nueva_variante(sesion, producto, datos, len(producto.variantes) + 1, usuario.id)
    sesion.add(variante)
    sesion.flush()
    _registrar_precio(sesion, variante, None, usuario)
    sesion.commit()
    sesion.expire(producto)
    return obtener_producto(sesion, producto.id)


def actualizar_variante(
    sesion: Session, variante_id: uuid.UUID, datos: VarianteActualizar, usuario: UsuarioActual
) -> Variante:
    variante = sesion.get(Variante, variante_id)
    if variante is None:
        raise NoEncontrado("Variante no encontrada")
    cambios = datos.model_dump(exclude_unset=True, mode="json")
    antes = {campo: _valor_json(getattr(variante, campo)) for campo in cambios}
    precio_anterior = variante.precio_venta
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(variante, campo, valor)
    if variante.precio_venta != precio_anterior:
        _registrar_precio(sesion, variante, precio_anterior, usuario)

    # Los cambios de precio quedan auditados: quién, cuándo, de cuánto a cuánto
    auditoria.registrar(
        sesion,
        entidad="Variante",
        entidad_id=variante.id,
        accion="ACTUALIZAR",
        usuario_id=usuario.id,
        usuario_correo=usuario.correo,
        antes=antes,
        despues=cambios,
    )
    sesion.commit()
    sesion.refresh(variante)
    return variante


def _registrar_precio(
    sesion: Session, variante: Variante, anterior: Decimal | None, usuario: UsuarioActual
) -> None:
    sesion.add(
        HistorialPrecio(
            variante_id=variante.id,
            precio_anterior=anterior,
            precio_nuevo=variante.precio_venta,
            responsable_id=usuario.id,
            responsable_nombre=usuario.nombre,
        )
    )


def historial_precios(sesion: Session, variante_id: uuid.UUID) -> list[HistorialPrecio]:
    if sesion.get(Variante, variante_id) is None:
        raise NoEncontrado("Variante no encontrada")
    return list(
        sesion.scalars(
            select(HistorialPrecio)
            .where(HistorialPrecio.variante_id == variante_id)
            .order_by(HistorialPrecio.fecha.desc(), HistorialPrecio.id)
        )
    )


def _valor_json(valor: object) -> object:
    return str(valor) if isinstance(valor, uuid.UUID | Decimal) else valor

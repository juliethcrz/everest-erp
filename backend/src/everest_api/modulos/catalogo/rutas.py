import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.catalogo import servicio
from everest_api.modulos.catalogo.esquemas import (
    CambioPrecio,
    CategoriaCrear,
    CategoriaSalida,
    ProductoActualizar,
    ProductoCrear,
    ProductoSalida,
    VarianteActualizar,
    VarianteCrear,
    VarianteSalida,
)

router = APIRouter(prefix="/api/catalogo", tags=["catálogo"])

PuedeVer = Annotated[UsuarioActual, Depends(requiere_permiso("catalogo.ver"))]
PuedeGestionar = Annotated[UsuarioActual, Depends(requiere_permiso("catalogo.gestionar"))]


@router.get("/categorias")
def listar_categorias(sesion: SesionBD, _: PuedeVer) -> list[CategoriaSalida]:
    return [CategoriaSalida.model_validate(c) for c in servicio.listar_categorias(sesion)]


@router.post("/categorias", status_code=status.HTTP_201_CREATED)
def crear_categoria(datos: CategoriaCrear, sesion: SesionBD, _: PuedeGestionar) -> CategoriaSalida:
    return CategoriaSalida.model_validate(servicio.crear_categoria(sesion, datos))


@router.get("/productos")
def listar_productos(
    sesion: SesionBD,
    _: PuedeVer,
    buscar: Annotated[str | None, Query(max_length=60)] = None,
    categoria_id: uuid.UUID | None = None,
    solo_activos: bool = True,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[ProductoSalida]:
    productos, total = servicio.listar_productos(
        sesion, buscar, categoria_id, solo_activos, limite, desplazamiento
    )
    return Pagina(elementos=[ProductoSalida.model_validate(p) for p in productos], total=total)


@router.get("/productos/{producto_id}")
def obtener_producto(producto_id: uuid.UUID, sesion: SesionBD, _: PuedeVer) -> ProductoSalida:
    return ProductoSalida.model_validate(servicio.obtener_producto(sesion, producto_id))


@router.post("/productos", status_code=status.HTTP_201_CREATED)
def crear_producto(
    datos: ProductoCrear, sesion: SesionBD, usuario: PuedeGestionar
) -> ProductoSalida:
    return ProductoSalida.model_validate(servicio.crear_producto(sesion, datos, usuario))


@router.patch("/productos/{producto_id}")
def actualizar_producto(
    producto_id: uuid.UUID, datos: ProductoActualizar, sesion: SesionBD, usuario: PuedeGestionar
) -> ProductoSalida:
    producto = servicio.actualizar_producto(sesion, producto_id, datos, usuario)
    return ProductoSalida.model_validate(producto)


@router.post("/productos/{producto_id}/variantes", status_code=status.HTTP_201_CREATED)
def agregar_variante(
    producto_id: uuid.UUID, datos: VarianteCrear, sesion: SesionBD, usuario: PuedeGestionar
) -> ProductoSalida:
    producto = servicio.agregar_variante(sesion, producto_id, datos, usuario)
    return ProductoSalida.model_validate(producto)


@router.patch("/variantes/{variante_id}")
def actualizar_variante(
    variante_id: uuid.UUID, datos: VarianteActualizar, sesion: SesionBD, usuario: PuedeGestionar
) -> VarianteSalida:
    variante = servicio.actualizar_variante(sesion, variante_id, datos, usuario)
    return VarianteSalida.model_validate(variante)


@router.get("/variantes/{variante_id}/precios")
def historial_precios(variante_id: uuid.UUID, sesion: SesionBD, _: PuedeVer) -> list[CambioPrecio]:
    return [CambioPrecio.model_validate(c) for c in servicio.historial_precios(sesion, variante_id)]

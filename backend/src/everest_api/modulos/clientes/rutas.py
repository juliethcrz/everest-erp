import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.clientes import metricas, servicio
from everest_api.modulos.clientes.esquemas import (
    ClienteActualizar,
    ClienteCrear,
    ClienteListado,
    ClienteSalida,
    CompraDelCliente,
    FichaCliente,
    IndicadoresClientes,
    SegmentoRFM,
)
from everest_api.modulos.terceros import servicio as terceros
from everest_api.modulos.terceros.esquemas import NotaCrear, NotaSalida

router = APIRouter(prefix="/api/clientes", tags=["clientes"])

PuedeVer = Annotated[UsuarioActual, Depends(requiere_permiso("terceros.ver"))]
PuedeGestionar = Annotated[UsuarioActual, Depends(requiere_permiso("terceros.gestionar"))]
Limite = Annotated[int, Query(ge=1, le=100)]
Desplazamiento = Annotated[int, Query(ge=0)]


@router.get("/indicadores")
def indicadores(sesion: SesionBD, _: PuedeVer) -> IndicadoresClientes:
    return metricas.indicadores(sesion)


@router.get("")
def listar_clientes(
    sesion: SesionBD,
    _: PuedeVer,
    buscar: Annotated[str | None, Query(max_length=60)] = None,
    segmento: SegmentoRFM | None = None,
    limite: Limite = 25,
    desplazamiento: Desplazamiento = 0,
) -> Pagina[ClienteListado]:
    clientes, total = servicio.listar_clientes(sesion, buscar, limite, desplazamiento, segmento)
    return Pagina(elementos=clientes, total=total)


@router.post("", status_code=status.HTTP_201_CREATED)
def crear_cliente(datos: ClienteCrear, sesion: SesionBD, actor: PuedeGestionar) -> ClienteSalida:
    return servicio.describir_cliente(servicio.crear_cliente(sesion, datos, actor))


@router.get("/{cliente_id}")
def ficha_del_cliente(cliente_id: uuid.UUID, sesion: SesionBD, usuario: PuedeVer) -> FichaCliente:
    # La ganancia que deja cada cliente es información del negocio, como los costos
    return servicio.ficha(sesion, cliente_id, ver_costos="costos.ver" in usuario.permisos)


@router.get("/{cliente_id}/compras")
def historial_de_compras(
    cliente_id: uuid.UUID,
    sesion: SesionBD,
    _: PuedeVer,
    limite: Limite = 25,
    desplazamiento: Desplazamiento = 0,
) -> Pagina[CompraDelCliente]:
    compras, total = servicio.historial(sesion, cliente_id, limite, desplazamiento)
    return Pagina(elementos=compras, total=total)


@router.patch("/{cliente_id}")
def actualizar_cliente(
    cliente_id: uuid.UUID, datos: ClienteActualizar, sesion: SesionBD, actor: PuedeGestionar
) -> ClienteSalida:
    return servicio.describir_cliente(servicio.actualizar_cliente(sesion, cliente_id, datos, actor))


@router.get("/{cliente_id}/notas")
def listar_notas(cliente_id: uuid.UUID, sesion: SesionBD, _: PuedeVer) -> list[NotaSalida]:
    cliente = servicio.obtener_cliente(sesion, cliente_id)
    return [NotaSalida.model_validate(n) for n in terceros.listar_notas(sesion, cliente)]


@router.post("/{cliente_id}/notas", status_code=status.HTTP_201_CREATED)
def agregar_nota(
    cliente_id: uuid.UUID, datos: NotaCrear, sesion: SesionBD, actor: PuedeGestionar
) -> NotaSalida:
    cliente = servicio.obtener_cliente(sesion, cliente_id)
    return NotaSalida.model_validate(terceros.agregar_nota(sesion, cliente, datos, actor))

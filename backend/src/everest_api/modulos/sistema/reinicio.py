"""Reiniciar el sistema (RF-068).

Borra los datos del día a día y conserva usuarios, roles, permisos y configuración. Antes de
borrar arma un respaldo (un ZIP con cada tabla en CSV) y lo guarda en el almacén: si el
respaldo no se puede guardar, no se borra nada. El borrado va en una sola transacción.

Cada tabla del sistema está en una de tres listas a propósito: una tabla nueva que nadie
clasifique hace fallar las pruebas, en vez de borrarse o quedarse por accidente.
"""

import csv
import hashlib
import io
import json
import uuid
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import Table, delete, func, select, text, update
from sqlalchemy.orm import Session

from everest_api.core.almacenamiento import obtener_almacen
from everest_api.core.errores import ErrorDeNegocio
from everest_api.core.seguridad import verificar_contrasena
from everest_api.modelos import Base
from everest_api.modulos.adjuntos.modelos import Adjunto, EntidadAdjunto
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.modelos import Empresa, Secuencia, Usuario

PALABRA_DE_CONFIRMACION = "BORRAR"
BOGOTA = ZoneInfo("America/Bogota")

# Nunca se borran: quién entra, cómo está configurado el negocio y los registros históricos
SE_CONSERVAN = frozenset(
    {
        "empresa",
        "sedes",
        "usuarios",
        "roles",
        "permisos",
        "roles_permisos",
        "usuarios_roles",
        "tokens_refresco",
        "tokens_recuperacion",
        "departamentos",
        "municipios",
        "secuencias",  # se conservan, pero vuelven a empezar en 1
        "modulos",
        "categorias_gasto",
        "gastos_fijos",
        "supuestos_proyeccion",
        # La auditoría y los informes emitidos son la memoria del sistema: no se reescriben
        "auditoria",
        "reportes_generados",
        # Se borran solo los soportes de compras y gastos; el logo y los respaldos quedan
        "adjuntos",
    }
)

# Se borran o se conservan según lo que se elija al reiniciar
MAESTROS = frozenset(
    {"categorias", "productos", "variantes", "historial_precios", "terceros", "notas_tercero"}
)

# Se borran siempre
OPERATIVAS = frozenset(
    {
        "ventas",
        "items_venta",
        "pagos_venta",
        "devoluciones_venta",
        "items_devolucion_venta",
        "cuentas_por_cobrar",
        "recibos_pago",
        "abonos",
        "movimientos_saldo_cliente",
        "compras",
        "items_compra",
        "devoluciones_compra",
        "items_devolucion_compra",
        "cuentas_por_pagar",
        "pagos_proveedor",
        "movimientos_saldo_proveedor",
        "ordenes_compra",
        "items_orden_compra",
        "lotes",
        "movimientos_inventario",
        "movimientos_lotes",
        "gastos",
        "presupuestos_gasto",
        # Salen de las ventas que se borran; los ajustes quedan en la auditoría
        "ajustes_impulsor",
        "proyecciones_registradas",
    }
)

# Nunca van en el respaldo: no sirven para restaurar y no deben salir del sistema
COLUMNAS_SECRETAS = frozenset({"hash_contrasena", "hash_token"})
ENTIDADES_DE_SOPORTE = (EntidadAdjunto.COMPRA, EntidadAdjunto.GASTO)


@dataclass(frozen=True)
class Resultado:
    respaldo: Adjunto
    borrados: dict[str, int]


def tablas_a_borrar(conservar_maestros: bool) -> list[Table]:
    nombres = OPERATIVAS if conservar_maestros else OPERATIVAS | MAESTROS
    tablas = [t for t in Base.metadata.sorted_tables if t.name in nombres]
    # Ninguna tabla que se conserva puede apuntar a una que se borra
    for tabla in Base.metadata.sorted_tables:
        if tabla.name in nombres:
            continue
        for llave in tabla.foreign_keys:
            if llave.column.table.name in nombres:
                raise RuntimeError(f"{tabla.name} depende de {llave.column.table.name}")
    return tablas


# Excel ejecuta como fórmula una celda que empieza así: un nombre como «=HYPERLINK(...)»
# escrito en la ficha de un cliente se volvería un enlace al abrir el respaldo
INICIO_DE_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def _celda(valor: object) -> str:
    if valor is None:
        return ""
    # Solo el texto se neutraliza: los números negativos se guardan tal cual
    if isinstance(valor, str) and valor.startswith(INICIO_DE_FORMULA):
        return "'" + valor
    return str(valor)


def _a_csv(sesion: Session, tabla: Table, filtro: object = None) -> tuple[bytes, int]:
    columnas = [c for c in tabla.columns if c.name not in COLUMNAS_SECRETAS]
    consulta = select(*columnas)
    if filtro is not None:
        consulta = consulta.where(filtro)  # type: ignore[arg-type]
    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow([c.name for c in columnas])
    filas = 0
    for fila in sesion.execute(consulta):
        escritor.writerow([_celda(v) for v in fila])
        filas += 1
    # Con BOM: Excel abre bien las tildes
    return salida.getvalue().encode("utf-8-sig"), filas


def _armar_respaldo(
    sesion: Session, tablas: list[Table], actor: UsuarioActual, conservar_maestros: bool
) -> tuple[bytes, dict[str, int]]:
    conteos: dict[str, int] = {}
    huellas: dict[str, str] = {}
    contenido = io.BytesIO()
    with zipfile.ZipFile(contenido, "w", zipfile.ZIP_DEFLATED) as zip_:
        partes = [(t, None) for t in tablas]
        partes.append((Adjunto.__table__, Adjunto.entidad.in_(ENTIDADES_DE_SOPORTE)))  # type: ignore[arg-type]
        partes.append((Secuencia.__table__, None))  # type: ignore[arg-type]
        for tabla, filtro in partes:
            datos, filas = _a_csv(sesion, tabla, filtro)
            zip_.writestr(f"{tabla.name}.csv", datos)
            conteos[tabla.name] = filas
            huellas[f"{tabla.name}.csv"] = hashlib.sha256(datos).hexdigest()
        manifiesto = {
            "sistema": "Everest ERP",
            "creado_en": datetime.now(UTC).isoformat(),
            "creado_por": actor.correo,
            "conservo_catalogo_clientes_y_proveedores": conservar_maestros,
            "filas": conteos,
            "sha256": huellas,
            "nota": "Los archivos de los soportes siguen en el almacén: su clave está en "
            "adjuntos.csv. Un texto que empezaba con = + - @ lleva una comilla simple delante.",
        }
        zip_.writestr("manifiesto.json", json.dumps(manifiesto, ensure_ascii=False, indent=2))
    return contenido.getvalue(), conteos


def reiniciar(
    sesion: Session,
    actor: UsuarioActual,
    confirmacion: str,
    contrasena: str,
    conservar_maestros: bool,
    ip: str | None,
) -> Resultado:
    if confirmacion != PALABRA_DE_CONFIRMACION:
        raise ErrorDeNegocio(f"Para reiniciar, escriba {PALABRA_DE_CONFIRMACION} en mayúsculas")
    usuario = sesion.get(Usuario, actor.id)
    if usuario is None or not verificar_contrasena(contrasena, usuario.hash_contrasena):
        raise ErrorDeNegocio("La contraseña no es correcta")
    empresa_id = sesion.scalars(select(Empresa.id)).one()

    tablas = tablas_a_borrar(conservar_maestros)
    # Bloquea las tablas desde ya: nadie registra una venta entre el respaldo y el borrado
    nombres = ", ".join(f'"{t.name}"' for t in tablas)
    sesion.execute(text(f"LOCK TABLE {nombres}, adjuntos IN ACCESS EXCLUSIVE MODE"))

    zip_, conteos = _armar_respaldo(sesion, tablas, actor, conservar_maestros)
    momento = datetime.now(BOGOTA).strftime("%Y-%m-%d-%H%M")
    respaldo_id = uuid.uuid4()
    respaldo = Adjunto(
        id=respaldo_id,
        entidad=EntidadAdjunto.RESPALDO,
        entidad_id=empresa_id,
        nombre=f"respaldo-everest-{momento}.zip",
        tipo="application/zip",
        tamano=len(zip_),
        sha256=hashlib.sha256(zip_).hexdigest(),
        clave=f"respaldo/{empresa_id}/{respaldo_id}.zip",
        creado_por=actor.id,
    )
    almacen = obtener_almacen()
    almacen.guardar(respaldo.clave, zip_, respaldo.tipo)

    try:
        # Una sola instrucción: PostgreSQL resuelve el orden entre las tablas que se vacían
        sesion.execute(text(f"TRUNCATE {nombres} RESTART IDENTITY"))
        sesion.execute(delete(Adjunto).where(Adjunto.entidad.in_(ENTIDADES_DE_SOPORTE)))
        sesion.execute(update(Secuencia).values(siguiente=1))
        sesion.add(respaldo)
        borrados = {t.name: conteos[t.name] for t in tablas if conteos[t.name]}
        soportes = conteos.get(Adjunto.__tablename__, 0)
        if soportes:
            borrados["adjuntos"] = soportes
        auditoria.registrar(
            sesion,
            entidad="Sistema",
            entidad_id=empresa_id,
            accion="REINICIAR",
            usuario_id=actor.id,
            usuario_correo=actor.correo,
            ip=ip,
            despues={
                "conservo_catalogo_clientes_y_proveedores": conservar_maestros,
                "borrados": borrados,
                "respaldo_id": str(respaldo_id),
                "respaldo_sha256": respaldo.sha256,
            },
        )
        sesion.commit()
    except Exception:
        sesion.rollback()
        # No se borró nada: el respaldo sobra y no debe quedar suelto en el almacén
        almacen.borrar(respaldo.clave)
        raise
    return Resultado(respaldo, borrados)


def respaldos(sesion: Session) -> list[Adjunto]:
    return list(
        sesion.scalars(
            select(Adjunto)
            .where(Adjunto.entidad == EntidadAdjunto.RESPALDO, Adjunto.activo)
            .order_by(Adjunto.creado_en.desc())
        )
    )


def total_de_filas(sesion: Session, tabla: str) -> int:
    """Para las pruebas y el resumen: cuántas filas tiene una tabla."""
    return int(sesion.scalar(select(func.count()).select_from(Base.metadata.tables[tabla])) or 0)

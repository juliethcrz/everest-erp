"""Carga los datos de demostración en una base vacía.

Uso: uv run python -m everest_api.semilla
Pide el correo y la contraseña del administrador al ejecutarse: no quedan en ningún archivo.
"""

import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from getpass import getpass

from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.core import contrasenas
from everest_api.core.base_datos import SesionLocal
from everest_api.core.seguridad import hashear_contrasena
from everest_api.modulos.catalogo.modelos import Categoria, Producto, Variante
from everest_api.modulos.inventario.modelos import Lote, Movimiento, MovimientoLote, TipoMovimiento
from everest_api.modulos.nucleo.modelos import Empresa, Permiso, Rol, Secuencia, Sede, Usuario
from everest_api.modulos.nucleo.permisos import PERMISOS, PERMISOS_VENDEDOR
from everest_api.modulos.terceros.modelos import Tercero, TipoDocumento

CATEGORIAS = [
    ("Sábanas", "SAB"),
    ("Edredones", "EDR"),
    ("Cobijas", "COB"),
    ("Almohadas", "ALM"),
    ("Toallas", "TOA"),
]

# (categoría, código, nombre, marca, [(atributos, precio de venta, costo, cantidad inicial)])
PRODUCTOS = [
    (
        "SAB",
        "SAB-001",
        "Juego de sábanas 180 hilos",
        "Samytex",
        [
            ({"color": "Azul", "tamano": "Doble"}, 89000, 52000, 12),
            ({"color": "Blanco", "tamano": "Doble"}, 89000, 52000, 10),
            ({"color": "Gris", "tamano": "Queen"}, 109000, 64000, 8),
        ],
    ),
    (
        "SAB",
        "SAB-002",
        "Juego de sábanas algodón premium",
        "Cannon",
        [
            ({"color": "Beige", "tamano": "Queen"}, 189000, 118000, 6),
            ({"color": "Blanco", "tamano": "King"}, 219000, 137000, 4),
        ],
    ),
    (
        "EDR",
        "EDR-001",
        "Edredón doble faz",
        "Edredona",
        [
            ({"color": "Vino", "tamano": "Doble"}, 159000, 95000, 7),
            ({"color": "Gris", "tamano": "Queen"}, 179000, 108000, 5),
        ],
    ),
    (
        "COB",
        "COB-001",
        "Cobija ovejera",
        "Samytex",
        [
            ({"color": "Café", "tamano": "Doble"}, 99000, 58000, 9),
        ],
    ),
    (
        "ALM",
        "ALM-001",
        "Almohada fibra siliconada",
        "Samytex",
        [
            ({"tamano": "Estándar"}, 35000, 18000, 20),
        ],
    ),
    (
        "TOA",
        "TOA-001",
        "Toalla de baño",
        "Cannon",
        [
            ({"color": "Blanco"}, 45000, 26000, 15),
            ({"color": "Azul"}, 45000, 26000, 3),
        ],
    ),
]

# (nombre, dirección, municipio DIVIPOLA)
PROVEEDORES = [
    ("Samytex", "San Victorino", "11001"),
    ("Edredona", "Normandía", "11001"),
    ("Cannon", None, "11001"),
]

# Clientes de ejemplo con datos ficticios
# (nombre, cédula, celular, municipio DIVIPOLA): Chiscas, Tunja y Bogotá para ver el mapa
CLIENTES = [
    ("Marta Gómez", "1052345678", "3104567890", "15180"),
    ("Luis Carreño", "1049876543", "3209876543", "15180"),
    ("Rosa Pinzón", "24123456", "3112223344", "15001"),
    ("Andrea Suárez", "1057654321", "3001112233", "11001"),
]


def crear_base(sesion: Session, correo_admin: str, contrasena_admin: str) -> tuple[Sede, Usuario]:
    """Empresa, sede, permisos, roles, consecutivos y el usuario administrador."""
    sesion.add(Empresa(nombre="Everest D'Home", ciudad="Chiscas", moneda="COP"))
    chiscas = Sede(nombre="Chiscas", ciudad="Chiscas")
    sesion.add(chiscas)

    # Algunas migraciones crean permisos nuevos: se reutilizan los que ya existan
    existentes = {p.codigo: p for p in sesion.scalars(select(Permiso))}
    permisos = {
        codigo: existentes.get(codigo) or Permiso(codigo=codigo, descripcion=d)
        for codigo, d in PERMISOS.items()
    }
    sesion.add_all(permisos.values())
    administrador = Rol(
        nombre="Administrador",
        descripcion="Acceso completo",
        es_del_sistema=True,
        permisos=list(permisos.values()),
    )
    vendedor = Rol(
        nombre="Vendedor",
        descripcion="Ventas, clientes y abonos",
        es_del_sistema=True,
        permisos=[permisos[c] for c in PERMISOS_VENDEDOR],
    )
    sesion.add_all([administrador, vendedor])

    sesion.add_all(
        [
            Secuencia(codigo="VENTA", prefijo="VTA"),
            Secuencia(codigo="COMPRA", prefijo="REC"),
        ]
    )
    sesion.flush()

    admin = Usuario(
        correo=correo_admin,
        hash_contrasena=hashear_contrasena(contrasena_admin),
        nombre="Administración Everest",
        sede_id=chiscas.id,
        roles=[administrador],
    )
    sesion.add(admin)
    sesion.flush()
    return chiscas, admin


def _cargar(sesion: Session, correo_admin: str, contrasena_admin: str) -> None:
    chiscas, _ = crear_base(sesion, correo_admin, contrasena_admin)

    for nombre, direccion, municipio in PROVEEDORES:
        sesion.add(
            Tercero(
                es_proveedor=True,
                tipo_documento=TipoDocumento.SIN_IDENTIFICAR,
                nombre=nombre,
                direccion=direccion,
                municipio_codigo=municipio,
            )
        )
    for nombre, cedula, celular, municipio in CLIENTES:
        sesion.add(
            Tercero(
                es_cliente=True,
                tipo_documento=TipoDocumento.CC,
                numero_documento=cedula,
                nombre=nombre,
                celular=celular,
                municipio_codigo=municipio,
                canal_origen="Local",
                autoriza_tratamiento_datos=True,
                fecha_autorizacion=datetime.now(UTC),
                cupo_credito=Decimal("500000"),
            )
        )

    categorias = {prefijo: Categoria(nombre=n, prefijo=prefijo) for n, prefijo in CATEGORIAS}
    sesion.add_all(categorias.values())
    sesion.flush()

    fecha_saldo = datetime.now(UTC) - timedelta(days=30)
    for prefijo, codigo, nombre, marca, variantes in PRODUCTOS:
        producto = Producto(
            codigo=codigo, nombre=nombre, marca=marca, categoria_id=categorias[prefijo].id
        )
        sesion.add(producto)
        sesion.flush()
        for indice, (atributos, precio, costo, cantidad) in enumerate(variantes, start=1):
            variante = Variante(
                producto_id=producto.id,
                sku=f"{codigo}-{indice:02d}",
                atributos=atributos,
                precio_venta=Decimal(precio),
                stock_minimo=5,
            )
            sesion.add(variante)
            sesion.flush()

            lote = Lote(
                variante_id=variante.id,
                sede_id=chiscas.id,
                fecha_entrada=fecha_saldo,
                costo_unitario=Decimal(costo),
                cantidad_inicial=cantidad,
                cantidad_disponible=cantidad,
                origen_tipo="SALDO_INICIAL",
            )
            sesion.add(lote)
            sesion.flush()

            movimiento = Movimiento(
                variante_id=variante.id,
                sede_id=chiscas.id,
                tipo=TipoMovimiento.ENTRADA_SALDO_INICIAL,
                fecha=fecha_saldo,
                cantidad=cantidad,
                costo_total=Decimal(costo) * cantidad,
                observaciones="Saldo inicial de demostración",
            )
            movimiento.lotes.append(
                MovimientoLote(lote_id=lote.id, cantidad=cantidad, costo_unitario=Decimal(costo))
            )
            sesion.add(movimiento)


def main() -> None:
    correo = input("Correo del administrador: ").strip().lower()
    contrasena = getpass("Contraseña (no se muestra al escribir): ")
    if getpass("Confirme la contraseña: ") != contrasena:
        sys.exit("Las contraseñas no coinciden.")
    try:
        contrasenas.validar(contrasena, correo=correo, nombre="Administradora")
    except contrasenas.ContrasenaDebil as error:
        sys.exit(str(error))

    with SesionLocal.begin() as sesion:
        if sesion.scalar(select(Empresa)) is not None:
            sys.exit("La base ya tiene datos; la semilla solo se carga en una base vacía.")
        _cargar(sesion, correo, contrasena)
    print("Datos de demostración cargados.")


if __name__ == "__main__":
    main()

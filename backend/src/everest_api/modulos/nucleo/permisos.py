"""Catálogo de permisos del sistema. Los roles se arman combinándolos."""

PERMISOS: dict[str, str] = {
    "usuarios.gestionar": "Crear usuarios y asignar roles",
    "catalogo.ver": "Consultar productos y precios",
    "catalogo.gestionar": "Crear y editar productos, variantes y precios",
    "inventario.ver": "Consultar existencias y kardex",
    "inventario.ajustar": "Registrar ajustes de inventario",
    "compras.registrar": "Registrar compras a proveedores",
    "compras.anular": "Anular compras",
    "terceros.ver": "Consultar clientes y proveedores",
    "terceros.gestionar": "Crear y editar clientes y proveedores",
    "ventas.crear": "Registrar ventas",
    "ventas.ver": "Consultar ventas",
    "ventas.anular": "Anular ventas",
    "ventas.descuento_sin_tope": "Dar descuentos por encima del tope permitido",
    "cartera.ver": "Consultar cuentas por cobrar",
    "cartera.abonar": "Registrar abonos",
    "cartera.exceder_cupo": "Vender a crédito por encima del cupo del cliente",
    "costos.ver": "Ver costos y márgenes",
    "gastos.ver": "Consultar gastos, presupuesto y utilidad",
    "gastos.registrar": "Registrar y anular gastos, gastos fijos y presupuesto",
    "cartera.eliminar_abono": "Eliminar y restaurar abonos",
    "configuracion.gestionar": "Cambiar los datos y parámetros de la empresa",
    "dashboard.ver": "Ver el tablero de indicadores",
    "estadisticas.ver": "Ver las estadísticas del negocio",
}

PERMISOS_VENDEDOR = [
    "catalogo.ver",
    "inventario.ver",
    "terceros.ver",
    "terceros.gestionar",
    "ventas.crear",
    "ventas.ver",
    "cartera.ver",
    "cartera.abonar",
]

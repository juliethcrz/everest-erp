import { Link } from "@tanstack/react-router";

import { Button } from "@/componentes/ui/button";

export function NoEncontrada() {
  return (
    <div className="flex min-h-[60dvh] flex-col items-center justify-center text-center">
      <p className="text-sm font-semibold text-primary">404</p>
      <h1 className="mt-2 text-2xl font-semibold">Esta página no existe</h1>
      <p className="mt-2 text-muted-foreground">Verifique la dirección o regrese al inicio.</p>
      <Button asChild className="mt-6">
        <Link to="/">Ir al inicio</Link>
      </Button>
    </div>
  );
}

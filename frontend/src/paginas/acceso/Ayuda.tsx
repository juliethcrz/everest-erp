import { CircleHelp, Mail, MessageCircle } from "lucide-react";
import { Popover } from "radix-ui";

import { useMarca } from "@/componentes/marca/useMarca";

/** «¿Necesitas ayuda?»: a quién acudir si no puedes ingresar. */
export function Ayuda() {
  const { nombre, correo, telefono } = useMarca();
  const whatsapp = telefono?.replace(/\D/g, "");

  return (
    <Popover.Root>
      <Popover.Trigger className="flex min-h-11 items-center gap-3 rounded-md text-[15px] font-medium text-marca outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring/50">
        <CircleHelp className="size-[30px] stroke-[1.5]" aria-hidden="true" />
        ¿Necesitas ayuda?
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          side="top"
          align="start"
          sideOffset={10}
          className="z-50 w-80 rounded-xl border bg-popover p-4 text-sm text-popover-foreground shadow-3"
        >
          <p className="font-semibold">¿Problemas para ingresar?</p>
          <p className="mt-1 text-muted-foreground">
            Para recuperar la contraseña, use «¿Olvidó su contraseña?». Para crear o desbloquear una
            cuenta, contacte al administrador de {nombre}.
          </p>
          {(correo ?? whatsapp) && (
            <div className="mt-3 grid gap-2">
              {correo && (
                <a href={`mailto:${correo}`} className="flex items-center gap-2 text-enlace">
                  <Mail className="size-4" aria-hidden="true" /> {correo}
                </a>
              )}
              {whatsapp && (
                <a
                  href={`https://wa.me/57${whatsapp.slice(-10)}`}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-2 text-enlace"
                >
                  <MessageCircle className="size-4" aria-hidden="true" /> Escribir por WhatsApp
                </a>
              )}
            </div>
          )}
          <Popover.Arrow className="fill-popover" />
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

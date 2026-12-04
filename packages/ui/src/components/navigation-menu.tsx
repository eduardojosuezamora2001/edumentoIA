import { NavigationMenu as Primitive } from "@base-ui/react/navigation-menu"
import { ArrowDown01Icon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"

export function NavigationMenu(props: Primitive.Root.Props) {
  return <Primitive.Root data-slot="navigation-menu" {...props}>
    {props.children}
    <Primitive.Portal>
      <Primitive.Positioner sideOffset={8} align="start" className="z-50 max-w-(--available-width)">
        <Primitive.Popup className="rounded-xl border bg-popover text-popover-foreground shadow-md">
          <Primitive.Viewport />
        </Primitive.Popup>
      </Primitive.Positioner>
    </Primitive.Portal>
  </Primitive.Root>
}

export function NavigationMenuList(props: Primitive.List.Props) {
  return <Primitive.List className="flex flex-wrap items-center gap-1" {...props} />
}

export const NavigationMenuItem = Primitive.Item
export const NavigationMenuContent = Primitive.Content

export function NavigationMenuTrigger({ children, ...props }: Primitive.Trigger.Props) {
  return <Primitive.Trigger className="group flex min-h-9 items-center gap-2 rounded-md px-3 py-2 text-sm font-medium hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring data-popup-open:bg-muted" {...props}>
    {children}
    <HugeiconsIcon icon={ArrowDown01Icon} className="size-3.5 group-aria-expanded:rotate-180" aria-hidden="true" />
  </Primitive.Trigger>
}

export function NavigationMenuLink(props: Primitive.Link.Props) {
  return <Primitive.Link
    className="flex min-h-9 items-center rounded-md px-3 py-2 text-sm font-medium hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring data-active:bg-muted"
    {...props} />
}

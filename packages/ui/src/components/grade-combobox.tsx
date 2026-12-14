import { Combobox } from "@base-ui/react/combobox"
import { ArrowDown01Icon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"
import { Input } from "./input"

export function GradeCombobox({ id, options, value, onChange, emptyLabel }: {
  id: string
  options: { value: string; label: string }[]
  value: string
  onChange: (value: string) => void
  emptyLabel: string
}) {
  return <Combobox.Root items={options} value={options.find(option => option.value === value) ?? null}
    itemToStringLabel={option => option.label}
    onValueChange={option => onChange(option?.value ?? "")}>
    <div className="relative">
      <Combobox.Input render={<Input id={id} className="h-9 pr-8" placeholder={emptyLabel} />} />
      <Combobox.Trigger type="button" aria-label={emptyLabel} className="absolute inset-y-0 right-0 flex items-center px-2">
        <HugeiconsIcon icon={ArrowDown01Icon} className="size-4" aria-hidden="true" />
      </Combobox.Trigger>
    </div>
    <Combobox.Portal>
      <Combobox.Positioner sideOffset={4} className="z-50">
        <Combobox.Popup className="w-(--anchor-width) rounded-lg border bg-popover p-1 text-popover-foreground shadow-md">
          <Combobox.List className="max-h-56 overflow-auto">
            {(option: (typeof options)[number]) => <Combobox.Item key={option.value} value={option}
              className="cursor-default rounded-md px-2 py-1.5 text-sm data-highlighted:bg-accent data-selected:font-semibold">
              {option.label}
            </Combobox.Item>}
          </Combobox.List>
        </Combobox.Popup>
      </Combobox.Positioner>
    </Combobox.Portal>
  </Combobox.Root>
}

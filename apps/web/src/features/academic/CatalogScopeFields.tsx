import { useId } from "react"
import { useTranslation } from "react-i18next"
import { Input } from "@workspace/ui/components/input"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"

export function Choice({
  name,
  label,
  options,
  optional = false,
  placeholder,
  defaultValue,
  value,
  onChange,
}: {
  name: string
  label: string
  options: { id: string; label: string }[]
  optional?: boolean
  placeholder?: string
  defaultValue?: string
  value?: string
  onChange?: (value: string) => void
}) {
  const { t } = useTranslation("academic")
  const id = useId()
  return (
    <div className="grid gap-1 text-sm">
      <label htmlFor={id}>{label}</label>
      <NativeSelect
        id={id}
        className="w-full"
        name={name}
        value={value}
        defaultValue={defaultValue}
        onChange={onChange ? (event) => onChange(event.target.value) : undefined}
        required={!optional}
      >
        <NativeSelectOption value="">{placeholder ?? t(optional ? "notSet" : "select")}</NativeSelectOption>
        {options.map((option) => (
          <NativeSelectOption key={option.id} value={option.id}>{option.label}</NativeSelectOption>
        ))}
      </NativeSelect>
    </div>
  )
}

export function CatalogDocumentScope({ grades }: { grades: number[] }) {
  const { t } = useTranslation("academic")
  if (grades.length === 1) {
    return (
      <div className="self-center text-sm">
        <input type="hidden" name="position" value={grades[0]} />
        {t("catalogDocumentGrade", { grade: grades[0] })}
      </div>
    )
  }
  if (grades.length > 1) {
    return (
      <Choice
        name="position"
        label={t("catalogDocumentScope")}
        defaultValue="0"
        options={[
          { id: "0", label: t("catalogWholeCycle") },
          ...grades.map((grade) => ({ id: String(grade), label: t("catalogGradeName", { grade }) })),
        ]}
      />
    )
  }
  return (
    <label className="grid gap-1 text-sm">
      {t("catalogLevelPosition")}
      <Input type="number" name="position" min={0} max={2147483647} defaultValue={0} required />
    </label>
  )
}

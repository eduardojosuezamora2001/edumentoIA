import { useTranslation } from "react-i18next"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { useTheme } from "./theme-provider"

export function Preferences() {
  const { t, i18n } = useTranslation(); const { theme, setTheme } = useTheme()
  return <FieldGroup className="grid gap-4 sm:grid-cols-2">
    <Field>
      <FieldLabel htmlFor="workspace-language">{t("language")}</FieldLabel>
      <NativeSelect id="workspace-language" className="w-full" value={i18n.language} onChange={event => void i18n.changeLanguage(event.target.value)}>
        <NativeSelectOption value="es-CR" lang="es-CR">Español (Costa Rica)</NativeSelectOption>
        <NativeSelectOption value="en" lang="en">English</NativeSelectOption>
      </NativeSelect>
    </Field>
    <Field>
      <FieldLabel htmlFor="workspace-theme">{t("theme")}</FieldLabel>
      <NativeSelect id="workspace-theme" className="w-full" value={theme} onChange={event => setTheme(event.target.value as "light" | "dark" | "system")}>
        <NativeSelectOption value="light">{t("light")}</NativeSelectOption>
        <NativeSelectOption value="dark">{t("dark")}</NativeSelectOption>
        <NativeSelectOption value="system">{t("system")}</NativeSelectOption>
      </NativeSelect>
    </Field>
  </FieldGroup>
}

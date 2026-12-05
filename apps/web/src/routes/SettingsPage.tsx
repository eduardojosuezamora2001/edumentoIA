import { Card, CardContent, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { PageHeading } from "../components/WorkspaceUI"
import { useTranslation } from "react-i18next"
import { Preferences } from "../components/WorkspacePreferences"

export function SettingsPage() {
  const { t } = useTranslation()
  return <>
    <PageHeading title={t("workspaceSettings")} />
    <Card className="w-full max-w-2xl">
      <CardHeader><CardTitle>{t("workspacePreferences")}</CardTitle></CardHeader>
      <CardContent><Preferences /></CardContent>
    </Card>
  </>
}

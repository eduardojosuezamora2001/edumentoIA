import { useId, useState } from "react"
import { useTranslation } from "react-i18next"
import { Upload01Icon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"
import { Button } from "@workspace/ui/components/button"

const maxFiles = 3
const maxBytes = 5 * 1024 * 1024
const fileKey = (file: File) => JSON.stringify([file.name, file.size, file.lastModified])

export async function encodeGenerationPdf(file: File) {
  return new Promise<{ name: string; pdf_base64: string }>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve({ name: file.name, pdf_base64: String(reader.result).split(",")[1] ?? "" })
    reader.onerror = () => reject(reader.error)
    reader.onabort = () => reject(new Error("PDF read aborted"))
    reader.readAsDataURL(file)
  })
}

export function GenerationPdfDropzone({ files, onChange, disabled }: {
  files: File[]
  onChange: (files: File[]) => void
  disabled: boolean
}) {
  const { t, i18n } = useTranslation("classroom")
  const id = useId()
  const [error, setError] = useState("")
  const [dragging, setDragging] = useState(false)
  const size = new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 1 })
  function add(incoming: FileList | File[]) {
    if (disabled) return
    setError("")
    const next = new Map(files.map(file => [fileKey(file), file]))
    for (const file of Array.from(incoming)) {
      if (next.has(fileKey(file))) continue
      if (!file.name.toLowerCase().endsWith(".pdf") || file.size === 0 || file.name.length > 200) {
        setError("generationFileTypeError")
      } else if (file.size > maxBytes) {
        setError("generationFileSizeError")
      } else if (next.size >= maxFiles) {
        setError("generationFileCountError")
      } else {
        next.set(fileKey(file), file)
      }
    }
    onChange(Array.from(next.values()))
  }
  return <fieldset disabled={disabled} className="grid min-w-0 gap-3">
    <legend className="mb-2 font-medium">{t("generationExtraDocuments")}</legend>
    <div data-dragging={dragging && !disabled}
      className="grid justify-items-center gap-2 rounded-xl border border-dashed bg-muted/30 p-5 text-center data-[dragging=true]:border-primary data-[dragging=true]:bg-primary/10"
      onDragOver={event => { event.preventDefault(); if (!disabled) setDragging(true) }}
      onDragLeave={event => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false)
      }}
      onDrop={event => { event.preventDefault(); setDragging(false); add(event.dataTransfer.files) }}>
      <HugeiconsIcon icon={Upload01Icon} aria-hidden="true" />
      <label htmlFor={id} className="cursor-pointer font-medium">{t("generationDropPdfs")}</label>
      <p id={id + "-hint"} className="text-sm text-muted-foreground">{t("generationPdfLimits")}</p>
      <input id={id} type="file" accept=".pdf,application/pdf" multiple aria-describedby={id + "-hint"}
        className="max-w-full text-sm text-muted-foreground file:mr-3 file:rounded-md file:border file:bg-background file:px-3 file:py-1.5 file:text-foreground"
        onChange={event => {
          if (event.currentTarget.files) add(event.currentTarget.files)
          event.currentTarget.value = ""
        }} />
    </div>
    {files.length > 0 ? <ul className="grid gap-2">
      {files.map(file => (
        <li key={fileKey(file)} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-2 text-sm">
          <div className="min-w-0">
            <p className="font-medium wrap-anywhere">{file.name}</p>
            <p className="text-muted-foreground">{size.format(file.size / (1024 * 1024))} MB</p>
          </div>
          <Button type="button" variant="ghost" size="sm" aria-label={t("generationRemoveNamedFile", { name: file.name })}
            onClick={() => { setError(""); onChange(files.filter(item => item !== file)) }}>
            {t("generationRemoveFile")}
          </Button>
        </li>
      ))}
    </ul> : null}
    {error ? <p role="alert" className="text-sm text-destructive">{t(error)}</p> : null}
  </fieldset>
}

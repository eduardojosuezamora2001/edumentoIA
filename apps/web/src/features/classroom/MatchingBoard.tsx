import { useLayoutEffect, useRef, useState, type DragEvent, type ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { BadgeXIcon, CheckmarkCircle02Icon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"

type Card = { id: string; content: ReactNode; linked?: boolean }
type Link = { left: string; right: string }
type Side = "left" | "right"
type DragCard = { side: Side; id: string }
type Line = { x: number; y: number; width: number; angle: number; category: string }

const pairColors = [
  "var(--chart-1)",
  "var(--success)",
  "var(--warning)",
  "var(--destructive)",
]

export function MatchingBoard({
  left,
  right,
  links,
  onReorder,
}: {
  left: Card[]
  right: Card[]
  links: Link[]
  onReorder?: (side: Side, source: string, target: string) => void
}) {
  const { t } = useTranslation("classroom")
  const board = useRef<HTMLDivElement>(null)
  const [lines, setLines] = useState<Line[]>([])
  const [dragged, setDragged] = useState<DragCard | null>(null)
  const [dropTarget, setDropTarget] = useState<DragCard | null>(null)
  const categoryColors = new Map(left.map(({ id }, index) => [
    id, pairColors[index % pairColors.length],
  ]))
  const optionCategories = new Map(links.map(({ left, right }) => [right, left]))

  function startDrag(event: DragEvent<HTMLButtonElement>, side: Side, id: string) {
    setDragged({ side, id })
    event.dataTransfer.setData("text/plain", id)
    event.dataTransfer.effectAllowed = "move"
  }

  function endDrag() {
    setDragged(null)
    setDropTarget(null)
  }

  function allowDrop(event: DragEvent<HTMLDivElement>, side: Side, id: string) {
    const source = dragged
    if (source?.side !== side || source.id === id) return
    event.preventDefault()
    event.dataTransfer.dropEffect = "move"
    setDropTarget((current) => current?.side === side && current.id === id ? current : { side, id })
  }

  function dropCard(event: DragEvent<HTMLDivElement>, side: Side, id: string) {
    event.preventDefault()
    const source = dragged
    endDrag()
    if (source?.side === side && source.id !== id) onReorder?.(side, source.id, id)
  }

  useLayoutEffect(() => {
    const root = board.current
    if (!root) return
    const nodes = Array.from(root.querySelectorAll<HTMLElement>("[data-match-side]"))
    const leftNodes = new Map(nodes.filter((node) => node.dataset.matchSide === "left").map((node) => [node.dataset.matchId, node]))
    const rightNodes = new Map(nodes.filter((node) => node.dataset.matchSide === "right").map((node) => [node.dataset.matchId, node]))
    function measure() {
      if (!root) return
      const frame = root.getBoundingClientRect()
      setLines(links.flatMap(({ left, right }) => {
        const start = leftNodes.get(left)?.getBoundingClientRect()
        const end = rightNodes.get(right)?.getBoundingClientRect()
        if (!start || !end) return []
        const x = start.left + start.width / 2 - frame.left
        const y = start.top + start.height / 2 - frame.top
        const dx = end.left + end.width / 2 - frame.left - x
        const dy = end.top + end.height / 2 - frame.top - y
        return [{ x, y, width: Math.hypot(dx, dy), angle: Math.atan2(dy, dx), category: left }]
      }))
    }
    measure()
    if (typeof ResizeObserver === "undefined") return
    const observer = new ResizeObserver(measure)
    observer.observe(root)
    nodes.forEach((node) => {
      if (node.parentElement) observer.observe(node.parentElement)
    })
    return () => observer.disconnect()
  }, [links, left, right])

  return (
    <div ref={board} className="relative grid min-w-0 grid-cols-2 gap-x-9 gap-y-2 sm:gap-x-20">
      <h4 className="text-sm font-semibold">{t("matchingCategories")}</h4>
      <h4 className="text-sm font-semibold">{t("matchingOptions")}</h4>
      {Array.from({ length: Math.max(left.length, right.length) }, (_, index) =>
        (["left", "right"] as const).map((side) => {
          const column = side === "left" ? left : right
          const card = column[index]
          if (!card) return <div key={side + index} />
          const category = side === "left" ? card.id : optionCategories.get(card.id)
          const color = category === undefined ? undefined : categoryColors.get(category)
          return (
            <div
              key={side + card.id}
              className="relative flex min-w-0 rounded-lg border bg-card"
              onDragOver={onReorder ? (event) => allowDrop(event, side, card.id) : undefined}
              onDragLeave={onReorder ? (event) => {
                if (event.relatedTarget instanceof Node && event.currentTarget.contains(event.relatedTarget)) return
                setDropTarget((current) => current?.side === side && current.id === card.id ? null : current)
              } : undefined}
              onDrop={onReorder ? (event) => dropCard(event, side, card.id) : undefined}
              style={color ? {
                borderColor: `color-mix(in oklab, ${color} 66%, var(--border))`,
                backgroundColor: `color-mix(in oklab, ${color} 14%, var(--card))`,
                outline: dropTarget?.side === side && dropTarget.id === card.id ? "2px solid var(--ring)" : undefined,
              } : undefined}
            >
              <div className="flex min-w-0 flex-1 flex-col p-2 sm:p-3">
                {onReorder && column.length > 1 && (
                  <Button type="button" variant="ghost" size="sm" draggable
                    className="self-end cursor-grab active:cursor-grabbing"
                    aria-label={t(side === "left" ? "reorderMatchingCategory" : "reorderMatchingOption", { position: index + 1 })}
                    onDragStart={(event) => startDrag(event, side, card.id)}
                    onDragEnd={endDrag}
                    onKeyDown={(event) => {
                      if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return
                      event.preventDefault()
                      const target = column[index + (event.key === "ArrowUp" ? -1 : 1)]
                      if (target) onReorder(side, card.id, target.id)
                    }}
                  >
                    <span aria-hidden="true">⠿</span>
                  </Button>
                )}
                {card.content}
              </div>
              <span
                aria-hidden="true"
                data-match-side={side}
                data-match-id={card.id}
                className={`absolute top-1/2 z-10 size-3 -translate-y-1/2 rounded-full border-2 border-muted-foreground bg-card ${side === "left" ? "-right-1.5" : "-left-1.5"}`}
                style={color ? { borderColor: color, backgroundColor: card.linked ? color : undefined } : undefined}
              />
            </div>
          )
        })
      )}
      <div aria-hidden="true" className="pointer-events-none absolute inset-0">
        {lines.map(({ x, y, width, angle, category }) => (
          <span key={category} className="absolute h-0.5 origin-left rounded-full bg-primary"
            style={{ left: x, top: y, width, backgroundColor: categoryColors.get(category), transform: `rotate(${angle}rad)` }} />
        ))}
      </div>
    </div>
  )
}

export function matchingAnswer(value: string | string[] | Record<string, string> | undefined) {
  return value && typeof value === "object" && !Array.isArray(value) ? value : {}
}

function PairResult({ correct }: { correct?: boolean }) {
  const { t } = useTranslation("classroom")
  if (correct === undefined) return null
  return <>
    <HugeiconsIcon icon={correct ? CheckmarkCircle02Icon : BadgeXIcon}
      aria-hidden="true" className={correct ? "size-5 text-success" : "size-5 text-destructive"} />
    <span className="sr-only">{t(correct ? "matchingPairCorrect" : "matchingPairIncorrect")}</span>
  </>
}

export function MatchingQuestion({
  left,
  right,
  value,
  onChange,
  disabled,
  pairResults,
}: {
  left: readonly string[]
  right: readonly string[]
  value: Record<string, string>
  onChange: (value: Record<string, string>) => void
  disabled?: boolean
  pairResults?: Record<string, boolean>
}) {
  const { t } = useTranslation("classroom")
  const [active, setActive] = useState<string>()
  const pairs = new Map(Object.entries(value).filter(([key, option]) => left.includes(key) && right.includes(option)))
  const links = Array.from(pairs, ([left, right]) => ({ left, right }))
  const linkedOptions = new Map(links.map(({ left, right }) => [right, left]))
  const results = new Map(Object.entries(pairResults ?? {}))

  function connect(option: string) {
    if (active === undefined) return
    for (const [category, assigned] of pairs) {
      if (assigned === option) pairs.delete(category)
    }
    pairs.set(active, option)
    onChange(Object.fromEntries(pairs))
    setActive(undefined)
  }

  return (
    <div className="grid gap-3">
      {!disabled && <p className="text-sm text-muted-foreground">{t("matchingInstructions")}</p>}
      <MatchingBoard
        links={links}
        left={left.map((category, index) => ({
          id: category,
          linked: pairs.has(category),
          content: <>
            <Button type="button" variant={active === category ? "secondary" : "ghost"}
              className="h-auto min-h-11 min-w-0 justify-start whitespace-normal text-left [overflow-wrap:anywhere]"
              disabled={disabled} aria-pressed={active === category}
              onClick={() => setActive(active === category ? undefined : category)}>
              <span className="min-w-0 flex-1">{index + 1}. {category}</span>
              <PairResult correct={pairs.has(category) ? results.get(category) : undefined} />
            </Button>
            {pairs.has(category) && (
              <span className="px-2 text-xs text-muted-foreground">
                {t("matchingLinkedTo", { option: right.indexOf(pairs.get(category)!) + 1 })}
              </span>
            )}
            {!disabled && active === category && pairs.has(category) && (
              <Button type="button" variant="ghost" size="sm" onClick={() => {
                pairs.delete(category)
                onChange(Object.fromEntries(pairs))
                setActive(undefined)
              }}>{t("removeMatchingLink")}</Button>
            )}
          </>,
        }))}
        right={right.map((option, index) => ({
          id: option,
          linked: linkedOptions.has(option),
          content: <Button type="button" variant="ghost"
            className="h-auto min-h-11 min-w-0 justify-start whitespace-normal text-left [overflow-wrap:anywhere]"
            disabled={disabled} aria-disabled={active === undefined || undefined}
            onClick={() => connect(option)}>
            <span className="min-w-0 flex-1">{index + 1}. {option}</span>
            <PairResult correct={results.get(linkedOptions.get(option) ?? "")} />
          </Button>,
        }))}
      />
      <p role="status" className="text-sm text-muted-foreground">
        {t("matchingProgress", { linked: pairs.size, total: left.length })}
      </p>
    </div>
  )
}

const classrooms = [
  { subject: "Español", code: "9-1", tone: "jade" },
  { subject: "Matemáticas", code: "9-1", tone: "blue" },
  { subject: "Ciencias", code: "9-2", tone: "jade" },
  { subject: "Estudios Sociales", code: "8-1", tone: "clay" },
  { subject: "Inglés", code: "8-2", tone: "blue" },
  { subject: "Educación Cívica", code: "7-1", tone: "clay" },
  { subject: "Español", code: "7-2", tone: "jade" },
  { subject: "Matemáticas", code: "8-2", tone: "blue" },
]

const byId = (id) => document.getElementById(id)
const theme = byId("theme")
const themeKey = "edumentor-brand-preview-theme"
try {
  const savedTheme = localStorage.getItem(themeKey)
  if (["system", "light", "dark"].includes(savedTheme)) theme.value = savedTheme
} catch { /* Local files may restrict storage. */ }
function applyTheme() {
  if (theme.value === "system") delete document.documentElement.dataset.theme
  else document.documentElement.dataset.theme = theme.value
}
applyTheme()
theme.addEventListener("change", () => {
  applyTheme()
  try { localStorage.setItem(themeKey, theme.value) } catch { /* The current theme still applies. */ }
})

const sidebar = byId("sidebar")
const menu = document.querySelector(".menu-toggle")
function toggleMenu(open) {
  sidebar.classList.toggle("is-open", open)
  menu.setAttribute("aria-expanded", String(open))
  if (open) sidebar.querySelector("nav a").focus()
}
menu.addEventListener("click", () => toggleMenu(menu.getAttribute("aria-expanded") === "false"))
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && sidebar.classList.contains("is-open") && menu.offsetWidth) {
    toggleMenu(false)
    menu.focus()
  }
})
sidebar.querySelector("[aria-current]").addEventListener("click", () => toggleMenu(false))

const tabs = Array.from(document.querySelectorAll('[role="tab"]'))
function selectTab(tab) {
  for (const item of tabs) {
    const selected = item === tab
    item.setAttribute("aria-selected", String(selected))
    item.tabIndex = selected ? 0 : -1
    byId(item.getAttribute("aria-controls")).hidden = !selected
  }
}
tabs.forEach((tab, index) => {
  tab.addEventListener("click", () => selectTab(tab))
  tab.addEventListener("keydown", (event) => {
    const destinations = { ArrowRight: (index + 1) % tabs.length, ArrowLeft: (index + tabs.length - 1) % tabs.length, Home: 0, End: tabs.length - 1 }
    if (!Object.hasOwn(destinations, event.key)) return
    event.preventDefault()
    const target = tabs[destinations[event.key]]
    selectTab(target)
    target.focus()
  })
})

const search = byId("search")
const limit = byId("limit")
const previous = byId("previous")
const next = byId("next")
const dialog = byId("room-dialog")
let page = 1
const normalize = (text) => text.trim().toLocaleLowerCase("es-CR").normalize("NFD").replace(/\p{M}/gu, "")

function element(tag, className, text = "") {
  const node = document.createElement(tag)
  node.className = className
  node.textContent = text
  return node
}

function roomCard(room) {
  const card = element("li", "room")
  const folio = element("div", "folio")
  folio.dataset.tone = room.tone
  folio.append(element("strong", "", room.code))
  const content = element("div", "room-body")
  content.append(element("h2", "", room.subject), element("p", "", `Sección ${room.code}`))
  const footer = element("div", "room-footer")
  const open = element("button", "", "Abrir aula →")
  open.type = "button"
  open.setAttribute("aria-label", `Abrir aula de ${room.subject}, sección ${room.code}`)
  open.addEventListener("click", () => {
    byId("dialog-title").textContent = room.subject
    byId("dialog-code").textContent = `Sección ${room.code}`
    dialog.showModal()
  })
  footer.append(open)
  card.append(folio, content, footer)
  return card
}

function renderRooms() {
  const term = normalize(search.value)
  const matches = classrooms.filter((room) => normalize(`${room.subject} ${room.code}`).includes(term))
  const size = Number(limit.value)
  const totalPages = Math.max(1, Math.ceil(matches.length / size))
  page = Math.min(Math.max(1, page), totalPages)
  const visible = matches.slice((page - 1) * size, page * size)
  byId("rooms").replaceChildren(...visible.map(roomCard))
  byId("empty").hidden = matches.length > 0
  byId("results").textContent = `Mostrando ${visible.length} de ${matches.length} aulas`
  byId("page").textContent = `Página ${page} de ${totalPages}`
  previous.disabled = page === 1
  next.disabled = page === totalPages
}

search.addEventListener("input", () => { page = 1; renderRooms() })
limit.addEventListener("change", () => { page = 1; renderRooms() })
previous.addEventListener("click", () => { page -= 1; renderRooms() })
next.addEventListener("click", () => { page += 1; renderRooms() })
renderRooms()

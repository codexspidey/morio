import { configuration, finishLogin, redirectToLogin, request } from "./signin.js"

const $ = (selector) => document.querySelector(selector)
const question = $("#question")
const notice = $("#notice")
const access = $("#access")
const key = $("#key")
const choices = $("#choices")
const thread = $("#thread")
let config, token, sessionId, busy = false
let isMock = false

function element(tag, text, className) {
  const node = document.createElement(tag)
  if (text !== undefined) node.textContent = text
  if (className) node.className = className
  return node
}

function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg")
  const use = document.createElementNS(svg.namespaceURI, "use")
  use.setAttribute("href", "#i-" + name)
  svg.setAttribute("aria-hidden", "true")
  svg.append(use)
  return svg
}

function button(text, className, click) {
  const node = element("button", text, className)
  node.type = "button"
  node.onclick = click
  return node
}

function tell(message = "", success = false) {
  notice.classList.toggle("success", success)
  notice.textContent = message
}

function setBusy(value) {
  busy = value
  question.readOnly = value
  for (const control of document.querySelectorAll("#send,#reset,#actions,#remove,#account,.proposal button")) {
    control.disabled = value
  }
}

function toggleChoices(show) {
  choices.hidden = !show
  $("#actions").setAttribute("aria-expanded", String(show))
}

function resize() {
  question.style.height = "auto"
  question.style.height = question.scrollHeight + "px"
  $("#counter").hidden = question.value.length < 3500
  $("#counter").textContent = question.value.length + "/4000"
}

function draft(text) {
  toggleChoices(false)
  question.value = text
  describeAction()
  resize()
  question.focus({ preventScroll: true })
  question.setSelectionRange(text.length, text.length)
}

function clearChat(keepDraft = false) {
  sessionId = undefined
  thread.replaceChildren()
  document.body.classList.remove("chatting")
  $("#conversation").hidden = $("#reset").hidden = $("#remove").hidden = true
  question.placeholder = "Ask a question…"
  question.rows = 2
  tell()
  draft(keepDraft ? question.value : "")
  window.scrollTo(0, 0)
}

function signOut(keepDraft = false) {
  token = undefined
  isMock = false
  $("#account").hidden = true
  $("#login").hidden = false
  $("#profile").close()
  clearChat(keepDraft)
}

function expired() {
  signOut(true)
  tell("Your session has expired. Sign in again to continue.")
}

async function signIn(value, signal) {
  const user = await (await request("/me", {
    headers: { Authorization: "Bearer " + value },
    signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(20000)]) : AbortSignal.timeout(20000),
  })).json()
  signal?.throwIfAborted()
  token = value
  isMock = user.tool_mode === "mock"
  for (const role of document.querySelectorAll(".role")) role.textContent = user.role
  $(".initial").textContent = user.role[0].toUpperCase()
  $("#account").ariaLabel = "Account, " + user.role
  $("#mode").textContent = isMock
    ? "Practice mode. Approvals are recorded here without contacting external services."
    : "Live mode. Approving a request can send it to an external service."
  $("#account").hidden = $("#login").disabled = false
  $("#login").hidden = true
  access.close()
  describeAction()
  tell(question.value ? "Signed in. Review your draft and send when ready." : "Signed in.", true)
  question.focus({ preventScroll: true })
}

async function startLogin() {
  if (config === undefined) return init()
  if (!config) {
    access.showModal()
    key.focus()
    return
  }
  try {
    await redirectToLogin(config, question.value)
  } catch {
    tell("Couldn’t start sign-in. Allow session storage and try again.")
  }
}

async function init() {
  $("#login").disabled = $("#send").disabled = true
  try {
    config = await configuration()
    if (config) {
      const value = await finishLogin(config, draft)
      if (value) await signIn(value)
    }
  } catch {
    tell(config === undefined
      ? "Can’t reach sign-in settings. Select Sign in to retry."
      : "Company sign-in didn’t finish. Select Sign in to try again.")
  } finally {
    $("#login").disabled = $("#send").disabled = false
  }
}

$("#authenticate").onsubmit = async event => {
  event.preventDefault()
  const submit = $("#authenticate button")
  if (submit.disabled) return
  submit.disabled = true
  $(".message").textContent = "Checking token…"
  const check = new AbortController()
  access.onclose = () => {
    check.abort()
    key.value = ""
    $(".message").textContent = ""
  }
  try {
    await signIn(key.value.trim(), check.signal)
  } catch (error) {
    if (check.signal.aborted) return
    $(".message").textContent = [401, 403].includes(error.status)
      ? "This token is invalid or expired. Generate a new one and paste it here."
      : error.status === 429 ? "Too many requests. Wait a minute and try again."
      : "Couldn’t verify your token. Check the service and try again."
    key.select()
  } finally {
    submit.disabled = false
  }
}
access.onclose = () => { key.value = "" }
$("#login").onclick = startLogin
$("#account").onclick = () => $("#profile").showModal()
$("#logout").onclick = () => signOut()
$("#reset").onclick = () => clearChat()
$("#help").onclick = () => $("#guide").showModal()
for (const close of document.querySelectorAll("[data-close]")) {
  close.onclick = () => close.closest("dialog").close()
}
window.addEventListener("pageshow", event => {
  if (event.persisted) location.reload()
})

const examples = [
  ["leave", "Time off", "How much annual leave do I get?", "How much sick leave can I take?", "How long is parental leave?"],
  ["home", "Workplace", "How many days a week can I work from home?", "How long is the lunch break?", "What’s the office WiFi network called?"],
  ["travel", "Expenses", "When do I need to submit travel expenses?", "What is the meal allowance?", "What’s the hotel allowance?"],
  ["it", "IT support", "How do I reach the IT help desk?", "Which VPN client should I use?", "How often are laptops replaced?"],
]
let round = 0
function suggest() {
  const list = $("#suggestions")
  list.replaceChildren()
  examples.forEach(([name, topic, ...questions]) => {
    const text = questions[round % questions.length]
    const row = button("", "suggestion", () => {
      tell()
      draft(text)
      question.scrollIntoView({ block: "nearest" })
    })
    const badge = element("span", "", "topic-icon " + name)
    badge.append(icon(name))
    row.append(badge, element("span", text), element("span", topic, "topic"), icon("up-right"))
    list.append(row)
  })
  round++
}
$("#shuffle").onclick = suggest

const instructions = {
  "/apply_leave": "Add the dates you need off.",
  "/raise_it_ticket": "Describe the issue you want IT to resolve.",
  "/send_slack_message": "Add the channel ID, a space, then your message.",
  "/my_actions": "Show the number of actions you’ve approved.",
}
function describeAction() {
  const command = question.value.trimStart().split(" ")[0]
  const hint = $("#hint")
  hint.hidden = !command.startsWith("/")
  hint.textContent = (token && isMock ? "Practice mode. " : "") +
    (Object.hasOwn(instructions, command) ? instructions[command] : "Choose a command from Actions.")
}
$("#actions").onclick = () => toggleChoices(choices.hidden)
choices.onclick = event => {
  const item = event.target.closest("[data-command]")
  if (!item) return
  const text = question.value.replace(/^\/\S+\s*/, "")
  tell()
  draft(item.dataset.command + (item.dataset.command.endsWith(" ") ? text : ""))
}
document.addEventListener("click", event => {
  if (!event.target.closest(".chooser")) toggleChoices(false)
})
document.addEventListener("focusin", event => {
  if (!event.target.closest(".chooser")) toggleChoices(false)
})
document.addEventListener("keydown", event => {
  if (!choices.hidden && event.key === "Escape") {
    toggleChoices(false)
    $("#actions").focus()
  }
})
question.oninput = () => {
  tell()
  resize()
  describeAction()
}
question.onkeydown = event => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    if (!$("#send").disabled) $("#composer").requestSubmit()
  }
}
window.addEventListener("resize", resize)

function api(path, method, body) {
  return request(path, {
    method,
    headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(150000),
  })
}

// Only display a completed answer. A later server error invalidates earlier text.
async function readChat(response) {
  const events = new Map()
  const blocks = (await response.text()).trim().split(/\r?\n\r?\n/)
  for (const block of blocks) {
    const match = /^event: (\w+)\r?\ndata: (.+)$/.exec(block)
    if (!match) throw new Error("Incomplete response")
    events.set(match[1], JSON.parse(match[2]))
  }
  if (events.has("error")) throw new Error(events.get("error"))
  if (!events.has("done") || !(events.has("token") || events.has("tool_request"))) {
    throw new Error("Incomplete response")
  }
  return events
}

function showAnswer(article, text, sources) {
  const copy = button("Copy", "plain copy", async () => {
    try {
      const refs = [...cited.values()].map(entry => entry.textContent)
      await navigator.clipboard.writeText([text, ...refs].join("\n"))
      copy.textContent = "Copied"
      setTimeout(() => copy.replaceChildren(icon("copy"), "Copy"), 1800)
    } catch {
      tell("Clipboard unavailable. Select the answer text to copy it.")
    }
  })
  copy.prepend(icon("copy"))
  article.querySelector(".byline").append(copy)
  const answer = element("p")
  const details = element("details", "", "sources")
  const cited = new Map()
  for (const part of text.split(/(\[\d+\])/)) {
    const number = /^\[(\d+)\]$/.exec(part)?.[1]
    const source = sources[Number(number) - 1]
    if (!source) {
      answer.append(part)
      continue
    }
    if (!cited.has(number)) {
      const entry = element("div", part + "  " + source.path + (source.version ? " · Version " + source.version : ""), "source")
      entry.tabIndex = -1
      cited.set(number, entry)
    }
    const ref = button(number, "citation", () => {
      details.open = true
      const entry = cited.get(number)
      entry.focus({ preventScroll: true })
      entry.scrollIntoView({ block: "center" })
    })
    ref.ariaLabel = "Source " + number + ", " + source.path
    answer.append(ref)
  }
  article.append(answer)
  if (cited.size) {
    details.append(element("summary", cited.size + (cited.size === 1 ? " source" : " sources")), ...cited.values())
    article.append(details)
  }
}

function showProposal(article, proposal) {
  const card = element("div", "", "proposal")
  const status = element("p", isMock
    ? "Practice mode · Approval records this action locally."
    : "Live mode · Approval sends this request.", "delivery")
  const review = element("div")
  const approve = button("Approve", "solid", async () => {
    if (busy) return
    setBusy(true)
    review.remove()
    status.textContent = "Checking approval…"
    try {
      const result = await api("/approvals/" + encodeURIComponent(proposal.id), "POST", {})
      if ((await result.json()).approved !== proposal.id) throw new Error()
      status.textContent = isMock ? "Approved in practice mode. Nothing was sent." : "Approved and sent."
    } catch (error) {
      if ([401, 403].includes(error.status)) return expired()
      if (error.status === 429) {
        card.append(review)
        status.textContent = "Too many requests. Wait a minute before approving."
      } else {
        status.textContent = "Approval couldn’t be confirmed. Check with your administrator before requesting it again."
      }
    } finally {
      setBusy(false)
    }
  })
  const dismiss = button("Dismiss", "outline", () => {
    review.remove()
    status.textContent = "Dismissed. This request was left unapproved."
  })
  review.append(approve, dismiss)
  status.setAttribute("role", "status")
  card.append(element("strong", "Review request"), element("p", proposal.summary), status, review)
  article.append(card)
}

function display(events, sent) {
  const article = element("article", undefined, "response")
  const label = element("div", "Morio", "byline")
  const mark = new Image()
  mark.src = "/assets/mark.svg"
  mark.alt = ""
  label.prepend(mark)
  article.append(label)
  if (events.has("tool_request")) showProposal(article, events.get("tool_request"))
  else if (sent === "/my_actions") {
    article.append(element("p", (isMock ? "Approved practice actions" : "Approved actions") + ": " + events.get("token")))
  } else showAnswer(article, events.get("token"), events.get("sources") || [])
  thread.append(article)
  sessionId = events.get("done").session_id || sessionId
  $("#remove").hidden = !sessionId
}

function chatError(error) {
  if (error.status === 429) return "Too many requests. Wait a minute before trying again."
  if (error.message === "rate_limit") return "The model provider has reached its limit. Try again later."
  if (error.message === "invalid_citation") return "Morio couldn’t verify the citations. Try a more specific question."
  if (error.name === "TimeoutError") return "The request timed out. Your draft is ready to retry."
  return "Couldn’t complete your request. Check your connection or try again later."
}

$("#composer").onsubmit = async event => {
  event.preventDefault()
  const sent = question.value.trim()
  if (!sent || busy) return
  if (!token) return startLogin()
  if (sent.startsWith("/")) {
    const [command, ...args] = sent.split(" ")
    if (!Object.hasOwn(instructions, command) || (command === "/my_actions" ? args.length : !args.length)) {
      question.focus()
      return tell("Check the command and its details in Actions.")
    }
  }
  tell()
  setBusy(true)
  document.body.classList.add("chatting")
  $("#progress").textContent = sent.startsWith("/") ? "Checking your request…" : "Checking sources…"
  $("#conversation").hidden = $("#reset").hidden = $("#pending").hidden = false
  const message = element("article", undefined, "mine")
  message.append(element("span", "You", "sr-only"), element("p", sent))
  thread.append(message)
  question.rows = 1
  question.placeholder = "Ask a follow-up…"
  draft("")
  window.scrollTo(0, document.body.scrollHeight)
  try {
    const response = await api("/chat", "POST", { question: sent, session_id: sessionId })
    display(await readChat(response), sent)
  } catch (error) {
    message.remove()
    draft(sent)
    if ([401, 403].includes(error.status)) return expired()
    if (!thread.childElementCount) clearChat(true)
    tell(chatError(error))
  } finally {
    $("#pending").hidden = true
    setBusy(false)
    if (document.body.classList.contains("chatting")) window.scrollTo(0, document.body.scrollHeight)
  }
}

$("#remove").onclick = () => $("#deletion").showModal()
$("#confirm-delete").onclick = async () => {
  if (!sessionId || busy) return
  $("#deletion").close()
  setBusy(true)
  try {
    await api("/sessions/" + encodeURIComponent(sessionId), "DELETE")
    clearChat()
    tell("Chat deleted.", true)
  } catch (error) {
    if ([401, 403].includes(error.status)) return expired()
    tell("Couldn’t confirm deletion. Please try again.")
  } finally {
    setBusy(false)
  }
}

suggest()
init()

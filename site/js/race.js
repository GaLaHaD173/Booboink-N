// The country race, new each UTC day: a row of flags under the figure, the leader on the right. A tap shows one.
import { addButton, pendingJiggles } from "./counter.js";
import { language } from "./words.js";

const RACE = "api/counts/race", RACE_EVERY_MS = 10000, GLIDE_MS = 8000, TICK_MS = 100;
const LEADERS = 5, SWAP_MS = 700, POP_MS = 600, POP_SCALE = 1.6, BUMP_MS = 160, BUMP_SCALE = 1.25, TELL_MS = 5000;
// A flag shakes faster the faster its country jiggles, and one slower than SLOW of the fastest keeps still.
const SHAKE_MS = 350, SLOW = 0.04, SPEED_KEEP = 0.6, FAR_S = 30 * 86400;
// On its side the page has the row between the bottom buttons. A slot is at least SLOT_MIN flags wide.
const SIDEWAYS = matchMedia("(min-aspect-ratio: 11/10)"), SLOT_MIN = 1.6, GAP_REM = 0.75;
const FLAGS = "vendor/flag-icons/flags/1x1/";
const TITLES = { today: "Jiggles today", jiggles: "Jiggles, all time", boinks: "Boinks, all time" };

const card = document.getElementById("race"), track = document.getElementById("track");
const bubble = document.getElementById("bubble"), finish = document.getElementById("finish");
const links = document.getElementById("links"), zoom = document.getElementById("zoom");
const title = card.querySelector("h1"), list = card.querySelector("ol"), note = card.querySelector("form span");
const tabs = [...card.querySelectorAll("nav button")];
const names = Intl.DisplayNames && new Intl.DisplayNames([language], { type: "region", style: "short" });
const runners = new Map(), seen = new Map();
// mine: this page's jiggles that the last reading did not hold yet. told: the country the bubble is about.
let race = null, shown = "", absent = false, mine = 0, told = null, quiet = 0, ends = 0;

function flag(code) {
  return Object.assign(new Image(), { src: `${FLAGS}${code.toLowerCase()}.svg`, alt: code, className: "flag" });
}

function nameOf(code) {
  return names?.of(code) ?? code;
}

function span(seconds) {
  if (seconds < 90) return `${Math.max(1, Math.round(seconds))} s`;
  if (seconds < 5400) return `${Math.round(seconds / 60)} min`;
  return seconds < 172800 ? `${Math.round(seconds / 3600)} h` : `${Math.round(seconds / 86400)} d`;
}

function untilMidnight(seconds) {
  const minutes = Math.floor(seconds / 60);
  return minutes < 60 ? span(seconds) : `${Math.floor(minutes / 60)}h ${minutes % 60}m`;
}

function entry(place, before) {
  const item = document.createElement("li"), rank = document.createElement("span");
  const name = document.createElement("span"), count = document.createElement("b");
  rank.textContent = place.rank;
  name.append(flag(place.country), nameOf(place.country));
  name.dir = "auto";
  count.textContent = place.count.toLocaleString("en-US");
  item.classList.toggle("you", place.country === race.you);
  item.classList.toggle("apart", before !== undefined && place.rank > before.rank + 1);
  item.append(rank, name, count);
  return item;
}

function draw() {
  title.textContent = TITLES[shown];
  for (const tab of tabs) tab.setAttribute("aria-pressed", tab.dataset.list === shown);
  list.replaceChildren(...race[shown].map((place, i, places) => entry(place, places[i - 1])));
}

function show(name) {
  shown = name;
  draw();
  tick();
}

function open(name) {
  if (!race || card.open) return;
  addButton("race");
  show(name);
  card.showModal();
}

// The neighbour of a place in today's ranking, one step up (-1) or down (1), when the reading holds it.
function beside(place, step) {
  const other = race.today[race.today.indexOf(place) + step];
  return other?.rank === place.rank + step ? other : null;
}

// The count a country shows now, on its way to the last reading.
function value(country, now) {
  const last = seen.get(country), done = Math.min(1, (now - last.at) / GLIDE_MS);
  return last.from + (last.count - last.from) * done + (last.own ? mine : 0);
}

function speedOf(country) {
  return seen.get(country).speed || 0;
}

// Notes the count and the jiggles a second of every country in the reading.
function measure(now) {
  const waiting = pendingJiggles();
  for (const place of race.today) {
    // A count that fell is a new day: the country starts again.
    const before = seen.get(place.country), old = before?.count > place.count ? undefined : before;
    const own = place.country === race.you;
    if (old && now - old.at < RACE_EVERY_MS / 2) continue;
    const fresh = old && (place.count - old.count) / ((now - old.at) / 1000);
    const speed = old?.speed === undefined ? fresh : old.speed * SPEED_KEEP + fresh * (1 - SPEED_KEEP);
    // A count carries on from what it shows, so a new reading never makes it jump.
    const from = old ? Math.min(value(place.country, now) - (own ? waiting : 0), place.count) : place.count;
    seen.set(place.country, { count: place.count, at: now, speed, from, own });
  }
  mine = waiting;
}

// How far a place is from the one behind it toward the one ahead, 0 to 1. The leader: how far ahead it is.
function along(place) {
  const ahead = beside(place, -1), behind = beside(place, 1), floor = behind?.count ?? 0;
  const part = ahead ? (place.count - floor) / (ahead.count - floor)
    : behind ? (place.count - floor) / (place.count - (beside(behind, 1)?.count ?? 0)) : 1;
  return Math.min(1, Math.max(0, part)) || 0;
}

// The width the flags have: the row less the finish at its right end.
function room() {
  return track.clientWidth - finish.offsetWidth;
}

// Sets the row's width on a page on its side, and returns how many leaders fit in the row.
function fit() {
  const rem = parseFloat(getComputedStyle(document.documentElement).fontSize), gap = GAP_REM * rem;
  const left = links.getBoundingClientRect().right + gap, right = zoom.getBoundingClientRect().left - gap;
  track.style.cssText = SIDEWAYS.matches ? `left: ${left}px; width: ${Math.max(0, right - left)}px; margin: 0` : "";
  // The finish marker is as wide as a flag.
  return Math.max(1, Math.min(LEADERS, Math.floor(room() / (SLOT_MIN * finish.firstChild.offsetWidth)) - 1));
}

function enter(country) {
  const item = document.createElement("button"), rank = document.createElement("span");
  item.append(flag(country), rank);
  item.addEventListener("click", () => tell(told === country ? null : country));
  track.append(item);
  return { item, rank };
}

// Puts each flag in its slot, the leader on the right, and as far along the slot as its country has come.
function arrange() {
  track.hidden = false;
  const leaders = fit();
  const places = race.today.filter((place) => place.rank <= leaders || place.country === race.you);
  for (const [country, runner] of runners) {
    if (places.some((place) => place.country === country)) continue;
    runner.item.remove();
    runners.delete(country);
  }
  const slot = room() / places.length;
  const fastest = Math.max(1e-9, ...places.map((place) => speedOf(place.country)));
  places.forEach((place, i) => {
    const runner = runners.get(place.country) ?? enter(place.country), mark = runner.item.firstChild;
    const x = (places.length - 1 - i) * slot + along(place) * (slot - runner.item.offsetWidth);
    const pace = speedOf(place.country) / fastest, beat = Math.round(SHAKE_MS / Math.sqrt(pace));
    const glide = runner.place === undefined ? 0 : runner.place === place.rank ? GLIDE_MS : SWAP_MS;
    runner.item.style.transition = `transform ${glide}ms ${glide === GLIDE_MS ? "linear" : "ease-out"}`;
    runner.item.style.transform = `translateX(${x.toFixed(1)}px)`;
    runner.item.classList.toggle("you", place.country === race.you);
    runner.item.classList.toggle("champion", place.country === race.champion);
    mark.style.animation = pace < SLOW ? "none" : `shake ${beat}ms ease-in-out infinite alternate`;
    if (place.rank < runner.place) mark.animate([{ transform: `scale(${POP_SCALE})` }, { transform: "none" }], POP_MS);
    runner.place = place.rank;
    runner.rank.textContent = place.rank;
    runners.set(place.country, runner);
  });
}

// Shows the bubble over one flag: the country, its jiggles, and when it passes the one ahead at this pace.
function tell(country) {
  const place = country && race.today.find((one) => one.country === country), runner = runners.get(country);
  clearTimeout(quiet);
  told = place && runner ? country : null;
  bubble.hidden = !told;
  if (!told) return;
  addButton("race");
  const ahead = beside(place, -1), closing = ahead && speedOf(country) - speedOf(ahead.country);
  const wait = ahead && (ahead.count - place.count) / closing;
  const [name, , chase] = bubble.children;
  name.textContent = `${place.rank}. ${nameOf(country)}`;
  chase.hidden = !(wait > 0 && wait < FAR_S);
  if (!chase.hidden) chase.replaceChildren("\u203a ", flag(ahead.country), ` ${span(wait)}`);
  tick();
  const spot = runner.item.getBoundingClientRect();
  const middle = spot.left + spot.width / 2 - track.getBoundingClientRect().left;
  const left = Math.min(track.clientWidth - bubble.offsetWidth, Math.max(0, middle - bubble.offsetWidth / 2));
  bubble.style.left = `${left}px`;
  quiet = setTimeout(tell, TELL_MS, null);
}

function tick() {
  if (!race || document.visibilityState !== "visible") return;
  const now = performance.now(), left = untilMidnight(Math.max(0, (ends - now) / 1000));
  const texts = [[finish.lastChild, left], [note, shown === "today" ? `Starts again in ${left}` : "Top 10, live"]];
  if (told) texts.push([bubble.children[1], Math.round(value(told, now)).toLocaleString("en-US")]);
  for (const [element, text] of texts) {
    if (element.textContent !== text) element.textContent = text;
  }
}

async function read() {
  if (absent || document.visibilityState !== "visible") return;
  try {
    const reply = await fetch(RACE);
    // 404: no counter service here, as in counter.js.
    absent = reply.status === 404;
    if (!reply.ok) return;
    race = await reply.json();
  } catch {
    return;
  }
  const now = performance.now();
  ends = now + race.left * 1000;
  if (told && !race.today.some((place) => place.country === told)) tell(null);
  measure(now);
  arrange();
  tick();
  if (card.open) draw();
}

// main.js tells each jiggle of this page: it counts for the visitor's country at once.
export function cheer() {
  const runner = runners.get(race?.you);
  if (!runner) return;
  mine++;
  runner.item.firstChild.animate([{ transform: `scale(${BUMP_SCALE})` }, { transform: "none" }], BUMP_MS);
}

for (const name of ["boinks", "jiggles"]) document.getElementById(name).addEventListener("click", () => open(name));
for (const tab of tabs) tab.addEventListener("click", () => show(tab.dataset.list));
bubble.addEventListener("click", () => {
  tell(null);
  open("today");
});
card.addEventListener("click", (e) => {
  if (e.target === card) card.close();
});
addEventListener("pointerdown", (e) => {
  if (told && !track.contains(e.target)) tell(null);
});
addEventListener("resize", () => race && arrange());
addEventListener("visibilitychange", read);
setInterval(read, RACE_EVERY_MS);
setInterval(tick, TICK_MS);
read();

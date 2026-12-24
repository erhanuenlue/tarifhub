/** Two checks both browser journeys run inside the page (page.evaluate): neither may use anything from outside itself. */

/** What stands wider than the window outside a box that scrolls by itself; [] where nothing scrolls sideways. */
export function sideways(): string[] {
  const edge = document.documentElement.clientWidth;
  const scrolls = (el: Element | null): boolean =>
    el !== null && el !== document.body && el !== document.documentElement &&
    (["auto", "scroll", "hidden"].includes(getComputedStyle(el).overflowX) || scrolls(el.parentElement));
  const past = Array.from(document.querySelectorAll("body *"))
    .filter((el) => el.getBoundingClientRect().right > edge + 0.5 && !scrolls(el.parentElement))
    .map((el) => `${el.tagName.toLowerCase()} to ${Math.round(el.getBoundingClientRect().right)} px`);
  const page = document.documentElement.scrollWidth;
  return [...(page > edge ? [`page ${page} px in ${edge} px`] : []), ...past].slice(0, 5);
}

/** The controls in sight that have no name a screen reader could say; [] where every one has one. */
export function controlsWithoutName(): string[] {
  const named = (el: Element) => {
    const labels = Array.from((el as HTMLInputElement).labels ?? []).map((l) => l.textContent);
    return [el.getAttribute("aria-label"), ...labels, ["BUTTON", "A", "SUMMARY"].includes(el.tagName) ? el.textContent : null].some((t) => t?.trim());
  };
  return Array.from(document.querySelectorAll("button, a[href], input, select, textarea, summary"))
    .filter((el) => (el as HTMLElement).offsetParent !== null && !named(el))
    .map((el) => el.outerHTML.slice(0, 120));
}

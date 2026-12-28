/** Milliseconds until the seal is pressed and the light has gone down, as in the stylesheet. */
const PRESSING = 560;

/**
 * Presses the seal of an open page, turns its ink into light and hands the parchment over to the fire.
 * @param ink everything written on the page
 * @returns once the parchment is gone
 */
export async function burnPage(parchment: HTMLElement, ink: Iterable<HTMLElement>, burn: (sheet: DOMRect, seal: DOMRect) => Promise<void>) {
  const dialog = parchment.closest('dialog')!;
  const picture = parchment.querySelector('.accept img')!;
  const seal = picture.getBoundingClientRect();
  const sheet = parchment.getBoundingClientRect();
  // The words light up one after the other, just before the fire reaches them.
  for (const word of ink) {
    const { x, y, width, height } = word.getBoundingClientRect();
    const distance = Math.hypot(x + width / 2 - seal.x - seal.width / 2, y + height / 2 - seal.y - seal.height / 2);
    word.style.setProperty('--wait', `${Math.round(100 + 1300 * Math.sqrt(distance / sheet.height))}ms`);
    word.classList.add('ink');
  }
  dialog.classList.add('is-accepted');
  await new Promise((pressed) => window.setTimeout(pressed, PRESSING));
  if (!dialog.open || !picture.isConnected) return;
  dialog.classList.add('is-burning');
  await burn(sheet, seal);
}

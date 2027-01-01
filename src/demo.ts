import '@fontsource/im-fell-english/latin-400-italic.css';
import './styles/base.css';
import './styles/demo.css';
import { languageButtons } from './languages';
import { query } from './query';
import { endScene } from './storage';
import { LANGUAGE, translatePage } from './text';

/** The page `/demo`: the app in a frame, and the way to every scene below it. The scenes are in `demo-game.ts`. */
const frame = query<HTMLIFrameElement>('#app');
translatePage();
query('nav').append(...languageButtons(true, endScene));
const links = [...document.querySelectorAll<HTMLAnchorElement>('nav a[href^="#"]')];

const play = () => {
  const current = links.find(({ hash }) => hash === location.hash) ?? links[0]!;
  for (const link of links) {
    if (link === current) link.setAttribute('aria-current', 'true');
    else link.removeAttribute('aria-current');
  }
  // Replaces the page in the frame, so that the way back leads through the scenes only once.
  frame.contentWindow!.location.replace(`${import.meta.env.BASE_URL}?demo=${current.hash.slice(1)}&lang=${LANGUAGE}`);
};

const restart = () => {
  endScene();
  play();
};

window.addEventListener('hashchange', restart);
// The scene that is already on starts again.
for (const link of links) link.addEventListener('click', () => link.hash === location.hash && restart());
// Goes on where it was: a phone that runs out of memory loads the page again, and the app has to know about it.
play();

/**
 * Plain (server-safe) module: the layout inlines this script in <head> so the
 * saved theme is applied before the page paints (no flash of wrong colours).
 */
export const THEME_KEY = "losrag.theme";

export const THEME_INIT_SCRIPT = `try{var t=localStorage.getItem("${THEME_KEY}");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}`;

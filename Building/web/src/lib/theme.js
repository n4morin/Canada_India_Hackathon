// Dark or light. Dark is the default (the ED at night); the choice is remembered on this computer.
// index.html applies the saved choice before the page draws, so there is no flash of the wrong theme.

const KEY = "care-theme";

export function savedTheme() {
  return localStorage.getItem(KEY) === "light" ? "light" : "dark";
}

export function applyTheme(theme) {
  const html = document.documentElement;
  html.classList.toggle("dark", theme === "dark");
  html.classList.toggle("light", theme === "light");
  html.style.colorScheme = theme;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", theme === "dark" ? "#0c0c0d" : "#f4f5f7");
  localStorage.setItem(KEY, theme);
}

// A colour from index.css, as a real value. Animations that blend between colours need real values,
// not var(--name), so they read the current theme's value here.
export function cssColor(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(`--${name}`).trim();
}

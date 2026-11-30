/** Light or dark as the system says, also while the page is open (the phone app's choice in Settings is not here). */
export function initWebTheme() {
  const system = window.matchMedia('(prefers-color-scheme: dark)')
  const apply = () => {
    document.documentElement.setAttribute('data-bs-theme', system.matches ? 'dark' : 'light')
    document.documentElement.classList.toggle('ion-palette-dark', system.matches)
  }
  apply()
  system.addEventListener('change', apply)
}

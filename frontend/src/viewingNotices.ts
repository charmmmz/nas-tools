import { session } from './api'

// A binding change invalidates all cached account data. Carry only the server
// warning through that reload, scoped to this tab and the same Row 9 account.
const key = 'row9:viewing-warning:' + session.scope
export function reloadViewing(warning?: string) {
  if (warning) {
    try {
      sessionStorage.setItem(key, warning)
    } catch {
      window.alert(warning)
    }
  }
  window.location.reload()
}

export function takeViewingWarning() {
  try {
    const warning = sessionStorage.getItem(key)
    sessionStorage.removeItem(key)
    return warning || ''
  } catch {
    return ''
  }
}

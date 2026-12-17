import { onScopeDispose, provide, ref, type InjectionKey, type Ref } from 'vue'

type Group = {
  mobile: Ref<boolean>
  expanded: Ref<string>
  validate?: () => boolean
}
export const settingsGroup: InjectionKey<Group> = Symbol('settings group')

// Keep the draft in the parent when crossing the phone breakpoint.
export function useSettingsRows() {
  const query = window.matchMedia('(max-width: 760px)')
  const mobile = ref(query.matches)
  const expanded = ref('')
  function resize() {
    expanded.value = ''
    mobile.value = query.matches
  }
  query.addEventListener('change', resize)
  onScopeDispose(() => query.removeEventListener('change', resize))
  provide(settingsGroup, { mobile, expanded })
  return { mobile, expanded }
}

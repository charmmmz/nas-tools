import { computed, reactive, toValue, type MaybeRefOrGetter } from 'vue'

type StorageAccess = Pick<Storage, 'getItem' | 'setItem'>

export function createStreamPreferences(scope: string, storage?: StorageAccess) {
  const storageKey = 'row9:' + scope + ':streams:sections'
  const choices = reactive<Record<string, boolean>>({})
  try {
    const saved = JSON.parse((storage ?? localStorage).getItem(storageKey) ?? '{}')
    if (saved && typeof saved === 'object') {
      for (const [key, value] of Object.entries(saved)) {
        if (typeof value === 'boolean') choices[key] = value
      }
    }
  } catch {
    // Use the original defaults when storage is unavailable or corrupt.
  }

  function section(key: MaybeRefOrGetter<string>, initiallyOpen = false) {
    return computed({
      get: () => choices[toValue(key)] ?? initiallyOpen,
      set(open: boolean) {
        choices[toValue(key)] = open
        try {
          (storage ?? localStorage).setItem(storageKey, JSON.stringify(choices))
        } catch {
          // The current page still shares the user's choices across titles.
        }
      },
    })
  }
  return { section }
}

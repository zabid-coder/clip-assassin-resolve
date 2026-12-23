import { useState, useEffect, useCallback } from 'react'

export function usePersistedState(key: string, initialValue: string): [string, (next: string) => void] {
  const storageKey = `clipAssassin:${key}`
  const [value, setValue] = useState<string>(() => {
    try {
      const saved = localStorage.getItem(storageKey)
      return saved !== null ? saved : initialValue
    } catch {
      return initialValue
    }
  })

  useEffect(() => {
    try {
      localStorage.setItem(storageKey, value)
    } catch {
      /* ignore storage quota errors */
    }
  }, [storageKey, value])

  const update = useCallback((next: string) => setValue(next), [])
  return [value, update]
}

import React, { useState } from 'react'
import { ChevronDown } from 'lucide-react'
import { INPUT_STYLES } from './design-tokens'
import type { CategoryKey } from './design-tokens'

interface SelectFieldProps {
  id: string
  options: Array<string | { value: string; label: string }>
  label?: string
  value?: string
  onChange?: (value: string) => void
  category?: CategoryKey
}

export const SelectField: React.FC<SelectFieldProps> = ({
  id,
  options,
  label,
  value,
  onChange,
  category = 'neutral',
}) => {
  const normalized = options.map((opt) =>
    typeof opt === 'string' ? { value: opt, label: opt } : opt
  )
  const [internalValue, setInternalValue] = useState<string>(() => {
    try {
      return localStorage.getItem(`clipAssassin:${id}`) || normalized[0]?.value || ''
    } catch {
      return normalized[0]?.value || ''
    }
  })

  const isControlled = value !== undefined
  const currentValue = isControlled ? value : internalValue
  const ringStyle = INPUT_STYLES.focusRing(category)
  const displayLabel = label || id.replace(/([A-Z])/g, ' $1').replace(/^./, (c) => c.toUpperCase())

  const handleChange = (next: string) => {
    if (!isControlled) setInternalValue(next)
    try {
      localStorage.setItem(`clipAssassin:${id}`, next)
    } catch {
      /* ignore */
    }
    onChange?.(next)
  }

  return (
    <div className="form-field">
      <label htmlFor={id} className="block text-xs text-white/60 mb-2">
        {displayLabel}
      </label>
      <div className="select-control">
        <select
          id={id}
          aria-label={displayLabel}
          value={currentValue}
          onChange={(e) => handleChange(e.target.value)}
          className={`${INPUT_STYLES.base} pr-10 appearance-none cursor-pointer`}
          style={ringStyle}
        >
          {normalized.map((opt) => (
            <option key={opt.value} value={opt.value} className="bg-[#111]">
              {opt.label}
            </option>
          ))}
        </select>
        <div className="absolute inset-y-0 right-0 flex items-center pr-3 pointer-events-none text-white/40">
          <ChevronDown size={16} />
        </div>
      </div>
    </div>
  )
}

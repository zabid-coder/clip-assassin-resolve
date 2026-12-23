import React, { useState } from 'react'
import { FolderSearch, FileSearch, Save } from 'lucide-react'
import { browsePath } from '../../api'
import { INPUT_STYLES } from './design-tokens'
import type { CategoryKey } from './design-tokens'

interface InputFieldProps {
  id: string
  placeholder: string
  label?: string
  value?: string
  defaultValue?: string
  onChange?: (value: string) => void
  type?: string
  min?: number
  max?: number
  step?: number
  className?: string
  browseType?: 'folder' | 'file' | 'save'
  category?: CategoryKey
}

export const InputField: React.FC<InputFieldProps> = ({
  id,
  placeholder,
  label,
  value,
  defaultValue = '',
  onChange,
  type = 'text',
  min,
  max,
  step,
  className = '',
  browseType,
  category = 'neutral',
}) => {
  const [loading, setLoading] = useState(false)
  const [internalValue, setInternalValue] = useState<string>(() => {
    try {
      return localStorage.getItem(`clipAssassin:${id}`) ?? defaultValue
    } catch {
      return defaultValue
    }
  })

  const isControlled = value !== undefined
  const currentValue = isControlled ? value : internalValue

  const updateValue = (next: string) => {
    if (!isControlled) setInternalValue(next)
    try {
      localStorage.setItem(`clipAssassin:${id}`, next)
    } catch {
      /* ignore storage errors */
    }
    onChange?.(next)
  }

  const handleBrowse = async () => {
    if (!browseType) return
    setLoading(true)
    try {
      const data = await browsePath(browseType)
      if (data.success && data.path) {
        updateValue(data.path)
      }
    } catch (err) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  const ringStyle = INPUT_STYLES.focusRing(category)
  const displayLabel = label || placeholder

  return (
    <div className="form-field">
      <label htmlFor={id} className="block text-xs text-white/60 mb-2">
        {displayLabel}
      </label>
      <div className={`field-control ${browseType ? 'with-browse' : ''}`}>
        <input
          id={id}
          aria-label={displayLabel}
          type={type}
          min={min}
          max={max}
          step={step}
          placeholder={placeholder}
          value={currentValue}
          onChange={(e) => updateValue(e.target.value)}
          className={`${INPUT_STYLES.base} ${browseType ? 'browse-value' : ''} ${className}`}
          style={ringStyle}
        />
        {browseType && (
          <button
            type="button"
            onClick={handleBrowse}
            disabled={loading}
            aria-label={`Browse for ${browseType}`}
            className={`field-browse ${loading ? 'is-loading' : ''}`}
            title={`Browse for ${browseType}`}
          >
            {browseType === 'folder' ? (
              <FolderSearch size={16} />
            ) : browseType === 'file' ? (
              <FileSearch size={16} />
            ) : (
              <Save size={16} />
            )}
          </button>
        )}
      </div>
    </div>
  )
}

import { type KeyboardEvent, type Ref, useState } from 'react'

import { describedBy } from '@/components/ui/field-ids'
import { Input } from '@/components/ui/Input'
import { useDebouncedValue } from '@/hooks/use-debounced-value'
import type { Place } from '@/types/api'
import { cx } from '@/utils/cx'

import { MIN_PLACE_QUERY_LENGTH, usePlaceSuggestions } from '../api/search-places'
import styles from './PlaceAutocomplete.module.css'

const SEARCH_DELAY_MS = 250

type PlaceAutocompleteProps = {
  id: string
  value: Place | null
  onChange: (place: Place | null) => void
  onBlur?: () => void
  error?: string | undefined
  placeholder?: string
  inputRef?: Ref<HTMLInputElement>
}

/**
 * A combobox (WAI-ARIA list autocomplete) over the place search API. Typing clears the
 * chosen place, so the form only ever holds a place the user picked from the list.
 */
export function PlaceAutocomplete({
  id,
  value,
  onChange,
  onBlur,
  error,
  placeholder,
  inputRef,
}: PlaceAutocompleteProps) {
  const [text, setText] = useState(value?.name ?? '')
  const [open, setOpen] = useState(false)
  const [activeIndex, setActiveIndex] = useState(-1)

  // Follow changes made outside the input, such as swapping origin and destination.
  const [shownValue, setShownValue] = useState(value)
  if (value !== shownValue) {
    setShownValue(value)
    if (value) setText(value.name)
  }

  const query = useDebouncedValue(text, SEARCH_DELAY_MS)
  const searching = open && value === null && query.trim().length >= MIN_PLACE_QUERY_LENGTH
  const { data: places = [], isFetching, isError } = usePlaceSuggestions(query, searching)

  const listId = `${id}-suggestions`
  const optionId = (index: number) => `${id}-option-${index}`

  function choose(place: Place) {
    onChange(place)
    setText(place.name)
    setOpen(false)
    setActiveIndex(-1)
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    switch (event.key) {
      case 'ArrowDown':
        event.preventDefault()
        setOpen(true)
        setActiveIndex((index) => Math.min(index + 1, places.length - 1))
        break
      case 'ArrowUp':
        event.preventDefault()
        setActiveIndex((index) => Math.max(index - 1, -1))
        break
      case 'Enter': {
        const place = searching ? places[activeIndex] : undefined
        if (place) {
          event.preventDefault()
          choose(place)
        }
        break
      }
      case 'Escape':
        setOpen(false)
        setActiveIndex(-1)
        break
    }
  }

  let status: string | null = null
  if (searching && places.length === 0) {
    if (isFetching) status = 'Searching…'
    else if (isError) status = 'Place search is unavailable right now.'
    else status = 'No matching places.'
  }

  return (
    <div className={styles.combobox}>
      <Input
        id={id}
        ref={inputRef}
        role="combobox"
        aria-expanded={searching}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={searching && activeIndex >= 0 ? optionId(activeIndex) : undefined}
        aria-describedby={describedBy(id, { error })}
        autoComplete="off"
        spellCheck={false}
        placeholder={placeholder}
        invalid={Boolean(error)}
        value={text}
        onChange={(event) => {
          setText(event.target.value)
          setOpen(true)
          setActiveIndex(-1)
          if (value) onChange(null)
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => {
          setOpen(false)
          onBlur?.()
        }}
        onKeyDown={handleKeyDown}
      />
      <div className={cx(styles.popover, !searching && styles.hidden)}>
        <ul id={listId} role="listbox" aria-label="Suggestions" className={styles.list}>
          {searching &&
            places.map((place, index) => (
              <li
                key={`${place.name}-${place.location.lat}-${place.location.lng}`}
                id={optionId(index)}
                role="option"
                aria-selected={index === activeIndex}
                className={cx(styles.option, index === activeIndex && styles.active)}
                // Keep focus in the input so blur doesn't close the list before the click lands.
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => choose(place)}
              >
                {place.name}
              </li>
            ))}
        </ul>
        {status && (
          <p className={styles.status} role="status">
            {status}
          </p>
        )}
      </div>
    </div>
  )
}

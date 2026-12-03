import { Popup } from 'maplibre-gl'
import { type ReactNode, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'

import { useMap } from './map-context'

type MapPopupProps = {
  lng: number
  lat: number
  /** Called when the user closes the popup (close button, Escape or a map click). */
  onClose: () => void
  children: ReactNode
}

/** A MapLibre popup whose content is rendered by React. */
export function MapPopup({ lng, lat, onClose, children }: MapPopupProps) {
  const map = useMap()
  const [container] = useState(() => document.createElement('div'))
  const onCloseRef = useRef(onClose)

  useEffect(() => {
    onCloseRef.current = onClose
  })

  useEffect(() => {
    let closedByReact = false
    const popup = new Popup({ maxWidth: '300px', offset: 12 })
      .setLngLat([lng, lat])
      .setDOMContent(container)
      .addTo(map)
    popup.on('close', () => {
      if (!closedByReact) onCloseRef.current()
    })

    return () => {
      closedByReact = true
      popup.remove()
    }
  }, [map, container, lng, lat])

  return createPortal(children, container)
}

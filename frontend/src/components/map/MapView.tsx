import 'maplibre-gl/dist/maplibre-gl.css'

import { Map as MapLibreMap, NavigationControl, setWorkerUrl } from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import { type ReactNode, useEffect, useRef, useState } from 'react'

import { Spinner } from '@/components/ui/Spinner'
import { env } from '@/config/env'

import { MapContext } from './map-context'
import { addSlotLayers } from './map-slots'
import styles from './MapView.module.css'

// MapLibre looks for its worker next to its own module, which bundling relocates.
setWorkerUrl(workerUrl)

const CONTINENTAL_US = { center: [-98.6, 39.8] as [number, number], zoom: 3.4 }

type MapViewProps = {
  /** Layers and markers. They mount once the style has loaded and can call `useMap()`. */
  children?: ReactNode
}

/**
 * Owns the single MapLibre instance. The map is created once and never re-rendered by React;
 * children add and update layers on it imperatively.
 */
export function MapView({ children }: MapViewProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const [map, setMap] = useState<MapLibreMap | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    const instance = new MapLibreMap({
      container,
      style: env.mapStyleUrl,
      ...CONTINENTAL_US,
      attributionControl: { compact: true },
      dragRotate: false,
      pitchWithRotate: false,
    })
    instance.touchZoomRotate.disableRotation()
    instance.addControl(new NavigationControl({ showCompass: false }), 'top-right')

    let loaded = false
    instance.once('load', () => {
      loaded = true
      addSlotLayers(instance)
      setMap(instance)
    })
    instance.on('error', ({ error }) => {
      // Before load this means the style itself failed; afterwards it is usually one tile.
      if (loaded) {
        console.warn('Map error', error)
      } else {
        setFailed(true)
      }
    })

    return () => {
      setMap(null)
      // Children remove their layers in their own cleanups during this same commit; destroy
      // the map only after they have run.
      queueMicrotask(() => instance.remove())
    }
  }, [])

  return (
    <div className={styles.root}>
      {/* MapLibre gives this container its own "Map" region role and label. */}
      <div ref={containerRef} className={styles.canvas} />
      {!map && !failed && (
        <div className={styles.overlay}>
          <Spinner label="Loading map" />
        </div>
      )}
      {failed && (
        <div className={styles.overlay} role="alert">
          The map couldn&apos;t load. Route details are still available in the side panel.
        </div>
      )}
      {map && <MapContext value={map}>{children}</MapContext>}
    </div>
  )
}

import { Marker } from 'maplibre-gl'
import { useEffect } from 'react'

import { useMap } from '@/components/map/map-context'

import { timeAtFrame, truckAt, type TruckTrack } from '../model/truck-track'
import { useForecastTimeline } from '../stores/forecast-timeline.store'

import styles from './TruckMarker.module.css'

type TruckMarkerProps = {
  track: TruckTrack
  /** Epoch milliseconds of the timeline's first frame. */
  startTime: number
}

/** The truck on the selected route at the timeline's time, moved without re-rendering. */
export function TruckMarker({ track, startTime }: TruckMarkerProps) {
  const map = useMap()

  useEffect(() => {
    const element = document.createElement('div')
    element.className = styles.truck ?? ''
    element.setAttribute('aria-hidden', 'true')

    const place = (frame: number) => {
      const truck = truckAt(track, timeAtFrame(startTime, frame))
      marker.setLngLat(truck.position)
      element.dataset.status = truck.status
    }

    const marker = new Marker({ element })
    place(useForecastTimeline.getState().frame)
    marker.addTo(map)

    const unsubscribe = useForecastTimeline.subscribe((state, previous) => {
      if (state.frame !== previous.frame) place(state.frame)
    })
    return () => {
      unsubscribe()
      marker.remove()
    }
  }, [map, track, startTime])

  return null
}

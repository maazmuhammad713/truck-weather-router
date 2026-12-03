/**
 * Stands in for `maplibre-gl`, which needs WebGL that jsdom lacks. It records what the app
 * asks of the map so tests can assert on sources, layers, filters and feature state.
 * Use with `vi.mock('maplibre-gl', () => import('@/testing/mocks/maplibre'))`.
 */
type MapEvent = {
  error?: Error
  features?: { properties: Record<string, unknown> }[]
}
type Handler = (event: MapEvent) => void
type Layer = { id: string; type: string; source?: string; filter?: unknown } & Record<
  string,
  unknown
>

/** A GeoJSON or canvas source, depending on what the app adds. */
class FakeSource {
  data: unknown
  playing = false
  plays = 0
  readonly options: Record<string, unknown>

  constructor(options: Record<string, unknown>) {
    this.options = options
    this.data = options.data
  }

  setData(data: unknown): this {
    this.data = data
    return this
  }

  play(): void {
    this.playing = true
    this.plays += 1
  }

  pause(): void {
    this.playing = false
  }
}

export class FakeMap {
  static instances: FakeMap[] = []

  readonly options: Record<string, unknown>
  readonly controls: unknown[] = []
  readonly touchZoomRotate = { disableRotation: () => {} }
  readonly sources = new globalThis.Map<string, FakeSource>()
  readonly layers: Layer[] = []
  readonly featureStates = new globalThis.Map<string, Record<string, unknown>>()
  readonly canvas = { style: { cursor: '' } }
  fittedBounds: unknown = null
  removed = false
  private readonly handlers = new globalThis.Map<string, Handler[]>()

  constructor(options: Record<string, unknown>) {
    this.options = options
    FakeMap.instances.push(this)
  }

  static latest(): FakeMap {
    const map = FakeMap.instances.at(-1)
    if (!map) throw new Error('No map has been created.')
    return map
  }

  addControl(control: unknown): this {
    this.controls.push(control)
    return this
  }

  // Events: `on(type, handler)` or `on(type, layerId, handler)`, as in MapLibre.
  on(type: string, layerOrHandler: string | Handler, maybeHandler?: Handler) {
    const key = typeof layerOrHandler === 'string' ? `${type}:${layerOrHandler}` : type
    const handler = typeof layerOrHandler === 'string' ? maybeHandler : layerOrHandler
    if (!handler) throw new Error('Missing handler')
    this.handlers.set(key, [...(this.handlers.get(key) ?? []), handler])
    return {
      unsubscribe: () => {
        this.handlers.set(
          key,
          (this.handlers.get(key) ?? []).filter((h) => h !== handler),
        )
      },
    }
  }

  once(type: string, handler: Handler): this {
    const subscription = this.on(type, (event) => {
      subscription.unsubscribe()
      handler(event)
    })
    return this
  }

  emit(type: string, event: MapEvent = {}): void {
    for (const handler of this.handlers.get(type) ?? []) handler(event)
  }

  /** Fires a layer event, e.g. a click on a feature of `layerId`. */
  emitOnLayer(type: string, layerId: string, event: MapEvent = {}): void {
    this.emit(`${type}:${layerId}`, event)
  }

  listenerCount(type: string, layerId?: string): number {
    return this.handlers.get(layerId ? `${type}:${layerId}` : type)?.length ?? 0
  }

  addSource(id: string, options: Record<string, unknown>): this {
    if (this.sources.has(id)) throw new Error(`Source "${id}" already exists.`)
    this.sources.set(id, new FakeSource(options))
    return this
  }

  getSource(id: string): FakeSource | undefined {
    return this.sources.get(id)
  }

  removeSource(id: string): this {
    if (this.layers.some((layer) => layer.source === id)) {
      throw new Error(`Source "${id}" is still used by a layer.`)
    }
    this.sources.delete(id)
    return this
  }

  addLayer(layer: Layer, beforeId?: string): this {
    if (this.getLayer(layer.id)) throw new Error(`Layer "${layer.id}" already exists.`)
    const index = beforeId ? this.layers.findIndex((l) => l.id === beforeId) : -1
    if (index === -1) this.layers.push(layer)
    else this.layers.splice(index, 0, layer)
    return this
  }

  getLayer(id: string): Layer | undefined {
    return this.layers.find((layer) => layer.id === id)
  }

  removeLayer(id: string): this {
    const index = this.layers.findIndex((layer) => layer.id === id)
    if (index !== -1) this.layers.splice(index, 1)
    return this
  }

  layerIds(): string[] {
    return this.layers.map((layer) => layer.id)
  }

  getStyle() {
    return { layers: this.layers }
  }

  setFilter(layerId: string, filter: unknown): this {
    const layer = this.getLayer(layerId)
    if (layer) layer.filter = filter
    return this
  }

  setFeatureState(
    { source, id }: { source: string; id: string | number },
    state: Record<string, unknown>,
  ) {
    this.featureStates.set(`${source}:${id}`, state)
  }

  removeFeatureState({ source }: { source: string }) {
    for (const key of this.featureStates.keys()) {
      if (key.startsWith(`${source}:`)) this.featureStates.delete(key)
    }
  }

  setLayoutProperty(layerId: string, name: string, value: unknown): this {
    const layer = this.getLayer(layerId)
    if (layer) layer.layout = { ...(layer.layout as object | undefined), [name]: value }
    return this
  }

  fitBounds(bounds: unknown): this {
    this.fittedBounds = bounds
    return this
  }

  getCanvas() {
    return this.canvas
  }

  remove(): void {
    this.removed = true
  }
}

export class FakePopup {
  static open: FakePopup[] = []

  readonly options: unknown
  lngLat: unknown = null
  private content: HTMLElement | null = null
  private readonly closeHandlers: (() => void)[] = []

  constructor(options?: unknown) {
    this.options = options
  }

  setLngLat(lngLat: unknown): this {
    this.lngLat = lngLat
    return this
  }

  setDOMContent(element: HTMLElement): this {
    this.content = element
    return this
  }

  addTo(_map: unknown): this {
    if (this.content) document.body.append(this.content)
    FakePopup.open.push(this)
    return this
  }

  on(type: string, handler: () => void): this {
    if (type === 'close') this.closeHandlers.push(handler)
    return this
  }

  remove(): this {
    this.content?.remove()
    FakePopup.open = FakePopup.open.filter((popup) => popup !== this)
    for (const handler of this.closeHandlers) handler()
    return this
  }
}

export class FakeMarker {
  static added: FakeMarker[] = []

  readonly element: HTMLElement
  lngLat: unknown = null

  constructor({ element }: { element: HTMLElement }) {
    this.element = element
  }

  setLngLat(lngLat: unknown): this {
    this.lngLat = lngLat
    return this
  }

  addTo(_map: unknown): this {
    FakeMarker.added.push(this)
    return this
  }

  remove(): this {
    FakeMarker.added = FakeMarker.added.filter((marker) => marker !== this)
    return this
  }
}

export function setWorkerUrl(_url: string): void {}

export class NavigationControl {
  readonly options: unknown

  constructor(options?: unknown) {
    this.options = options
  }
}

export { FakeMap as Map, FakeMarker as Marker, FakePopup as Popup }

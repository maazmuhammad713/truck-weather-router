/**
 * Stands in for `maplibre-gl`, which needs WebGL that jsdom lacks.
 * Use with `vi.mock('maplibre-gl', () => import('@/testing/mocks/maplibre'))`.
 */
type Handler = (event: { error?: Error }) => void

export class FakeMap {
  static instances: FakeMap[] = []

  readonly options: Record<string, unknown>
  readonly controls: unknown[] = []
  readonly touchZoomRotate = { disableRotation: () => {} }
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

  on(type: string, handler: Handler): this {
    this.handlers.set(type, [...(this.handlers.get(type) ?? []), handler])
    return this
  }

  once(type: string, handler: Handler): this {
    const wrapped: Handler = (event) => {
      this.handlers.set(
        type,
        (this.handlers.get(type) ?? []).filter((h) => h !== wrapped),
      )
      handler(event)
    }
    return this.on(type, wrapped)
  }

  emit(type: string, event: { error?: Error } = {}): void {
    for (const handler of this.handlers.get(type) ?? []) handler(event)
  }

  remove(): void {
    this.removed = true
  }
}

export function setWorkerUrl(_url: string): void {}

export class NavigationControl {
  readonly options: unknown

  constructor(options?: unknown) {
    this.options = options
  }
}

export { FakeMap as Map }

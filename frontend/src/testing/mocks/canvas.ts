/** What a test can see of the frames drawn into a 2D canvas. */
export type FakeContext2D = {
  canvas: HTMLCanvasElement
  frames: Uint8ClampedArray[]
  createImageData: (width: number, height: number) => { data: Uint8ClampedArray }
  putImageData: (image: { data: Uint8ClampedArray }, x: number, y: number) => void
}

const contexts = new WeakMap<HTMLCanvasElement, FakeContext2D>()

export function contextOf(canvas: unknown): FakeContext2D | undefined {
  return canvas instanceof HTMLCanvasElement ? contexts.get(canvas) : undefined
}

function getContext(this: HTMLCanvasElement): FakeContext2D {
  let context = contexts.get(this)
  if (!context) {
    context = {
      canvas: this,
      frames: [],
      createImageData: (width, height) => ({ data: new Uint8ClampedArray(width * height * 4) }),
      putImageData(image) {
        this.frames.push(image.data.slice())
      },
    }
    contexts.set(this, context)
  }
  return context
}

/** jsdom has no canvas drawing; give 2D contexts just enough to record image data. */
export function installFakeCanvas(): void {
  HTMLCanvasElement.prototype.getContext = getContext as unknown as HTMLCanvasElement['getContext']
}

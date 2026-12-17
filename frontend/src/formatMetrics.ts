import metrics from './assets/formats/format-metrics.json' with { type: 'json' }
import type { Mark } from './library'

type Frame = {
  width: number
  height?: number
  offsetY?: number
  zoom?: number
  canvasHeight?: number
}

type ListFrame = Pick<Partial<Frame>, 'width' | 'zoom' | 'canvasHeight'> & { top?: number; margin?: number }
const overrides: Partial<Record<Mark, ListFrame>> = metrics.list.overrides
export const losslessAspect = metrics.lossless.width

// Detail rows center the artwork. Compact rows align visible capitals with adjacent text.
export function formatStyle(name: Mark, compact: boolean) {
  const base: Frame = metrics.formats[name]
  const list = compact ? overrides[name] : undefined
  const width = list?.width ?? base.width
  const height = compact ? metrics.list.capHeight : base.height ?? 1
  const canvas = compact ? list?.canvasHeight ?? 1 : base.canvasHeight ?? height
  const zoom = (compact ? list?.zoom : base.zoom) ?? 1
  return {
    '--format-width': width + 'em',
    '--format-height': height + 'em',
    '--format-canvas': canvas + 'em',
    '--format-zoom': zoom * 100 + '%',
    '--format-top': (list?.top ?? 0) + 'em',
    '--format-translate': !compact && base.offsetY ? `translateY(${base.offsetY}em)` : 'none',
    '--format-margin': (list?.margin ?? 0) + 'em',
  }
}

export function trackStyle(codec: string) {
  if (!Object.hasOwn(metrics.tracks, codec)) return
  const frame = metrics.tracks[codec as keyof typeof metrics.tracks]
  return { width: frame.width + 'em', height: '1em', transform: `translateY(${frame.offsetY}em)` }
}

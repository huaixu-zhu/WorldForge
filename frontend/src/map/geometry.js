/** 地图矢量几何工具：坐标换算、面积、命中判断与规则图形生成。 */

export function clampPoint(x, y, width, height) {
  return [
    Math.min(Math.max(x, 0.01), width - 0.01),
    Math.min(Math.max(y, 0.01), height - 0.01),
  ]
}

export function closeRing(points) {
  if (!Array.isArray(points) || points.length < 3) return []
  const ring = points.map((point) => [round4(point[0]), round4(point[1])])
  const first = ring[0]
  const last = ring[ring.length - 1]
  if (first[0] !== last[0] || first[1] !== last[1]) {
    ring.push([first[0], first[1]])
  }
  return ring
}

export function rectRing(start, end) {
  const x0 = Math.min(start.x, end.x)
  const x1 = Math.max(start.x, end.x)
  const y0 = Math.min(start.y, end.y)
  const y1 = Math.max(start.y, end.y)
  return [
    [round4(x0), round4(y0)],
    [round4(x1), round4(y0)],
    [round4(x1), round4(y1)],
    [round4(x0), round4(y1)],
    [round4(x0), round4(y0)],
  ]
}

export function circleRing(center, radius, segments = 40) {
  const count = Math.max(12, Math.round(segments))
  const points = []
  for (let index = 0; index < count; index += 1) {
    const angle = (index / count) * Math.PI * 2
    points.push([
      round4(center.x + Math.cos(angle) * radius),
      round4(center.y + Math.sin(angle) * radius),
    ])
  }
  points.push([...points[0]])
  return points
}

/** 鞋带公式计算单环面积（格²） */
export function ringArea(ring) {
  if (!Array.isArray(ring) || ring.length < 3) return 0
  let total = 0
  for (let index = 0; index < ring.length - 1; index += 1) {
    const [x1, y1] = ring[index]
    const [x2, y2] = ring[index + 1]
    total += x1 * y2 - x2 * y1
  }
  return Math.abs(total) / 2
}

export function featureArea(feature) {
  const geometry = feature?.geometry
  if (!geometry) return 0
  if (geometry.type === 'Polygon') {
    return (geometry.coordinates ?? []).reduce((sum, ring) => sum + ringArea(ring), 0)
  }
  return 0
}

export function pointInRing(x, y, ring) {
  if (!Array.isArray(ring) || ring.length < 3) return false
  let inside = false
  for (let index = 0, prev = ring.length - 1; index < ring.length; prev = index, index += 1) {
    const [xi, yi] = ring[index]
    const [xj, yj] = ring[prev]
    const intersects =
      yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi || Number.EPSILON) + xi
    if (intersects) inside = !inside
  }
  return inside
}

export function distanceToSegment(px, py, ax, ay, bx, by) {
  const dx = bx - ax
  const dy = by - ay
  const lengthSquared = dx * dx + dy * dy
  if (lengthSquared === 0) return Math.hypot(px - ax, py - ay)
  let t = ((px - ax) * dx + (py - ay) * dy) / lengthSquared
  t = Math.min(1, Math.max(0, t))
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy))
}

export function distanceToPolyline(x, y, points) {
  if (!Array.isArray(points) || points.length === 0) return Infinity
  if (points.length === 1) return Math.hypot(x - points[0][0], y - points[0][1])
  let best = Infinity
  for (let index = 0; index < points.length - 1; index += 1) {
    const [ax, ay] = points[index]
    const [bx, by] = points[index + 1]
    best = Math.min(best, distanceToSegment(x, y, ax, ay, bx, by))
  }
  return best
}

export function round4(value) {
  return Math.round(value * 10000) / 10000
}

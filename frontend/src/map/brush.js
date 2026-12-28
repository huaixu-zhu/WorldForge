/** 地物笔刷：按地物形态生成需要修改的格子索引。 */

function clampIndex(value, max) {
  return Math.min(Math.max(value, 0), max - 1)
}

/** 整数格之间的 Bresenham 连线，保证快速拖动时笔迹连续 */
export function lineCells(from, to) {
  const cells = []
  let x0 = Math.round(from.x)
  let y0 = Math.round(from.y)
  const x1 = Math.round(to.x)
  const y1 = Math.round(to.y)
  const dx = Math.abs(x1 - x0)
  const dy = Math.abs(y1 - y0)
  const sx = x0 < x1 ? 1 : -1
  const sy = y0 < y1 ? 1 : -1
  let error = dx - dy

  for (let guard = 0; guard < 4096; guard += 1) {
    cells.push([x0, y0])
    if (x0 === x1 && y0 === y1) break
    const doubleError = error * 2
    if (doubleError > -dy) {
      error -= dy
      x0 += sx
    }
    if (doubleError < dx) {
      error += dx
      y0 += sy
    }
  }
  return cells
}

function addSquare(indices, cx, cy, size, width, height) {
  const half = Math.floor(size / 2)
  for (let dy = -half; dy <= half; dy += 1) {
    for (let dx = -half; dx <= half; dx += 1) {
      const x = cx + dx
      const y = cy + dy
      if (x < 0 || y < 0 || x >= width || y >= height) continue
      indices.add(y * width + x)
    }
  }
}

function addRound(indices, cx, cy, size, width, height) {
  const radius = size / 2
  const reach = Math.ceil(radius)
  const limit = (radius + 0.15) ** 2
  for (let dy = -reach; dy <= reach; dy += 1) {
    for (let dx = -reach; dx <= reach; dx += 1) {
      if (dx * dx + dy * dy > limit) continue
      const x = cx + dx
      const y = cy + dy
      if (x < 0 || y < 0 || x >= width || y >= height) continue
      indices.add(y * width + x)
    }
  }
}

function distanceToSegment(px, py, ax, ay, bx, by) {
  const dx = bx - ax
  const dy = by - ay
  const lengthSquared = dx * dx + dy * dy
  if (lengthSquared === 0) return Math.hypot(px - ax, py - ay)
  let t = ((px - ax) * dx + (py - ay) * dy) / lengthSquared
  t = Math.min(1, Math.max(0, t))
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy))
}

function addLine(indices, from, to, thickness, width, height) {
  const startX = from.x
  const startY = from.y
  const endX = to.x
  const endY = to.y
  const reach = thickness / 2 + 0.45
  const minX = clampIndex(Math.floor(Math.min(startX, endX) - reach), width)
  const maxX = clampIndex(Math.ceil(Math.max(startX, endX) + reach), width)
  const minY = clampIndex(Math.floor(Math.min(startY, endY) - reach), height)
  const maxY = clampIndex(Math.ceil(Math.max(startY, endY) + reach), height)

  for (let y = minY; y <= maxY; y += 1) {
    for (let x = minX; x <= maxX; x += 1) {
      const distance = distanceToSegment(x + 0.5, y + 0.5, startX, startY, endX, endY)
      if (distance > reach) continue
      indices.add(y * width + x)
    }
  }
}

/**
 * 计算一次笔刷操作覆盖的格子索引。
 * shape：圆形（面状地物）、方形（人工设施）、长条（河流与道路）。
 */
export function brushIndices({ shape, size, from, to, width, height }) {
  const indices = new Set()
  if (width <= 0 || height <= 0) return []

  const start = {
    x: Math.min(Math.max(from.x, 0), width - 1),
    y: Math.min(Math.max(from.y, 0), height - 1),
  }
  const end = {
    x: Math.min(Math.max(to.x, 0), width - 1),
    y: Math.min(Math.max(to.y, 0), height - 1),
  }

  if (shape === 'line') {
    const thickness = Math.min(4, Math.max(1, Math.round(size / 4)))
    if (start.x === end.x && start.y === end.y) {
      const length = Math.max(2, Math.round(size / 2))
      const half = Math.floor(length / 2)
      addLine(
        indices,
        { x: start.x - half, y: start.y },
        { x: start.x + half, y: start.y },
        thickness,
        width,
        height,
      )
      return [...indices]
    }
    addLine(indices, start, end, thickness, width, height)
    return [...indices]
  }

  const cells = lineCells(start, end)
  const add = shape === 'square' ? addSquare : addRound
  cells.forEach(([cx, cy]) => add(indices, cx, cy, size, width, height))
  return [...indices]
}

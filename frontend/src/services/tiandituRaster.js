/**
 * 浏览器端瓦片拼接：线上后端出口 IP 会被天地图 WAF 拦截，
 * 因此由浏览器按后端返回的拼接计划直接拉取瓦片，拼成一张图后交给后端分类。
 */

const TILE_HOST_COUNT = 8
const FETCH_CONCURRENCY = 6

function tileUrl(layer, key, zoom, x, y) {
  const host = `t${(x + y + zoom) % TILE_HOST_COUNT}`
  return (
    `https://${host}.tianditu.gov.cn/${layer}_w/wmts` +
    '?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0' +
    `&LAYER=${layer}&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles` +
    `&TILEMATRIX=${zoom}&TILEROW=${y}&TILECOL=${x}&tk=${key}`
  )
}

async function fetchTileBitmap(layer, key, zoom, x, y) {
  const response = await fetch(tileUrl(layer, key, zoom, x, y), {
    mode: 'cors',
    credentials: 'omit',
    referrerPolicy: 'no-referrer-when-downgrade',
  })
  if (!response.ok) {
    throw new Error(`天地图瓦片请求失败（HTTP ${response.status}）`)
  }
  const blob = await response.blob()
  if (!blob.type.startsWith('image/')) {
    throw new Error('天地图返回的不是图片，请检查 Key 与域名白名单')
  }
  return createImageBitmap(blob)
}

/**
 * 按后端拼接计划拉取瓦片，裁剪并缩放为目标尺寸，返回 PNG data URL。
 * @param {{zoom:number,tile_size:number,tile_range:object,crop:object,tile_count:number}} plan
 * @param {{basemap:string,key:string,width:number,height:number,onProgress?:Function}} options
 */
export async function composeRegionImage(plan, options) {
  const { basemap, key, width, height, onProgress } = options
  const { zoom, tile_size: tileSize, tile_range: range, crop } = plan
  const cols = range.x1 - range.x0 + 1
  const rows = range.y1 - range.y0 + 1
  const total = cols * rows

  const canvas = document.createElement('canvas')
  canvas.width = cols * tileSize
  canvas.height = rows * tileSize
  const context = canvas.getContext('2d')
  if (!context) {
    throw new Error('当前浏览器不支持 Canvas 绘制')
  }

  const coords = []
  for (let y = range.y0; y <= range.y1; y += 1) {
    for (let x = range.x0; x <= range.x1; x += 1) {
      coords.push({ x, y })
    }
  }

  let cursor = 0
  let done = 0
  async function worker() {
    while (cursor < coords.length) {
      const current = coords[cursor]
      cursor += 1
      const bitmap = await fetchTileBitmap(basemap, key, zoom, current.x, current.y)
      context.drawImage(
        bitmap,
        (current.x - range.x0) * tileSize,
        (current.y - range.y0) * tileSize,
      )
      bitmap.close()
      done += 1
      if (onProgress) onProgress(done, total)
    }
  }

  await Promise.all(
    Array.from({ length: Math.min(FETCH_CONCURRENCY, coords.length) }, () => worker()),
  )

  const left = Math.max(0, Math.min(canvas.width - 1, crop.left))
  const top = Math.max(0, Math.min(canvas.height - 1, crop.top))
  const right = Math.max(left + 1, Math.min(canvas.width, crop.right))
  const bottom = Math.max(top + 1, Math.min(canvas.height, crop.bottom))

  const output = document.createElement('canvas')
  output.width = width
  output.height = height
  const outputContext = output.getContext('2d')
  outputContext.drawImage(
    canvas,
    left,
    top,
    right - left,
    bottom - top,
    0,
    0,
    width,
    height,
  )
  return output.toDataURL('image/png')
}

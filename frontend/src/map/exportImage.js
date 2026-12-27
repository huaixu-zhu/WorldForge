/** 当前编辑状态导出为 PNG：按完整地图范围绘制，不包含工具栏与鼠标悬停。 */

import { buildTerrainCanvases } from './terrainTexture'

const LAYER_TERRAIN = 'layer-terrain'
const LAYER_ECOLOGY = 'layer-ecology'
const LAYER_WATER = 'layer-water'
const LAYER_ANNOTATION = 'layer-annotation'

function layerStyle(layers, id) {
  const layer = layers.find((item) => item.id === id)
  return {
    visible: layer ? layer.visible !== false : true,
    opacity: typeof layer?.opacity === 'number' ? layer.opacity : 1,
  }
}

export function exportMapPng(mapDocument, layers = []) {
  if (!mapDocument?.cells?.length) {
    return Promise.reject(new Error('地图数据不完整，无法导出 PNG'))
  }

  const { width, height } = mapDocument
  const { baseCanvas, forestCanvas } = buildTerrainCanvases(mapDocument)
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const context = canvas.getContext('2d')
  if (!context) {
    return Promise.reject(new Error('浏览器无法创建导出画布'))
  }

  context.fillStyle = '#0b0e13'
  context.fillRect(0, 0, width, height)

  const terrain = layerStyle(layers, LAYER_TERRAIN)
  const ecology = layerStyle(layers, LAYER_ECOLOGY)
  const water = layerStyle(layers, LAYER_WATER)
  const annotation = layerStyle(layers, LAYER_ANNOTATION)

  if (terrain.visible) {
    context.globalAlpha = terrain.opacity
    context.drawImage(baseCanvas, 0, 0)
    if (ecology.visible) {
      context.globalAlpha = ecology.opacity
      context.drawImage(forestCanvas, 0, 0)
    }
  }

  const features = mapDocument.features ?? []
  const lineWidth = Math.max(1, Math.round(Math.min(width, height) / 180))

  if (water.visible) {
    context.globalAlpha = water.opacity
    context.strokeStyle = '#9ad4f2'
    context.lineWidth = lineWidth
    context.lineCap = 'round'
    context.lineJoin = 'round'

    features.forEach((feature) => {
      if (feature.type !== 'river' || feature.layer_id !== LAYER_WATER) return
      const coordinates = feature.geometry?.coordinates ?? []
      if (coordinates.length < 2) return
      context.beginPath()
      context.moveTo(coordinates[0][0] + 0.5, coordinates[0][1] + 0.5)
      for (let index = 1; index < coordinates.length; index += 1) {
        context.lineTo(coordinates[index][0] + 0.5, coordinates[index][1] + 0.5)
      }
      context.stroke()
    })
  }

  if (annotation.visible) {
    context.globalAlpha = annotation.opacity
    const radius = Math.max(2, Math.min(width, height) / 90)

    features.forEach((feature) => {
      if (feature.type !== 'marker' || feature.layer_id !== LAYER_ANNOTATION) return
      const point = feature.geometry?.coordinates?.[0]
      if (!point) return
      const x = point[0] + 0.5
      const y = point[1] + 0.5

      context.beginPath()
      context.arc(x, y, radius + 1.2, 0, Math.PI * 2)
      context.fillStyle = 'rgba(11, 14, 19, 0.65)'
      context.fill()

      context.beginPath()
      context.arc(x, y, radius, 0, Math.PI * 2)
      context.fillStyle = '#7fe0b5'
      context.fill()

      context.beginPath()
      context.arc(x, y, radius * 0.42, 0, Math.PI * 2)
      context.fillStyle = '#0d2b24'
      context.fill()
    })
  }

  context.globalAlpha = 1

  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (blob) resolve(blob)
      else reject(new Error('PNG 编码失败'))
    }, 'image/png')
  })
}

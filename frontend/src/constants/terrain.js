/**
 * 地形枚举与配色
 * 枚举与 DATABASE.md 保持一致，用作左侧地形调色板与属性面板图例
 */
export const TERRAINS = [
  { value: 'deep_ocean', label: '深海', color: '#12283f', group: 'water' },
  { value: 'shallow_ocean', label: '浅海', color: '#1f4f70', group: 'water' },
  { value: 'lake', label: '湖泊', color: '#2c7296', group: 'water' },
  { value: 'plain', label: '平原', color: '#6f8a5c', group: 'land' },
  { value: 'grassland', label: '草原', color: '#8fa95f', group: 'land' },
  { value: 'hill', label: '丘陵', color: '#7c7663', group: 'land' },
  { value: 'mountain', label: '山地', color: '#8d857a', group: 'land' },
  { value: 'high_mountain', label: '高山', color: '#cfd4de', group: 'land' },
  { value: 'desert', label: '荒漠', color: '#c2a76a', group: 'land' },
  { value: 'snow', label: '雪地', color: '#e6ecf5', group: 'land' },
  { value: 'forest', label: '森林', color: '#35624a', group: 'ecology' },
]

export const TERRAIN_MAP = TERRAINS.reduce((map, terrain) => {
  map[terrain.value] = terrain
  return map
}, {})

export const DEFAULT_TERRAIN = 'plain'

export function terrainColor(value) {
  return TERRAIN_MAP[value]?.color ?? '#4b5568'
}

export function terrainLabel(value) {
  return TERRAIN_MAP[value]?.label ?? '未知地形'
}

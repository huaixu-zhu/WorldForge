/**
 * 地图尺寸与随机生成参数约定，与 API.md 中的 GenerationConfig 对齐
 */
export const MAP_LIMITS = {
  minSize: 64,
  maxSize: 1024,
  maxCells: 1048576,
}

export const SIZE_PRESETS = [
  { label: '128', width: 128, height: 128, hint: '小区域' },
  { label: '256', width: 256, height: 256, hint: '默认尺寸' },
  { label: '512', width: 512, height: 512, hint: '大世界' },
  { label: '1024', width: 1024, height: 1024, hint: '百万格大陆' },
]

export const DEFAULT_GENERATION = {
  seed: 202601,
  continent_count: 2,
  ocean_ratio: 0.55,
  mountain_density: 0.18,
  forest_density: 0.35,
  river_count: 4,
  lake_count: 3,
}

/**
 * 生成参数元信息：创建页与编辑器属性面板共用
 * percent 为 true 时按百分比展示与调节
 */
export const GENERATION_FIELDS = [
  {
    key: 'continent_count',
    label: '大陆数量',
    min: 1,
    max: 8,
    step: 1,
    hint: '控制主要陆地区域的数量，数值越大世界越破碎。',
  },
  {
    key: 'ocean_ratio',
    label: '海洋比例',
    min: 0.2,
    max: 0.85,
    step: 0.01,
    percent: true,
    hint: '目标海洋占比。实际生成结果可能存在合理偏差。',
  },
  {
    key: 'mountain_density',
    label: '山脉密度',
    min: 0,
    max: 0.6,
    step: 0.01,
    percent: true,
    hint: '影响山地与高山的出现倾向。',
  },
  {
    key: 'forest_density',
    label: '森林密度',
    min: 0,
    max: 1,
    step: 0.01,
    percent: true,
    hint: '湿度充足的陆地上森林的覆盖倾向。',
  },
  {
    key: 'river_count',
    label: '河流数量',
    min: 0,
    max: 20,
    step: 1,
    hint: '目标河流条数，河流以独立线要素保存。',
  },
  {
    key: 'lake_count',
    label: '湖泊数量',
    min: 0,
    max: 20,
    step: 1,
    hint: '目标湖泊数量，湖泊以栅格地形表达。',
  },
]

export function totalCells(width, height) {
  return (Number(width) || 0) * (Number(height) || 0)
}

export function validateMapSize(width, height) {
  if (!Number.isInteger(width) || !Number.isInteger(height)) {
    return '宽高必须为整数'
  }
  if (width < MAP_LIMITS.minSize || width > MAP_LIMITS.maxSize) {
    return `宽度需在 ${MAP_LIMITS.minSize}–${MAP_LIMITS.maxSize} 格之间`
  }
  if (height < MAP_LIMITS.minSize || height > MAP_LIMITS.maxSize) {
    return `高度需在 ${MAP_LIMITS.minSize}–${MAP_LIMITS.maxSize} 格之间`
  }
  if (totalCells(width, height) > MAP_LIMITS.maxCells) {
    return `单张地图总格数不得超过 ${MAP_LIMITS.maxCells.toLocaleString('en-US')} 格`
  }
  return ''
}

export function formatParamValue(field, value) {
  if (field.percent) {
    return `${Math.round(value * 100)}%`
  }
  return String(value)
}

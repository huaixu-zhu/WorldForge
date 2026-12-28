/**
 * 三级地物分类目录（与 backend/app/core/terrain.py 严格一致）。
 * 一级 3 类、二级 17 类、三级 60 类，颜色取自分类表给定的 RGB。
 * 三级代码即 MapDocument.cells[].terrain 的枚举取值。
 */

const GROUP_DEFS = [
  {
    id: 'water',
    label: '水域',
    children: [
      {
        id: 'water.ocean',
        label: '海洋水域',
        items: [
          ['water_ocean_deep', '深海（>200 m）', 18, 52, 96],
          ['water_ocean_mid', '大洋中上层（50–200 m）', 28, 74, 128],
          ['water_ocean_shelf', '近海/大陆架（<50 m）', 46, 104, 156],
          ['water_ocean_tidal', '潮间带/滨海湿地水域', 104, 168, 176],
        ],
      },
      {
        id: 'water.inland',
        label: '内陆地表水域',
        items: [
          ['water_inland_lake_fresh', '淡水湖泊（常年）', 64, 140, 198],
          ['water_inland_lake_saline', '咸水湖/内陆盐湖', 108, 160, 180],
          ['water_inland_river', '河流/运河', 72, 132, 184],
          ['water_inland_reservoir', '水库/人工水面', 84, 148, 172],
        ],
      },
      {
        id: 'water.wetland',
        label: '内陆湿地水域',
        items: [
          ['water_wetland_fresh_marsh', '淡水沼泽', 88, 152, 128],
          ['water_wetland_peat', '泥炭地/泥炭沼泽', 76, 116, 96],
          ['water_wetland_salt_marsh', '盐沼/碱滩', 136, 168, 152],
        ],
      },
    ],
  },
  {
    id: 'land',
    label: '陆地自然与半自然地表',
    children: [
      {
        id: 'land.flat',
        label: '低地与平坦地表',
        items: [
          ['land_flat_dry_farmland', '平原（耕地，旱作）', 228, 216, 168],
          ['land_flat_paddy', '平原（水田/灌溉农业）', 184, 208, 144],
          ['land_flat_steppe', '草原（温带/高寒草甸）', 172, 196, 116],
          ['land_flat_meadow', '草甸/湿草甸', 156, 188, 124],
        ],
      },
      {
        id: 'land.hill',
        label: '丘陵与台地',
        items: [
          ['land_hill_low', '低丘（相对高度 <100 m）', 136, 172, 100],
          ['land_hill_high', '高丘/台地（100–200 m）', 120, 152, 88],
          ['land_hill_shrub', '灌丛/灌木地', 148, 156, 100],
        ],
      },
      {
        id: 'land.mountain',
        label: '山地与高山',
        items: [
          ['land_mountain_low', '低山（500–1000 m）', 100, 132, 80],
          ['land_mountain_mid', '中山（1000–3500 m）', 84, 108, 72],
          ['land_mountain_high', '高山（>3500 m）', 128, 124, 104],
          ['land_mountain_bare_rock', '极高山裸岩', 144, 136, 120],
        ],
      },
      {
        id: 'land.forest',
        label: '森林',
        items: [
          ['land_forest_broadleaf', '阔叶林', 72, 124, 68],
          ['land_forest_conifer', '针叶林', 56, 96, 64],
          ['land_forest_mixed', '混交林', 64, 108, 68],
          ['land_forest_open', '疏林/林地', 104, 136, 84],
        ],
      },
      {
        id: 'land.desert',
        label: '荒漠与裸露地表',
        items: [
          ['land_desert_sandy', '沙质荒漠/沙地', 212, 188, 132],
          ['land_desert_gravel', '砾质荒漠/戈壁', 176, 164, 140],
          ['land_desert_rocky', '岩质荒漠/裸岩', 152, 144, 132],
          ['land_desert_saline', '盐碱地/盐壳', 196, 200, 188],
        ],
      },
      {
        id: 'land.cold',
        label: '冰雪与寒冻地表',
        items: [
          ['land_cold_glacier', '冰川', 216, 228, 236],
          ['land_cold_snow', '永久积雪', 236, 240, 244],
          ['land_cold_tundra', '苔原/冻土地表', 168, 172, 152],
        ],
      },
      {
        id: 'land.wetland',
        label: '湿地（陆地过渡型）',
        items: [
          ['land_wetland_fresh_marsh', '内陆淡水沼泽', 88, 140, 112],
          ['land_wetland_peat', '泥炭沼泽', 76, 104, 88],
          ['land_wetland_mangrove', '红树林/潮滩湿地', 72, 116, 100],
        ],
      },
    ],
  },
  {
    id: 'urban',
    label: '人工地表（人类居住与利用）',
    children: [
      {
        id: 'urban.rural',
        label: '乡村与低密度居住',
        items: [
          ['urban_rural_homestead', '农村宅基地/散居', 244, 220, 168],
          ['urban_rural_low_density', '低密度居住区（独立住宅）', 236, 204, 148],
          ['urban_rural_mixed', '乡村混合用地（居住+农杂）', 224, 196, 156],
        ],
      },
      {
        id: 'urban.residential',
        label: '城镇居住',
        items: [
          ['urban_residential_mid', '中密度居住区', 232, 176, 100],
          ['urban_residential_high', '高密度居住区（多层/高层）', 216, 140, 72],
          ['urban_residential_general', '城镇住宅用地（综合）', 255, 255, 45],
        ],
      },
      {
        id: 'urban.commercial',
        label: '商业与服务业',
        items: [
          ['urban_commercial_general', '一般商业区', 232, 80, 80],
          ['urban_commercial_cbd', '中心商务区（CBD）/高强度商业', 188, 48, 80],
          ['urban_commercial_retail', '零售/市场用地', 244, 112, 104],
        ],
      },
      {
        id: 'urban.industrial',
        label: '工业与仓储',
        items: [
          ['urban_industrial_general', '一般工业区', 156, 124, 168],
          ['urban_industrial_heavy', '重工业/大型厂区', 128, 96, 144],
          ['urban_industrial_warehouse', '仓储/物流用地', 176, 156, 184],
          ['urban_industrial_mining', '采矿/采石场', 148, 132, 124],
        ],
      },
      {
        id: 'urban.transport',
        label: '交通与基础设施',
        items: [
          ['urban_transport_road', '公路/道路用地', 168, 168, 168],
          ['urban_transport_rail', '铁路用地', 136, 136, 144],
          ['urban_transport_airport_port', '机场/港口', 184, 184, 192],
          ['urban_transport_utility', '公用设施用地（能源/水处理）', 152, 152, 164],
        ],
      },
      {
        id: 'urban.public',
        label: '公共管理与公共服务',
        items: [
          ['urban_public_education', '教育/科研用地', 232, 132, 176],
          ['urban_public_medical', '医疗/社会福利', 244, 152, 136],
          ['urban_public_government', '行政/机关团体', 200, 100, 172],
          ['urban_public_culture_sports', '文化/体育', 80, 176, 144],
        ],
      },
      {
        id: 'urban.green',
        label: '人工开敞绿地',
        items: [
          ['urban_green_park', '城市公园/绿地', 144, 196, 120],
          ['urban_green_sports', '体育/休闲设施绿地', 120, 172, 104],
          ['urban_green_memorial', '墓地/纪念性绿地', 132, 160, 112],
        ],
      },
    ],
  },
]

function toHex(r, g, b) {
  return `#${[r, g, b].map((value) => value.toString(16).padStart(2, '0')).join('').toUpperCase()}`
}

export const TERRAIN_TREE = GROUP_DEFS.map((group) => ({
  id: group.id,
  label: group.label,
  children: group.children.map((child) => ({
    id: child.id,
    label: child.label,
    children: child.items.map(([code, label, r, g, b]) => ({
      code,
      label,
      color: toHex(r, g, b),
    })),
  })),
}))

export const TERRAINS = []
TERRAIN_TREE.forEach((level1) => {
  level1.children.forEach((level2) => {
    level2.children.forEach((item) => {
      TERRAINS.push({
        value: item.code,
        label: item.label,
        color: item.color,
        level1: level1.id,
        level1Label: level1.label,
        level2: level2.id,
        level2Label: level2.label,
      })
    })
  })
})

export const TERRAIN_MAP = TERRAINS.reduce((map, terrain) => {
  map[terrain.value] = terrain
  return map
}, {})

export const DEFAULT_TERRAIN = 'land_flat_dry_farmland'

export const WATER_TERRAINS = new Set(
  TERRAINS.filter((terrain) => terrain.level1 === 'water').map((terrain) => terrain.value),
)

// 显隐控制可用的键：一级、二级分组 ID 与三级代码
export const VISIBILITY_KEYS = new Set([
  ...TERRAIN_TREE.map((group) => group.id),
  ...TERRAIN_TREE.flatMap((group) => group.children.map((child) => child.id)),
  ...TERRAINS.map((terrain) => terrain.value),
])

export function terrainColor(value) {
  return TERRAIN_MAP[value]?.color ?? '#4B5568'
}

export function terrainLabel(value) {
  return TERRAIN_MAP[value]?.label ?? '未知地物'
}

export function terrainLevel1(value) {
  return TERRAIN_MAP[value]?.level1 ?? ''
}

export function terrainLevel2(value) {
  return TERRAIN_MAP[value]?.level2 ?? ''
}

/** 返回某个一级/二级分组下的三级代码列表 */
export function codesOfGroup(groupId) {
  return TERRAINS.filter(
    (terrain) => terrain.level1 === groupId || terrain.level2 === groupId,
  ).map((terrain) => terrain.value)
}

/** 某个三级地物是否可见：三级、二级、一级任一层级被关闭即隐藏 */
export function isTerrainVisible(visibility, code) {
  const terrain = TERRAIN_MAP[code]
  if (!terrain) return true
  if (visibility?.[code] === false) return false
  if (visibility?.[terrain.level2] === false) return false
  if (visibility?.[terrain.level1] === false) return false
  return true
}

// 每种地物的典型海拔与湿度，绘制时同步写入格子，保证画面与数据一致
const LEVEL2_PROFILE = {
  'water.ocean': [0.2, 0.95],
  'water.inland': [0.3, 0.9],
  'water.wetland': [0.32, 0.95],
  'land.flat': [0.45, 0.5],
  'land.hill': [0.6, 0.45],
  'land.mountain': [0.82, 0.4],
  'land.forest': [0.62, 0.76],
  'land.desert': [0.45, 0.1],
  'land.cold': [0.9, 0.35],
  'land.wetland': [0.35, 0.9],
  'urban.rural': [0.47, 0.5],
  'urban.residential': [0.5, 0.45],
  'urban.commercial': [0.5, 0.4],
  'urban.industrial': [0.5, 0.35],
  'urban.transport': [0.5, 0.4],
  'urban.public': [0.5, 0.5],
  'urban.green': [0.48, 0.6],
}

const CODE_PROFILE_OVERRIDES = {
  water_ocean_deep: [0.12, 0.95],
  water_ocean_mid: [0.18, 0.95],
  water_ocean_shelf: [0.24, 0.92],
  water_ocean_tidal: [0.29, 0.9],
  land_flat_dry_farmland: [0.45, 0.45],
  land_flat_paddy: [0.4, 0.72],
  land_flat_steppe: [0.46, 0.38],
  land_flat_meadow: [0.44, 0.62],
  land_hill_low: [0.58, 0.5],
  land_hill_high: [0.64, 0.46],
  land_hill_shrub: [0.6, 0.34],
  land_mountain_low: [0.74, 0.5],
  land_mountain_mid: [0.82, 0.45],
  land_mountain_high: [0.9, 0.35],
  land_mountain_bare_rock: [0.96, 0.25],
  land_cold_glacier: [0.95, 0.3],
  land_cold_snow: [0.92, 0.35],
  land_cold_tundra: [0.7, 0.4],
}

export function terrainProfileOf(code) {
  const override = CODE_PROFILE_OVERRIDES[code]
  if (override) return override
  const level2 = TERRAIN_MAP[code]?.level2
  return LEVEL2_PROFILE[level2] ?? [0.5, 0.5]
}

// 笔刷形态：河流、道路等线状地物使用长条笔刷，面状人工设施使用方形笔刷
const LINE_TERRAINS = new Set([
  'water_inland_river',
  'urban_transport_road',
  'urban_transport_rail',
])

const SQUARE_TERRAINS = new Set([
  'urban_transport_airport_port',
  'urban_transport_utility',
  'urban_commercial_cbd',
  'urban_industrial_heavy',
])

export const BRUSH_SHAPE_LABELS = {
  round: '圆形',
  square: '方形',
  line: '长条',
}

export function brushShapeOf(code) {
  if (LINE_TERRAINS.has(code)) return 'line'
  if (SQUARE_TERRAINS.has(code)) return 'square'
  return 'round'
}

export const TERRAIN_INDEX = TERRAINS.reduce((map, terrain, index) => {
  map[terrain.value] = index
  return map
}, {})

export const TERRAIN_BY_INDEX = TERRAINS.map((terrain) => terrain.value)

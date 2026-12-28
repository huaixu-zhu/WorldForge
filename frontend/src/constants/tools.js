/**
 * 编辑器左侧工具定义。
 * brush 为 true 的工具使用当前笔刷与地形设置；group 表示按一级地物分类快速切换；
 * vector 工具用于创建用户自定义的矢量面要素。
 */
export const EDITOR_TOOLS = [
  {
    key: 'select',
    label: '选择',
    shortcut: 'V',
    hint: '点击画布上的矢量区域、河流或标记进行选中，右侧可编辑属性。',
  },
  {
    key: 'brush',
    label: '地物画笔',
    shortcut: 'B',
    brush: true,
    hint: '按下方所选三级地物逐格绘制，直接修改地图栅格数据。',
  },
  {
    key: 'eraser',
    label: '橡皮擦',
    shortcut: 'E',
    brush: true,
    hint: '擦除自己绘制过的格子，恢复为打开项目时的原始地物。',
  },
  {
    key: 'water',
    label: '水域',
    shortcut: 'W',
    brush: true,
    group: 'water',
    terrain: 'water_inland_lake_fresh',
    hint: '按水域一级分类快速绘制，具体地物在下方三级表中选择。',
  },
  {
    key: 'land',
    label: '陆地',
    shortcut: 'L',
    brush: true,
    group: 'land',
    terrain: 'land_flat_dry_farmland',
    hint: '按陆地自然与半自然地表的分类绘制山、林、草原与荒漠。',
  },
  {
    key: 'urban',
    label: '人工地表',
    shortcut: 'U',
    brush: true,
    group: 'urban',
    terrain: 'urban_residential_mid',
    hint: '绘制城镇、道路与人工设施等地物。',
  },
  {
    key: 'vector',
    label: '自定义矢量',
    shortcut: 'N',
    vector: true,
    hint: '创建规则或不规则矢量区域，并像 SHP 一样编辑属性表。',
  },
]

export const TOOL_MAP = EDITOR_TOOLS.reduce((map, tool) => {
  map[tool.key] = tool
  return map
}, {})

export const VECTOR_MODES = [
  { key: 'rect', label: '矩形', hint: '按住拖动绘制规则矩形区域' },
  { key: 'circle', label: '圆形', hint: '按住拖动绘制圆形区域' },
  { key: 'polygon', label: '多边形', hint: '逐点单击，回到起点或双击闭合' },
  { key: 'freehand', label: '自由绘制', hint: '按住后随心拖动绘制区域边界' },
]

export const DEFAULT_VECTOR_COLOR = '#E8C87A'

export const ZOOM_LEVELS = [25, 50, 75, 100, 150, 200, 300, 400]

export const ZOOM_MIN = 25
export const ZOOM_MAX = 400

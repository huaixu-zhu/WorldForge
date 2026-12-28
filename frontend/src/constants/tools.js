/**
 * 编辑器左侧绘制工具定义
 * brush 为 true 的工具使用当前笔刷与地形设置；addMarker 的工具在画布点击时放置要素
 */
export const EDITOR_TOOLS = [
  {
    key: 'select',
    label: '选择',
    shortcut: 'V',
    hint: '选择地图要素，查看与修改属性',
  },
  {
    key: 'brush',
    label: '地物画笔',
    shortcut: 'B',
    brush: true,
    hint: '按左侧所选三级地物逐格绘制',
  },
  {
    key: 'eraser',
    label: '橡皮擦',
    shortcut: 'E',
    brush: true,
    hint: '将格子恢复为默认地物（平原耕地）',
  },
  {
    key: 'water',
    label: '水域',
    shortcut: 'W',
    brush: true,
    terrain: 'water_ocean_shelf',
    hint: '快速绘制近海与大陆架水域',
  },
  {
    key: 'forest',
    label: '森林',
    shortcut: 'F',
    brush: true,
    terrain: 'land_forest_mixed',
    hint: '快速绘制混交林区域',
  },
  {
    key: 'mountain',
    label: '山脉',
    shortcut: 'M',
    brush: true,
    terrain: 'land_mountain_mid',
    hint: '快速绘制中山与高山',
  },
  {
    key: 'city',
    label: '城市',
    shortcut: 'C',
    addMarker: true,
    hint: '在画布上点击放置城市标记',
  },
  {
    key: 'river',
    label: '河流',
    shortcut: 'R',
    hint: '绘制河流线要素（P1 规划中）',
  },
]

export const TOOL_MAP = EDITOR_TOOLS.reduce((map, tool) => {
  map[tool.key] = tool
  return map
}, {})

export const ZOOM_LEVELS = [25, 50, 75, 100, 150, 200, 300, 400]

export const ZOOM_MIN = 25
export const ZOOM_MAX = 400

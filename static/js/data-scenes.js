window.cpTemplates = []
window.cpScenes = []
window.cpSceneMap = {}

window.cpTaskTypeLabel = tt => ({ counter: '计数', timer: '计时', text: '记录', diet: '减重', binary: '打卡', word: '背词', recite: '背诵' })[tt] || '打卡'

window.cpCategoryMap = {
  build: { icon: 'fa-seedling', color: '#34d399', label: '习惯养成' },
  quit: { icon: 'fa-ban', color: '#f87171', label: '戒除' },
  learn: { icon: 'fa-book', color: '#1d4ed8', label: '学习' },
  fitness: { icon: 'fa-dumbbell', color: '#fbbf24', label: '运动' },
  mind: { icon: 'fa-brain', color: '#c084fc', label: '心灵' },
  other: { icon: 'fa-star', color: '#635bff', label: '其他' },
}
window.cpCat = cat => window.cpCategoryMap[cat] || window.cpCategoryMap.other

;(function () {
  const QUIZ_QUESTIONS = [
    { key: 'q1', label: '早上醒来后，多久抽第一支？', options: [{ v: 3, l: '5 分钟内' }, { v: 2, l: '6-30 分钟' }, { v: 1, l: '31-60 分钟' }, { v: 0, l: '1 小时以后' }] },
    { key: 'q2', label: '你每天大概抽多少支？', options: [{ v: 0, l: '10 支以内' }, { v: 1, l: '11-20 支' }, { v: 2, l: '21-30 支' }, { v: 3, l: '30 支以上' }] },
    { key: 'q3', label: '哪一支你最不愿意放弃？', options: [{ v: 1, l: '晨起第一支' }, { v: 0, l: '其他任意一支' }] },
    { key: 'q4', label: '在不能抽的场所（高铁/医院），会觉得难忍吗？', options: [{ v: 1, l: '会，比较难受' }, { v: 0, l: '还好，能忍住' }] },
  ]
  Object.assign(window.cpCreate, {
    quizQuestions() { return QUIZ_QUESTIONS },

    quizScore() {
      const q = window.appState.create.quiz
      return ['q1', 'q2', 'q3', 'q4'].reduce((s, k) => s + (Number(q[k]) || 0), 0)
    },

    toggleQuiz() {
      const c = window.appState.create
      c.quiz.show = !c.quiz.show
      if (c.quiz.show) c.quiz.applied = false
    },

    applyQuiz() {
      const c = window.appState.create
      const score = this.quizScore()
      if (score <= 3) {
        c.ladderInterval = 2
        c.ladderStep = 2
      } else if (score <= 6) {
        c.ladderInterval = 1
        c.ladderStep = 1
      } else {
        c.ladderInterval = 2
        c.ladderStep = 1
      }
      c.quiz.applied = true
      c.quiz.show = false
      const tip = score >= 7
        ? '依赖偏高：已按更缓的节奏设置（每 ' + c.ladderInterval + ' 天减 ' + c.ladderStep + ' 根），目标可以先设为当前量的一半'
        : '已按你的依赖程度设好节奏：每 ' + c.ladderInterval + ' 天减 ' + c.ladderStep + ' 根'
      window.cpToast(tip)
    },

    isPeriodScene() {
      const c = window.appState.create
      const sc = c.sceneTemplate && window.cpSceneMap[c.sceneTemplate]
      return !!sc && ['counter', 'timer', 'word'].indexOf(sc.task_type) >= 0
    },

    isSportScene() {
      const c = window.appState.create
      const sc = c.sceneTemplate && window.cpSceneMap[c.sceneTemplate]
      return !!sc && ['fitness', 'running'].indexOf(sc.id) >= 0
    },

    sportOptions() {
      return [
        { met: 9.8, label: '跑步' }, { met: 7.5, label: '骑行' }, { met: 11.8, label: '跳绳' },
        { met: 8.0, label: '游泳' }, { met: 5.0, label: '力量训练' }, { met: 6.0, label: '综合健身' },
        { met: 4.3, label: '快走' }, { met: 3.0, label: '瑜伽' },
      ]
    },

    selectSport(met, label) {
      const c = window.appState.create
      c.sportMet = c.sportMet === met ? 0 : met
      c.sportLabel = c.sportMet ? label : ''
      c.periodUnit = c.sportMet ? '千卡' : '分钟'
    },

    syncLadder(p) {
      const c = window.appState.create
      if (!p || typeof p !== 'object') return
      const dir = String(p.direction || '')
      const isQuit = c.sceneTemplate === 'quit' || String(p.category || '') === 'quit'
      c.goalRule = String(p.goal_rule || 'fixed')
      c.ladderEn = c.goalRule === 'ladder' && !!p.ladder_start
      if (c.ladderEn) {
        c.ladderStart = Number(p.ladder_start) || 0
        c.ladderGoal = Number(p.ladder_goal) || 1
        c.ladderInterval = Math.max(1, Number(p.ladder_interval) || 1)
        c.ladderStep = Number(p.ladder_step) || 1
        if (dir === 'decrease' && !c.ladderGoal) c.ladderGoal = 0
      } else if (isQuit && c.ladderStart > 0) {
        c.ladderEn = true
        c.ladderInterval = Math.max(1, c.ladderInterval || 1)
        c.ladderStep = c.ladderStep || 1
        if (dir === 'decrease') c.ladderGoal = c.ladderGoal || 0
      }
    },

    ladderDir() {
      const c = window.appState.create
      const sc = c.sceneTemplate && window.cpSceneMap[c.sceneTemplate]
      if (sc && sc.id === 'quit') return 'decrease'
      return String(c.parsed && c.parsed.direction || 'increase')
    },

    ladderUnit() {
      const c = window.appState.create
      const sc = c.sceneTemplate && window.cpSceneMap[c.sceneTemplate]
      return String(c.parsed && c.parsed.unit || (sc && sc.unit) || '次')
    },

    ladderNodes() {
      const c = window.appState.create
      if (!c.ladderEn || c.ladderStart <= 0) return []
      const days = Math.max(7, c.editDays || 66)
      const interval = Math.max(1, c.ladderInterval || 1)
      const step = Math.max(0.5, c.ladderStep || 1)
      const isDesc = this.ladderDir() === 'decrease'
      const nodes = []
      for (let d = 1; d <= days; d += interval) {
        const elapsed = Math.floor((d - 1) / interval)
        let v = isDesc
          ? Math.max(c.ladderGoal, c.ladderStart - elapsed * step)
          : Math.min(c.ladderGoal, c.ladderStart + elapsed * step)
        v = Math.round(v * 100) / 100
        nodes.push({ day: d, value: v })
        if (!isDesc && v >= c.ladderGoal) break
        if (isDesc && v <= c.ladderGoal) break
      }
      return nodes
    },

    ladderInterval() {
      return Math.max(1, window.appState.create.ladderInterval || 1)
    },

    archiveMilestones(a) {
      const labels = { 50: '累计少抽 50 根', 100: '累计少抽 100 根', 200: '累计少抽 200 根', 500: '累计少抽 500 根', 1000: '累计少抽 1000 根' }
      return (a.milestones || []).map(k => ({ key: k, label: labels[String(k).replace('avoided_', '')] || String(k) }))
    },

    archivePct(a) {
      const b = Number(a.baseline) || 0
      const f = Number(a.final_cap) || 0
      return b > 0 && f < b ? Math.max(1, Math.round((b - f) / b * 100)) : 0
    },

    genStatus(ratio) {
      const total = window.appState.create.genTotal || 0
      if (ratio < 0.3) return '正在理解你的目标，设计专属计划…'
      if (ratio < 0.7) return '正在编排' + (total ? ' ' + total + ' 天' : '') + '的逐日节奏…'
      if (ratio < 0.9) return '正在安排稳扎稳打的巩固期…'
      return '正在收尾，准备出发'
    },

    milestoneNodes() {
      const c = window.appState.create
      const days = c.editDays || c.genTotal || (c.plan.length ? c.plan[c.plan.length - 1].day : 0)
      if (!days || days < 7) return days === 1 ? [{ day: 1, label: '出发' }] : []
      const all = []
      for (let d = 7; d < days; d += 7) all.push(d)
      let picked = all
      if (all.length > 6) {
        const gap = Math.ceil(all.length / 6)
        picked = all.filter((_, i) => i % gap === 0)
      }
      const nodes = picked.map(d => ({ day: d, label: '回顾·盘点' }))
      nodes.unshift({ day: 1, label: '出发' })
      if (days > 1) nodes.push({ day: days, label: '收官冲刺' })
      return nodes
    },
  })
})()
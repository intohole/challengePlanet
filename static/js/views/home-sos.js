window.cpViews = window.cpViews || {}
window.cpViews.home = window.cpViews.home || {}
;(function () {
  const V = window.cpViews.home
  const SOS_TRIGGERS = [
    { k: '', l: '不选' }, { k: 'stress', l: '😰 压力' }, { k: 'social', l: '👥 社交' },
    { k: 'drink', l: '🍺 酒后' }, { k: 'meal', l: '🍚 饭后' }, { k: 'bored', l: '😞 无聊' }, { k: 'habit', l: '🔄 习惯性' },
  ]

  V._sosEntry = function (t, ch) {
    if (!ch || ch.direction !== 'decrease' || ch.status !== 'active') return ''
    return '<button class="cp-sos-entry" data-testid="sos-entry" onclick="cpViews.home.openSos()"><i class="fas fa-life-ring"></i> 烟瘾来袭？点我急救</button>'
  }

  V.openSos = function () {
    const d = this.data
    d.sos = { show: true, phase: 'breath', left: 60, timer: null, trigger: '', intensity: 3, resisted: true, saving: false }
    this._sosTick()
    this.rerender()
  }

  V._sosTick = function () {
    const d = this.data
    const sos = d.sos
    if (!sos || !sos.show) return
    if (sos.left <= 0) {
      sos.phase = 'log'
      this.rerender()
      return
    }
    sos.left -= 1
    sos.timer = setTimeout(() => { this._sosTick(); if (d.sos && d.sos.phase === 'breath') this.rerender() }, 1000)
  }

  V.sosSkipBreath = function () {
    const d = this.data
    if (d.sos) { d.sos.phase = 'log'; if (d.sos.timer) clearTimeout(d.sos.timer) }
    this.rerender()
  }

  V.setSosTrigger = function (k) {
    if (this.data.sos) this.data.sos.trigger = k
    this.rerender()
  }

  V.setSosIntensity = function (n) {
    if (this.data.sos) this.data.sos.intensity = n
    this.rerender()
  }

  V.setSosResisted = function (v) {
    if (this.data.sos) this.data.sos.resisted = !!v
    this.rerender()
  }

  V.closeSos = function () {
    const d = this.data
    if (d.sos && d.sos.timer) clearTimeout(d.sos.timer)
    d.sos = null
    this.rerender()
  }

  V.submitSos = async function () {
    const s = window.appState
    const ch = s.current
    const d = this.data
    if (!ch || !d.sos || d.sos.saving) return
    d.sos.saving = true
    try {
      const r = await window.cpApi.post('/challenges/' + ch.id + '/craving', {
        trigger: d.sos.trigger, intensity: d.sos.intensity, resisted: d.sos.resisted,
      })
      this.closeSos()
      window.cpToast(r.message || '记下了')
    } catch (e) {
      window.cpToast(window.cpErrMsg(e, '记录失败，请重试'))
      if (d.sos) d.sos.saving = false
      this.rerender()
    }
  }

  V.sosPanel = function () {
    const d = this.data
    const sos = d.sos
    if (!sos || !sos.show) return ''
    let body
    if (sos.phase === 'breath') {
      body = '<div class="cp-sos-breath"><div class="cp-sos-circle" aria-hidden="true"></div><p class="cp-sos-breath-hint">跟着圆圈，慢慢呼吸</p><p class="cp-sos-count" data-testid="sos-count">' + sos.left + 's</p><button class="cp-sos-skip" onclick="cpViews.home.sosSkipBreath()">跳过呼吸，直接记录</button></div>'
    } else {
      const trig = SOS_TRIGGERS.map(tg => '<button class="cp-pick-btn cp-ctx-chip' + (sos.trigger === tg.k ? ' active' : '') + '" onclick="cpViews.home.setSosTrigger(\'' + tg.k + '\')">' + tg.l + '</button>').join('')
      const dots = [1, 2, 3, 4, 5].map(n => '<button class="cp-sos-dot' + (sos.intensity >= n ? ' on' : '') + '" aria-label="强度' + n + '" onclick="cpViews.home.setSosIntensity(' + n + ')">' + n + '</button>').join('')
      body = '<div class="cp-sos-log"><p class="cp-sos-q">刚才是什么触发了烟瘾？</p><div class="cp-pick-btns">' + trig + '</div><p class="cp-sos-q">冲动有多强？</p><div class="cp-sos-dots">' + dots + '</div><p class="cp-sos-q">这次撑住了吗？</p><div class="cp-pick-btns"><button class="cp-pick-btn' + (sos.resisted ? ' active' : '') + '" onclick="cpViews.home.setSosResisted(true)">✅ 撑住了</button><button class="cp-pick-btn' + (!sos.resisted ? ' active' : '') + '" onclick="cpViews.home.setSosResisted(false)">没撑住</button></div><button class="cp-sos-save" data-testid="sos-save" onclick="cpViews.home.submitSos()" ' + (sos.saving ? 'disabled' : '') + '>记下这一次</button></div>'
    }
    return '<div class="cp-modal-overlay" data-testid="sos-panel" onclick="if(event.target===this)cpViews.home.closeSos()"><div class="cp-sos-panel glass-card"><div class="cp-sos-head"><span class="cp-sos-title"><i class="fas fa-life-ring"></i> 烟瘾急救</span><button class="cp-sos-close" aria-label="关闭" onclick="cpViews.home.closeSos()"><i class="fas fa-xmark"></i></button></div>' + body + '</div></div>'
  }
})()

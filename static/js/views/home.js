window.cpViews = window.cpViews || {}
window.cpViews.home = (function () {
  const moodMap = { good: '😊 状态不错', normal: '😐 一般般', bad: '😔 有点难' }
  const moodEmoji = { good: '😊', normal: '😐', bad: '😔' }

  const statusBadgeOf = function (ch) {
    if (!ch) return null
    if (ch.status === 'graduated') return { label: '已毕业', short: '毕业', icon: 'fa-graduation-cap', cls: 'grad' }
    return ch.status === 'completed' ? { label: '已完成', short: '完成', icon: 'fa-circle-check', cls: 'done' } : null
  }
  const V = {
    el: null,
    loadedFor: null,
    data: { today: null, checkins: [], mercy: null, weekly: null, guidance: null, insightRunning: false, insightText: '', insightError: '', loading: false, error: '', checking: false, lastFeedback: '', chest: 0, declaration: '', shields: 0, adaptive: null, taskValue: 0, textValue: '', contextTag: '', moodTag: '', missionBusy: false, sos: null, dietSlot: '', fbStreaming: false, fbPending: null, fbTried: 0, activeTab: 'today', dietTarget: null, weightTrend: null, dietDesc: '', dietResult: null, dietChecking: false, dietImage: '', weightInput: '', wordCards: [], wordIdx: 0, wordSeen: 0, wordKnown: 0, wordBlur: 0, wordForgot: 0, wordRevealed: false, wordLoading: false, wordCardsDay: 0, wordNewTotal: 0, wordReviewTotal: 0, wordReviewToday: [], wordSessionKey: '', poem: null, poemLoading: false, poemShow: false, pmRunning: false, pmLeft: 1500, pmPhase: 'work', stRunning: false, stElapsed: 0, progLoaded: false, prevChecked: null },

    _freshData(loading) {
      return { today: null, checkins: [], mercy: null, weekly: null, guidance: null, insightRunning: false, insightText: '', insightError: '', loading: !!loading, error: '', checking: false, lastFeedback: '', chest: 0, declaration: '', shields: 0, adaptive: null, taskValue: 0, textValue: '', contextTag: '', moodTag: '', missionBusy: false, sos: null, dietSlot: '', fbStreaming: false, fbPending: null, fbTried: 0, activeTab: 'today', dietTarget: null, weightTrend: null, dietDesc: '', dietResult: null, dietChecking: false, dietImage: '', weightInput: '', wordCards: [], wordIdx: 0, wordSeen: 0, wordKnown: 0, wordBlur: 0, wordForgot: 0, wordRevealed: false, wordLoading: false, wordCardsDay: 0, wordNewTotal: 0, wordReviewTotal: 0, wordReviewToday: [], wordSessionKey: '', poem: null, poemLoading: false, poemShow: false, pmRunning: false, pmLeft: 1500, pmPhase: 'work', stRunning: false, stElapsed: 0, progLoaded: false, prevChecked: null }
    },

    render(el, quiet) {
      this.el = el
      this._mdJobs = []
      el.classList.toggle('cp-quiet', !!quiet)
      const s = window.appState
      const greet = (window.NexusUtils && NexusUtils.getGreeting) ? NexusUtils.getGreeting() : '你好'
      let html = '<div class="cp-greet"><div><h1>' + greet + '，' + window.cpEsc(s.nickname) + '</h1><p>' + window.cpTodayStr() + '</p></div>'
      if (s.booted && s.challenges.length && s.pendingCount > 0) {
        html += '<span class="cp-pending-badge"><i class="fas fa-bolt"></i>待打卡 ' + s.pendingCount + '</span>'
      }
      html += '</div>'
      html += '<div class="cp-view">'
      if (!s.booted) {
        html += this._skeleton()
      } else if (!s.challenges.length) {
        html += s.loadError ? '<div class="cp-error-box cp-error-box-full"><i class="fas fa-circle-exclamation"></i><span>' + window.cpEsc(s.loadError) + '</span><button class="cp-btn-ghost" onclick="cpViews.home.load()">重试</button></div>' : this._empty()
      } else if (s.current) {
        html += this._main(s)
      }
      html += '</div>'
      html += this.sosPanel()
      if (window.cpNuxTeardown) window.cpNuxTeardown()
      el.innerHTML = html
      const gx = el.querySelector('#galaxy-box')
      if (gx && s.current && window.NuxGalaxy) {
        const cat = window.cpCat(s.current.category)
        window.NuxGalaxy.render(gx, { total: s.current.total_days, completed: s.current.completed_days || 0, streak: s.current.streak || 0, color: cat.color, icon: s.current.icon || '' })
      }
      this._flushMarkdown()
      const nz = el.querySelector('#cp-nux-checkin')
      if (nz && window.cpNuxMount) window.cpNuxMount(nz)
      const actChip = el.querySelector('.cp-ch-chip.active')
      if (actChip && actChip.scrollIntoView) actChip.scrollIntoView({ inline: 'nearest', block: 'nearest' })
    },

    _pushMd(text) {
      this._mdSeq = (this._mdSeq || 0) + 1
      const id = 'cp-md-' + this._mdSeq
      this._mdJobs.push({ id: id, text: text })
      return id
    },

    _flushMarkdown() {
      const jobs = this._mdJobs || []
      this._mdJobs = []
      jobs.forEach(job => {
        const el = document.getElementById(job.id)
        if (!el) return
        if (!window.NexusMarkdown) { el.textContent = job.text || ''; return }
        window.NexusMarkdown.renderToAsync(el, job.text || '').catch(() => { el.textContent = job.text || '' })
      })
    },

    onShow() { this.load() },

    rerender() {
      const el = document.getElementById('view-root')
      if (!el || window.appState.view !== 'home') return
      this.el = el
      this.render(el, true)
    },

    async load() {
      const s = window.appState
      const ch = s.current
      if (!ch) { this.loadedFor = null; return }
      const seq = this._loadSeq = (this._loadSeq || 0) + 1
      if (this.loadedFor !== ch.id) {
        this.loadedFor = ch.id
        if (window.cpClearLearnTimers) window.cpClearLearnTimers()
        this.data = this._freshData(true)
        this.rerender()
      }
      const safe = p => p.catch(() => null)
      const isDiet = ch.task_type === 'diet'
      const inactive = ch.status !== 'active'
      const withTimeout = (p, ms) => Promise.race([p, new Promise(r => setTimeout(() => r(null), ms))])
      const [today, guidance, dietTarget, weightTrend] = await Promise.all([
        withTimeout(window.cpApi.get('/challenges/' + ch.id + '/today').catch(e => { this._todayErr = e; return null }), 10000),
        inactive ? Promise.resolve(null) : withTimeout(safe(window.cpApi.get('/challenges/' + ch.id + '/guidance')), 6000),
        isDiet ? withTimeout(safe(window.cpApi.get('/challenges/' + ch.id + '/diet/target')), 8000) : Promise.resolve(null),
        isDiet ? withTimeout(safe(window.cpApi.get('/challenges/' + ch.id + '/weight/trend')), 8000) : Promise.resolve(null),
      ])
      if (seq !== this._loadSeq || this.loadedFor !== ch.id || s.current !== ch) return
      const d = this.data
      d.today = today
      if (today && today.journey) this._celebrateJourney(ch.id, today.journey)
      if (window.appState.slipDeeplink === Number(ch.id)) {
        window.appState.slipDeeplink = null
        if (today && today.slip && today.slip.yesterday_over && !today.slip.today_checked && today.slip.can_shift) {
          this.openShiftFromDeepLink(ch.id)
        }
      }
      d.guidance = guidance || null
      d.dietTarget = isDiet ? (dietTarget || null) : null
      d.weightTrend = isDiet ? (weightTrend || null) : null
      if (today && d.prevChecked !== null && d.prevChecked !== today.checked_in) d.progLoaded = false
      if (today) d.prevChecked = today.checked_in
      if (!d.weightInput && d.weightTrend && d.weightTrend.latest) {
        try { d.weightInput = String(Number(d.weightTrend.latest.weight_kg) || '') } catch (e) {}
      }
      if (!d.declaration && today && today.checked_in) {
        try { d.declaration = localStorage.getItem('cp_decl_' + ch.id + '_' + today.date) || '' } catch (e) {}
      }
      const apiDecl = today && today.checkin_data && today.checkin_data.declaration
      if (apiDecl) {
        d.declaration = apiDecl
        try { localStorage.setItem('cp_decl_' + ch.id + '_' + today.date, apiDecl) } catch (e) {}
      }
      const notStarted = ch.start_date && ch.start_date > window.cpTodayStr()
      if (!today && this._todayErr && !notStarted && ch.status === 'active') d.error = window.cpErrMsg(this._todayErr, '今日任务加载失败')
      else d.error = ''
      this._todayErr = null
      if (!d.lastFeedback && !d.fbStreaming && today && today.checkin_data && today.checkin_data.ai_feedback) d.lastFeedback = today.checkin_data.ai_feedback
      d.loading = false
      this.rerender()
      if (!inactive) this._ensureFeedback(ch.id)
    },

    _skeleton() {
      return '<div class="glass-card nux-skeleton" role="status" aria-busy="true" aria-label="加载中"><div class="nux-skeleton-avatar" aria-hidden="true"></div><div class="nux-skeleton-content" aria-hidden="true"><div class="nux-skeleton-row"></div><div class="nux-skeleton-row" style="width:60%"></div><div class="nux-skeleton-row" style="width:80%"></div><div class="nux-skeleton-row" style="width:40%"></div></div></div>'
    },

    _empty() {
      let html = '<div class="glass-card nx-empty-state"><i aria-hidden="true">🌍</i><h3>开启你的第一个挑战</h3><p>选择一个模板，或描述目标让 AI 为你规划每一天</p><div class="nx-empty-actions cp-templates">'
      window.cpTemplates.forEach((t, i) => {
        html += '<button class="cp-template-card" onclick="cpViews.home.useTemplate(' + i + ')"><span class="cp-template-icon">' + t.icon + '</span><span class="cp-template-title">' + window.cpEsc(t.title) + '</span><span class="cp-template-desc">' + window.cpEsc(t.desc) + '</span><span class="cp-template-days">' + t.days + '天</span></button>'
      })
      html += '</div><div class="nx-empty-actions"><button class="cp-btn-primary" onclick="cpCreate.open()"><i class="fas fa-wand-magic-sparkles"></i> 自定义挑战</button></div></div>'
      return html
    },

    switchTab(tab) {
      const d = this.data
      if (d.activeTab === tab) return
      d.activeTab = tab
      this.rerender()
      if (tab === 'progress' || tab === 'insight') this._ensureProgData()
    },

    _ensureProgData() {
      const s = window.appState
      const ch = s.current
      const d = this.data
      if (!ch || d.progLoaded) return Promise.resolve()
      d.progLoaded = true
      const safe = p => p.catch(() => null)
      return Promise.all([
        safe(window.cpApi.checkins(ch.id)),
        safe(window.cpApi.get('/challenges/' + ch.id + '/adaptive/pending')),
        safe(window.cpApi.get('/challenges/' + ch.id + '/mercy')),
      ]).then(([checkins, adaptive, mercy]) => {
        d.checkins = checkins || []
        d.adaptive = (adaptive && adaptive.suggestion) || null
        d.mercy = mercy || null
        if (this.el) this.rerender()
      })
    },

    _chips(s, ch) {
      if (s.challenges.length <= 1) return ''
      let html = '<div class="cp-ch-scroll">'
      const ordered = s.challenges.slice().sort((a, b) => (b.rescue && b.rescue.missed_days ? 1 : 0) - (a.rescue && a.rescue.missed_days ? 1 : 0) || (b.rescue && b.rescue.missed_days ? b.rescue.missed_days : 0) - (a.rescue && a.rescue.missed_days ? a.rescue.missed_days : 0))
      ordered.forEach(c => {
        const cc = window.cpCat(c.category)
        const r = c.status === 'active' && c.rescue && c.rescue.missed_days
        const st = statusBadgeOf(c)
        html += '<div class="cp-ch-chip' + (c.id === ch.id ? ' active' : '') + '" onclick="cpSelectChallenge(\'' + c.id + '\')"><i class="fas ' + (c.status === 'resting' ? 'fa-box-archive' : cc.icon) + '" style="color:' + cc.color + '"></i><span>' + window.cpEsc(window.cpTitleClean(c.title)) + '</span>' + (c.status === 'resting' ? '<span class="cp-chip-badge">🌙 告一段落</span>' : '') + (st ? '<span class="cp-chip-badge st-' + st.cls + '"><i class="fas ' + st.icon + '" aria-hidden="true"></i>' + st.short + '</span>' : '') + (r ? '<span class="cp-chip-badge rescue">⚡断' + r + '天</span>' : '') + '<span class="cp-chip-badge">' + (c.completed_days || 0) + '/' + c.total_days + '</span></div>'
      })
      html += '</div>'
      return html
    },

    async revive(id) {
      const ch = window.appState.challenges.find(c => c.id === Number(id))
      const days = (ch && ch.completed_days) || 0
      const msg = days > 0
        ? '重新出发会开启一段新旅程——从今天重新计程，之前 ' + days + ' 天的坚持都保留。确定开始吗？'
        : '重新出发会开启一段新旅程——从今天重新计程。确定开始吗？'
      if (!(await window.nuxConfirm(msg))) return
      try {
        const res = await window.cpApi.post('/challenges/' + id + '/revive')
        const d = res.data || res
        if (d && d.revived) {
          window.cpToast((ch ? '「' + window.cpTitleClean(ch.title) + '」' : '') + '已重新出发，新的旅程从今天开始！')
          this.loadedFor = null
          await window.cpLoadChallenges()
          const fresh = window.appState.challenges.find(c => c.id === Number(id))
          if (fresh) window.appState.current = fresh
          this.load()
        } else {
          window.cpToast('这段挑战不在告一段落状态')
        }
      } catch (e) {
        window.cpToast(window.cpErrMsg(e, '重新出发失败，请稍后重试'))
      }
    },

    revivedTodayOf(ch) {
      return !!(ch && ch.status === 'active' && ch.start_date === window.cpTodayStr() && (ch.completed_days || 0) > 0)
    },

    goCheckin() {
      const el = document.querySelector('.cp-cta-main')
      if (!el) { this.load(); return }
      el.scrollIntoView({ behavior: 'smooth', block: 'center' })
      el.classList.add('cp-cta-flash')
      setTimeout(() => el.classList.remove('cp-cta-flash'), 1400)
    },

    _main(s) {
      const ch = s.current
      const d = this.data
      let html = '<div class="cp-home-primary">'
      if (ch.status === 'resting') {
        html += this._chips(s, ch)
        html += '<div class="glass-card cp-rest-card" data-testid="resting-card">'
        html += '<div class="cp-rest-icon">' + (ch.icon || '🌙') + '</div>'
        html += '<h3 class="cp-rest-title">' + window.cpEsc(window.cpTitleClean(ch.title)) + '</h3>'
        html += '<p class="cp-rest-lede">这段旅程已告一段落——' + (ch.completed_days || 0) + ' 天的坚持都在。想继续的话，随时从今天重新出发。</p>'
        html += '<button class="cp-btn-primary" data-testid="revive-btn" onclick="cpViews.home.revive(' + ch.id + ')"><i class="fas fa-arrows-rotate"></i> 重新出发</button>'
        html += '</div>'
        html += '<button class="cp-fab" title="新建挑战" aria-label="新建挑战" onclick="cpCreate.open()"><i class="fas fa-plus"></i></button>'
        html += '</div>'
        return html
      }
      html += this._chips(s, ch)

      const st = statusBadgeOf(ch)
      html += '<div class="glass-card cp-hero cp-ch-titlebar"><div class="cp-ch-title-main"><div class="cp-hero-title">' + (ch.icon ? ch.icon + ' ' : '') + window.cpEsc(window.cpTitleClean(ch.title)) + '</div>' + (st ? '<span class="cp-hero-status st-' + st.cls + '" data-testid="hero-status" title="' + st.label + '"><i class="fas ' + st.icon + '" aria-hidden="true"></i>' + st.short + '</span>' : '') + (ch.total_days ? '<span class="cp-ch-title-meta"><i class="fas fa-flag-checkered"></i> ' + (ch.completed_days || 0) + '/' + ch.total_days + ' 天</span>' : '') + '<div class="cp-hero-actions">' + (ch.status === 'active' ? '<button class="cp-hero-share-btn" title="放弃挑战" aria-label="放弃挑战" onclick="cpViews.home.abandonCurrent()"><i class="fas fa-flag"></i></button>' : '') + (ch.share_token ? '<button class="cp-hero-share-btn" title="复制分享链接" aria-label="复制分享链接" onclick="cpViews.home.openShareConfig()"><i class="fas fa-link"></i></button>' : '') + '<button class="cp-hero-share-btn cp-hero-companion-btn" title="AI 伴学" aria-label="AI 伴学" onclick="cpCompanion.open()"><i class="fas fa-robot"></i></button></div></div></div>'

      if (d.loading && !d.today) return html + this._skeleton() + '</div>'
      if (d.error) html += '<div class="cp-error-box"><i class="fas fa-circle-exclamation"></i><span>' + window.cpEsc(d.error) + '</span><button class="cp-btn-ghost" onclick="cpViews.home.load()">重试</button></div>'
      html += this._rescueCards(s)
      html += this._todayTop(s)
      html += '</div>'
      html += '<div class="cp-home-secondary">'
      html += '<div class="cp-tabs"><button class="cp-tab' + (d.activeTab === 'today' ? ' active' : '') + '" onclick="cpViews.home.switchTab(\'today\')"><i class="fas fa-fire"></i><span>今日</span></button><button class="cp-tab' + (d.activeTab === 'progress' ? ' active' : '') + '" onclick="cpViews.home.switchTab(\'progress\')"><i class="fas fa-chart-line"></i><span>进度</span></button><button class="cp-tab' + (d.activeTab === 'insight' ? ' active' : '') + '" onclick="cpViews.home.switchTab(\'insight\')"><i class="fas fa-lightbulb"></i><span>洞察</span></button></div>'
      if (d.activeTab === 'progress') html += this._tabProgress(s)
      else if (d.activeTab === 'insight') html += this._tabInsight(s)
      else html += this._tabToday(s)
      html += '</div>'
      html += '<button class="cp-fab" title="新建挑战" aria-label="新建挑战" onclick="cpCreate.open()"><i class="fas fa-plus"></i></button>'
      return html
    },

    _todayTop(s) {
      const d = this.data
      let html = ''
      const cur = s.current
      const revivedToday = this.revivedTodayOf(cur)
      if (revivedToday) {
        html += this._reviveStrip(cur)
      } else if (cur && cur.status === 'active' && cur.rescue && cur.rescue.missed_days) {
        html += this._rescueCardHtml(cur)
      } else if (d.guidance && d.guidance.is_at_risk) {
        html += '<div class="cp-risk-banner"><i class="fas fa-triangle-exclamation"></i><span>中断了！今天重新打卡，节奏就能恢复</span><button class="cp-risk-btn" onclick="cpViews.home.goCheckin()">立即打卡</button></div>'
      }
      html += this._gradWelcome(s)
      html += this._taskArea(s)
      return html
    },

    _reviveStrip(ch) {
      const days = (ch.completed_days || 0)
      return '<div class="cp-revive-strip" data-testid="revive-strip"><i class="fas fa-seedling" aria-hidden="true"></i><span><b>新旅程第 1 天。</b>之前 ' + days + ' 天的坚持都算数，今天的上限按新旅程重新计。</span></div>'
    },

    _tabToday(s) {
      const ch = s.current
      const d = this.data
      const t = d.today
      let html = this._todayTimeline(s)
      if (!t || !ch || t.not_started || ch.status !== 'active') return html
      const tt = t.task_type || ch.task_type || 'binary'
      html += this._afterCheckin(tt, t, ch)
      if (ch.direction === 'decrease' && t.journey) html += this._journeyCard(t.journey, ch)
      return html
    },

    async abandonCurrent() {
      const ch = window.appState.current
      if (!ch) return
      window.cpEndJourney(ch.id)
    },

    useTemplate(i) {
      const t = window.cpTemplates[i]
      window.cpCreate.open({ rawInput: t.title + '，' + t.desc, days: t.days, category: t.category, scene: t.scene })
    },

    moodLabel(m) { return moodMap[m] || m },
  }

  V._cacheDeclaration = function (chId, dateStr, text) {
    try { localStorage.setItem('cp_decl_' + chId + '_' + dateStr, text) } catch (e) {}
  }

  V._streamFeedback = async function (chId, checkinId, force) {
    const d = this.data
    if (!chId || !checkinId) return
    if (d.fbStreaming) { d.fbPending = checkinId; return }
    d.fbStreaming = true
    d.fbPending = null
    this._fbSeq = (this._fbSeq || 0) + 1
    const seq = this._fbSeq
    const finish = () => {
      if (seq !== this._fbSeq) return
      d.fbStreaming = false
      this.rerender()
      if (d.fbPending) { const nxt = d.fbPending; d.fbPending = null; this._streamFeedback(chId, nxt) }
    }
    try {
      await window.api.streamPost('/challenges/' + chId + '/feedback/stream', { checkin_id: checkinId, force: !!force }, {
        onEvent: (ev, data) => {
          if (!data || seq !== this._fbSeq) return
          if (data.type === 'token') {
            d.lastFeedback = (d.lastFeedback || '') + (data.token || '')
            const box = document.getElementById('cp-fb-text')
            if (box) box.textContent = d.lastFeedback
            else this.rerender()
          } else if (data.type === 'done') {
            d.lastFeedback = String(data.content || d.lastFeedback || '').trim()
            if (data.declaration) {
              d.declaration = data.declaration
              const t = d.today
              if (t && t.date) this._cacheDeclaration(chId, t.date, data.declaration)
            }
            finish()
          }
        },
        onError: () => finish(),
        timeout: 90000,
      })
    } catch (e) { finish() }
  }

  V._ensureFeedback = function (chId) {
    const d = this.data
    const t = d.today
    const ck = t && t.today_checkins
    const last = ck && ck.length ? ck[ck.length - 1] : null
    if (!chId || !last || last.ai_feedback) return
    if (d.fbStreaming || d.fbTried === last.id) return
    d.fbTried = last.id
    this._streamFeedback(chId, last.id)
  }
  return V
})()
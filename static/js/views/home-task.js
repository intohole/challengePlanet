;(function () {
  const V = window.cpViews.home

  V._gradWelcome = function (s) {
    const ch = s.current
    const t = this.data.today
    if (!s.gradShowcase || !ch || ch.status !== 'active' || !t) return ''
    const j = t.journey
    if (!j || !j.graduation || j.graduation.state !== 'graduated') return ''
    const a = t.absence
    if (a && !a.today_checked && a.can_shift) return ''
    const key = 'cp_grad_welcome_dismiss_' + ch.id + '_' + window.cpTodayStr()
    try { if (sessionStorage.getItem(key)) return '' } catch (e) {}
    const unit = window.cpEsc(j.unit || '')
    const avoidedLine = Number(j.cigarettes_avoided) > 0
      ? (a ? '记录的日子里累计少抽了 <b>' + window.cpFmtInt(j.cigarettes_avoided) + '</b> ' + unit + '。' : '累计少抽了 <b>' + window.cpFmtInt(j.cigarettes_avoided) + '</b> ' + unit + '。')
      : ''
    return '<div class="cp-grad-welcome" data-testid="grad-welcome">'
      + '<div class="cp-grad-welcome-icon"><i class="fas fa-graduation-cap" aria-hidden="true"></i></div>'
      + '<div class="cp-grad-welcome-body">'
      + '<p class="cp-grad-welcome-kicker">减量阶梯毕业</p>'
      + '<p class="cp-grad-welcome-head">从每天约 ' + window.cpFmtInt(j.baseline) + ' ' + unit + '，走到 ' + window.cpFmtInt(j.graduation.final_cap) + ' ' + unit + '</p>'
      + (avoidedLine ? '<p class="cp-grad-welcome-sub">' + avoidedLine + '</p>' : '')
      + '<p class="cp-grad-welcome-note">证书已为你保留，不会过期。</p>'
      + '<div class="cp-grad-welcome-actions">'
      + '<button class="cp-grad-welcome-btn" data-testid="grad-welcome-btn" onclick="cpOpenShare(\'grad\')"><i class="fas fa-award" aria-hidden="true"></i> 领取毕业证书</button>'
      + '<button class="cp-grad-welcome-dismiss" onclick="cpViews.home.dismissGradWelcome(' + ch.id + ')">先逛逛</button>'
      + '</div></div></div>'
  }

  V.dismissGradWelcome = function (chId) {
    try { sessionStorage.setItem('cp_grad_welcome_dismiss_' + chId + '_' + window.cpTodayStr(), '1') } catch (e) {}
    this.rerender()
  }

  V._taskArea = function (s) {
    const ch = s.current
    const d = this.data
    const t = d.today
    let html = ''
    if (ch.status !== 'active') {
      if (ch.status === 'graduated') {
        const cap = Number(ch.ladder_goal) || 0
        const unit = window.cpEsc(ch.unit || '')
        const start = Number(ch.ladder_start) || 0
        const days = ch.completed_days || 0
        const ladderLine = start > 0
          ? '<div class="cp-grad-ladder"><span class="cp-grad-ladder-from">' + window.cpFmtNum(start) + ' ' + unit + '/天</span><span class="cp-grad-ladder-track"><i></i><i></i><i></i></span><span class="cp-grad-ladder-to">' + window.cpFmtNum(cap) + ' ' + unit + '/天</span></div>'
          : ''
        const lastTxt = cap > 0
          ? '<p class="cp-task-desc">' + days + ' 天走到今天。最后一程，把剩下的 ' + window.cpFmtNum(cap) + ' ' + unit + ' 也放下——从 ' + window.cpFmtNum(cap) + ' 到 0。</p><button class="cp-btn-primary cp-block" onclick="cpNextLeg()"><i class="fas fa-seedling" aria-hidden="true"></i> 开始最后一程：到 0</button>'
          : '<p class="cp-task-desc">' + days + ' 天，一点没剩。这份战绩已永久保留，在「我的」页随时回看。</p><button class="cp-btn-ghost cp-block" onclick="switchView(\'me\')"><i class="fas fa-box-archive" aria-hidden="true"></i> 去我的页回看</button>'
        return '<div class="glass-card cp-task-card cp-grad-done"><div class="cp-grad-emblem"><i class="fas fa-graduation-cap" aria-hidden="true"></i></div><p class="cp-task-title">减量阶梯毕业</p>' + ladderLine + lastTxt + '</div>'
      }
      return '<div class="glass-card cp-task-card"><p class="cp-task-title">' + (ch.status === 'completed' ? '🎉 挑战完成，太棒了！' : '挑战已结束，打卡战绩已保留') + '</p><p class="cp-task-desc">想开始下一段旅程，随时新建；这段战绩在「我的」页随时回看。</p></div>'
    }
    if (!t) {
      if (ch.start_date && ch.start_date > window.cpTodayStr()) return '<div class="glass-card cp-task-card"><p class="cp-task-title">挑战尚未开始</p><p class="cp-task-desc">将于 ' + ch.start_date + ' 正式开始，先去准备一下吧。</p></div>'
      return ''
    }
    if (t.not_started) {
      return '<div class="glass-card cp-task-card"><p class="cp-task-title">挑战尚未开始</p><p class="cp-task-desc">将于 ' + (ch.start_date || '') + ' 正式开始，先去准备一下吧。</p></div>'
    }
    const tt = t.task_type || ch.task_type || 'binary'
    const ttLabel = window.cpTaskTypeLabel(tt) || '打卡'
    const returnState = t.return_state || null
    if (returnState) html += this._returnHero(returnState, t, ch)
    else html += this._slipCard(t, ch)
    if (!returnState) html += this._absenceCard(t, ch)
    if (window.cpRecallTrack) {
      if (returnState) window.cpRecallTrack.seen(ch.id, 'return')
      if (t.slip && t.slip.yesterday_over && !t.slip.today_checked) window.cpRecallTrack.seen(ch.id, 'slip')
      if (t.absence && !t.absence.today_checked) window.cpRecallTrack.seen(ch.id, 'absence')
    }
    const isDiet = tt === 'diet' || ch.task_type === 'diet'
    const isMultiMode = !!t.repeatable || ch.decompose_mode === 'time_slot' || ch.task_type === 'counter' || ch.task_type === 'timer' || tt === 'counter' || tt === 'timer'
    const baseline = t.dynamic_baseline || 0
    const isAdaptive = t.goal_rule === 'adaptive'
    const isDecrease = ch.direction === 'decrease'
    const goalTarget = window.cpNumOr(t.today_target, window.cpNumOr(t.task_target, window.cpNumOr(ch.target_value, 1)))
    html += '<div class="glass-card cp-task-card"><div class="cp-task-head"><span class="cp-task-day"><i class="fas fa-flag"></i>已打卡 ' + (ch.completed_days || 0) + '/' + (ch.total_days || 0) + ' 天</span><div class="cp-task-head-right"><span class="cp-task-type-badge">' + ttLabel + '</span><span class="cp-task-pct">' + (t.progress_pct || 0) + '% 完成</span></div></div><p class="cp-task-title">' + window.cpEsc(t.task_title || '完成今日打卡') + '</p>'
    if (t.task_description) html += '<p class="cp-task-desc">' + window.cpEsc(t.task_description) + '</p>'
    if (isDiet) {
      html += this._dietTargetPanel(t, ch)
    } else if (t.goal_rule === 'ladder' && t.today_total !== undefined) {
      html += this._ladderBlock(t, ch)
    } else if (isAdaptive && baseline > 0) {
      const unit = window.cpEsc(t.task_unit || '')
      const mainText = isDecrease ? '比昨天少 <b>' + baseline.toFixed(1) + '</b> ' + unit : '比昨天多 <b>' + baseline.toFixed(1) + '</b> ' + unit
      html += '<div class="cp-task-target"><i class="fas fa-bullseye"></i> ' + mainText + '</div>'
    } else if (t.task_target && t.task_target > 0) {
      const capNum = window.cpNumOr(t.today_cap, window.cpNumOr(t.today_target, window.cpNumOr(t.task_target, 0)))
      const capLabel = isDecrease ? '今日上限' : '今日目标'
      html += '<div class="cp-task-target"><i class="fas fa-bullseye"></i> ' + capLabel + ' <b>' + window.cpFmtNum(capNum) + '</b> ' + window.cpEsc(t.task_unit || '') + '</div>'
    }
    if ((isMultiMode || isDecrease) && t.today_total !== undefined) {
      if (t.goal_rule !== 'ladder') {
        const target = isAdaptive && baseline > 0 ? baseline : goalTarget
        const total = Number(t.today_total) || 0
        const ratio = target > 0 ? total / target : 0
        let pct, barColor
        if (isDecrease) {
          pct = target > 0 ? Math.min(100, Math.round(ratio * 100)) : 0
          barColor = total <= target ? 'var(--emerald)' : 'var(--amber)'
        } else {
          pct = Math.round(Math.min(100, ratio * 100))
          barColor = ratio >= 1 ? 'var(--emerald)' : (ratio >= 0.8 ? 'var(--amber)' : 'var(--primary)')
        }
        html += '<div class="cp-task-progress"><div class="cp-task-progress-bar"><div class="cp-task-progress-fill" style="width:' + pct + '%;background:' + barColor + '"></div></div>'
        html += '<div class="cp-task-progress-info"><span style="color:' + barColor + '">' + window.cpFmtNum(total) + '</span><span class="cp-task-progress-sep">/</span><span>' + window.cpFmtNum(target) + ' ' + window.cpEsc(t.unit || ch.unit || '') + '</span></div></div>'
      }
    const hint = this._remainHint(t, ch, isDecrease)
    if (hint) html += hint
  }
  if (t.period_target && t.period_target > 0) html += this._periodCard(t)
    if ((t.calories_week || 0) > 0 || (t.calories_today || 0) > 0) html += this._calorieCard(t)
    html += '</div>'
    html += this._missionCard(t, ch)
    html += this._sosEntry(t, ch)
    if (isDiet) {
      html += this._dietArea(t, ch, (d.today && d.today.checkins_date))
    } else {
      html += this._checkinArea(tt, t, ch)
    }
    return html
  }

  V._journeyCard = function (j, ch) {
    if (!j) return ''
    const unit = window.cpEsc(j.unit || '')
    let html = '<div class="glass-card cp-journey" data-testid="journey-card">'
    html += '<div class="cp-journey-head"><span class="cp-journey-title"><i class="fas fa-route"></i> ' + (j.mode === 'reduction' ? '减量旅程' : '戒断旅程') + '</span>'
    if (Number(j.ladder_total_stages) > 1) html += '<span class="cp-journey-stage">阶梯 ' + j.ladder_stage + '/' + j.ladder_total_stages + ' 档</span>'
    html += '</div>'
    if (j.mode === 'reduction') {
      html += '<div class="cp-journey-hero"><b>' + window.cpFmtInt(j.cigarettes_avoided) + '</b><span>' + unit + '已少抽</span><em>-' + j.reduction_pct + '%</em></div>'
      html += '<div class="cp-journey-sub">相比起点每天约 ' + window.cpFmtInt(j.baseline) + ' ' + unit + '，已省下约 <b>¥' + window.cpFmtInt(j.money_saved) + '</b></div>'
      if (j.money_note) html += '<div class="cp-journey-note">' + window.cpEsc(j.money_note) + '</div>'
      if (Number(j.ladder_total_stages) > 1) {
        const pct = Math.min(100, Math.round(Number(j.ladder_stage) / Number(j.ladder_total_stages) * 100))
        const grad = j.graduation
        let goalText
        if (grad && grad.state === 'graduated') {
          goalText = grad.keep_days_total > 1
            ? '🎓 已毕业 · 保持期第 ' + grad.keep_day + '/' + grad.keep_days_total + ' 天'
            : '🎓 已毕业 · 阶梯完整走完'
        } else if (grad && grad.state === 'approaching' && grad.days_to_graduation > 0) {
          goalText = '🎓 距毕业还有 ' + grad.days_to_graduation + ' 天（' + grad.graduation_date + '）'
        } else if (Number(j.days_to_goal) > 0) {
          goalText = '距终点还有 ' + j.days_to_goal + ' 天（' + window.cpEsc(j.goal_date || '') + ' 到达）'
        } else {
          goalText = '已到达阶梯终点 🎉'
        }
        html += '<div class="cp-journey-ladder' + (grad && grad.state === 'graduated' ? ' graduated' : '') + '"><div class="cp-journey-ladder-bar"><i style="width:' + pct + '%"></i></div><span>' + goalText + '</span></div>'
        const adjs = j.adjustments || []
        if (adjs.length) {
          const last = adjs[adjs.length - 1]
          html += '<div class="cp-journey-adjust"><i class="fas fa-stairs" aria-hidden="true"></i> ' + adjs.length + ' 次换挡 · 最近 ' + window.cpEsc(String(last.date || '')) + ' +' + Number(last.shift) + ' 天'
            + ' <button class="cp-journey-adjust-btn" onclick="cpViews.home.openShift(' + ch.id + ')">再调</button></div>'
        }
      }
    } else {
      html += '<div class="cp-journey-hero"><b>' + (j.quit_days || 0) + '</b><span>天戒断旅程</span></div>'
    }
    const gradBlock = j.graduation
    if (gradBlock && gradBlock.state === 'graduated') {
      html += '<div class="cp-grad-banner"><div class="cp-grad-banner-text"><b>🎓 减量阶梯毕业</b><span>每一根没抽的烟都算数，这份成果值得带走</span></div><button class="cp-grad-cert-btn" onclick="cpOpenShare(\'grad\')"><i class="fas fa-award"></i> 毕业证书</button></div>'
    }
    const reached = (j.milestones || []).filter(m => m.reached)
    if (reached.length) html += '<div class="cp-journey-ms">' + reached.map(m => '<span class="cp-journey-ms-chip">🏅 ' + window.cpEsc(m.label) + '</span>').join('') + '</div>'
    const h = j.health || {}
    const ms = h.milestones || []
    if (ms.length) {
      const nextMs = ms.find(m => !m.reached)
      html += '<details class="cp-journey-health"><summary><i class="fas fa-heart-pulse"></i> 身体恢复线' + (nextMs ? ' · 下一站：' + window.cpEsc(nextMs.title) : ' · 全部达成') + '</summary>'
      if (h.anchor_label) html += '<div class="cp-journey-health-note">' + window.cpEsc(h.anchor_label) + '</div>'
      ms.forEach(m => {
        html += '<div class="cp-journey-health-item' + (m.reached ? ' reached' : '') + '"><i class="fas ' + (m.reached ? 'fa-circle-check' : 'fa-circle') + '"></i><div><b>' + window.cpEsc(m.title) + '</b><span>' + window.cpEsc(m.detail) + '</span><em>' + (m.reached ? '已达成' : window.cpEsc(m.reach_date)) + '</em></div></div>'
      })
      html += '<div class="cp-journey-src">' + window.cpEsc(h.source_note || '') + '</div></details>'
    }
    return html + '</div>'
  }

  V._slopeBar = function (t, ch) {
    const d = this.data
    let rb = d.returnBlock
    if (rb === undefined) {
      try { rb = JSON.parse(sessionStorage.getItem('cp_rb_' + ch.id + '_' + window.cpTodayStr()) || 'null') } catch (e) { rb = null }
      d.returnBlock = rb
    }
    if (!rb || !rb.suggest_adjust) return ''
    const unit = window.cpEsc(ch.unit || t.unit || '')
    const last = window.cpFmtInt(rb.last_value)
    const cap = window.cpFmtInt(t.today_cap || t.today_target || 0)
    return '<div class="cp-slope-bar" data-testid="slope-bar"><i class="fas fa-stairs" aria-hidden="true"></i><span>上次记录 <b>' + last + ' ' + unit + '</b>，高于今天上限 <b>' + cap + ' ' + unit + '</b>——坡太陡可以后移。</span><button class="cp-slope-btn" onclick="cpViews.home.openShift(' + ch.id + ',\'absence\')">阶梯后移</button></div>'
  }

  V._celebrateJourney = function (chId, j) {
    if (!chId || !j) return
    const keys = (j.milestones || []).filter(m => m.reached).map(m => m.key)
    if (!keys.length) return
    const storeKey = 'cp_journey_ms_' + chId
    const today = window.cpTodayStr()
    let prev = null
    try { prev = JSON.parse(sessionStorage.getItem(storeKey) || 'null') } catch (e) { prev = null }
    if (prev && prev.date === today && Array.isArray(prev.keys)) {
      const fresh = keys.filter(k => prev.keys.indexOf(k) < 0)
      if (fresh.length) {
        const labels = (j.milestones || []).filter(m => fresh.indexOf(m.key) >= 0).map(m => m.label)
        window.cpCelebrate('🏅 ' + labels.join(' · '))
      }
    }
    try { sessionStorage.setItem(storeKey, JSON.stringify({ date: today, keys: keys })) } catch (e) {}
  }

  V._afterCheckin = function (tt, t, ch) {
    const d = this.data
    if (!t.checked_in) return ''
    let html = this._slopeBar(t, ch)
    if (tt === 'text' && t.checkin_data && t.checkin_data.reflection) {
      html += '<div class="glass-card cp-text-display"><div class="cp-text-display-head"><i class="fas fa-quote-left"></i> 今日记录</div><p class="cp-text-display-body">' + window.cpEsc(t.checkin_data.reflection) + '</p></div>'
    }
    if (d.declaration) html += '<div class="cp-declare">🔥 ' + window.cpEsc(d.declaration) + '</div>'
    const plan = ch.ai_plan || []
    const next = plan[t.day_number]
    if (next && next.title) {
      html += '<div class="cp-tomorrow-enhanced"><div class="cp-tomorrow-icon">🌅</div><div class="cp-tomorrow-body"><div class="cp-tomorrow-label">明日预告</div><div class="cp-tomorrow-title">' + window.cpEsc(next.title) + '</div>' + (next.description ? '<div class="cp-tomorrow-desc">' + window.cpEsc(next.description) + '</div>' : '') + '</div></div>'
    }
    if (d.lastFeedback) {
      if (d.fbStreaming) {
        html += '<div class="cp-ai-card"><div class="cp-ai-head"><i class="fas fa-robot"></i> AI 教练反馈<span class="cp-ai-badge">生成中…</span></div><div class="cp-md nx-md"><span class="cp-typing-dots"><i></i><i></i><i></i></span><span id="cp-fb-text">' + window.cpEsc(d.lastFeedback) + '</span></div>'
      } else {
        html += '<div class="cp-ai-card"><div class="cp-ai-head"><i class="fas fa-robot"></i> AI 教练反馈<span class="cp-ai-badge">今日陪伴</span></div><div class="cp-md nx-md" id="' + this._pushMd(d.lastFeedback) + '"></div>'
      }
      if (d.chest) html += '<span class="cp-chest-tag">🎁 惊喜宝箱 +' + d.chest + ' 分</span>'
      html += '</div>'
    } else if (d.fbStreaming) {
      html += '<div class="cp-ai-card"><div class="cp-ai-head"><i class="fas fa-robot"></i> AI 教练反馈<span class="cp-ai-badge">生成中…</span></div><div class="cp-md nx-md"><span class="cp-typing-dots"><i></i><i></i><i></i></span><span id="cp-fb-text"></span></div></div>'
    } else if (d.chest) {
      html += '<div class="cp-ai-card"><span class="cp-chest-tag">🎁 惊喜宝箱 +' + d.chest + ' 分</span></div>'
    }
    html += '<div class="cp-sub-actions"><button class="cp-btn-ghost" onclick="cpViews.home.openReflection()"><i class="fas fa-pen"></i> ' + ((t.checkin_data && t.checkin_data.reflection) ? '查看/改心得' : '写心得') + '</button><button class="cp-btn-ghost" onclick="cpOpenShare()"><i class="fas fa-share-nodes"></i> 分享海报</button></div>'
    return html
  }

  V._remainHint = function (t, ch, isDecrease) {
    if (t.settled) return ''
    const unit = window.cpEsc(t.unit || ch.unit || '')
    const target = window.cpNumOr(t.today_target, window.cpNumOr(t.task_target, window.cpNumOr(ch.target_value, 1)))
    const total = (t.today_total || 0)
    const fc = (t.forecast) || {}
    if (isDecrease) {
      if (fc.enabled) {
        const cap = Number(t.today_target) || 0
        const over = cap > 0 && total > cap
        const willOver = cap > 0 && Number(fc.projected) > cap
        const state = over ? 'over' : (willOver ? 'warn' : 'ok')
        const overAmt = over ? (total - cap) : Math.max(0, Number(fc.projected) - cap)
        const statusLabel = over ? '已超计划' : (willOver ? '预计会超' : '在计划内')
        const alert = over
          ? '<div class="cp-dash-alert over"><i class="fas fa-circle-exclamation"></i>已超 ' + window.cpFmtInt(overAmt) + ' ' + unit + '，少抽的都还在——现在收住，明天是新的一天</div>'
          : (willOver ? '<div class="cp-dash-alert warn"><i class="fas fa-triangle-exclamation"></i>按现在的节奏会超 ' + window.cpFmtInt(overAmt) + ' ' + unit + '，现在收住还来得及</div>' : '')
        let cells = '<span class="cp-dash-cell"><b>' + window.cpFmtInt(total) + '</b> 已记</span>'
        if (!fc.quiet && Number(fc.projected) > 0) cells += '<span class="cp-dash-cell">预计 <b>' + window.cpFmtInt(fc.projected) + '</b> ' + unit + '</span>'
        if (!over && fc.touch_at) cells += '<span class="cp-dash-cell">触顶 <b>' + fc.touch_at + '</b></span>'
        if (!over && fc.remaining_units > 0) cells += '<span class="cp-dash-cell">还可 <b>' + window.cpFmtInt(fc.remaining_units) + '</b> ' + unit + '</span>'
        const ladder = fc.ladder_outlook && fc.ladder_outlook.message ? '<div class="cp-dash-panel ladder"><i class="fas fa-stairs"></i><span>' + window.cpEsc(fc.ladder_outlook.message) + '</span></div>' : ''
        const pattern = fc.context_pattern ? '<div class="cp-dash-panel pattern"><i class="fas fa-chart-simple"></i><span>' + window.cpEsc(fc.context_pattern) + '</span></div>' : ''
        const windowLine = (!over && fc.risk_window_msg) ? '<div class="cp-dash-window"><i class="fas fa-route"></i>' + window.cpEsc(fc.risk_window_msg) + '</div>' : ''
        const basis = fc.basis ? '<div class="cp-dash-meta">' + window.cpEsc(fc.basis) + (fc.confidence_label ? ' · ' + fc.confidence_label + '把握' : '') + '</div>' : ''
        const status = '<div class="cp-dash-status ' + state + '">' + statusLabel + '</div>'
        return '<div class="cp-dash">' + status + '<div class="cp-dash-metrics">' + cells + '</div>' + alert + windowLine + basis + ladder + pattern + '</div>'
      }
      return '<div class="cp-remain-hint"><i class="fas fa-bullseye"></i>守住 ' + window.cpFmtNum(target) + ' ' + unit + ' 以内即为今日达标</div>'
    }
    if ((t.remaining || 0) <= 0) return ''
    const winInc = fc.risk_window_msg ? '<div class="cp-dash-window"><i class="fas fa-route"></i>' + window.cpEsc(fc.risk_window_msg) + '</div>' : ''
    const patInc = fc.context_pattern ? '<div class="cp-dash-panel pattern"><i class="fas fa-chart-simple"></i><span>' + window.cpEsc(fc.context_pattern) + '</span></div>' : ''
    if (fc.enabled && (fc.reach_at || winInc || patInc)) {
      const basis = fc.basis ? '<div class="cp-dash-meta">' + window.cpEsc(fc.basis) + (fc.confidence_label ? ' · ' + fc.confidence_label + '把握' : '') + '</div>' : ''
      const reachCell = fc.reach_at
        ? '<span class="cp-dash-cell">预计 <b>' + fc.reach_at + '</b> 达标</span>'
        : '<span class="cp-dash-cell">还差 <b>' + window.cpFmtInt(t.remaining) + '</b> ' + unit + '</span>'
      return '<div class="cp-dash"><div class="cp-dash-metrics"><span class="cp-dash-cell">已记 <b>' + window.cpFmtInt(total) + '</b> / ' + window.cpFmtInt(target) + '</span>' + reachCell + '</div>' + winInc + basis + patInc + '</div>'
    }
    return '<div class="cp-remain-hint"><i class="fas fa-bullseye"></i>还差 <b>' + window.cpFmtNum(t.remaining) + '</b> ' + unit + ' 达标</div>'
  }

  V._periodCard = function (t) {
    const total = (t.period_total !== undefined ? t.period_total : t.week_total) || 0
    const target = t.period_target || 0
    const pct = Math.min(100, Math.round(total / target * 100))
    const unit = window.cpEsc(t.period_unit || '')
    const days = t.period_days || 7
    const label = days === 7 ? '本周' : '每' + days + '天'
    const done = !!t.week_settled
    const color = done ? 'var(--emerald)' : 'var(--primary)'
    let h = '<div class="cp-task-target"><i class="fas fa-calendar-week"></i> ' + label + '目标 <b>' + target + '</b> ' + unit + (done ? ' <span style="color:var(--emerald)">✓ 已达成</span>' : '') + '</div>'
    h += '<div class="cp-task-progress"><div class="cp-task-progress-bar"><div class="cp-task-progress-fill" style="width:' + pct + '%;background:' + color + '"></div></div>'
    h += '<div class="cp-task-progress-info"><span style="color:' + color + '">' + total + '</span><span class="cp-task-progress-sep">/</span><span>' + target + ' ' + unit + '</span></div></div>'
    if (!done) h += '<div class="cp-remain-hint"><i class="fas fa-bullseye"></i>还差 <b>' + Math.max(0, target - total) + '</b> ' + unit + ' 达成' + label + '目标</div>'
    return h
  }

  V._calorieCard = function (t) {
    return '<div class="cp-task-target"><i class="fas fa-fire" style="color:var(--amber)"></i> 卡路里 <b>' + (t.calories_today || 0) + '</b> 今日 · <b>' + (t.calories_week || 0) + '</b> 本周 千卡</div>'
  }

  V._paceRail = function (total, projected, cap, unit, state) {
    const hasProj = projected > 0
    const scale = Math.max(cap, total, hasProj ? projected : 0, 1) * 1.12
    const fillPct = Math.min(100, total / scale * 100)
    const capPct = Math.min(100, cap / scale * 100)
    const projPct = hasProj ? Math.min(100, projected / scale * 100) : 0
    const color = state === 'over' ? 'var(--red)' : (state === 'warn' ? 'var(--amber)' : 'var(--emerald)')
    const label = '已记 ' + window.cpFmtInt(total) + (hasProj ? '，预计 ' + window.cpFmtInt(projected) : '') + '，目标 ' + window.cpFmtInt(cap) + ' ' + unit
    let h = '<div class="cp-rail" role="img" aria-label="' + window.cpEsc(label) + '"><div class="cp-rail-track">'
    h += '<div class="cp-rail-fill" style="width:' + fillPct + '%;background:' + color + '"></div>'
    h += '<div class="cp-rail-cap" style="left:' + capPct + '%"></div>'
    if (hasProj) h += '<div class="cp-rail-proj" style="left:' + projPct + '%;background:' + color + '"></div>'
    return h + '</div></div>'
  }

  V._ladderBlock = function (t, ch) {
    const cap = Number(t.today_cap) || Number(t.today_target) || 0
    const total = Number(t.today_total) || 0
    const unit = window.cpEsc(t.unit || ch.unit || '')
    const isDesc = ch.direction === 'decrease' || String(t.direction) === 'decrease'
    const fc = t.forecast || {}
    const state = total > cap ? 'over' : (fc.enabled && fc.risk_level === 1 ? 'warn' : 'ok')
    const label = isDesc ? '今日上限' : '今日目标'
    let html = '<div class="cp-ladder-daily"><div class="cp-ladder-daily-head"><span>' + label + ' <b>' + window.cpFmtNum(cap) + '</b> ' + unit + '</span>'
    if (t.ladder_goal && t.ladder_start) {
      const restartMark = t.restarted ? '<i class="fas fa-arrows-rotate" style="font-size:10px;opacity:.75" title="重新出发后：从 ' + window.cpFmtNum(Number(t.ladder_start)) + ' 重新递减"></i> ' : ''
      html += '<span class="cp-ladder-daily-path">' + restartMark + window.cpFmtNum(Number(t.ladder_start)) + '→' + window.cpFmtNum(Number(t.ladder_goal)) + ' <i class="fas fa-stairs" style="font-size:11px"></i> 阶梯</span>'
    }
    html += '</div>'
    html += this._paceRail(total, Number(fc.projected) || 0, cap, unit, state)
    return html + '</div>'
  }

  V._returnHero = function (rs, t, ch) {
    const unit = window.cpEsc(t.unit || ch.unit || '')
    const micro = Number(rs.micro_target) || 0
    const dis = this.data.checking ? 'disabled' : ''
    const rst = rs.restart
    if (rst && rst.status === 'pending') {
      const rc = window.cpFmtNum(Number(rst.restart_cap) || 0)
      const cc = window.cpFmtNum(Number(rst.current_cap) || 0)
      return '<div class="glass-card cp-task-card cp-return-hero" data-testid="restart-card">'
        + '<div class="cp-return-emblem"><i class="fas fa-arrows-rotate" aria-hidden="true"></i></div>'
        + '<p class="cp-task-title">欢迎回来——从 ' + rc + ' ' + unit + ' 重新出发</p>'
        + '<p class="cp-task-desc">离开了 ' + window.cpFmtInt(rs.gap_days) + ' 天，走过的 <b>' + window.cpFmtInt(rs.walked_days) + '</b> 天都算数。'
        + '阶梯按日历走到了每天 <b>' + cc + ' ' + unit + '</b>，对刚回来的你太陡了。上次你守在 <b>' + rc + ' ' + unit + '</b>。</p>'
        + '<div class="cp-return-micro"><i class="fas fa-feather" aria-hidden="true"></i> 从 ' + rc + ' ' + unit + ' 接着往下走，毕业日重新计算。</div>'
        + '<button class="cp-btn-primary cp-block" ' + dis + ' data-testid="restart-accept" onclick="cpViews.home.respondRestart(' + ch.id + ',' + rst.suggestion_id + ',true)"><i class="fas fa-flag-checkered" aria-hidden="true"></i> 从 ' + rc + ' ' + unit + ' 重新出发</button>'
        + '<button class="cp-absence-dismiss" data-testid="restart-reject" ' + dis + ' onclick="cpViews.home.respondRestart(' + ch.id + ',' + rst.suggestion_id + ',false)">保持每天 ' + cc + ' ' + unit + '</button>'
        + '</div>'
    }
    const microLine = micro > 0 && unit
      ? '今天先做最小的：<b>' + window.cpFmtNum(micro) + ' ' + unit + '</b>（目标的 1/5）'
      : '今天先记一笔，就算今天上路'
    let backfill = ''
    if (rs.reward_granted) {
      backfill = '<p class="cp-return-backfill cp-return-backfill-done"><i class="fas fa-gift" aria-hidden="true"></i> 连续回来 3 天做到了，送你 1 张免费补签卡（补签时自动可用）</p>'
    } else {
      const done = Math.min(Number(rs.backfill_done) || 1, Number(rs.backfill_target) || 3)
      backfill = '<p class="cp-return-backfill"><i class="fas fa-gift" aria-hidden="true"></i> 连续回来 ' + done + '/' + (rs.backfill_target || 3) + ' 天，送 1 张免费补签卡</p>'
    }
    return '<div class="glass-card cp-task-card cp-return-hero" data-testid="return-hero">'
      + '<div class="cp-return-emblem"><i class="fas fa-door-open" aria-hidden="true"></i></div>'
      + '<p class="cp-task-title">欢迎回来，这是你回来的第 ' + window.cpFmtInt(rs.return_day) + ' 天</p>'
      + '<p class="cp-task-desc">离开了 ' + window.cpFmtInt(rs.gap_days) + ' 天，走过的 <b>' + window.cpFmtInt(rs.walked_days) + '</b> 天都算数。</p>'
      + '<div class="cp-return-micro"><i class="fas fa-feather" aria-hidden="true"></i> ' + microLine + '</div>'
      + '<button class="cp-btn-primary cp-block" ' + dis + ' onclick="cpViews.home.logAbsenceReturn(' + ch.id + ')"><i class="fas fa-pen" aria-hidden="true"></i> 今天记一笔</button>'
      + backfill + '</div>'
  }

  V.respondRestart = async function (chId, suggestionId, accept) {
    const s = window.appState
    const ch = s.current
    if (!ch || Number(ch.id) !== Number(chId) || this.data.checking) return
    this.data.checking = true
    const cc = Number((((this.data.today || {}).return_state || {}).restart || {}).current_cap || 0)
    const feedback = accept ? '已重新出发——今天的上限已按你的节奏调整'
      : (cc > 0 ? '好的，保持每天 ' + window.cpFmtNum(cc) + '——这个建议已收下，近期不会再问' : '好的，已记录你的选择，近期不会再问')
    try {
      await window.api.post('/challenges/' + chId + '/adaptive/' + suggestionId + '/respond', { accept: !!accept })
    } catch (e) {
      window.cpToast(window.cpErrMsg(e, '操作没成功——卡片还在，请再试一次'))
      return
    } finally { this.data.checking = false }
    this.loadedFor = null
    await this.load()
    this.data.lastFeedback = feedback
    window.cpToast(feedback)
    this.rerender()
  }
})()
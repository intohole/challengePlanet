window.cpViews = window.cpViews || {}
window.cpViews.home = window.cpViews.home || {}
;(function () {
  const V = window.cpViews.home

  V._missionCard = function (t, ch) {
    const m = t && t.mission
    if (!m || !ch || ch.status !== 'active') return ''
    const doneHtml = m.done
      ? '<div class="cp-mission-done"><i class="fas fa-circle-check"></i> 今日小任务已完成</div>'
      : '<button class="cp-mission-btn" data-testid="mission-btn" onclick="cpViews.home.completeMission()"><i class="fas fa-check"></i> 完成了</button>'
    return '<div class="glass-card cp-mission-card" data-testid="mission-card"><div class="cp-mission-head"><span class="cp-mission-badge"><i class="fas fa-bolt"></i> 今日小任务</span><span class="cp-mission-min">≈ ' + m.minutes + ' 分钟</span></div><p class="cp-mission-title">' + window.cpEsc(m.title) + '</p><p class="cp-mission-detail">' + window.cpEsc(m.detail) + '</p>' + doneHtml + '</div>'
  }

  V.completeMission = async function () {
    const s = window.appState
    const ch = s.current
    const d = this.data
    if (!ch || d.missionBusy) return
    d.missionBusy = true
    try {
      const r = await window.cpApi.post('/challenges/' + ch.id + '/mission/complete')
      window.cpCelebrate((r.points_earned || 0) > 0 ? '小任务完成 +' + r.points_earned + ' 分' : '小任务完成')
      if (d.today && d.today.mission) d.today.mission.done = true
    } catch (e) {
      window.cpToast(window.cpErrMsg(e, '完成失败，请重试'))
    } finally {
      d.missionBusy = false
      this.rerender()
    }
  }
})()

/**
 * 云栖 Web 版前端 - 原生 JS 单页应用
 * 热更新：每 2 秒轮询 /api/version，检测到变化自动刷新
 */

// ============ 全局状态 ============
const state = {
    data: null,           // { profile, settings, sessions, task, stats, ... }
    scenes: [],           // 九大场景配置
    currentSceneId: 'fresh',
    currentPage: 'home',
    sending: false,
    version: 0,
};

const API = {
    GET_VERSION:  () => fetch('/api/version').then(r => r.json()),
    GET_SCENES:   () => fetch('/api/scenes').then(r => r.json()),
    GET_DATA:     () => fetch('/api/data').then(r => r.json()),
    GENERATE:     (body) => fetch('/api/generate', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(body),
    }).then(r => r.json()),
    SAVE_PROFILE: (body) => fetch('/api/save_profile', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(body),
    }).then(r => r.json()),
    SAVE_SETTINGS: (body) => fetch('/api/save_settings', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(body),
    }).then(r => r.json()),
    TASK_TOGGLE:  () => fetch('/api/task_toggle', {method: 'POST'}).then(r => r.json()),
    CLEAR_DATA:   () => fetch('/api/clear_data', {method: 'POST'}).then(r => r.json()),
};

// ============ 工具 ============
function $(sel, root=document) { return root.querySelector(sel); }
function $$(sel, root=document) { return [...root.querySelectorAll(sel)]; }

function showToast(text, duration=2200) {
    const el = $('#toast');
    el.textContent = text;
    el.style.display = 'block';
    clearTimeout(el._t);
    el._t = setTimeout(() => el.style.display = 'none', duration);
}

function copyText(text) {
    if (!text) return;
    if (navigator.clipboard) {
        navigator.clipboard.writeText(text).then(() => showToast('已复制到剪贴板'));
    } else {
        // fallback
        const ta = document.createElement('textarea');
        ta.value = text; document.body.appendChild(ta);
        ta.select(); document.execCommand('copy'); document.body.removeChild(ta);
        showToast('已复制到剪贴板');
    }
}

function escapeHtml(s) {
    if (!s) return '';
    const d = document.createElement('div');
    d.textContent = String(s);
    return d.innerHTML;
}

// ============ 初始化 ============
async function init() {
    try {
        const scenesRes = await API.GET_SCENES();
        state.scenes = scenesRes.scenes || [];
    } catch (e) { console.error('加载场景失败', e); }

    await refreshAll();
    bindNav();
    bindHeroSearch();
    bindChat();
    bindArchive();
    bindSettings();
    startHotReload();
}

// ============ Hero 搜索框绑定 ============
// 场景关键词匹配表：输入文本命中任一关键词 → 跳到对应场景
const SCENE_KEYWORDS = [
    { sceneId: 'dorm',    words: ['室友', '宿舍', '熬夜', '睡觉', '床', '打扫', '卫生', '值日', '借东西', '借', '还', '吵'] },
    { sceneId: 'teacher', words: ['老师', '导师', '请假', '成绩', '分数', '挂科', '推荐信', '实验', 'email', '邮件', '邮箱'] },
    { sceneId: 'team',    words: ['小组', '队友', '划水', '作业', '分工', '进度', '拖', '催', 'deadline'] },
    { sceneId: 'mood',    words: ['焦虑', '压力', '睡不着', '失眠', '想家', '孤单', '一个人', '不如别人', '比较', '难受', '心情不好', '哭', '低落', '抑郁', '崩溃'] },
    { sceneId: 'love',    words: ['喜欢', '心动', '表白', '被拒', '恋爱', '约会', '约', '对象', '忽冷忽热', '拒绝'] },
    { sceneId: 'career',  words: ['面试', '简历', '求职', 'offer', 'HR', '实习', '工作', '招人'] },
    { sceneId: 'club',    words: ['社团', '班委', '竞选', '招新', '群发', '通知', '没人参加', '活动没人'] },
    { sceneId: 'rewrite', words: ['改写', '把话', '换个说法', '怎么说更好', '正式点', '委婉'] },
    { sceneId: 'fresh',   words: ['新生', '刚入学', '新同学', '开学', '社团招新'] },
];
function matchScene(text) {
    const lower = text.toLowerCase();
    for (const entry of SCENE_KEYWORDS) {
        if (entry.words.some(w => text.includes(w) || lower.includes(w.toLowerCase()))) {
            return entry.sceneId;
        }
    }
    return 'fresh';  // 默认
}

function bindHeroSearch() {
    const form = $('#hero-search-form');
    const input = $('#hero-search-input');
    if (!form) return;

    const submit = () => {
        const text = input.value.trim();
        if (!text) return;
        const sceneId = matchScene(text);
        openChat(sceneId);
        input.value = '';
        // 等 DOM 切换后把文字填入对话输入框
        setTimeout(() => {
            const chatInput = $('#chat-input');
            if (chatInput) {
                chatInput.value = text;
                chatInput.focus();
            }
        }, 50);
    };

    form.addEventListener('submit', (e) => { e.preventDefault(); submit(); });
    $('#hero-search-btn').addEventListener('click', submit);
}

async function refreshAll() {
    try {
        state.data = await API.GET_DATA();
        state.version = state.data.version || 0;
    } catch (e) { console.error('加载数据失败', e); return; }

    renderHome();
    renderChat();
    renderArchive();
    renderSettings();
}

// ============ 热更新 ============
function startHotReload() {
    setInterval(async () => {
        try {
            const res = await API.GET_VERSION();
            if (res.version !== state.version) {
                console.log(`[云栖] 版本更新 ${state.version} → ${res.version}，刷新数据`);
                await refreshAll();
            }
        } catch (e) { /* 忽略网络错误 */ }
    }, 2000);
}

// ============ 导航 ============
function bindNav() {
    $$('.nav-item').forEach(btn => {
        btn.addEventListener('click', () => {
            const page = btn.dataset.page;
            switchPage(page);
        });
    });
}

function switchPage(page) {
    state.currentPage = page;
    $$('.nav-item').forEach(b => b.classList.toggle('active', b.dataset.page === page));
    $$('.page').forEach(p => p.classList.toggle('active', p.id === `page-${page}`));

    if (page === 'chat') {
        openChat(state.currentSceneId);
    }
}

// ============ 首页 ============
// 圆形入口配置：九大场景 + 每日小行动 + 校园档案 + 安全边界
const CIRCLE_ENTRIES = [
    { sceneId: 'fresh',   name: '新生适应', desc: '刚入学、认识新同学',
        svg: '<circle cx="12" cy="12" r="3"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4M5 5l3 3M16 16l3 3M5 19l3-3M16 8l3-3"/>' },
    { sceneId: 'dorm',    name: '室友相处', desc: '作息、卫生、小摩擦',
        svg: '<rect x="4" y="10" width="16" height="8" rx="1"/><path d="M8 10V7M16 10V7"/><circle cx="8" cy="6" r="1.5"/><circle cx="16" cy="6" r="1.5"/>' },
    { sceneId: 'teacher', name: '师生沟通', desc: '请假、问成绩、推荐信',
        svg: '<path d="M4 4h12a2 2 0 012 2v12H6a2 2 0 01-2-2V4z"/><path d="M8 9h6M8 13h4"/><path d="M18 10l2 2-2 2"/>' },
    { sceneId: 'club',    name: '社团班级', desc: '招新、活动、班委竞选',
        svg: '<circle cx="8" cy="9" r="2.5"/><circle cx="16" cy="9" r="2.5"/><circle cx="12" cy="17" r="2.5"/><path d="M10.5 10.5l-1.5 4M13.5 10.5l1.5 4"/>' },
    { sceneId: 'team',    name: '小组作业', desc: '分工、催进度、队友划水',
        svg: '<circle cx="6" cy="8" r="2"/><circle cx="18" cy="8" r="2"/><circle cx="12" cy="18" r="2"/><path d="M8 9l6 7M16 9l-6 7M6 10h12"/>' },
    { sceneId: 'career',  name: '实习求职', desc: '简历、面试、offer',
        svg: '<rect x="3" y="8" width="18" height="12" rx="2"/><path d="M8 8V5a2 2 0 012-2h4a2 2 0 012 2v3"/><path d="M3 13h18M10 13v7M14 13v7"/>' },
    { sceneId: 'mood',    name: '情绪支持', desc: '焦虑、想家、失眠',
        svg: '<path d="M20.8 4.6a5.5 5.5 0 00-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 00-7.8 7.8l8.8 8.8 8.8-8.8a5.5 5.5 0 000-7.8z"/>' },
    { sceneId: 'love',    name: '校园恋爱', desc: '邀约、表白、相处',
        svg: '<path d="M12 21s-7-4.5-7-10a4 4 0 017-2.6A4 4 0 0119 11c0 5.5-7 10-7 10z"/>' },
    { sceneId: 'rewrite', name: '表达改写', desc: '换成正式、温和、简洁版',
        svg: '<path d="M4 7h16M4 12h10M4 17h16"/><path d="M17 14l3 3-3 3M20 17H12"/>' },
    { sceneId: '__task',  name: '今日小行动', desc: '每天一件小事，连续打卡',
        svg: '<path d="M5 12l5 5L20 7"/><path d="M4 4h16v16H4z"/>' },
    { sceneId: '__archive', name: '校园档案', desc: '记录一位你在意的联系人',
        svg: '<circle cx="12" cy="8" r="3"/><path d="M5 20v-1a7 7 0 0114 0v1"/><path d="M8 20l2-6M16 20l-2-6"/>' },
    { sceneId: '__safety', name: '安全边界', desc: '高风险内容会优先引导求助',
        svg: '<path d="M12 2l8 3v7c0 5-4 8-8 10-4-2-8-5-8-10V5l8-3z"/><path d="M12 8v5M12 16v.5"/>' },
];

// 各圆形入口的点击行为
function onCircleEntry(entry) {
    if (entry.sceneId === '__task') {
        API.TASK_TOGGLE().then(() => refreshAll());
        return;
    }
    if (entry.sceneId === '__archive') {
        switchPage('archive');
        return;
    }
    if (entry.sceneId === '__safety') {
        openChat('mood');
        showToast('安全边界说明：高风险内容会优先引导求助');
        return;
    }
    openChat(entry.sceneId);
}

function renderHome() {
    const d = state.data;
    if (!d) return;

    // Hero 胶囊标签：本周新增对话数
    $('#hero-chip').textContent = `本周新增 ${d.stats?.week_count || 0} 条对话`;

    $('#greeting').textContent = d.greeting || '同学';
    $('#date-text').textContent = d.date_text || '';
    $('#daily-tip-text').textContent = d.daily_tip || '';

    // 状态指数
    const mood = d.stats?.mood || {};
    $('#mood-score').textContent = mood.score != null ? mood.score : '--';
    const trendEl = $('#mood-trend');
    trendEl.textContent = mood.trend || '';
    $('#mood-note').textContent = mood.note || '';

    // 今日小行动
    const action = d.task_action || {text: ''};
    $('#task-text').textContent = action.text || '';
    $('#task-streak').textContent = `已连续 ${d.task?.streak || 0} 天`;

    const toggleBtn = $('#task-toggle');
    if (d.task?.done) {
        toggleBtn.textContent = '已完成 · 点击取消';
        toggleBtn.className = 'btn btn-done';
    } else {
        toggleBtn.textContent = '完成打卡';
        toggleBtn.className = 'btn';
    }
    toggleBtn.onclick = async () => { await API.TASK_TOGGLE(); await refreshAll(); };

    // 本周对话
    $('#week-count').textContent = d.stats?.week_count || 0;
    $('#scene-count').textContent = `覆盖 ${d.stats?.scene_count || 0} 个场景`;

    // ============ 圆形入口矩阵（六列两行，12 项） ============
    const grid = $('#scenes-grid');
    grid.innerHTML = '';
    CIRCLE_ENTRIES.forEach((entry, idx) => {
        const el = document.createElement('div');
        el.className = 'entry-item';
        el.setAttribute('data-desc', entry.desc);
        el.innerHTML = `
            <div class="entry-circle" data-idx="${idx}">
                <svg viewBox="0 0 24 24" stroke="#6C5CE7">${entry.svg}</svg>
            </div>
            <div class="entry-label">${entry.name}</div>
        `;
        el.onclick = () => onCircleEntry(entry);
        grid.appendChild(el);
    });

    // ============ 最近对话（横滚卡片条） ============
    const recent = $('#recent-list');
    const recentList = d.recent || [];
    if (!recentList.length) {
        recent.innerHTML = `<div class="recent-empty">还没有对话记录，点上面任意圆形入口开始吧。</div>`;
    } else {
        recent.innerHTML = '';
        recentList.forEach(item => {
            const el = document.createElement('div');
            el.className = 'recent-item';
            el.innerHTML = `
                <div class="recent-head">
                    <div class="scene-badge">${item.badge}</div>
                    <div class="recent-name">${item.name}</div>
                </div>
                <div class="recent-preview">${escapeHtml(item.preview)}</div>
                <div class="recent-time">${item.time}</div>
            `;
            el.onclick = () => openChat(item.scene_id);
            recent.appendChild(el);
        });
    }
}

// ============ 对话页 ============
function bindChat() {
    // Enter 发送
    const input = $('#chat-input');
    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendChat();
        }
    });

    $('#chat-send').onclick = sendChat;

    $('#pick-scene-btn').onclick = openScenePicker;

    $('#scene-picker').addEventListener('click', (e) => {
        if (e.target.id === 'scene-picker') closeScenePicker();
    });
}

function openChat(sceneId) {
    state.currentSceneId = sceneId;
    state.currentPage = 'chat';
    $$('.nav-item').forEach(b => b.classList.toggle('active', b.dataset.page === 'chat'));
    $$('.page').forEach(p => p.classList.toggle('active', p.id === 'page-chat'));
    renderChat();
}

function renderChat() {
    const scene = state.scenes.find(s => s.id === state.currentSceneId) || {};
    $('#chat-title').textContent = scene.name || '';
    let desc = scene.desc || '';
    const profile = state.data?.profile;
    if (profile && profile.nickname) {
        desc += ` · 参考档案：${profile.nickname}`;
    }
    $('#chat-desc').textContent = desc;

    // 快捷问题
    const quick = $('#quick-row');
    quick.innerHTML = `<span class="quick-label">可以这样问：</span>`;
    (scene.quick_replies || []).forEach(text => {
        const btn = document.createElement('button');
        btn.className = 'quick-btn';
        btn.textContent = text;
        btn.onclick = () => {
            $('#chat-input').value = text;
            $('#chat-input').focus();
        };
        quick.appendChild(btn);
    });

    renderMessages();
}

function renderMessages() {
    const box = $('#chat-messages');
    const messages = state.data?.sessions?.[state.currentSceneId] || [];

    if (!messages.length) {
        box.innerHTML = `<div class="msg-empty">从下面的快捷问题开始，也可以直接说出你遇到的事。</div>`;
        return;
    }

    box.innerHTML = '';
    messages.forEach((m, idx) => {
        box.appendChild(renderMessage(m, idx === messages.length - 1));
    });
    box.scrollTop = box.scrollHeight;
}

function renderMessage(m, isLast) {
    const row = document.createElement('div');
    row.className = `msg-row ${m.role}`;

    if (m.role === 'user') {
        row.innerHTML = `<div class="bubble-user">${escapeHtml(m.text)}</div>`;
        return row;
    }

    if (m.source === 'pending') {
        row.innerHTML = `<div class="bubble-ai"><div class="pending">正在整理思路…</div></div>`;
        return row;
    }

    let html = '<div class="bubble-ai">';
    if (m.ref) html += `<div class="ref">${escapeHtml(m.ref)}</div>`;
    if (m.empathy) html += `<div class="empathy">${escapeHtml(m.empathy)}</div>`;

    if (m.suggestions && m.suggestions.length) {
        html += '<div class="suggestions-title">可以这样做</div>';
        m.suggestions.forEach(s => {
            html += `<div class="suggestion-item">${escapeHtml(s)}</div>`;
        });
    }

    if (m.script) {
        html += `
            <div class="script-block">
                <div class="script-top">
                    <span class="script-label">可以直接说</span>
                    <button class="script-copy" onclick="window.copyText(${JSON.stringify(m.script)})">复制</button>
                </div>
                <div class="script-text">${escapeHtml(m.script)}</div>
            </div>
        `;
    }

    const SOURCE_LABELS = {
        local: '本地引擎 · 断网可用',
        ai: 'AI 生成',
        safety: '安全提示',
        pending: '正在整理',
    };
    html += '<div class="msg-foot">';
    html += `<span>${SOURCE_LABELS[m.source] || '本地引擎'}</span>`;
    if (isLast && !state.sending) {
        html += `<button class="regenerate" onclick="window.regenerate()">重新生成</button>`;
    }
    html += '</div></div>';

    row.innerHTML = html;
    return row;
}

async function sendChat() {
    if (state.sending) return;
    const input = $('#chat-input');
    const text = input.value.trim();
    if (!text) return;

    state.sending = true;
    input.value = '';

    // 先乐观地添加消息
    const messages = state.data?.sessions?.[state.currentSceneId] || [];
    messages.push({role: 'user', text, time: Date.now()/1000});
    messages.push({role: 'assistant', source: 'pending'});
    if (!state.data.sessions) state.data.sessions = {};
    state.data.sessions[state.currentSceneId] = messages;
    renderMessages();

    try {
        // 构建 history
        const history = messages.slice(0, -2).map(m => ({
            role: m.role,
            text: m.role === 'user' ? m.text : (m.empathy || m.script || ''),
        }));

        const res = await API.GENERATE({
            scene_id: state.currentSceneId,
            text,
            history,
        });
        if (res.ok) {
            state.data.sessions[state.currentSceneId] = res.messages;
            state.data.version++;
            state.version = state.data.version;
        }
    } catch (e) {
        console.error('发送失败', e);
        // 回退 pending
        const msgs = state.data.sessions[state.currentSceneId];
        if (msgs && msgs.length) msgs.pop(); // 移除 pending
        showToast('请求失败，请重试');
    } finally {
        state.sending = false;
        renderMessages();
    }
}

async function regenerate() {
    if (state.sending) return;
    const messages = state.data?.sessions?.[state.currentSceneId] || [];
    // 移除末尾的 assistant 消息，找到最后一条 user
    while (messages.length && messages[messages.length-1].role === 'assistant') {
        messages.pop();
    }
    if (!messages.length || messages[messages.length-1].role !== 'user') return;

    const lastUser = messages[messages.length-1].text;
    messages.push({role: 'assistant', source: 'pending'});
    state.sending = true;
    renderMessages();

    try {
        const history = messages.slice(0, -2).map(m => ({
            role: m.role,
            text: m.role === 'user' ? m.text : (m.empathy || m.script || ''),
        }));
        const res = await API.GENERATE({
            scene_id: state.currentSceneId,
            text: lastUser,
            history,
        });
        if (res.ok) {
            state.data.sessions[state.currentSceneId] = res.messages;
        }
    } catch (e) {
        console.error('重新生成失败', e);
        showToast('请求失败，请重试');
    } finally {
        state.sending = false;
        renderMessages();
    }
}

// 挂到 window 上供 onclick 使用
window.copyText = copyText;
window.regenerate = regenerate;

// 切换场景弹窗
function openScenePicker() {
    const overlay = $('#scene-picker');
    const grid = $('#scene-picker-grid');
    grid.innerHTML = '';
    state.scenes.forEach(scene => {
        const btn = document.createElement('button');
        btn.className = 'scene-picker-item';
        btn.textContent = `${scene.badge}　${scene.name}`;
        btn.onclick = () => { closeScenePicker(); openChat(scene.id); };
        grid.appendChild(btn);
    });
    overlay.style.display = 'flex';
}
function closeScenePicker() { $('#scene-picker').style.display = 'none'; }

// ============ 校园档案 ============
const IDENTITIES = ['室友', '同班同学', '任课老师', '学长学姐', '社团伙伴', '实习 HR', '其他'];
let archiveEditing = { likes: [], avoids: [], dates: [] };

function bindArchive() {
    // 身份 chips
    const idBox = $('#archive-identity');
    idBox.innerHTML = '';
    IDENTITIES.forEach(val => {
        const chip = document.createElement('button');
        chip.className = 'chip';
        chip.textContent = val;
        chip.dataset.value = val;
        chip.onclick = () => {
            archiveEditing.identity = val;
            $$('#archive-identity .chip').forEach(c => c.classList.toggle('active', c.dataset.value === val));
        };
        idBox.appendChild(chip);
    });

    // 添加标签
    $$('[data-add]').forEach(btn => {
        btn.onclick = () => {
            const type = btn.dataset.add;
            if (type === 'like' || type === 'avoid') {
                const input = $(`#archive-${type}-input`);
                const val = input.value.trim();
                if (val && !archiveEditing[type + 's'].includes(val)) {
                    archiveEditing[type + 's'].push(val);
                    input.value = '';
                    renderArchiveTags();
                }
            } else if (type === 'date') {
                const title = $('#archive-date-title').value.trim();
                const value = $('#archive-date-value').value.trim();
                if (!title || !value) { showToast('日期名称和日期都要填'); return; }
                archiveEditing.dates.push({title, date: value});
                $('#archive-date-title').value = '';
                $('#archive-date-value').value = '';
                renderArchiveDates();
            }
        };
    });

    $('#archive-save').onclick = saveArchive;
}

function renderArchive() {
    const p = state.data?.profile || {};
    $('#archive-nickname').value = p.nickname || '';
    $('#archive-relation').value = p.relation || '';
    $('#archive-note').value = p.note || '';
    archiveEditing = {
        likes: [...(p.likes || [])],
        avoids: [...(p.avoid || [])],
        dates: [...(p.dates || [])],
        identity: p.identity || '',
    };

    // 同步 chips
    $$('#archive-identity .chip').forEach(c => {
        c.classList.toggle('active', c.dataset.value === archiveEditing.identity);
    });

    renderArchiveTags();
    renderArchiveDates();
}

function renderArchiveTags() {
    ['likes', 'avoids'].forEach(key => {
        const container = $(`#archive-${key === 'likes' ? 'likes' : 'avoids'}`);
        container.innerHTML = '';
        const items = archiveEditing[key];
        if (!items.length) {
            container.innerHTML = `<span class="tag-empty">还没有添加</span>`;
            return;
        }
        items.forEach((text, idx) => {
            const el = document.createElement('span');
            el.className = 'tag-item';
            el.innerHTML = `${escapeHtml(text)}<span class="tag-close" data-idx="${idx}" data-key="${key}">×</span>`;
            container.appendChild(el);
        });
    });
}

function renderArchiveDates() {
    const box = $('#archive-dates');
    box.innerHTML = '';
    const items = archiveEditing.dates;
    if (!items.length) {
        box.innerHTML = `<span class="tag-empty">还没有添加重要日期</span>`;
        return;
    }
    items.forEach((d, idx) => {
        const el = document.createElement('div');
        el.className = 'date-item';
        el.innerHTML = `
            <div><span class="date-name">${escapeHtml(d.title)}</span> <span class="date-val">${escapeHtml(d.date)}</span></div>
            <button class="date-del" data-date-idx="${idx}">删除</button>
        `;
        box.appendChild(el);
    });
}

// 事件委托
document.addEventListener('click', (e) => {
    // 删除标签
    const close = e.target.closest('.tag-close');
    if (close) {
        const idx = parseInt(close.dataset.idx);
        const key = close.dataset.key;
        archiveEditing[key].splice(idx, 1);
        renderArchiveTags();
        return;
    }
    // 删除日期
    const del = e.target.closest('.date-del');
    if (del) {
        const idx = parseInt(del.dataset.dateIdx);
        archiveEditing.dates.splice(idx, 1);
        renderArchiveDates();
        return;
    }
});

async function saveArchive() {
    const body = {
        nickname: $('#archive-nickname').value.trim(),
        identity: archiveEditing.identity || '',
        relation: $('#archive-relation').value.trim(),
        likes: archiveEditing.likes,
        avoids: archiveEditing.avoids,
        dates: archiveEditing.dates,
        note: $('#archive-note').value.trim(),
    };
    try {
        await API.SAVE_PROFILE(body);
        await refreshAll();
        showToast('校园档案已保存');
    } catch (e) {
        showToast('保存失败');
    }
}

// ============ 设置页 ============
const STYLE_OPTIONS = ['温和', '干练', '幽默', '简洁'];
let styleEditing = '温和';

function bindSettings() {
    // 风格 chips
    const box = $('#settings-style');
    box.innerHTML = '';
    STYLE_OPTIONS.forEach(val => {
        const chip = document.createElement('button');
        chip.className = 'chip';
        chip.textContent = val;
        chip.dataset.value = val;
        chip.onclick = () => {
            styleEditing = val;
            $$('#settings-style .chip').forEach(c => c.classList.toggle('active', c.dataset.value === val));
        };
        box.appendChild(chip);
    });

    $('#settings-key-toggle').onclick = () => {
        const input = $('#settings-key');
        if (input.type === 'password') {
            input.type = 'text';
            $('#settings-key-toggle').textContent = '隐藏';
        } else {
            input.type = 'password';
            $('#settings-key-toggle').textContent = '显示';
        }
    };

    $('#settings-save').onclick = saveSettings;
    $('#settings-export').onclick = exportData;
    $('#settings-clear').onclick = clearAllData;
}

function renderSettings() {
    const s = state.data?.settings || {};
    styleEditing = s.style || '温和';
    $$('#settings-style .chip').forEach(c => c.classList.toggle('active', c.dataset.value === styleEditing));
    $('#settings-url').value = s.ai_base_url || '';
    $('#settings-model').value = s.ai_model || '';
    $('#settings-key').value = s.ai_key || '';
    $('#settings-data-file').textContent = state.data?.data_file || '';
}

async function saveSettings() {
    const body = {
        style: styleEditing,
        ai_base_url: $('#settings-url').value.trim(),
        ai_key: $('#settings-key').value.trim(),
        ai_model: $('#settings-model').value.trim(),
    };
    try {
        await API.SAVE_SETTINGS(body);
        await refreshAll();
        showToast('设置已保存');
    } catch (e) {
        showToast('保存失败');
    }
}

function exportData() {
    // 直接下载当前 data 快照
    const json = JSON.stringify(state.data || {}, null, 2);
    const blob = new Blob([json], {type: 'application/json'});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `云栖数据备份_${new Date().toISOString().slice(0,10)}.json`;
    a.click();
    showToast('已导出');
}

async function clearAllData() {
    if (!confirm('将删除校园档案、全部对话与打卡记录，且无法恢复。确定继续吗？')) return;
    try {
        await API.CLEAR_DATA();
        await refreshAll();
        showToast('本地数据已清空');
    } catch (e) {
        showToast('清空失败');
    }
}

// ============ 启动 ============
document.addEventListener('DOMContentLoaded', init);

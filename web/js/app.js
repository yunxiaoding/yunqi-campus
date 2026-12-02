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
    TASK_EDIT:    (text) => fetch('/api/task_edit', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({text}),
    }).then(r => r.json()),
    CLEAR_DATA:   () => fetch('/api/clear_data', {method: 'POST'}).then(r => r.json()),
    // 食堂
    CANTEEN_ADD:  (body) => fetch('/api/canteen/add',   {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>r.json()),
    CANTEEN_EDIT: (body) => fetch('/api/canteen/edit',  {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>r.json()),
    CANTEEN_DEL:  (cid)  => fetch('/api/canteen/delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cid})}).then(r=>r.json()),
    CANTEEN_REVIEW:(body)=> fetch('/api/canteen/review',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>r.json()),
    CANTEEN_REVIEW_DEL:(body)=> fetch('/api/canteen/review/delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>r.json()),
    CANTEEN_CROSS_REVIEW_DEL:(body)=> fetch('/api/canteen/cross_review_delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>r.json()),
    CROSS_ADD:    (body) => fetch('/api/canteen/cross_add',   {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>r.json()),
    CROSS_DEL:    (fid)  => fetch('/api/canteen/cross_delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({fid})}).then(r=>r.json()),
    CROSS_REVIEW: (body) => fetch('/api/canteen/cross_review',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>r.json()),
};

// ============ 全局违禁词（与后端同步） ============
const FRONT_BANNED_WORDS = [
    "傻逼", "操", "操你", "操我", "去死", "废物", "垃圾人", "畜生", "贱人",
    "狗东西", "滚蛋", "白痴", "蠢货", "混账", "王八蛋", "混账东西", "low逼",
    "菜鸡", "弱智", "他妈", "他妈的", "他娘的", "你妈", "你他妈", "傻b", "sb",
    "shit", "fuck", "asshole", "bitch",
    "台独", "港独", "藏独", "疆独",
    "赌博", "博彩", "六合彩", "彩票代理", "毒品", "吸毒", "贩毒", "约炮",
    "一夜情", "卖淫", "嫖娼",
];
function checkBannedText(text) {
    if (!text) return null;
    const lowered = text.toLowerCase().replace(/[\s\W_]+/g, "");
    for (const w of FRONT_BANNED_WORDS) {
        if (lowered.includes(w.toLowerCase())) return w;
    }
    return null;
}

// ============ 图片上传辅助组件（原生 FileReader → data URI） ============
// 返回 { previewEl: HTMLDivElement, getImages: () => string[], setDisabled: (bool) => void }
function createImageUploader() {
    const MAX_IMAGES = 3;
    const MAX_BYTES = 2 * 1024 * 1024;

    const wrap = document.createElement('div');
    wrap.className = 'img-uploader';
    wrap.innerHTML = `
        <div class="img-upload-btn" role="button" tabindex="0">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#6C5CE7" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
                <polyline points="17 8 12 3 7 8"/>
                <line x1="12" y1="3" x2="12" y2="15"/>
            </svg>
            <span>添加图片（最多 ${MAX_IMAGES} 张）</span>
        </div>
        <input type="file" accept="image/jpeg,image/png,image/webp" multiple style="display:none;">
        <div class="img-thumb-row"></div>
    `;
    const fileInput = wrap.querySelector('input');
    const thumbRow = wrap.querySelector('.img-thumb-row');

    const state = { uris: [], disabled: false };

    const refreshUI = () => {
        thumbRow.innerHTML = '';
        wrap.querySelector('.img-upload-btn').style.display = state.uris.length >= MAX_IMAGES ? 'none' : 'flex';
        state.uris.forEach((uri, idx) => {
            const t = document.createElement('div');
            t.className = 'img-thumb';
            t.innerHTML = `<img src="${uri}" alt=""><button class="img-thumb-del" data-i="${idx}" title="删除">×</button>`;
            thumbRow.appendChild(t);
        });
        thumbRow.querySelectorAll('.img-thumb-del').forEach(btn => {
            btn.onclick = (e) => {
                e.stopPropagation();
                state.uris.splice(parseInt(btn.dataset.i), 1);
                refreshUI();
            };
        });
    };

    wrap.querySelector('.img-upload-btn').onclick = () => { if (!state.disabled) fileInput.click(); };
    wrap.querySelector('.img-upload-btn').addEventListener('keydown', (e) => {
        if ((e.key === 'Enter' || e.key === ' ') && !state.disabled) fileInput.click();
    });

    fileInput.addEventListener('change', async () => {
        const files = [...fileInput.files];
        fileInput.value = '';
        for (const f of files) {
            if (state.uris.length >= MAX_IMAGES) break;
            // 类型检查
            if (!/^image\/(jpeg|png|webp)$/.test(f.type)) {
                showToast('仅支持 JPG/PNG/WebP 格式');
                continue;
            }
            if (f.size > MAX_BYTES) {
                showToast('单张图片不能超过 2MB');
                continue;
            }
            const uri = await new Promise(resolve => {
                const r = new FileReader();
                r.onload = () => resolve(r.result);
                r.readAsDataURL(f);
            });
            state.uris.push(uri);
        }
        refreshUI();
    });

    refreshUI();

    return {
        element: wrap,
        getImages: () => state.uris.slice(),
        setDisabled: (bool) => { state.disabled = bool; },
        setImages: (uris) => { state.uris = uris.slice(); refreshUI(); },
        clear: () => { state.uris = []; refreshUI(); },
    };
}

// ============ 大图查看弹窗（原生） ============
function openLightbox(images, index = 0) {
    if (!images || !images.length) return;
    let modal = $('#lightbox-modal');
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'lightbox-modal';
        modal.className = 'lightbox';
        document.body.appendChild(modal);
        modal.addEventListener('click', (e) => {
            if (e.target === modal) modal.style.display = 'none';
        });
    }
    let cur = Math.max(0, Math.min(index, images.length - 1));
    const render = () => {
        modal.innerHTML = `
            <div class="lightbox-inner">
                <button class="lightbox-close" id="lightbox-close">×</button>
                ${images.length > 1 ? `<button class="lightbox-prev" id="lightbox-prev">‹</button>` : ''}
                <img src="${images[cur]}" alt="">
                ${images.length > 1 ? `<button class="lightbox-next" id="lightbox-next">›</button>` : ''}
                <div class="lightbox-counter">${cur + 1} / ${images.length}</div>
            </div>
        `;
        modal.style.display = 'flex';
        $('#lightbox-close').onclick = () => modal.style.display = 'none';
        const prev = $('#lightbox-prev');
        const next = $('#lightbox-next');
        if (prev) prev.onclick = () => { cur = (cur - 1 + images.length) % images.length; render(); };
        if (next) next.onclick = () => { cur = (cur + 1) % images.length; render(); };
    };
    render();
}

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
    bindTaskEdit();
    bindChat();
    bindArchive();
    bindSettings();
    bindCanteen();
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
    if (page === 'canteen') {
        renderCanteenPage();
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
    { sceneId: '__canteen', name: '校园食堂', desc: '记食堂、打星评分、看排行榜',
        svg: '<path d="M3 11h18M5 11V8a2 2 0 012-2h10a2 2 0 012 2v3M5 11v8h14v-8M9 11v3M15 11v3"/>' },
    { sceneId: '__archive', name: '校园档案', desc: '记录一位你在意的联系人',
        svg: '<circle cx="12" cy="8" r="3"/><path d="M5 20v-1a7 7 0 0114 0v1"/><path d="M8 20l2-6M16 20l-2-6"/>' },
    { sceneId: '__safety', name: '安全边界', desc: '高风险内容会优先引导求助',
        svg: '<path d="M12 2l8 3v7c0 5-4 8-8 10-4-2-8-5-8-10V5l8-3z"/><path d="M12 8v5M12 16v.5"/>' },
];

// 各圆形入口的点击行为
function onCircleEntry(entry) {
    if (entry.sceneId === '__canteen') {
        switchPage('canteen');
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

    // 今日小行动（可编辑 textarea）
    const action = d.task_action || {text: ''};
    const editEl = $('#task-edit');
    if (editEl && document.activeElement !== editEl) {
        // 光标在输入框里时不覆盖，避免打断用户正在写
        editEl.value = action.text || '';
    }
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

// ============ 今日小行动可编辑绑定 ============
function bindTaskEdit() {
    const el = $('#task-edit');
    if (!el) return;

    // 回车（Ctrl+Enter 或普通 Enter 不换行）直接保存；失焦也保存
    let savedSnapshot = '';

    const save = async () => {
        const text = el.value.trim();
        if (text === savedSnapshot) return;
        savedSnapshot = text;
        try {
            await API.TASK_EDIT(text);
            showToast(text ? '已保存今日小行动' : '已恢复每日推荐');
            await refreshAll();
        } catch (e) {
            showToast('保存失败');
        }
    };

    el.addEventListener('blur', save);
    el.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            el.blur();  // 触发 blur 保存
        }
    });
}

// ============ 校园食堂模块 ============
const canteenState = {
    tab: 'school',            // school / nearby
    editModalOpen: false,
    editingItem: null,        // { cid, name, kind, location, specialty, note }
    reviewOpenCid: null,      // 当前展开评价面板的 canteen
    reviewStar: 0,
};

function bindCanteen() {
    // Tab 切换
    $$('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            $$('.tab-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            canteenState.tab = btn.dataset.tab;
            renderCanteenPage();
        });
    });

    // 新增按钮
    const addBtn = $('#canteen-add');
    if (addBtn) addBtn.addEventListener('click', () => openEditModal(null, canteenState.tab));

    // 关闭评价面板
    const closeBtn = $('#review-panel-close');
    if (closeBtn) closeBtn.addEventListener('click', () => {
        canteenState.reviewOpenCid = null;
        canteenState.reviewStar = 0;
        renderCanteenPage();
    });

    // 评论删除按钮：document 全局委托（覆盖本校 + 跨校所有动态渲染按钮）
    document.addEventListener('click', (e) => {
        const btn = e.target.closest('.review-delete-btn');
        if (!btn) return;
        e.stopPropagation();
        handleDeleteReview(btn);
    });

    // 删除评论执行流程：确认 → 禁用按钮 → 请求 → 成功/失败回调
    function handleDeleteReview(btn) {
        // 统一读取：本校食堂用 cid，跨校美食用 fid（互斥）
        const cid = btn.dataset.cid;
        const fid = btn.dataset.fid;
        const reviewId = btn.dataset.reviewId;

        // 参数校验（有问题必须提示，禁止静默 return）
        if (!reviewId || (!cid && !fid)) {
            console.error('删除按钮参数缺失:', { cid, fid, reviewId, btnOuter: btn.outerHTML.slice(0,100) });
            alert('删除按钮参数缺失，请刷新页面重试');
            return;
        }

        // 二次确认
        if (!confirm('确定删除这条评论吗？')) return;

        // 按钮置灰 + 禁用（防重复点击）
        const originalText = btn.textContent;
        btn.classList.add('disabled');
        btn.textContent = '删除中...';
        btn.style.pointerEvents = 'none';
        btn.style.opacity = '0.6';

        // 根据携带的 ID 分流到不同接口
        const endpoint = fid ? API.CANTEEN_CROSS_REVIEW_DEL : API.CANTEEN_REVIEW_DEL;
        const body = fid
            ? { fid: fid, review_id: reviewId }
            : { canteen_id: cid, review_id: reviewId };

        endpoint(body).then(res => {
            // fetch 2xx/4xx 都 resolve（除非网络断），手动判断 ok 字段
            if (res && res.ok) {
                renderCanteenPage();
            } else {
                // res.error 来自后端返回（400/403/404 都带 error）
                const msg = (res && res.error) || '删除失败，请重试';
                const finalMsg = (res && res.error && res.error.includes('仅可删除'))
                    ? '无法删除系统预置评论' : msg;
                alert(finalMsg);
                _restoreBtn(btn, originalText);
            }
        }).catch(err => {
            // 网络异常 / 后端挂了
            console.error('删除评论请求异常:', err);
            alert('删除请求失败，请检查网络后重试');
            _restoreBtn(btn, originalText);
        });
    }

    function _restoreBtn(btn, originalText) {
        btn.classList.remove('disabled');
        btn.textContent = originalText;
        btn.style.pointerEvents = '';
        btn.style.opacity = '';
    }

    // 星星评分
    $$('#review-star-row .star').forEach(star => {
        star.addEventListener('click', () => {
            canteenState.reviewStar = parseInt(star.dataset.star);
            updateStarsDisplay();
        });
        star.addEventListener('mouseenter', () => {
            const n = parseInt(star.dataset.star);
            $$('#review-star-row .star').forEach((s, i) => {
                s.classList.toggle('active', i < n);
            });
        });
    });
    const starRow = $('#review-star-row');
    if (starRow) starRow.addEventListener('mouseleave', () => updateStarsDisplay());

    // 提交评价
    const submitBtn = $('#review-submit');
    if (submitBtn) submitBtn.addEventListener('click', submitReview);

    // 跨校美食添加
    const crossAddBtn = $('#cross-add');
    if (crossAddBtn) crossAddBtn.addEventListener('click', async () => {
        const school = $('#cross-school').value.trim();
        const dish = $('#cross-dish').value.trim();
        const intro = $('#cross-intro').value.trim();
        if (!school || !dish) { showToast('学校和菜品都要填'); return; }
        await API.CROSS_ADD({school, dish, intro});
        $('#cross-school').value = '';
        $('#cross-dish').value = '';
        $('#cross-intro').value = '';
        showToast('已添加');
        await refreshAll();
    });

    // Edit 弹窗的确认 / 取消（动态生成，用事件委托在 modal 上）
    const modal = $('#canteen-edit-modal');
    if (modal) modal.addEventListener('click', (e) => {
        if (e.target.id === 'canteen-edit-cancel') closeEditModal();
        if (e.target.id === 'canteen-edit-save') saveEditModal();
        if (e.target === modal) closeEditModal();
    });
}

function updateStarsDisplay() {
    const n = canteenState.reviewStar;
    $$('#review-star-row .star').forEach((s, i) => s.classList.toggle('active', i < n));
    const tip = $('#star-tip');
    if (tip) {
        tip.textContent = n ? `${n} 星 · ${['很差','一般','还行','不错','很棒'][n-1]}` : '点击星星评分';
    }
}

async function submitReview() {
    const cid = canteenState.reviewOpenCid;
    const rating = canteenState.reviewStar;
    const text = $('#review-text').value.trim();
    if (!cid || rating < 1) { showToast('先打星'); return; }
    // 违禁词校验
    const hit = checkBannedText(text);
    if (hit) { showToast(`内容包含违规词汇「${hit}」，请修改后再提交`); return; }
    // 取图片
    const images = (canteenState.reviewUploader ? canteenState.reviewUploader.getImages() : []);
    const submitBtn = $('#review-submit');
    submitBtn.disabled = true;
    submitBtn.textContent = '提交中…';
    try {
        const res = await API.CANTEEN_REVIEW({cid, rating, text, images});
        if (res.error) { showToast(res.error); return; }
        $('#review-text').value = '';
        canteenState.reviewStar = 0;
        if (canteenState.reviewUploader) canteenState.reviewUploader.clear();
        showToast('评价已提交');
        await refreshAll();
        renderCanteenPage();
    } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = '提交评价';
    }
}

// 编辑弹窗（简单 confirm 式 modal，不用 confirm 以保持风格统一）
function openEditModal(existing, defaultKind) {
    canteenState.editingItem = existing ? {...existing} : {
        cid: '', name: '', kind: defaultKind || 'school',
        location: '', specialty: '', note: '',
    };
    const el = canteenState.editingItem;
    const isEdit = !!existing;

    // 惰性创建 modal
    let modal = $('#canteen-edit-modal');
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'canteen-edit-modal';
        modal.className = 'modal-overlay';
        document.body.appendChild(modal);
    }
    modal.style.display = 'flex';
    modal.innerHTML = `
        <div class="modal" style="width:480px;">
            <h3>${isEdit ? '编辑食堂' : '新增食堂'}</h3>
            <div class="form-group"><label>食堂名称 *</label><input id="edit-name" type="text" placeholder="例如：一食堂"></div>
            <div class="form-group"><label>位置</label><input id="edit-location" type="text" placeholder="例如：本部东区"></div>
            <div class="form-group"><label>主打菜品</label><input id="edit-specialty" type="text" placeholder="例如：麻辣香锅"></div>
            <div class="form-group"><label>备注</label><input id="edit-note" type="text" placeholder="例如：高峰期排队 20 分钟"></div>
            <div class="form-group"><label>类型</label>
                <div class="chip-group">
                    <button type="button" class="chip edit-kind-btn" data-kind="school">本校食堂</button>
                    <button type="button" class="chip edit-kind-btn" data-kind="nearby">周边食堂</button>
                </div>
            </div>
            <div class="action-row" style="justify-content:flex-end;gap:8px;">
                <button class="btn-soft" id="canteen-edit-cancel">取消</button>
                <button class="btn-primary" id="canteen-edit-save">保存</button>
            </div>
        </div>
    `;
    $('#edit-name').value = el.name;
    $('#edit-location').value = el.location;
    $('#edit-specialty').value = el.specialty;
    $('#edit-note').value = el.note;
    $$('.edit-kind-btn').forEach(b => b.classList.toggle('active', b.dataset.kind === el.kind));
    $$('.edit-kind-btn').forEach(b => b.onclick = () => {
        el.kind = b.dataset.kind;
        $$('.edit-kind-btn').forEach(x => x.classList.toggle('active', x === b));
    });
}

function closeEditModal() {
    const modal = $('#canteen-edit-modal');
    if (modal) modal.style.display = 'none';
    canteenState.editingItem = null;
}

async function saveEditModal() {
    const el = canteenState.editingItem;
    if (!el) return;
    const name = $('#edit-name').value.trim();
    if (!name) { showToast('食堂名称必填'); return; }
    const payload = {
        name, kind: el.kind,
        location: $('#edit-location').value.trim(),
        specialty: $('#edit-specialty').value.trim(),
        note: $('#edit-note').value.trim(),
    };
    if (el.cid) {
        payload.cid = el.cid;
        await API.CANTEEN_EDIT(payload);
        showToast('已更新');
    } else {
        await API.CANTEEN_ADD(payload);
        showToast('已新增');
    }
    closeEditModal();
    await refreshAll();
    renderCanteenPage();
}

function renderCanteenPage() {
    const d = state.data;
    if (!d) return;
    const all = d.canteens || [];
    const filtered = all.filter(c => c.kind === canteenState.tab);

    // --- 模块 1：食堂列表 ---
    const listBox = $('#canteen-list');
    const empty = $('#canteen-empty');
    listBox.innerHTML = '';
    if (!filtered.length) {
        empty.style.display = 'block';
    } else {
        empty.style.display = 'none';
        filtered.forEach(c => {
            const div = document.createElement('div');
            div.className = 'canteen-item';
            div.innerHTML = `
                <div class="canteen-main">
                    <div class="canteen-name">${escapeHtml(c.name)}</div>
                    <div class="canteen-meta">
                        ${c.location ? escapeHtml(c.location) : ''}
                        ${c.specialty ? `<span class="canteen-specialty-tag">${escapeHtml(c.specialty)}</span>` : ''}
                        ${c.avg_rating ? ` · ⭐ ${c.avg_rating.toFixed(1)} (${c.review_count})` : ''}
                    </div>
                </div>
                <div class="canteen-actions">
                    <button class="canteen-edit" data-cid="${c.cid}">编辑</button>
                    <button class="canteen-del" data-cid="${c.cid}">删除</button>
                </div>
            `;
            div.addEventListener('click', (e) => {
                if (e.target.classList.contains('canteen-edit')) {
                    e.stopPropagation(); openEditModal(c, c.kind);
                    return;
                }
                if (e.target.classList.contains('canteen-del')) {
                    e.stopPropagation();
                    if (!confirm(`删除「${c.name}」及其全部评价？`)) return;
                    API.CANTEEN_DEL(c.cid).then(() => { refreshAll(); renderCanteenPage(); });
                    return;
                }
                // 点击条目 → 展开/切换评价面板
                if (canteenState.reviewOpenCid === c.cid) {
                    canteenState.reviewOpenCid = null;
                } else {
                    canteenState.reviewOpenCid = c.cid;
                    canteenState.reviewStar = 0;
                }
                renderCanteenPage();
            });
            listBox.appendChild(div);
        });
    }

    // --- 模块 2：排行榜 ---
    const ranked = all.slice().sort((a, b) => {
        if ((b.avg_rating || 0) !== (a.avg_rating || 0))
            return (b.avg_rating || 0) - (a.avg_rating || 0);
        return (b.review_count || 0) - (a.review_count || 0);
    });
    const rankBox = $('#canteen-ranking');
    const rankEmpty = $('#ranking-empty');
    rankBox.innerHTML = '';
    if (!ranked.length || !ranked.some(c => c.review_count > 0)) {
        rankEmpty.style.display = 'block';
    } else {
        rankEmpty.style.display = 'none';
        ranked.forEach((c, i) => {
            if (!c.review_count) return;  // 无评价不上榜
            const div = document.createElement('div');
            div.className = 'rank-item';
            div.innerHTML = `
                <div class="rank-num">${i + 1}</div>
                <div class="rank-main">
                    <div class="rank-name">${escapeHtml(c.name)}</div>
                    <div class="rank-stars">${'★'.repeat(Math.round(c.avg_rating))}${'☆'.repeat(5 - Math.round(c.avg_rating))}
                        <span style="color:var(--muted);font-size:11px;margin-left:6px;">${c.avg_rating.toFixed(1)} · ${c.review_count} 条评价</span>
                    </div>
                </div>
                <div class="rank-meta">${c.specialty ? escapeHtml(c.specialty) : ''}</div>
            `;
            div.onclick = () => {
                canteenState.reviewOpenCid = c.cid;
                canteenState.reviewStar = 0;
                renderCanteenPage();
            };
            rankBox.appendChild(div);
        });
    }

    // --- 模块 3：评价面板 ---
    const panel = $('#canteen-review-panel');
    if (canteenState.reviewOpenCid) {
        const target = all.find(c => c.cid === canteenState.reviewOpenCid);
        if (target) {
            panel.style.display = 'block';
            $('#review-canteen-name').textContent = target.name;
            const metaParts = [
                target.kind === 'school' ? '本校食堂' : '周边食堂',
                target.location,
                target.specialty,
            ].filter(Boolean);
            $('#review-canteen-meta').textContent = metaParts.join(' · ');
            updateStarsDisplay();

            // 首次显示时注入 uploader（只注入一次，避免重复）
            if (!canteenState.reviewUploader) {
                const host = document.createElement('div');
                host.id = 'review-uploader-host';
                $('#review-text').after(host);
                canteenState.reviewUploader = createImageUploader();
                host.appendChild(canteenState.reviewUploader.element);
            } else if (canteenState.reviewUploader.clear) {
                canteenState.reviewUploader.clear();
            }

            const listBox2 = $('#review-list');
            listBox2.innerHTML = '';
            if (!target.reviews.length) {
                listBox2.innerHTML = `<div class="review-empty">还没有评价，来做第一个吧。</div>`;
            } else {
                target.reviews.slice().reverse().forEach(r => {
                    const item = document.createElement('div');
                    item.className = 'review-item';
                    const stars = '★'.repeat(r.rating) + '☆'.repeat(5 - r.rating);
                    const time = new Date(r.time * 1000);
                    const timeStr = `${time.getMonth()+1}/${time.getDate()} ${time.getHours().toString().padStart(2,'0')}:${time.getMinutes().toString().padStart(2,'0')}`;
                    const imagesHtml = (r.images && r.images.length)
                        ? `<div class="review-images">${r.images.map((src,i) => `<img src="${src}" alt="" data-src="${src}" data-i="${i}">`).join('')}</div>`
                        : '';
                    // 仅用户自己提交的评论（source==='user'）显示删除按钮
                    const showDelBtn = (r.source === 'user');
                    item.innerHTML = `
                        <div class="review-head">
                            <span class="review-rating">${stars}</span>
                            <span class="review-time">${timeStr}</span>
                            ${showDelBtn ? `<span class="review-delete-btn" data-cid="${target.cid}" data-review-id="${r.rid}">删除</span>` : ''}
                        </div>
                        ${r.text ? `<div class="review-body">${escapeHtml(r.text)}</div>` : ''}
                        ${imagesHtml}
                    `;
                    if (r.images && r.images.length) {
                        item.querySelectorAll('.review-images img').forEach(thumb => {
                            thumb.onclick = (e) => {
                                e.stopPropagation();
                                openLightbox(r.images, parseInt(thumb.dataset.i));
                            };
                        });
                    }
                    listBox2.appendChild(item);
                });
            }
        } else {
            panel.style.display = 'none';
        }
    } else {
        panel.style.display = 'none';
    }

    // --- 模块 4：跨校美食（可点击卡片 + 评分摘要） ---
    const crossBox = $('#cross-list');
    crossBox.innerHTML = '';
    (d.cross_foods || []).forEach(f => {
        const starsHtml = f.review_count
            ? `${'★'.repeat(Math.round(f.avg_rating))}${'☆'.repeat(5 - Math.round(f.avg_rating))}
               <span class="cross-rating-num">${f.avg_rating.toFixed(1)} · ${f.review_count} 条</span>`
            : '<span class="cross-no-rating">暂无评价</span>';
        const div = document.createElement('div');
        div.className = 'cross-item';
        div.innerHTML = `
            <button class="cross-del" data-fid="${f.fid}" title="删除这条美食参考" aria-label="删除">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <polyline points="3 6 5 6 21 6"/>
                    <path d="M19 6l-1 14a2 2 0 01-2 2H8a2 2 0 01-2-2L5 6"/>
                    <path d="M10 11v6M14 11v6"/>
                    <path d="M9 6V4a2 2 0 012-2h2a2 2 0 012 2v2"/>
                </svg>
            </button>
            <div class="cross-school">${escapeHtml(f.school)}${f.user_added ? ' · 自加' : ''}</div>
            <div class="cross-dish">${escapeHtml(f.dish)}</div>
            ${f.intro ? `<div class="cross-intro">${escapeHtml(f.intro)}</div>` : ''}
            <div class="cross-rating">${starsHtml}</div>
        `;
        // 点击卡片 → 打开详情弹窗（删除按钮除外）
        div.addEventListener('click', (e) => {
            if (e.target.classList.contains('cross-del') || e.target.closest('.cross-del')) return;
            openCrossDetail(f.fid);
        });
        const delBtn = div.querySelector('.cross-del');
        delBtn.onclick = (e) => {
            e.stopPropagation();
            openCrossDeleteConfirm(f, delBtn);
        };
        crossBox.appendChild(div);
    });
}

// ============ 跨校美食删除确认 ============
let _pendingCrossDelete = null;

function openCrossDeleteConfirm(item, btn) {
    _pendingCrossDelete = { fid: item.fid, dish: item.dish };
    let modal = $('#cross-delete-modal');
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'cross-delete-modal';
        modal.className = 'modal-overlay';
        document.body.appendChild(modal);
        modal.addEventListener('click', (e) => { if (e.target === modal) closeCrossDeleteConfirm(); });
    }
    modal.style.display = 'flex';
    modal.innerHTML = `
        <div class="modal" style="width:420px;">
            <h3>确认删除</h3>
            <p style="color:var(--text-sub);font-size:14px;line-height:1.6;margin:12px 0 20px;">
                确定删除「<b>${escapeHtml(item.dish)}</b>」这条美食参考吗？<br>
                对应的评价与图片也会一并删除，无法恢复。
            </p>
            <div class="action-row" style="justify-content:flex-end;gap:8px;">
                <button class="btn-soft" id="cross-delete-cancel">取消</button>
                <button class="btn-danger" id="cross-delete-confirm">确认删除</button>
            </div>
        </div>
    `;
    $('#cross-delete-cancel').onclick = closeCrossDeleteConfirm;
    $('#cross-delete-confirm').onclick = async () => {
        const fid = _pendingCrossDelete?.fid;
        if (!fid) return;
        const confirmBtn = $('#cross-delete-confirm');
        confirmBtn.disabled = true;
        confirmBtn.textContent = '删除中…';
        if (btn) btn.disabled = true;
        try {
            const res = await API.CROSS_DEL(fid);
            if (res.error) { showToast(res.error); return; }
            showToast('已删除');
            closeCrossDeleteConfirm();
            await refreshAll();
            renderCanteenPage();
        } finally {
            if (btn) btn.disabled = false;
        }
    };
}

function closeCrossDeleteConfirm() {
    const modal = $('#cross-delete-modal');
    if (modal) modal.style.display = 'none';
    _pendingCrossDelete = null;
}

// ============ 跨校美食详情弹窗 ============
function openCrossDetail(fid) {
    const item = state.data?.cross_foods?.find(f => f.fid === fid);
    if (!item) return;

    const ratings = (item.reviews || []).map(r => r.rating).filter(x => 1 <= x && x <= 5);
    const avg = ratings.length ? (ratings.reduce((a,b)=>a+b,0)/ratings.length) : 0;
    const roundedStars = Math.round(avg);

    // 惰性创建 modal
    let modal = $('#cross-detail-modal');
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'cross-detail-modal';
        modal.className = 'modal-overlay';
        document.body.appendChild(modal);
        modal.addEventListener('click', (e) => {
            if (e.target === modal) closeCrossDetail();
        });
    }
    modal.style.display = 'flex';
    modal.innerHTML = `
        <div class="modal cross-detail-modal" style="width:560px;max-height:85vh;display:flex;flex-direction:column;">
            <div class="cross-detail-head">
                <div class="cross-detail-title-group">
                    <div class="cross-detail-school">${escapeHtml(item.school)}</div>
                    <h3 class="cross-detail-dish">${escapeHtml(item.dish)}</h3>
                </div>
                <button class="cross-detail-close" id="cross-detail-close-btn" title="关闭">×</button>
            </div>

            <div class="cross-detail-body" style="flex:1;overflow-y:auto;">
                <div class="cross-detail-intro">${escapeHtml(item.intro || '')}</div>

                <!-- 综合评分 -->
                <div class="cross-detail-rating-block">
                    <span class="cross-detail-label">综合评分</span>
                    <span class="cross-detail-stars">${'★'.repeat(roundedStars)}${'☆'.repeat(5-roundedStars)}</span>
                    <span class="cross-detail-avg">${avg ? avg.toFixed(1) : '暂无'}分</span>
                    <span class="cross-detail-count">${ratings.length} 条评价</span>
                </div>

                <!-- 提交评价 -->
                <div class="cross-detail-submit">
                    <div class="star-row cross-star-row" id="cross-star-row">
                        <span class="star" data-star="1">★</span>
                        <span class="star" data-star="2">★</span>
                        <span class="star" data-star="3">★</span>
                        <span class="star" data-star="4">★</span>
                        <span class="star" data-star="5">★</span>
                        <span class="star-tip" id="cross-star-tip">点击星星评分</span>
                    </div>
                    <textarea id="cross-review-text" rows="2" placeholder="写几句你的感受（可填）"></textarea>
                    <div id="cross-review-uploader"></div>
                    <button class="btn-primary" id="cross-review-submit">提交评价</button>
                </div>

                <!-- 评价列表 -->
                <h4 class="review-list-title">全部评价（${ratings.length}）</h4>
                <div id="cross-review-list" class="cross-review-list"></div>
            </div>
        </div>
    `;

    // 注入 uploader
    const crossUploader = createImageUploader();
    $('#cross-review-uploader').appendChild(crossUploader.element);

    // 评价列表（倒序）
    const listBox = $('#cross-review-list');
    listBox.innerHTML = '';
    const sortedReviews = (item.reviews || []).slice().reverse();
    if (!sortedReviews.length) {
        listBox.innerHTML = `<div class="review-empty">还没有评价，来做第一个吧。</div>`;
    } else {
        sortedReviews.slice(0, 50).forEach(r => {
            const div = document.createElement('div');
            div.className = 'review-item';
            const stars = '★'.repeat(r.rating) + '☆'.repeat(5 - r.rating);
            const time = new Date(r.time * 1000);
            const timeStr = `${time.getMonth()+1}/${time.getDate()} ${time.getHours().toString().padStart(2,'0')}:${time.getMinutes().toString().padStart(2,'0')}`;
            const imagesHtml = (r.images && r.images.length)
                ? `<div class="review-images">${r.images.map((src,i) => `<img src="${src}" alt="" data-src="${src}" data-i="${i}">`).join('')}</div>`
                : '';
            const showDelBtn = (r.source === 'user');
            div.innerHTML = `
                <div class="review-head">
                    <span class="review-rating">${stars}</span>
                    <span class="review-time">${timeStr}</span>
                    ${showDelBtn ? `<span class="review-delete-btn" data-fid="${item.fid}" data-review-id="${r.rid}">删除</span>` : ''}
                </div>
                ${r.text ? `<div class="review-body">${escapeHtml(r.text)}</div>` : ''}
                ${imagesHtml}
            `;
            // 点击缩略图 → 大图查看
            if (r.images && r.images.length) {
                div.querySelectorAll('.review-images img').forEach(thumb => {
                    thumb.onclick = (e) => {
                        e.stopPropagation();
                        openLightbox(r.images, parseInt(thumb.dataset.i));
                    };
                });
            }
            listBox.appendChild(div);
        });
    }

    // 关闭
    $('#cross-detail-close-btn').onclick = closeCrossDetail;

    // 星星交互
    let chosenStar = 0;
    const starRow = $('#cross-star-row');
    const tipEl = $('#cross-star-tip');
    const updateCrossStars = () => {
        $$('#cross-star-row .star').forEach((s, i) => s.classList.toggle('active', i < chosenStar));
        tipEl.textContent = chosenStar ? `${chosenStar} 星 · ${['很差','一般','还行','不错','很棒'][chosenStar-1]}` : '点击星星评分';
    };
    $$('#cross-star-row .star').forEach(star => {
        star.addEventListener('click', () => { chosenStar = parseInt(star.dataset.star); updateCrossStars(); });
        star.addEventListener('mouseenter', () => {
            const n = parseInt(star.dataset.star);
            $$('#cross-star-row .star').forEach((s, i) => s.classList.toggle('active', i < n));
        });
    });
    starRow.addEventListener('mouseleave', updateCrossStars);

    // 提交
    const submitBtn = $('#cross-review-submit');
    submitBtn.onclick = async () => {
        if (!chosenStar) { showToast('先打星'); return; }
        const text = $('#cross-review-text').value.trim();
        const hit = checkBannedText(text);
        if (hit) { showToast(`内容包含违规词汇「${hit}」，请修改后再提交`); return; }
        const images = crossUploader.getImages();
        submitBtn.disabled = true;
        submitBtn.textContent = '提交中…';
        try {
            const res = await API.CROSS_REVIEW({fid: fid, rating: chosenStar, text, images});
            if (res.error) { showToast(res.error); return; }
            showToast('评价已提交');
            closeCrossDetail();
            await refreshAll();
            renderCanteenPage();
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = '提交评价';
        }
    };
}

function closeCrossDetail() {
    const modal = $('#cross-detail-modal');
    if (modal) modal.style.display = 'none';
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
                    <button class="script-copy copy-btn" data-text="${escapeHtml(m.script)}">复制</button>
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

// ============ 复制功能（事件委托，零内联 onclick） ============
document.addEventListener('click', function (e) {
    if (!e.target.classList.contains('copy-btn')) {
        return;
    }

    var copyBtn = e.target;
    var targetText = copyBtn.getAttribute('data-text') || '';

    if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(targetText).then(function () {
            showCopyFeedback(copyBtn);
        }).catch(function () {
            fallbackCopy(targetText, copyBtn);
        });
    } else {
        fallbackCopy(targetText, copyBtn);
    }
});

function fallbackCopy(text, btn) {
    var tempInput = document.createElement('textarea');
    tempInput.value = text;
    tempInput.style.position = 'fixed';
    tempInput.style.left = '-9999px';
    tempInput.style.top = '-9999px';
    tempInput.style.opacity = '0';
    document.body.appendChild(tempInput);
    tempInput.select();

    try {
        document.execCommand('copy');
        showCopyFeedback(btn);
    } catch (err) {
        console.error('复制操作失败：', err);
    }

    document.body.removeChild(tempInput);
}

function showCopyFeedback(btn) {
    var originalText = btn.innerText;
    btn.innerText = '已复制';
    setTimeout(function () {
        btn.innerText = originalText;
    }, 2000);
}


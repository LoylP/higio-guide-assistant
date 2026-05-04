import re
import hashlib
import streamlit as st
from streamlit_cookies_controller import CookieController
from assistant.guide_chat import GuideChatService

# ─── PAGE CONFIG ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="HigioCloud Assistant",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ─── COOKIE CONTROLLER (phải khởi tạo sớm, trước mọi render) ──────────────────
cookies = CookieController()

# ─── GLOBAL CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

:root {
    --bg-page:        #f0f4f0;
    --bg-card:        #ffffff;
    --bg-input:       #ffffff;
    --border:         #d4e4d4;
    --border-focus:   #2d7d52;
    --accent:         #2d7d52;
    --accent-light:   #e6f4ed;
    --accent-mid:     #4caf82;
    --accent-dark:    #1a5438;
    --text-primary:   #1a2e1a;
    --text-secondary: #3d5e44;
    --text-muted:     #7a9882;
    --danger:         #dc2626;
    --danger-light:   #fff5f5;
    --shadow-sm:      0 1px 3px rgba(45,125,82,0.07), 0 1px 2px rgba(0,0,0,0.04);
    --shadow-md:      0 4px 16px rgba(45,125,82,0.10), 0 2px 6px rgba(0,0,0,0.05);
    --shadow-lg:      0 12px 40px rgba(45,125,82,0.14), 0 4px 12px rgba(0,0,0,0.07);
    --radius-sm:      8px;
    --radius-md:      14px;
    --radius-lg:      20px;
}

*, *::before, *::after { box-sizing: border-box; }

html, body, [data-testid="stAppViewContainer"] {
    background: var(--bg-page) !important;
    font-family: 'Be Vietnam Pro', sans-serif !important;
    color: var(--text-primary) !important;
}

[data-testid="stAppViewContainer"] {
    background:
        radial-gradient(ellipse 70% 50% at 5% 15%, rgba(45,125,82,0.08) 0%, transparent 55%),
        radial-gradient(ellipse 55% 40% at 95% 85%, rgba(76,175,130,0.07) 0%, transparent 50%),
        var(--bg-page) !important;
}

#MainMenu, footer, header,
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="collapsedControl"],
[data-testid="stSidebar"] { display: none !important; }

section.main > div { padding: 0 !important; max-width: 100% !important; }

@keyframes fadeSlideUp {
    from { opacity:0; transform:translateY(20px); }
    to   { opacity:1; transform:translateY(0); }
}
@keyframes msgIn {
    from { opacity:0; transform:translateY(8px); }
    to   { opacity:1; transform:translateY(0); }
}
@keyframes pulse-ring {
    0%,100% { box-shadow: 0 4px 20px rgba(45,125,82,0.2),  0 0 0 0   rgba(45,125,82,0); }
    50%      { box-shadow: 0 4px 24px rgba(45,125,82,0.28), 0 0 0 10px rgba(45,125,82,0.06); }
}
@keyframes spin { to { transform: rotate(360deg); } }
@keyframes typing-dot {
    0%,80%,100% { transform:scale(0.55); opacity:0.35; }
    40%         { transform:scale(1);    opacity:1; }
}

/* ── LOGIN ── */
.login-card {
    background: var(--bg-card); border: 1px solid var(--border);
    border-radius: var(--radius-lg); padding: 2.75rem 2.5rem 2.5rem;
    width: 100%; box-shadow: var(--shadow-lg);
    animation: fadeSlideUp 0.45s ease both; margin-top: 4rem;
}
.login-logo { display:flex; align-items:center; gap:10px; margin-bottom:1.75rem; }
.login-logo-icon {
    width:42px; height:42px;
    background: linear-gradient(135deg, var(--accent), var(--accent-mid));
    border-radius:11px; display:flex; align-items:center; justify-content:center;
    font-size:18px; box-shadow:0 4px 14px rgba(45,125,82,0.28);
}
.login-logo-text { font-size:1.2rem; font-weight:700; color:var(--accent-dark); letter-spacing:-0.02em; }
.login-title { font-size:1.65rem; font-weight:700; color:var(--text-primary); margin-bottom:0.3rem; letter-spacing:-0.03em; }
.login-subtitle { font-size:0.84rem; color:var(--text-muted); margin-bottom:1.75rem; line-height:1.5; }
.login-error {
    background: var(--danger-light); border:1px solid #fecaca;
    border-radius:var(--radius-sm); padding:0.65rem 0.9rem;
    color:var(--danger); font-size:0.84rem; margin-bottom:1rem;
}
.remember-label { font-size:0.82rem; color:var(--text-muted); }

[data-testid="stTextInput"] input {
    background: var(--bg-input) !important; border: 1.5px solid var(--border) !important;
    border-radius: var(--radius-sm) !important; color: var(--text-primary) !important;
    font-family: 'Be Vietnam Pro', sans-serif !important; font-size: 0.9rem !important;
    transition: border-color 0.2s, box-shadow 0.2s;
}
[data-testid="stTextInput"] input::placeholder { color:#aec0b0 !important; }
[data-testid="stTextInput"] input:focus {
    border-color: var(--border-focus) !important;
    box-shadow: 0 0 0 3px rgba(45,125,82,0.12) !important; outline: none !important;
}
[data-testid="stTextInput"] label {
    color: var(--text-secondary) !important; font-size: 0.78rem !important;
    font-weight:600 !important; letter-spacing:0.05em !important;
    font-family: 'Be Vietnam Pro', sans-serif !important;
}

/* ── TOPBAR ── */
.topbar-brand { display:flex; align-items:center; gap:8px; padding:8px 0; }
.topbar-icon {
    width:32px; height:32px;
    background: linear-gradient(135deg, var(--accent), var(--accent-mid));
    border-radius:8px; display:flex; align-items:center; justify-content:center;
    font-size:14px; box-shadow:0 2px 8px rgba(45,125,82,0.22); flex-shrink:0;
}
.topbar-name { font-size:0.95rem; font-weight:700; color:var(--text-primary); letter-spacing:-0.02em; }
.topbar-badge {
    font-size:0.6rem; font-weight:700; background:var(--accent-light);
    color:var(--accent); border:1px solid rgba(45,125,82,0.22); border-radius:99px;
    padding:1px 7px; letter-spacing:0.07em; vertical-align:middle; margin-left:2px;
}
.user-pill {
    display:inline-flex; align-items:center; gap:6px;
    padding:4px 10px 4px 4px; background:var(--accent-light);
    border:1px solid rgba(45,125,82,0.18); border-radius:99px; margin-top:4px;
}
.user-avatar {
    width:26px; height:26px; border-radius:50%;
    background: linear-gradient(135deg, var(--accent), #6dbf96);
    display:flex; align-items:center; justify-content:center;
    font-size:0.65rem; font-weight:700; color:white; flex-shrink:0;
}
.user-email {
    font-size:0.74rem; color:var(--accent-dark); font-weight:500;
    max-width:160px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;
}
.divider { height:1px; background:var(--border); margin-bottom:1rem; }

/* ── BUTTONS ── */
.stButton > button {
    font-family: 'Be Vietnam Pro', sans-serif !important; font-weight: 600 !important;
    border-radius: var(--radius-sm) !important; border: 1.5px solid var(--border) !important;
    background: var(--bg-card) !important; color: var(--text-secondary) !important;
    transition: all 0.18s ease !important; font-size: 0.83rem !important;
    box-shadow: var(--shadow-sm) !important;
}
.stButton > button:hover {
    background: var(--accent-light) !important; border-color: rgba(45,125,82,0.4) !important;
    color: var(--accent-dark) !important; transform: translateY(-1px) !important;
    box-shadow: var(--shadow-md) !important;
}
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, var(--accent), var(--accent-mid)) !important;
    border: none !important; color: white !important;
    box-shadow: 0 4px 14px rgba(45,125,82,0.3) !important;
    font-size: 0.9rem !important; width:100%;
}
.stButton > button[kind="primary"]:hover {
    box-shadow: 0 6px 20px rgba(45,125,82,0.4) !important; transform: translateY(-2px) !important;
}
.stop-btn-wrap .stButton > button {
    background: #fff0f0 !important; border: 1.5px solid #fca5a5 !important;
    color: var(--danger) !important; font-size: 0.82rem !important;
    padding: 0.4rem 1rem !important; border-radius: 99px !important; box-shadow: none !important;
}
.stop-btn-wrap .stButton > button:hover {
    background: #fee2e2 !important; border-color: var(--danger) !important; transform: none !important;
}

/* ── WELCOME ── */
.welcome-screen {
    display:flex; flex-direction:column; align-items:center; text-align:center;
    padding:2.5rem 1.5rem 1.5rem; animation: fadeSlideUp 0.5s ease both;
}
.welcome-orb {
    width:66px; height:66px;
    background: linear-gradient(135deg, var(--accent), var(--accent-mid));
    border-radius:50%; display:flex; align-items:center; justify-content:center;
    font-size:1.8rem; margin-bottom:1.2rem;
    box-shadow:0 4px 20px rgba(45,125,82,0.25); animation: pulse-ring 3.5s ease-in-out infinite;
}
.welcome-title { font-size:1.55rem; font-weight:700; color:var(--text-primary); margin-bottom:0.4rem; letter-spacing:-0.03em; }
.welcome-sub { font-size:0.875rem; color:var(--text-muted); max-width:380px; line-height:1.65; margin-bottom:2rem; }
.sug-label { font-size:0.72rem; font-weight:700; color:var(--text-muted); letter-spacing:0.08em; text-transform:uppercase; margin-bottom:0.75rem; }

/* ── CHAT MESSAGES ── */
[data-testid="stChatMessage"] {
    background: transparent !important; border:none !important;
    padding:0.2rem 0 !important; max-width:820px !important;
    margin:0 auto !important; animation: msgIn 0.22s ease both;
}
[data-testid="stChatMessage"] p {
    color: var(--text-primary) !important; font-size:0.875rem !important;
    line-height:1.68 !important; font-family:'Be Vietnam Pro', sans-serif !important;
}
[data-testid="stChatMessage"] li { color: var(--text-primary) !important; font-size:0.875rem !important; line-height:1.68 !important; }
[data-testid="stChatMessage"] h1,
[data-testid="stChatMessage"] h2,
[data-testid="stChatMessage"] h3 { color: var(--text-primary) !important; font-family:'Be Vietnam Pro', sans-serif !important; }
[data-testid="stChatMessage"] code {
    font-family:'JetBrains Mono', monospace !important; font-size:0.8rem !important;
    background:#e4f2ea !important; padding:2px 6px !important;
    border-radius:5px !important; color:var(--accent-dark) !important;
}
[data-testid="stChatMessage"] pre {
    background:#f3f8f5 !important; border:1px solid var(--border) !important;
    border-radius:var(--radius-sm) !important; padding:1rem !important;
}
[data-testid="stChatMessage"] pre code { background:transparent !important; padding:0 !important; color:var(--text-primary) !important; }
[data-testid="chatAvatarIcon-assistant"],
[data-testid="chatAvatarIcon-user"] {
    background: var(--accent-light) !important; border: 1.5px solid rgba(45,125,82,0.2) !important; color: var(--accent) !important;
}

/* ── CHAT INPUT ── */
/* Streamlit always renders chat_input at page bottom regardless of columns.
   We style it once and hide any duplicate via nth-of-type. */
[data-testid="stChatInput"] {
    border-radius: var(--radius-md) !important; background: var(--bg-input) !important;
    border: 1.5px solid var(--border) !important; box-shadow: var(--shadow-sm) !important;
    max-width: 820px !important; margin: 0 auto !important;
    transition: border-color 0.2s, box-shadow 0.2s;
}
[data-testid="stChatInput"]:focus-within {
    border-color: var(--border-focus) !important;
    box-shadow: 0 0 0 3px rgba(45,125,82,0.1), var(--shadow-sm) !important;
}
[data-testid="stChatInput"] textarea {
    font-family: 'Be Vietnam Pro', sans-serif !important; font-size: 0.9rem !important;
    color: #374151 !important; background: transparent !important; caret-color: var(--accent) !important;
}
[data-testid="stChatInput"] textarea::placeholder { color: #aec0b0 !important; }
[data-testid="stChatInput"] button { background: var(--accent) !important; border-radius:8px !important; color: white !important; border:none !important; }

/* Hide the ghost/second chat input that appears when inside columns */
.stChatFloatingInputContainer ~ .stChatFloatingInputContainer { display: none !important; }
div[data-testid="stBottom"] ~ div[data-testid="stBottom"] { display: none !important; }

/* ── LOADING ── */
.typing-indicator {
    display:inline-flex; align-items:center; gap:8px; padding:0.65rem 1rem;
    background:var(--bg-card); border:1px solid var(--border);
    border-radius:var(--radius-md); border-bottom-left-radius:4px;
    box-shadow:var(--shadow-sm); animation: msgIn 0.2s ease both;
}
.typing-spinner {
    width:15px; height:15px; border:2px solid var(--border); border-top-color:var(--accent);
    border-radius:50%; animation:spin 0.7s linear infinite; flex-shrink:0;
}
.typing-text { font-size:0.82rem; color:var(--text-muted); font-style:italic; }
.typing-dots { display:flex; gap:3px; align-items:center; }
.typing-dots span { width:5px; height:5px; border-radius:50%; background:var(--accent-mid); display:inline-block; }
.typing-dots span:nth-child(1) { animation: typing-dot 1.2s ease infinite 0s; }
.typing-dots span:nth-child(2) { animation: typing-dot 1.2s ease infinite 0.2s; }
.typing-dots span:nth-child(3) { animation: typing-dot 1.2s ease infinite 0.4s; }

.input-hint { text-align:center; font-size:0.7rem; color:#999; margin-top:0.4rem; letter-spacing:0.02em; }

::-webkit-scrollbar { width:5px; }
::-webkit-scrollbar-track { background:transparent; }
::-webkit-scrollbar-thumb { background:#c4d9c8; border-radius:9px; }
::-webkit-scrollbar-thumb:hover { background:#a8c4ae; }

[data-testid="stImage"] img { border-radius:var(--radius-sm); border:1px solid var(--border); box-shadow:var(--shadow-sm); }
[data-testid="stImage"] figcaption { font-size:0.73rem !important; color:var(--text-muted) !important; font-family:'JetBrains Mono', monospace !important; text-align:center; }
</style>
""", unsafe_allow_html=True)


# ─── CONSTANTS ──────────────────────────────────────────────────────────────────
VALID_CREDENTIALS = {"pmc@fpt.com": "123456@pmc"}
COOKIE_NAME = "higio_auth"
COOKIE_MAX_AGE = 60 * 60 * 24 * 1 

SUGGESTIONS = [
    {"icon": "🖥️", "text": "Hướng dẫn tạo máy ảo trên HigioCloud"},
    {"icon": "🔒", "text": "Cách cấu hình Security Group"},
    {"icon": "💾", "text": "Quản lý Object Storage (S3)"},
    {"icon": "🌐", "text": "Thiết lập VPC và Subnet"},
    {"icon": "📊", "text": "Theo dõi tài nguyên với Monitoring"},
    {"icon": "🔑", "text": "Tạo và quản lý SSH Key Pair"},
]


# ─── AUTH HELPERS ────────────────────────────────────────────────────────────────
def _make_token(email: str) -> str:
    """Simple token: sha256(email + secret). Không dùng JWT để tránh dependency."""
    secret = "higio_secret_2025"
    return hashlib.sha256(f"{email}:{secret}".encode()).hexdigest()


def _verify_token(token: str) -> str | None:
    """Trả về email nếu token hợp lệ, else None."""
    for email in VALID_CREDENTIALS:
        if _make_token(email) == token:
            return email
    return None


def do_login(email: str, password: str) -> bool:
    if VALID_CREDENTIALS.get(email.strip()) == password:
        st.query_params["user"] = email.strip() # Lưu vào URL
        return True
    return False


def save_auth_cookie(email: str):
    cookies.set(COOKIE_NAME, _make_token(email), max_age=COOKIE_MAX_AGE)


def clear_auth_cookie():
    cookies.remove(COOKIE_NAME)


def check_cookie_login() -> str | None:
    """Đọc cookie, trả về email nếu hợp lệ."""
    try:
        token = cookies.get(COOKIE_NAME)
        if token:
            return _verify_token(token)
    except Exception:
        pass
    return None


# ─── SESSION HELPERS ─────────────────────────────────────────────────────────────
def init_session():
    defaults = {
        "logged_in": False,
        "login_email": "",
        "messages": [],
        "assistant": None,
        "login_error": "",
        "is_loading": False,
        "pending_query": None,
        "cookie_checked": False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def do_logout():
    st.query_params.clear()
    st.session_state.logged_in = False
    st.session_state.messages = []


def new_chat():
    st.session_state.messages = []
    st.session_state.is_loading = False
    st.session_state.pending_query = None


def stop_loading():
    if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
        st.session_state.messages.pop()
    st.session_state.is_loading = False
    st.session_state.pending_query = None


# ─── RENDER HELPERS ──────────────────────────────────────────────────────────────
def render_mixed_content(content: str, images: list[dict]) -> None:
    image_map = {item["relative_path"]: item for item in images}
    lines = content.splitlines()
    text_buffer = []
    pattern = re.compile(
        r"^\s*\(?-?\s*([A-Za-z0-9_\-./]+)\s+\|\s+exists=(True|False)\)?\s*$"
    )

    def flush():
        nonlocal text_buffer
        if text_buffer:
            block = "\n".join(text_buffer).strip()
            if block:
                st.markdown(block)
            text_buffer = []

    for line in lines:
        m = pattern.match(line)
        if m:
            flush()
            rel = m.group(1).strip()
            exists = m.group(2) == "True"
            item = image_map.get(rel)
            if item and exists and item.get("absolute_path"):
                st.image(item["absolute_path"], caption=rel, use_container_width=True)
            else:
                st.caption(f"⚠️ Không tìm thấy tệp: {rel}")
        else:
            text_buffer.append(line)
    flush()


# ─── LOGIN PAGE ──────────────────────────────────────────────────────────────────
def page_login():
    _, col_form, _ = st.columns([1, 2, 1])
    with col_form:
        st.markdown("""
        <div class="login-card">
            <div class="login-logo">
                <div class="login-logo-icon">☁️</div>
                <div class="login-logo-text">HigioCloud</div>
            </div>
            <div class="login-title">Đăng nhập</div>
            <div class="login-subtitle">Truy cập hệ thống hỗ trợ hướng dẫn sử dụng HigioCloud</div>
        </div>
        """, unsafe_allow_html=True)

        if st.session_state.login_error:
            st.markdown(
                f'<div class="login-error">⚠️ {st.session_state.login_error}</div>',
                unsafe_allow_html=True,
            )

        email    = st.text_input("EMAIL",    placeholder="your@email.com", key="input_email")
        password = st.text_input("MẬT KHẨU", placeholder="••••••••••", type="password", key="input_password")

        st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)

        if st.button("Đăng nhập →", type="primary", key="btn_login"):
            if not email or not password:
                st.session_state.login_error = "Vui lòng nhập đầy đủ email và mật khẩu."
                st.rerun()
            elif do_login(email, password):
                st.session_state.logged_in   = True
                st.session_state.login_email = email.strip()
                st.session_state.login_error = ""
                if st.session_state.assistant is None:
                    st.session_state.assistant = GuideChatService()
                st.rerun()
            else:
                st.session_state.login_error = "Email hoặc mật khẩu không đúng."
                st.rerun()


# ─── CHAT PAGE ───────────────────────────────────────────────────────────────────
def page_chat():
    user_initials = "".join(
        p[0].upper()
        for p in st.session_state.login_email.split("@")[0].split(".")[:2]
    ) or "U"

    # ── TOPBAR ──
    col_brand, _, col_actions = st.columns([4, 2, 4])
    with col_brand:
        st.markdown(f"""
        <div class="topbar-brand">
            <div class="topbar-icon">☁️</div>
            <span class="topbar-name">HigioCloud Assistant</span>
            <span class="topbar-badge">BETA</span>
        </div>
        """, unsafe_allow_html=True)
    with col_actions:
        ca, cb, cc = st.columns([3, 4, 2])
        with ca:
            if st.button("✦ Chat mới", key="btn_new", use_container_width=True):
                new_chat(); st.rerun()
        with cb:
            st.markdown(
                f'<div class="user-pill">'
                f'<div class="user-avatar">{user_initials}</div>'
                f'<span class="user-email">{st.session_state.login_email}</span>'
                f'</div>', unsafe_allow_html=True,
            )
        with cc:
            if st.button("↩ Thoát", key="btn_logout", use_container_width=True):
                do_logout(); st.rerun()

    st.markdown('<div class="divider"></div>', unsafe_allow_html=True)

    # ── WELCOME + SUGGESTIONS ──
    if not st.session_state.messages and not st.session_state.is_loading:
        st.markdown("""
        <div class="welcome-screen">
            <div class="welcome-orb">☁️</div>
            <div class="welcome-title">Xin chào! Tôi có thể giúp gì?</div>
            <div class="welcome-sub">
                Hỏi bất cứ điều gì về HigioCloud — tạo máy ảo, quản lý lưu trữ,
                cấu hình mạng, bảo mật và giám sát hệ thống.
            </div>
            <div class="sug-label">Câu hỏi gợi ý</div>
        </div>
        """, unsafe_allow_html=True)

        _, mid, _ = st.columns([1, 6, 1])
        with mid:
            cols = st.columns(3)
            for i, s in enumerate(SUGGESTIONS):
                with cols[i % 3]:
                    if st.button(f"{s['icon']}  {s['text']}", key=f"sug_{i}", use_container_width=True):
                        st.session_state.pending_query = s["text"]
                        st.session_state.is_loading    = True
                        st.rerun()
        st.markdown("<br>", unsafe_allow_html=True)

    # ── MESSAGES + LOADING ──
    # Không dùng st.columns() quanh đây để tránh render chat_input lần 2
    st.markdown('<div style="max-width:860px;margin:0 auto;padding:0 1rem;">', unsafe_allow_html=True)

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"], avatar="☁️" if msg["role"] == "assistant" else "🧑"):
            if msg["role"] == "assistant":
                render_mixed_content(msg["content"], msg.get("images", []))
            else:
                st.markdown(msg["content"])

    if st.session_state.is_loading:
        with st.chat_message("assistant", avatar="☁️"):
            left, right = st.columns([6, 2])
            with left:
                st.markdown("""
                <div class="typing-indicator">
                    <div class="typing-spinner"></div>
                    <span class="typing-text">Đang tìm kiếm hướng dẫn</span>
                    <div class="typing-dots"><span></span><span></span><span></span></div>
                </div>
                """, unsafe_allow_html=True)
            with right:
                st.markdown('<div class="stop-btn-wrap">', unsafe_allow_html=True)
                if st.button("✕ Stop", key="btn_stop"):
                    stop_loading(); st.rerun()
                st.markdown('</div>', unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)

    # ── CHAT INPUT — gọi đúng 1 lần, NGOÀI mọi st.columns() ──
    query = st.chat_input(
        "Nhập câu hỏi về HigioCloud…" if not st.session_state.is_loading else "⏳ Đang xử lý…",
        key="chat_input",
        disabled=st.session_state.is_loading,
    )

    if query and not st.session_state.is_loading:
        st.session_state.pending_query = query
        st.session_state.is_loading    = True
        st.rerun()

    if st.session_state.is_loading and st.session_state.pending_query:
        text = st.session_state.pending_query
        st.session_state.pending_query = None
        st.session_state.messages.append({"role": "user", "content": text})
        _call_assistant()
        st.session_state.is_loading = False
        st.rerun()


def _call_assistant():
    query  = st.session_state.messages[-1]["content"]
    result = st.session_state.assistant.answer(query)
    if result.get("ok"):
        content = result["rendered"]
        images  = result.get("images", [])
    else:
        content = result.get("message", "Đã xảy ra lỗi không xác định.")
        sug     = result.get("suggestions", [])
        if sug:
            content += "\n\n**Gợi ý gần nhất:**\n"
            for s in sug:
                content += f"- {s['service_name']} (`{s['service_id']}`)\n"
        images = []
    st.session_state.messages.append({"role": "assistant", "content": content, "images": images})


# ─── MAIN ────────────────────────────────────────────────────────────────────────
def init_session():
    saved_email = st.query_params.get("user", "")
    is_logged = True if saved_email in VALID_CREDENTIALS else False

    defaults = {
        "logged_in": is_logged,
        "login_email": saved_email,
        "messages": [],
        "assistant": None,
        "login_error": "",
        "is_loading": False,
        "pending_query": None,
        "cookie_checked": False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v
            
    if st.session_state.logged_in and st.session_state.assistant is None:
        st.session_state.assistant = GuideChatService()

# Initialize session state FIRST
init_session()

# Auto-login từ cookie (chỉ check 1 lần mỗi session)
if not st.session_state.logged_in and not st.session_state.cookie_checked:
    st.session_state.cookie_checked = True
    email_from_cookie = check_cookie_login()
    if email_from_cookie:
        st.session_state.logged_in   = True
        st.session_state.login_email = email_from_cookie
        if st.session_state.assistant is None:
            st.session_state.assistant = GuideChatService()
        st.rerun()

if not st.session_state.logged_in:
    page_login()
else:
    page_chat()

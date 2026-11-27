import base64
import os
import streamlit as st
from groq import Groq
import pypdf
import docx

# --- 1. KONFIGURASI HALAMAN ---
PAGE_ICON = "hardy-profile.png" if os.path.exists("hardy-profile.png") else "✨"

st.set_page_config(
    page_title="Tanya Hardy - AI Assistant",
    page_icon=PAGE_ICON,
    layout="centered",
    initial_sidebar_state="collapsed"
)

AVATAR_AI = "hardy-profile.png" if os.path.exists("hardy-profile.png") else "https://api.iconify.design/solar:ghost-bold-duotone.svg?color=%238b5cf6"
AVATAR_USER = "https://api.iconify.design/solar:user-circle-bold-duotone.svg?color=%233b82f6"

@st.cache_data
def get_image_base64(path):
    if os.path.exists(path):
        with open(path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode()
    return None

img_data = get_image_base64("hardy-profile.png")

# --- 2. CSS MODERN ALA WEB AI & STYLING HAMBURGER/SIDEBAR ---
st.markdown("""
<style>
    /* Percantik tombol hamburger bawaan Streamlit */
    [data-testid="stSidebarCollapsedControl"] {
        background-color: rgba(139, 92, 246, 0.12);
        border: 1px solid rgba(139, 92, 246, 0.3);
        border-radius: 10px;
        padding: 4px;
        margin: 8px;
        transition: all 0.2s ease;
    }
    [data-testid="stSidebarCollapsedControl"]:hover {
        background-color: rgba(139, 92, 246, 0.25);
        transform: scale(1.05);
    }

    /* Styling Sidebar */
    [data-testid="stSidebar"] {
        border-right: 1px solid rgba(148, 163, 184, 0.15);
    }
    .sidebar-brand {
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 10px 12px;
        background: linear-gradient(135deg, rgba(59, 130, 246, 0.12), rgba(139, 92, 246, 0.12));
        border: 1px solid rgba(139, 92, 246, 0.25);
        border-radius: 14px;
        margin-bottom: 14px;
    }
    .sidebar-brand-title {
        font-size: 1.15rem;
        font-weight: 700;
        background: linear-gradient(90deg, #3b82f6, #8b5cf6);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
    }
    .sidebar-brand-sub {
        font-size: 0.78rem;
        color: #64748b;
        margin: 0;
    }
    .attachment-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: rgba(139, 92, 246, 0.12);
        border: 1px solid rgba(139, 92, 246, 0.3);
        color: #8b5cf6;
        padding: 4px 10px;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 500;
        margin-bottom: 8px;
    }

    /* Hero Section */
    .hero-container {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 12px;
        margin-top: 1rem;
        margin-bottom: 0.3rem;
    }
    .hero-title-text {
        font-size: 2.3rem;
        font-weight: 700;
        background: linear-gradient(90deg, #3b82f6, #8b5cf6);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        line-height: 1.2;
    }
    .hero-sub {
        text-align: center;
        color: #64748b;
        font-size: 0.95rem;
        margin-bottom: 1.8rem;
    }

    @keyframes pulseText {
        0% { opacity: 0.4; }
        50% { opacity: 1; }
        100% { opacity: 0.4; }
    }
    .thinking-status {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        color: #8b5cf6;
        font-weight: 500;
        font-size: 0.95rem;
        animation: pulseText 1.4s infinite ease-in-out;
    }
</style>
""", unsafe_allow_html=True)

# --- 3. FUNGSI EKSTRAKSI DOKUMEN, FOTO & DAFTAR MODEL AKTIF ---
def extract_document_text(uploaded_file):
    file_ext = uploaded_file.name.split(".")[-1].lower()
    text = ""
    try:
        if file_ext == "pdf":
            reader = pypdf.PdfReader(uploaded_file)
            for page in reader.pages:
                text += (page.extract_text() or "") + "\n"
        elif file_ext == "docx":
            doc = docx.Document(uploaded_file)
            text = "\n".join([para.text for para in doc.paragraphs])
        elif file_ext in ["txt", "csv", "md", "py", "json"]:
            text = uploaded_file.getvalue().decode("utf-8", errors="ignore")
    except Exception as e:
        return f"[Gagal membaca isi file: {str(e)}]"
    return text.strip()[:12000]

def encode_uploaded_image(uploaded_file):
    bytes_data = uploaded_file.getvalue()
    b64_str = base64.b64encode(bytes_data).decode("utf-8")
    mime_type = uploaded_file.type or "image/jpeg"
    return f"data:{mime_type};base64,{b64_str}"

@st.cache_data(ttl=300)
def get_available_groq_models(_api_key):
    """Mengambil langsung daftar model yang aktif di akun Groq agar tidak pernah error 404."""
    try:
        client = Groq(api_key=_api_key)
        models = client.models.list().data
        # Filter model khusus chat (hindari whisper/tts/guard)
        excluded = ("whisper", "tts", "guard", "safeguard", "embed")
        chat_models = [
            m.id for m in models
            if not any(ex in m.id.lower() for ex in excluded)
        ]
        # Prioritaskan model Llama / Qwen / GPT-OSS di urutan atas
        chat_models.sort(key=lambda x: (0 if "llama" in x or "qwen" in x else 1, x))
        return chat_models if chat_models else ["llama-3.1-8b-instant"]
    except Exception:
        return ["llama-3.1-8b-instant"]

# --- 4. SIDEBAR MODERN ALA WEB AI ---
api_key = None
try:
    if "GROQ_API_KEY" in st.secrets:
        api_key = st.secrets["GROQ_API_KEY"]
except Exception:
    pass

with st.sidebar:
    avatar_html = (
        f'<img src="data:image/png;base64,{img_data}" style="width:42px;height:42px;border-radius:50%;object-fit:cover;border:2px solid #8b5cf6;" />'
        if img_data else '<span style="font-size:1.8rem;">✨</span>'
    )
    st.markdown(f"""
    <div class="sidebar-brand">
        {avatar_html}
        <div>
            <p class="sidebar-brand-title">Tanya Hardy</p>
            <p class="sidebar-brand-sub">AI Assistant • Developed by Hardy</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    if st.button("➕  Obrolan Baru", use_container_width=True, type="primary"):
        st.session_state.messages = []
        st.rerun()

    st.divider()

    st.markdown("##### 🧠 Model & Konfigurasi")
    if not api_key:
        api_key = st.text_input("Groq API Key:", type="password", placeholder="gsk_...")
        st.caption("[Dapatkan API Key Gratis di Groq Console →](https://console.groq.com/)")

    available_models = get_available_groq_models(api_key) if api_key else ["llama-3.1-8b-instant"]
    selected_model = st.selectbox(
        "Pilih Model AI:",
        options=available_models,
        label_visibility="collapsed"
    )

    st.divider()
    st.caption("💡 **Tips:** Klik ikon klip **(📎)** langsung di dalam kolom chat untuk melampirkan foto atau dokumen (PDF, DOCX, TXT, CSV).")

# --- 5. SESI & TAMPILAN UTAMA ---
if "messages" not in st.session_state:
    st.session_state.messages = []

if len(st.session_state.messages) == 0:
    if img_data:
        st.markdown(
            f'''
            <div class="hero-container">
                <img src="data:image/png;base64,{img_data}" style="width: 48px; height: 48px; border-radius: 50%; object-fit: cover; border: 2px solid #8b5cf6;" />
                <span class="hero-title-text">Tanya Hardy</span>
            </div>
            ''',
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            '''
            <div class="hero-container">
                <span style="font-size: 2rem;">✨</span>
                <span class="hero-title-text">Tanya Hardy</span>
            </div>
            ''',
            unsafe_allow_html=True
        )

    st.markdown('<div class="hero-sub">Tanyakan apa saja, analisis foto, atau bedah isi dokumenmu secara instan.</div>', unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        if st.button("💡 Jelaskan cara kerja Machine Learning", use_container_width=True):
            st.session_state.temp_prompt = "Jelaskan cara kerja Machine Learning secara sederhana untuk pemula"
            st.rerun()
        if st.button("💻 Buatkan fungsi Python membaca file CSV", use_container_width=True):
            st.session_state.temp_prompt = "Buatkan fungsi Python untuk membaca dan memproses file CSV beserta penjelasannya"
            st.rerun()
    with col2:
        if st.button("✍️ Buatkan draf permohonan izin", use_container_width=True):
            st.session_state.temp_prompt = "Buatkan contoh draf surat izin resmi tidak masuk kegiatan"
            st.rerun()
        if st.button("🚀 Tips jago problem solving coding", use_container_width=True):
            st.session_state.temp_prompt = "Berikan strategi terbaik untuk melatih logika algoritma dan problem solving di programming"
            st.rerun()

# Tampilkan riwayat chat
for msg in st.session_state.messages:
    avatar = AVATAR_USER if msg["role"] == "user" else AVATAR_AI
    with st.chat_message(msg["role"], avatar=avatar):
        if msg.get("attachment_name"):
            st.markdown(f'<div class="attachment-badge">📎 {msg["attachment_name"]}</div>', unsafe_allow_html=True)
        if msg.get("image_bytes"):
            st.image(msg["image_bytes"], width=280)
        st.markdown(msg["content"])

# --- 6. INPUT CHAT DENGAN TOMBOL LAMPIRAN MENYATU (ALA CHATGPT / GEMINI) ---
chat_submission = st.chat_input(
    "Ketik pesan atau lampirkan file di sini...",
    accept_file=True,
    file_type=["png", "jpg", "jpeg", "webp", "pdf", "docx", "txt", "csv"]
)

prompt = None
uploaded_file = None

if chat_submission:
    prompt = chat_submission.text
    if chat_submission.files:
        uploaded_file = chat_submission.files[0]
        # Jika pengguna melampirkan file tanpa mengetik teks, beri prompt otomatis
        if not prompt or not prompt.strip():
            prompt = "Tolong analisis dan jelaskan isi dari file yang saya lampirkan ini."

if "temp_prompt" in st.session_state and st.session_state.temp_prompt:
    prompt = st.session_state.temp_prompt
    st.session_state.temp_prompt = None

if prompt:
    if not api_key:
        st.error("⚠️ API Key belum disetel. Klik ikon garis tiga (☰) di pojok kiri atas untuk memasukkan Groq API Key.")
    else:
        attachment_name = uploaded_file.name if uploaded_file else None
        is_image = uploaded_file and uploaded_file.type.startswith("image/")
        image_bytes = uploaded_file.getvalue() if is_image else None
        image_data_url = encode_uploaded_image(uploaded_file) if is_image else None
        doc_text = extract_document_text(uploaded_file) if (uploaded_file and not is_image) else None

        st.session_state.messages.append({
            "role": "user",
            "content": prompt,
            "attachment_name": attachment_name,
            "image_bytes": image_bytes
        })

        with st.chat_message("user", avatar=AVATAR_USER):
            if attachment_name:
                st.markdown(f'<div class="attachment-badge">📎 {attachment_name}</div>', unsafe_allow_html=True)
            if image_bytes:
                st.image(image_bytes, width=280)
            st.markdown(prompt)

        client = Groq(api_key=api_key)

        system_message = {
            "role": "system",
            "content": (
                "Kamu adalah Tanya Hardy, asisten AI cerdas serba bisa buatan Hardy. "
                "ATURAN UTAMA: Selalu gunakan dan balas dalam BAHASA INDONESIA yang natural, ramah, dan komunikatif, "
                "bahkan jika pengguna menyapa dengan kata seperti 'hallo', 'hi', atau kata sapaan lainnya. "
                "Jangan pernah membalas menggunakan bahasa asing kecuali jika pengguna secara gamblang meminta penerjemahan."
            )
        }

        history_messages = [system_message]
        for m in st.session_state.messages[-4:-1]:
            history_messages.append({"role": m["role"], "content": m["content"]})

        if is_image and image_data_url:
            # Cari model vision yang aktif di akun Groq, fallback ke model yang dipilih
            vision_candidates = [m for m in available_models if "vision" in m.lower() or "scout" in m.lower() or "maverick" in m.lower()]
            active_model = vision_candidates[0] if vision_candidates else selected_model
            current_user_msg = {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": image_data_url}}
                ]
            }
        elif doc_text:
            active_model = selected_model
            combined_prompt = (
                f"Berikut adalah isi dari dokumen '{attachment_name}' yang dilampirkan pengguna:\n"
                f"--- ISI DOKUMEN ---\n{doc_text}\n--- AKHIR DOKUMEN ---\n\n"
                f"Pertanyaan/Instruksi pengguna: {prompt}"
            )
            current_user_msg = {"role": "user", "content": combined_prompt}
        else:
            active_model = selected_model
            current_user_msg = {"role": "user", "content": prompt}

        history_messages.append(current_user_msg)

        with st.chat_message("assistant", avatar=AVATAR_AI):
            response_container = st.empty()
            response_container.markdown(
                '<div class="thinking-status">🌀 <i>Tanya Hardy sedang berpikir...</i></div>',
                unsafe_allow_html=True
            )

            try:
                completion = client.chat.completions.create(
                    model=active_model,
                    messages=history_messages,
                    max_tokens=1024,
                    stream=True
                )

                full_response = ""
                first_chunk = True

                for chunk in completion:
                    content = chunk.choices[0].delta.content
                    if content:
                        if first_chunk:
                            response_container.empty()
                            first_chunk = False
                        full_response += content
                        response_container.markdown(full_response + "▌")

                response_container.markdown(full_response)
                st.session_state.messages.append({"role": "assistant", "content": full_response})

            except Exception as e:
                response_container.empty()
                if "429" in str(e):
                    st.warning("⏳ Server sedang sibuk karena batas permintaan per menit. Silakan tunggu beberapa detik lalu coba lagi.")
                else:
                    st.error(f"Terjadi kesalahan: {str(e)}")

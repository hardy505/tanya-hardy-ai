import base64
import io
import json
import os
import re
import urllib.parse
import requests
import streamlit as st
from groq import Groq
import pypdf
import docx
from fpdf import FPDF
import openpyxl
from PIL import Image, ImageEnhance, ImageFilter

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

# --- 2. CSS MODERN & TOMBOL + MENYATU DENGAN CHAT INPUT ---
st.markdown("""
<style>
    /* Percantik tombol hamburger sidebar */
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

    /* Badge lampiran & mode aktif */
    .attachment-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: rgba(139, 92, 246, 0.12);
        border: 1px solid rgba(139, 92, 246, 0.3);
        color: #8b5cf6;
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 500;
        margin-bottom: 8px;
    }

    /* Tombol + Popover bulat di area bawah */
    [data-testid="stBottom"] [data-testid="stPopover"] button {
        border-radius: 50% !important;
        width: 42px !important;
        height: 42px !important;
        padding: 0 !important;
        font-size: 1.3rem !important;
        font-weight: 600 !important;
        border: 1px solid rgba(139, 92, 246, 0.35) !important;
        background-color: rgba(139, 92, 246, 0.08) !important;
        color: #8b5cf6 !important;
    }
    [data-testid="stBottom"] [data-testid="stPopover"] button:hover {
        background-color: rgba(139, 92, 246, 0.2) !important;
    }
    [data-testid="stBottom"] [data-testid="stPopover"] button svg {
        display: none !important;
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

# --- 3. FUNGSI BANTUAN: BACA FILE, GENERATE & EDIT GAMBAR, BUAT DOKUMEN ---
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

def upload_temp_image_for_ai(image_bytes, filename="image.jpg"):
    """Unggah gambar sementara ke host publik gratis agar bisa dibaca oleh model Image-to-Image."""
    # Kompres/resize ringan agar proses upload dan edit AI cepat
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img.thumbnail((1024, 1024))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)
    compressed_bytes = buf.getvalue()

    # Coba tmpfiles.org (otomatis terhapus dalam 60 menit)
    try:
        res = requests.post(
            "https://tmpfiles.org/api/v1/upload",
            files={"file": (filename, compressed_bytes, "image/jpeg")},
            timeout=20
        )
        if res.status_code == 200:
            raw_url = res.json()["data"]["url"]
            # Ubah menjadi direct download URL
            return raw_url.replace("tmpfiles.org/", "tmpfiles.org/dl/")
    except Exception:
        pass

    # Fallback ke catbox.moe
    res = requests.post(
        "https://catbox.moe/user/api.php",
        data={"reqtype": "fileupload"},
        files={"fileToUpload": (filename, compressed_bytes, "image/jpeg")},
        timeout=20
    )
    res.raise_for_status()
    return res.text.strip()

def generate_ai_image(prompt_en):
    """Generate gambar baru dari teks (Gratis via Pollinations Flux)."""
    encoded_prompt = urllib.parse.quote(prompt_en)
    seed = int.from_bytes(os.urandom(2), "big")
    url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?model=flux&width=1024&height=1024&nologo=true&seed={seed}"
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()
    return resp.content

def edit_ai_image(image_bytes, edit_prompt_en):
    """Edit foto menggunakan model Flux Kontext (Gratis Image-to-Image)."""
    public_img_url = upload_temp_image_for_ai(image_bytes)
    encoded_prompt = urllib.parse.quote(edit_prompt_en)
    encoded_img = urllib.parse.quote(public_img_url, safe="")
    seed = int.from_bytes(os.urandom(2), "big")
    url = (
        f"https://image.pollinations.ai/prompt/{encoded_prompt}"
        f"?model=kontext&image={encoded_img}&nologo=true&seed={seed}"
    )
    resp = requests.get(url, timeout=75)
    resp.raise_for_status()
    return resp.content

def quick_enhance_local(image_bytes):
    """Percantik foto secara instan (pencahayaan, warna, ketajaman) tanpa antrean AI."""
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img = ImageEnhance.Color(img).enhance(1.18)
    img = ImageEnhance.Contrast(img).enhance(1.12)
    img = ImageEnhance.Brightness(img).enhance(1.06)
    img = img.filter(ImageFilter.SHARPEN)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

def create_docx_bytes(title, content):
    doc = docx.Document()
    doc.add_heading(title, level=1)
    for line in content.split("\n"):
        clean_line = line.strip()
        if not clean_line:
            continue
        if clean_line.startswith("### "):
            doc.add_heading(clean_line.replace("### ", ""), level=3)
        elif clean_line.startswith("## "):
            doc.add_heading(clean_line.replace("## ", ""), level=2)
        elif clean_line.startswith("# "):
            doc.add_heading(clean_line.replace("# ", ""), level=1)
        elif clean_line.startswith(("- ", "* ")):
            doc.add_paragraph(clean_line[2:], style="List Bullet")
        else:
            doc.add_paragraph(clean_line.replace("**", ""))
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()

def create_pdf_bytes(title, content):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    safe_title = title.encode("latin-1", "replace").decode("latin-1")
    safe_content = content.replace("**", "").encode("latin-1", "replace").decode("latin-1")

    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(0, 10, safe_title)
    pdf.ln(4)
    pdf.set_font("Helvetica", size=11)
    for line in safe_content.split("\n"):
        pdf.multi_cell(0, 7, line)
    return bytes(pdf.output())

def create_xlsx_bytes(sheet_title, rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_title[:30]
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()

@st.cache_data(ttl=300)
def get_available_groq_models(_api_key):
    try:
        client = Groq(api_key=_api_key)
        models = client.models.list().data
        excluded = ("whisper", "tts", "guard", "safeguard", "embed")
        chat_models = [m.id for m in models if not any(ex in m.id.lower() for ex in excluded)]
        chat_models.sort(key=lambda x: (0 if "llama" in x or "qwen" in x else 1, x))
        return chat_models if chat_models else ["llama-3.1-8b-instant"]
    except Exception:
        return ["llama-3.1-8b-instant"]

# --- 4. INISIALISASI STATE ---
if "messages" not in st.session_state:
    st.session_state.messages = []
if "attach_mode" not in st.session_state:
    st.session_state.attach_mode = None  # None | 'photo' | 'doc' | 'gen_image' | 'edit_image' | 'gen_doc'
if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = 0

# --- 5. SIDEBAR MODERN ---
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
        st.session_state.attach_mode = None
        st.session_state.uploader_key += 1
        st.rerun()

    st.divider()
    st.markdown("##### 🧠 Model & Konfigurasi")
    if not api_key:
        api_key = st.text_input("Groq API Key:", type="password", placeholder="gsk_...")
        st.caption("[Dapatkan API Key Gratis di Groq Console →](https://console.groq.com/)")

    available_models = get_available_groq_models(api_key) if api_key else ["llama-3.1-8b-instant"]
    selected_model = st.selectbox("Pilih Model AI:", options=available_models, label_visibility="collapsed")

    st.divider()
    st.markdown("##### ✨ Fitur Gratis Tanya Hardy")
    st.caption(
        "Klik tombol **+** di kiri kolom chat:\n"
        "- 🖼️ **Lampirkan Foto** (Analisis gambar)\n"
        "- 📄 **Lampirkan Dokumen** (PDF, DOCX, CSV)\n"
        "- 🎨 **Buat Foto AI** (Text-to-Image)\n"
        "- 🪄 **Edit Foto AI** (Percantik, hapus objek, tambah teks)\n"
        "- 📑 **Buat Dokumen** (Word, PDF, Excel)"
    )

# --- 6. TAMPILAN HERO & RIWAYAT CHAT ---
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

    st.markdown('<div class="hero-sub">Asisten AI serba bisa: analisis file, edit & buat foto AI, hingga susun dokumen siap unduh.</div>', unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🎨 Buatkan gambar astronot di Bali", use_container_width=True):
            st.session_state.attach_mode = "gen_image"
            st.session_state.temp_prompt = "Buatkan gambar astronot sedang minum kopi di sawah terasering Bali saat matahari terbit, gaya sinematik"
            st.rerun()
        if st.button("📑 Buatkan dokumen proposal kegiatan (DOCX)", use_container_width=True):
            st.session_state.attach_mode = "gen_doc"
            st.session_state.temp_prompt = "Buatkan dokumen Word proposal kegiatan lomba coding tingkat mahasiswa"
            st.rerun()
    with col2:
        if st.button("🪄 Mau edit & percantik foto", use_container_width=True):
            st.session_state.attach_mode = "edit_image"
            st.rerun()
        if st.button("📊 Buatkan tabel anggaran acara (Excel)", use_container_width=True):
            st.session_state.attach_mode = "gen_doc"
            st.session_state.temp_prompt = "Buatkan file Excel rincian anggaran acara seminar teknologi untuk 100 peserta"
            st.rerun()

for idx, msg in enumerate(st.session_state.messages):
    avatar = AVATAR_USER if msg["role"] == "user" else AVATAR_AI
    with st.chat_message(msg["role"], avatar=avatar):
        if msg.get("attachment_name"):
            st.markdown(f'<div class="attachment-badge">📎 {msg["attachment_name"]}</div>', unsafe_allow_html=True)
        if msg.get("image_bytes"):
            st.image(msg["image_bytes"], width=320)
        st.markdown(msg["content"])
        if msg.get("gen_image_bytes"):
            st.image(msg["gen_image_bytes"], caption=msg.get("gen_image_caption", "Hasil AI"), use_container_width=True)
            st.download_button(
                label="⬇️ Unduh Gambar (PNG)",
                data=msg["gen_image_bytes"],
                file_name=f"tanya-hardy-{idx}.png",
                mime="image/png",
                key=f"dl_img_{idx}"
            )
        if msg.get("gen_doc_bytes"):
            st.download_button(
                label=f"⬇️ Unduh Dokumen ({msg['gen_doc_name']})",
                data=msg["gen_doc_bytes"],
                file_name=msg["gen_doc_name"],
                mime=msg["gen_doc_mime"],
                key=f"dl_doc_{idx}"
            )

# --- 7. AREA INPUT BAWAH DENGAN MENU PILIHAN (+) ---
uploaded_file = None
doc_format_choice = "DOCX (Word)"
edit_engine_choice = "AI Kreatif (Hapus objek, ganti gaya, tambah teks)"

with st._bottom:
    if st.session_state.attach_mode == "photo":
        c_info, c_close = st.columns([0.9, 0.1])
        c_info.markdown('<div class="attachment-badge">🖼️ Mode Lampirkan Foto Aktif</div>', unsafe_allow_html=True)
        if c_close.button("✖", key="close_photo", help="Batal"):
            st.session_state.attach_mode = None
            st.rerun()
        uploaded_file = st.file_uploader(
            "Pilih Foto (JPG, PNG, WEBP)",
            type=["png", "jpg", "jpeg", "webp"],
            key=f"photo_up_{st.session_state.uploader_key}"
        )

    elif st.session_state.attach_mode == "doc":
        c_info, c_close = st.columns([0.9, 0.1])
        c_info.markdown('<div class="attachment-badge">📄 Mode Lampirkan Dokumen Aktif</div>', unsafe_allow_html=True)
        if c_close.button("✖", key="close_doc", help="Batal"):
            st.session_state.attach_mode = None
            st.rerun()
        uploaded_file = st.file_uploader(
            "Pilih Dokumen (PDF, DOCX, TXT, CSV)",
            type=["pdf", "docx", "txt", "csv"],
            key=f"doc_up_{st.session_state.uploader_key}"
        )

    elif st.session_state.attach_mode == "gen_image":
        c_info, c_close = st.columns([0.9, 0.1])
        c_info.markdown('<div class="attachment-badge">🎨 Mode Buat Foto AI — Ketik deskripsi gambar di bawah</div>', unsafe_allow_html=True)
        if c_close.button("✖", key="close_gen_img", help="Batal"):
            st.session_state.attach_mode = None
            st.rerun()

    elif st.session_state.attach_mode == "edit_image":
        c_info, c_engine, c_close = st.columns([0.48, 0.42, 0.1])
        c_info.markdown('<div class="attachment-badge">🪄 Mode Edit Foto</div>', unsafe_allow_html=True)
        edit_engine_choice = c_engine.selectbox(
            "Mode Edit",
            ["AI Kreatif (Hapus objek, ganti gaya, tambah teks)", "Percantik Cepat (Auto HD & Warna)"],
            label_visibility="collapsed"
        )
        if c_close.button("✖", key="close_edit_img", help="Batal"):
            st.session_state.attach_mode = None
            st.rerun()
        uploaded_file = st.file_uploader(
            "Unggah foto yang ingin diedit (JPG, PNG, WEBP)",
            type=["png", "jpg", "jpeg", "webp"],
            key=f"edit_up_{st.session_state.uploader_key}"
        )

    elif st.session_state.attach_mode == "gen_doc":
        c_info, c_fmt, c_close = st.columns([0.55, 0.35, 0.1])
        c_info.markdown('<div class="attachment-badge">📑 Mode Buat Dokumen</div>', unsafe_allow_html=True)
        doc_format_choice = c_fmt.selectbox(
            "Format",
            ["DOCX (Word)", "PDF", "XLSX (Excel)"],
            label_visibility="collapsed"
        )
        if c_close.button("✖", key="close_gen_doc", help="Batal"):
            st.session_state.attach_mode = None
            st.rerun()

    col_plus, col_input = st.columns([0.09, 0.91], vertical_alignment="bottom")

    with col_plus:
        with st.popover("➕", help="Lampirkan atau Buat Konten"):
            st.markdown("**Lampirkan File**")
            if st.button("🖼️ Lampirkan Foto", use_container_width=True):
                st.session_state.attach_mode = "photo"
                st.rerun()
            if st.button("📄 Lampirkan Dokumen", use_container_width=True):
                st.session_state.attach_mode = "doc"
                st.rerun()
            st.divider()
            st.markdown("**Kecerdasan Buatan**")
            if st.button("🎨 Buat Foto (Generate Image)", use_container_width=True):
                st.session_state.attach_mode = "gen_image"
                st.rerun()
            if st.button("🪄 Edit Foto (Percantik / Hapus / Teks)", use_container_width=True):
                st.session_state.attach_mode = "edit_image"
                st.rerun()
            if st.button("📑 Buat Dokumen (Word/PDF/Excel)", use_container_width=True):
                st.session_state.attach_mode = "gen_doc"
                st.rerun()

    with col_input:
        placeholders = {
            "photo": "Tanyakan sesuatu tentang foto yang dilampirkan...",
            "doc": "Tanyakan atau minta ringkasan dari dokumen ini...",
            "gen_image": "Deskripsikan gambar yang ingin dibuat...",
            "edit_image": "Contoh: percantik pencahayaan, hapus orang di belakang, tambah tulisan 'SALE'...",
            "gen_doc": "Tuliskan topik atau isi dokumen yang ingin dibuat...",
            None: "Ketik pesan, atau klik + untuk lampirkan/buat/edit file..."
        }
        prompt = st.chat_input(placeholders[st.session_state.attach_mode])

if "temp_prompt" in st.session_state and st.session_state.temp_prompt:
    prompt = st.session_state.temp_prompt
    st.session_state.temp_prompt = None

# --- 8. PEMROSESAN PESAN & AKSI CERDAS ---
if prompt:
    if not api_key:
        st.error("⚠️ API Key belum disetel. Klik ikon garis tiga (☰) di pojok kiri atas untuk memasukkan Groq API Key.")
    elif st.session_state.attach_mode == "edit_image" and not uploaded_file:
        st.warning("⚠️ Silakan unggah foto terlebih dahulu pada kotak di atas sebelum mengirim instruksi edit.")
    else:
        attachment_name = uploaded_file.name if uploaded_file else None
        is_image_upload = uploaded_file and uploaded_file.type.startswith("image/")
        image_bytes = uploaded_file.getvalue() if is_image_upload else None
        image_data_url = encode_uploaded_image(uploaded_file) if is_image_upload else None
        doc_text = extract_document_text(uploaded_file) if (uploaded_file and not is_image_upload) else None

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
                st.image(image_bytes, width=320)
            st.markdown(prompt)

        client = Groq(api_key=api_key)
        current_mode = st.session_state.attach_mode

        lower_p = prompt.lower()
        if not current_mode and not uploaded_file:
            if any(k in lower_p for k in ["buatkan gambar", "generate gambar", "buat gambar", "buatkan foto", "ilustrasi gambar"]):
                current_mode = "gen_image"
            elif any(k in lower_p for k in ["buatkan dokumen", "buat file word", "buatkan pdf", "buatkan excel", "file docx"]):
                current_mode = "gen_doc"

        with st.chat_message("assistant", avatar=AVATAR_AI):
            response_container = st.empty()
            response_container.markdown(
                '<div class="thinking-status">🌀 <i>Tanya Hardy sedang memproses...</i></div>',
                unsafe_allow_html=True
            )

            try:
                # === CABANG A: EDIT FOTO AI (IMAGE-TO-IMAGE / AUTO ENHANCE) ===
                if current_mode == "edit_image" and image_bytes:
                    if "Percantik Cepat" in edit_engine_choice:
                        edited_bytes = quick_enhance_local(image_bytes)
                        reply_text = "Foto berhasil dipercantik (peningkatan pencahayaan, kontras, warna, dan ketajaman) secara instan!"
                    else:
                        # Terjemahkan instruksi edit ke Bahasa Inggris yang jelas untuk model Flux Kontext
                        trans_res = client.chat.completions.create(
                            model=selected_model,
                            messages=[
                                {"role": "system", "content": "Translate the user's image editing instruction into a clear, concise English editing prompt for an image-to-image model (e.g., 'Remove the person in the background', 'Enhance lighting and make it look cinematic', 'Add bold glowing text saying HELLO at the top'). Output ONLY the English instruction."},
                                {"role": "user", "content": prompt}
                            ],
                            max_tokens=100
                        )
                        en_edit_prompt = trans_res.choices[0].message.content.strip()
                        response_container.markdown('<div class="thinking-status">🪄 <i>AI sedang mengedit fotomu, mohon tunggu sebentar...</i></div>', unsafe_allow_html=True)
                        edited_bytes = edit_ai_image(image_bytes, en_edit_prompt)
                        reply_text = f"Ini hasil editan fotomu berdasarkan instruksi:\n\n> *{prompt}*"

                    response_container.markdown(reply_text)
                    st.image(edited_bytes, use_container_width=True)
                    st.download_button(
                        label="⬇️ Unduh Foto Hasil Edit (PNG)",
                        data=edited_bytes,
                        file_name="tanya-hardy-edited.png",
                        mime="image/png"
                    )

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": reply_text,
                        "gen_image_bytes": edited_bytes,
                        "gen_image_caption": f"Edited: {prompt}"
                    })

                # === CABANG B: GENERATE FOTO AI ===
                elif current_mode == "gen_image":
                    enhance_res = client.chat.completions.create(
                        model=selected_model,
                        messages=[
                            {"role": "system", "content": "Translate and expand the user's image request into a detailed, vivid English image generation prompt (max 40 words). Output ONLY the English prompt, nothing else."},
                            {"role": "user", "content": prompt}
                        ],
                        max_tokens=100
                    )
                    en_prompt = enhance_res.choices[0].message.content.strip()
                    response_container.markdown('<div class="thinking-status">🎨 <i>Sedang melukis gambar sesuai imajinasimu...</i></div>', unsafe_allow_html=True)

                    gen_img_bytes = generate_ai_image(en_prompt)
                    reply_text = f"Ini hasil gambar yang dibuat berdasarkan deskripsimu:\n\n> *{prompt}*"
                    response_container.markdown(reply_text)
                    st.image(gen_img_bytes, use_container_width=True)
                    st.download_button(
                        label="⬇️ Unduh Gambar (PNG)",
                        data=gen_img_bytes,
                        file_name="tanya-hardy-image.png",
                        mime="image/png"
                    )

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": reply_text,
                        "gen_image_bytes": gen_img_bytes,
                        "gen_image_caption": prompt
                    })

                # === CABANG C: GENERATE DOKUMEN (DOCX / PDF / XLSX) ===
                elif current_mode == "gen_doc":
                    is_excel = "XLSX" in doc_format_choice or "excel" in lower_p
                    is_pdf = "PDF" in doc_format_choice or "pdf" in lower_p

                    if is_excel:
                        sys_doc = (
                            "Kamu adalah pembuat spreadsheet profesional. Kembalikan HANYA JSON valid berbentuk array 2D "
                            "(baris dan kolom) tanpa markdown ```json atau teks pengantar apa pun. "
                            "Contoh: [[\"No\", \"Item\", \"Biaya\"], [1, \"Sewa Tempat\", 2000000]]"
                        )
                        doc_res = client.chat.completions.create(
                            model=selected_model,
                            messages=[{"role": "system", "content": sys_doc}, {"role": "user", "content": prompt}],
                            max_tokens=1500
                        )
                        raw_json = re.sub(r"```json|```", "", doc_res.choices[0].message.content).strip()
                        rows = json.loads(raw_json)
                        file_bytes = create_xlsx_bytes("Data_TanyaHardy", rows)
                        file_name = "Dokumen_Tanya_Hardy.xlsx"
                        mime_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        reply_text = f"File spreadsheet **Excel (`{file_name}`)** sudah selesai disusun! Silakan klik tombol di bawah untuk mengunduhnya."
                    else:
                        sys_doc = (
                            "Kamu adalah penulis dokumen profesional. Buat isi dokumen lengkap, rapi, dan terstruktur dalam Bahasa Indonesia "
                            "sesuai permintaan pengguna. Gunakan heading (#, ##) dan poin-poin yang jelas. Jangan tambahkan basa-basi pembuka atau penutup."
                        )
                        doc_res = client.chat.completions.create(
                            model=selected_model,
                            messages=[{"role": "system", "content": sys_doc}, {"role": "user", "content": prompt}],
                            max_tokens=1800
                        )
                        doc_body = doc_res.choices[0].message.content.strip()
                        doc_title = prompt[:50].capitalize()

                        if is_pdf:
                            file_bytes = create_pdf_bytes(doc_title, doc_body)
                            file_name = "Dokumen_Tanya_Hardy.pdf"
                            mime_type = "application/pdf"
                        else:
                            file_bytes = create_docx_bytes(doc_title, doc_body)
                            file_name = "Dokumen_Tanya_Hardy.docx"
                            mime_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

                        reply_text = f"Dokumen **{file_name}** berhasil dibuat! Berikut pratinjau singkat isinya, dan kamu bisa langsung mengunduh file aslinya di bawah:\n\n---\n{doc_body[:600]}..."

                    response_container.markdown(reply_text)
                    st.download_button(
                        label=f"⬇️ Unduh Dokumen ({file_name})",
                        data=file_bytes,
                        file_name=file_name,
                        mime=mime_type
                    )

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": reply_text,
                        "gen_doc_bytes": file_bytes,
                        "gen_doc_name": file_name,
                        "gen_doc_mime": mime_type
                    })

                # === CABANG D: CHAT NORMAL / ANALISIS FOTO / ANALISIS DOKUMEN ===
                else:
                    system_message = {
                        "role": "system",
                        "content": (
                            "Kamu adalah Tanya Hardy, asisten AI cerdas serba bisa buatan Hardy. "
                            "ATURAN UTAMA: Selalu gunakan dan balas dalam BAHASA INDONESIA yang natural, ramah, dan komunikatif."
                        )
                    }
                    history_messages = [system_message]
                    for m in st.session_state.messages[-4:-1]:
                        history_messages.append({"role": m["role"], "content": m["content"]})

                    if is_image_upload and image_data_url:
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

                # Reset mode & uploader setelah berhasil dikirim
                if st.session_state.attach_mode or uploaded_file:
                    st.session_state.attach_mode = None
                    st.session_state.uploader_key += 1
                    st.rerun()

            except Exception as e:
                response_container.empty()
                if "429" in str(e):
                    st.warning("⏳ Server sedang sibuk karena batas permintaan per menit. Silakan tunggu beberapa detik lalu coba lagi.")
                else:
                    st.error(f"Terjadi kesalahan: {str(e)}")

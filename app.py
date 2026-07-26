import os
import json
import wave
import gradio as gr
from vosk import Model, KaldiRecognizer
from deep_translator import GoogleTranslator
from Sastrawi.Stemmer.StemmerFactory import StemmerFactory

# SASTRAWI
print("Memuat NLP Sastrawi Stemmer...")
factory = StemmerFactory()
stemmer = factory.create_stemmer()

# DATABASE KAMUS (JSON)
def muat_kamus(nama_file):
    try:
        with open(nama_file, 'r', encoding='utf-8') as file:
            return json.load(file)
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError:
        return {}

kamus_wanci = muat_kamus('kamus.json')

# ATURAN IMBUHAN WANCI
aturan_subjek = {
    # Orang Pertama Tunggal
    "saya": {"depan_subjek": "te ", "depan_kerja": "ku"},
    "aku": {"depan_subjek": "te ", "depan_kerja": "ku"},
    
    # Orang Kedua Tunggal
    "kamu": {"depan_subjek": "te ", "depan_kerja": "nu"},
    "engkau": {"depan_subjek": "te ", "depan_kerja": "nu"},
    
    # Orang Ketiga Tunggal
    "dia": {"depan_subjek": "te ", "depan_kerja": "no"},
    "ia": {"depan_subjek": "te ", "depan_kerja": "no"},
    
    # Orang Pertama Jamak
    "kami": {"depan_subjek": "yi ", "depan_kerja": "to"},
    "kita": {"depan_subjek": "yi ", "depan_kerja": "to"},
    
    # Orang Kedua Jamak
    "kalian": {"depan_subjek": "yi ", "depan_kerja": "no"},
    
    # Orang Ketiga Jamak
    "mereka": {"depan_subjek": "te ", "depan_kerja": "no"}
}

# FUNCTION TRANSLATE DENGAN SASTRAWI
def terjemahkan_ke_wanci(teks_id):
    teks_id = teks_id.lower()
    
    if teks_id in kamus_wanci and kamus_wanci[teks_id] != "":
        return kamus_wanci[teks_id], []
        
    frasa_kamus = sorted([k for k in kamus_wanci.keys() if " " in k], key=len, reverse=True)
    for frasa in frasa_kamus:
        if frasa in teks_id and kamus_wanci[frasa] != "":
            frasa_tanpa_spasi = frasa.replace(" ", "_")
            teks_id = teks_id.replace(frasa, frasa_tanpa_spasi)
    
    kata_kata = teks_id.split()
    hasil_terjemahan = []
    kata_kosong = []
    
    ingatan_subjek = None
    
    for indeks_sekarang, kata_mentah in enumerate(kata_kata):
        kata = kata_mentah.replace("_", " ")
        
        if kata == "oleh":
            continue

        if " " in kata:
            kata_dasar = kata 
        else:
            kata_dasar = stemmer.stem(kata)
            
        if kata in aturan_subjek:
            ingatan_subjek = aturan_subjek[kata] 
            terjemahan_subjek = kamus_wanci.get(kata, f"[{kata}]")
            
            kata_jadi = ingatan_subjek["depan_subjek"] + terjemahan_subjek
            hasil_terjemahan.append(kata_jadi)
            continue 
            
        terjemahan_dasar = kamus_wanci.get(kata_dasar, "")
        
        if terjemahan_dasar != "":
            is_kata_kerja_aktif = (kata.startswith("me") or kata.startswith("ber") or 
                                   kata.startswith("mem") or kata.startswith("men") or 
                                   kata.startswith("meng"))
            
            # Deteksi kata kerja PASIF (awalan di-)
            is_kata_kerja_pasif = kata.startswith("di") and kata_dasar in kata and kata != kata_dasar
            
            if " " in kata:
                is_kata_kerja_aktif = False
                is_kata_kerja_pasif = False

            # ATURAN KALIMAT PASIF (Objek + Kerja + Subjek)
            if is_kata_kerja_pasif:
                subjek_ditemukan = None
                
                for kata_depan in kata_kata[indeks_sekarang + 1:]:
                    if kata_depan in aturan_subjek:
                        subjek_ditemukan = aturan_subjek[kata_depan]
                        break 
                
                if subjek_ditemukan:
                    kata_jadi = subjek_ditemukan["depan_kerja"] + terjemahan_dasar + "e"
                    hasil_terjemahan.append(kata_jadi)
                else:
                    kata_jadi = "no" + terjemahan_dasar + "e"
                    hasil_terjemahan.append(kata_jadi)

            # ATURAN KALIMAT AKTIF (Subjek + Kerja + Objek)
            elif ingatan_subjek and (is_kata_kerja_aktif or kata == kata_dasar): 
                kata_pengecualian = ["tidak", "tak", "bukan", "sudah", "akan", "sedang", "di", "ke", "dari"]
                if kata not in kata_pengecualian:
                    kata_jadi = ingatan_subjek["depan_kerja"] + terjemahan_dasar
                    hasil_terjemahan.append(kata_jadi)
                    ingatan_subjek = None 
                else:
                    hasil_terjemahan.append(terjemahan_dasar)
            
            # JIKA BUKAN KATA KERJA
            else:
                hasil_terjemahan.append(terjemahan_dasar)
        else:
            hasil_terjemahan.append(f"[{kata_dasar}]")
            if kata_dasar not in kata_kosong:
                kata_kosong.append(kata_dasar)
            
    return " ".join(hasil_terjemahan), kata_kosong

# MODEL VOSK
print("Memuat Model Vosk untuk Web...")
model = Model("model_inggris") 

# FUNGSI INPUT AUDIO DARI WEB
def proses_audio(audio_path):
    if audio_path is None:
        return "Tidak ada suara.", "", "", "Silakan rekam suara terlebih dahulu."

    wf = wave.open(audio_path, "rb")
    
    rec = KaldiRecognizer(model, wf.getframerate())
    
    hasil_teks_en = ""
    while True:
        data = wf.readframes(4000)
        if len(data) == 0:
            break
        if rec.AcceptWaveform(data):
            hasil_json = json.loads(rec.Result())
            hasil_teks_en += hasil_json.get("text", "") + " "
            
    final_json = json.loads(rec.FinalResult())
    hasil_teks_en += final_json.get("text", "")
    hasil_teks_en = hasil_teks_en.strip()

    if not hasil_teks_en:
        return "Suara tidak jelas", "", "", "Coba bicara lebih dekat ke mikrofon."

    # Terjemahkan EN -> ID
    teks_id = GoogleTranslator(source='en', target='id').translate(hasil_teks_en)
    teks_wanci, daftar_kosong = terjemahkan_ke_wanci(teks_id)

    peringatan = ""
    if daftar_kosong:
        peringatan = f"⚠️ Tambahkan ke kamus.json: {', '.join(daftar_kosong)}"
    else:
        peringatan = "✅ Semua kata berhasil diterjemahkan!"

    return hasil_teks_en, teks_id, teks_wanci, peringatan

# WEB GUI (GRADIO)

css_pantai = """
/* Latar Belakang Seluruh Halaman */
body {
    background: linear-gradient(135deg, #FFFDE4 0%, #F5E6C4 20%, #BFEFFF 100%) !important;
    font-family: 'Poppins', 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif !important;
}

/* Menghilangkan Background Asli Gradio */
.gradio-container {
    background-color: transparent !important;
}

/* Gaya Kotak Teks (Wadah) - Efek Kaca Laut */
.gr-box {
    background-color: rgba(255, 255, 255, 0.75) !important;
    border-radius: 20px !important;
    border: 2px solid #90e0ef !important; 
    box-shadow: 0 8px 32px 0 rgba(31, 38, 135, 0.2) !important;
    backdrop-filter: blur(4px);
    -webkit-backdrop-filter: blur(4px);
}

/* Gaya Judul Halaman */
h1 {
    color: #023e8a !important;
    text-shadow: 2px 2px 4px rgba(0,0,0,0.1);
    font-weight: 800 !important;
    text-align: center;
}

/* Gaya Sub-Judul */
.prose p {
    color: #0077b6 !important;
    font-weight: 500;
}

/* Gaya Tombol Utama (Terjemahkan) */
button.primary {
    background: linear-gradient(45deg, #0077b6, #00b4d8) !important;
    color: white !important;
    border-radius: 50px !important;
    border: none !important;
    font-weight: bold !important;
    text-transform: uppercase;
    letter-spacing: 1px;
    box-shadow: 0 4px 15px rgba(0, 180, 216, 0.4) !important;
    transition: all 0.3s ease !important;
}
button.primary:hover {
    background: linear-gradient(45deg, #00b4d8, #0077b6) !important;
    transform: translateY(-2px);
    box-shadow: 0 6px 20px rgba(0, 180, 216, 0.6) !important;
}

/* Gaya Tombol Sekunder (Reset / Rekam Ulang) */
button.secondary {
    background: white !important;
    color: #0077b6 !important;
    border: 2px solid #0077b6 !important;
    border-radius: 50px !important;
    font-weight: bold !important;
}

/* Gaya Label dan Kotak Teks */
.gr-box strong { color: #03045e !important; }
.gr-textbox input:focus, .gr-textbox textarea:focus { border-color: #ffd166 !important; ring-color: #ffd166 !important; }

/* Menyembunyikan Footer */
footer { display: none !important; }
"""

with gr.Blocks(theme=gr.themes.Glass(), css=css_pantai) as antarmuka_web:
    gr.Markdown("# 🌊 Kamus Wanci 🏖️")
    gr.Markdown("Bicara dalam bahasa Inggris, lalu klik **Terjemahkan**.")
    
    with gr.Column(scale=1, min_width=300):
        with gr.Row():
            rekaman = gr.Audio(sources=["microphone"], type="filepath", label="🗣️ Mikrofon Anda")
            
        with gr.Column():
            tombol_reset = gr.Button("🗑️ Rekam Ulang / Hapus", variant="secondary")
            tombol_proses = gr.Button("🔄 Terjemahkan Sekarang", variant="primary")
            
        with gr.Row():
            out_en = gr.Textbox(label="🇺🇸 1. Teks Inggris (Vosk)")
            out_id = gr.Textbox(label="🇮🇩 2. Teks Indonesia (Google)")
            
        with gr.Row():
            out_wanci = gr.Textbox(label="🏝️ 3. Teks Bahasa Wanci (Result)", lines=3)
            
        with gr.Row():
            out_info = gr.Textbox(label="📋 Status Kamus", interactive=False)

    # LOGIKA TOMBOL

    # Tombol Terjemahan
    tombol_proses.click(
        fn=proses_audio, 
        inputs=rekaman, 
        outputs=[out_en, out_id, out_wanci, out_info]
    )

    # 2. Tombol Reset
    def bersihkan_layar():
        return None, "", "", "", "Siap menerima rekaman baru."

    tombol_reset.click(
        fn=bersihkan_layar,
        inputs=None,
        outputs=[rekaman, out_en, out_id, out_wanci, out_info]
    )

if __name__ == "__main__":
    print("Menjalankan server web...")

    if os.environ.get("RENDER"):
        antarmuka_web.launch(
            server_name="0.0.0.0",
            server_port=int(os.environ.get("PORT", 7860))
        )
    else:
        antarmuka_web.launch()
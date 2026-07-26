import json
import pyaudio
from vosk import Model, KaldiRecognizer
from deep_translator import GoogleTranslator

# 1. MEMUAT DATABASE KAMUS
def muat_kamus(nama_file):
    try:
        with open(nama_file, 'r', encoding='utf-8') as file:
            return json.load(file)
    except FileNotFoundError:
        print(f"Error: File {nama_file} tidak ditemukan!")
        return {}
    except json.JSONDecodeError:
        print(f"Error: Format file {nama_file} salah. Cek tanda kutip dan komanya.")
        return {}

kamus_wanci = muat_kamus('kamus.json')


# 2. FUNGSI PENERJEMAH
def terjemahkan_ke_wanci(teks_id):
    teks_id = teks_id.lower()
    
    # Cek apakah kalimat/frasa utuh ada di kamus dan tidak kosong
    if teks_id in kamus_wanci and kamus_wanci[teks_id] != "":
        return kamus_wanci[teks_id], [] # Mengembalikan terjemahan utuh dan list kosong
    
    # Jika tidak, terjemahkan kata per kata
    kata_kata = teks_id.split()
    hasil_terjemahan = []
    kata_kosong = [] # Menyimpan daftar kata yang belum ada terjemahannya
    
    for kata in kata_kata:
        # Ambil terjemahan, jika tidak ada kembalikan string kosong ""
        terjemahan = kamus_wanci.get(kata, "") 
        
        if terjemahan == "":
            # Jika belum ada terjemahan, biarkan bahasa Indonesia tapi beri kurung siku
            hasil_terjemahan.append(f"[{kata}]") 
            # Masukkan ke daftar peringatan (cegah duplikat)
            if kata not in kata_kosong:
                kata_kosong.append(kata)
        else:
            hasil_terjemahan.append(terjemahan) 
            
    return " ".join(hasil_terjemahan), kata_kosong

# 3. INISIALISASI VOSK (SPEECH TO TEXT)
print("Memuat Model Vosk... Mohon tunggu sebentar.")
model = Model("model_inggris") 
recognizer = KaldiRecognizer(model, 16000)

mic = pyaudio.PyAudio()
stream = mic.open(format=pyaudio.paInt16, channels=1, rate=16000, input=True, frames_per_buffer=8192)
stream.start_stream()

print("\n==========================================")
print("🎤 Menunggu suara... (Bicara bahasa Inggris)")
print("Tekan Ctrl+C untuk berhenti.")
print("==========================================\n")

# 4. LOOPING UTAMA (PIPELINE)
try:
    while True:
        data = stream.read(4096, exception_on_overflow=False)
        
        if recognizer.AcceptWaveform(data):
            hasil_json = json.loads(recognizer.Result())
            teks_en = hasil_json.get("text", "")
            
            if teks_en:
                print(f"[1] Suara (EN)      : {teks_en}")
                
                # Terjemahkan Inggris -> Indonesia
                teks_id = GoogleTranslator(source='en', target='id').translate(teks_en)
                print(f"[2] Terjemahan (ID) : {teks_id}")
                
                # Terjemahkan Indonesia -> Wanci
                teks_wanci, daftar_kosong = terjemahkan_ke_wanci(teks_id)
                print(f"[3] Bahasa Wanci    : {teks_wanci}")
                
                # Tampilkan peringatan jika ada kata yang belum diterjemahkan
                if daftar_kosong:
                    kata_peringatan = ", ".join(daftar_kosong)
                    print(f"    ⚠️  Kata belum diterjemahkan: {kata_peringatan}")
                    print(f"    💡  Buka kamus.json dan isi bagian: \"kata\": \"\"")
                
                print("-" * 50)

except KeyboardInterrupt:
    print("\nProgram dihentikan oleh pengguna.")
    stream.stop_stream()
    stream.close()
    mic.terminate()
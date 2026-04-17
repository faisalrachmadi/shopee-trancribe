import tkinter as tk
from tkinter import messagebox, filedialog
import json
import re
import urllib.request
import tempfile
import os
import whisper
import torch
import threading
import sys

# =========================
# REDIRECT PRINT KE GUI
# =========================
class RedirectText:
    def __init__(self, text_widget):
        self.text_widget = text_widget

    def write(self, string):
        self.text_widget.insert(tk.END, string)
        self.text_widget.see(tk.END)

    def flush(self):
        pass


# =========================
# GLOBAL MODEL
# =========================
device = "cuda" if torch.cuda.is_available() else "cpu"
model = None


# =========================
# LOAD MODEL (BACKGROUND)
# =========================
def load_model():
    global model
    print("🔄 Loading Whisper model (medium)...")
    try:
        model = whisper.load_model("medium", device=device)
        print("✅ Model siap digunakan\n")
    except Exception as e:
        print(f"❌ Gagal load model: {e}\n")


# =========================
# EXTRACT VIDEO URL
# =========================
def fetch_url(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as response:
        return response.read().decode("utf-8")


def extract_next_data(html: str) -> dict:
    match = re.search(
        r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.+?)</script>',
        html,
        re.DOTALL
    )
    if not match:
        raise ValueError("Tidak menemukan __NEXT_DATA__")

    return json.loads(match.group(1))


def extract_video_url(next_data: dict) -> str:
    return next_data["props"]["pageProps"]["mediaInfo"]["video"]["watermarkVideoUrl"]


def extract(url: str) -> str:
    html = fetch_url(url)
    next_data = extract_next_data(html)
    return extract_video_url(next_data)


# =========================
# TRANSCRIBE
# =========================
def transcribe_from_url(video_url, save_path):
    temp_path = None

    try:
        print("🔄 Streaming video...")

        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
            req = urllib.request.Request(video_url, headers={"User-Agent": "Mozilla/5.0"})

            with urllib.request.urlopen(req) as response:
                while True:
                    chunk = response.read(8192)
                    if not chunk:
                        break
                    tmp.write(chunk)

            temp_path = tmp.name

        print("🧠 Mulai transcribe...\n")

        result = model.transcribe(
            temp_path,
            language="id",
            task="transcribe",
            fp16=False,
            temperature=0,
            verbose=True
        )

        text = result["text"].strip()
        sentences = re.split(r'(?<=[.!?]) +', text)

        with open(save_path, "w", encoding="utf-8") as f:
            for s in sentences:
                if s.strip():
                    f.write(s.strip() + "\n\n")

        print("\n✅ Transcribe selesai!")
        print(f"📄 Disimpan di: {save_path}")

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
            print("🧹 Temp file dihapus\n")


# =========================
# PROCESS THREAD
# =========================
def process():
    if model is None:
        print("⏳ Model masih loading, tunggu sebentar...\n")
        return

    url = entry_url.get().strip()

    if not url:
        messagebox.showwarning("Warning", "Masukkan URL dulu")
        return

    save_path = filedialog.asksaveasfilename(
        defaultextension=".txt",
        filetypes=[("Text File", "*.txt")],
        title="Simpan transcript sebagai"
    )

    if not save_path:
        return

    try:
        print("🔍 Extracting video URL...")
        video_url = extract(url)

        print("🎬 Video URL ditemukan\n")

        transcribe_from_url(video_url, save_path)

    except Exception as e:
        messagebox.showerror("Error", str(e))


def on_process():
    threading.Thread(target=process, daemon=True).start()


# =========================
# GUI
# =========================
root = tk.Tk()
root.title("Shopee → Transcribe (Full Monitor)")
root.geometry("600x450")

tk.Label(root, text="Shopee URL:").pack(pady=10)

entry_url = tk.Entry(root, width=70)
entry_url.pack(pady=5)

tk.Button(root, text="Process", command=on_process).pack(pady=10)

tk.Label(root, text="Log Output:").pack()

log_text = tk.Text(root, height=15)
log_text.pack(padx=10, pady=5, fill="both", expand=True)

# redirect print ke GUI
sys.stdout = RedirectText(log_text)
sys.stderr = RedirectText(log_text)

# load model di background (SETELAH GUI siap)
threading.Thread(target=load_model, daemon=True).start()

root.mainloop()
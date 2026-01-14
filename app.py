import os
import sys
import cv2
import json
import uuid
import subprocess
import glob
import time
from urllib.parse import urlparse, parse_qs
from dotenv import load_dotenv
from flask import Flask, request, jsonify, send_from_directory, render_template
from flask_cors import CORS
# Menggunakan import module langsung untuk menghindari konflik namespace
import youtube_transcript_api
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound
from groq import Groq
from ultralytics import YOLO
import numpy as np
import mediapipe as mp

# Load environment variables dari .env file
load_dotenv()

app = Flask(__name__)
CORS(app)

# --- KONFIGURASI API KEY ---
# Baca dari .env file - JANGAN hardcode di sini!
# Dapatkan API key gratis dari: https://console.groq.com/keys
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
# Model Groq yang tersedia (fast dan free)
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
# Model fallback
GROQ_FALLBACK_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "mixtral-8x7b-32768"
]

# Lokasi bin tool eksternal
_scripts_dir = os.path.dirname(sys.executable)
_yt_dlp_candidate = os.path.join(_scripts_dir, "yt-dlp.exe" if os.name == "nt" else "yt-dlp")
YTDLP_BIN = os.getenv("YTDLP_BIN", _yt_dlp_candidate if os.path.exists(_yt_dlp_candidate) else "yt-dlp")
FFMPEG_BIN = os.getenv("FFMPEG_BIN", "ffmpeg")

UPLOAD_FOLDER = 'static/clips'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# Folder untuk menyimpan source video yang diunduh
SOURCE_FOLDER = 'static/source'
if not os.path.exists(SOURCE_FOLDER):
    os.makedirs(SOURCE_FOLDER)

# Folder untuk thumbnail klip
THUMB_FOLDER = 'static/thumbnails'
if not os.path.exists(THUMB_FOLDER):
    os.makedirs(THUMB_FOLDER)

# Load YOLO model untuk deteksi orang/tubuh (fallback jika wajah tidak terdeteksi)
print("[*] Loading YOLOv8 model...")
yolo_model = YOLO('yolov8n.pt')  # nano model (ringan, cepat)
print("[*] YOLO model loaded successfully")

# Load MediaPipe Face Detection (lebih akurat dari Haar Cascade untuk multi-person)
print("[*] Loading MediaPipe Face Detection...")
# Beberapa versi MediaPipe (tasks-only) tidak menyediakan mp.solutions
mp_face_detection = None
face_detector = None
try:
    if hasattr(mp, "solutions") and hasattr(mp.solutions, "face_detection"):
        mp_face_detection = mp.solutions.face_detection
        face_detector = mp_face_detection.FaceDetection(
            model_selection=1,
            min_detection_confidence=0.4
        )
        print("[*] MediaPipe Face Detection loaded successfully")
    else:
        print("[WARN] MediaPipe 'solutions.face_detection' tidak tersedia pada versi terpasang. Akan fallback ke YOLO.")
except Exception as e:
    print(f"[WARN] Gagal menginisialisasi MediaPipe Face Detection: {e}. Akan fallback ke YOLO.")

def extract_video_id(url):
    # Gunakan urlparse agar tahan terhadap variasi query
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower()

    # Format short: https://youtu.be/<id>
    if host.endswith('youtu.be'):
        vid = parsed.path.lstrip('/')
        return vid or None

    # Format watch: https://www.youtube.com/watch?v=<id>&...
    qs = parse_qs(parsed.query)
    if 'v' in qs and qs['v']:
        return qs['v'][0]

    # Fallback untuk URL dengan pola v=<id>?si=...
    if 'v=' in url:
        candidate = url.split('v=')[1]
        for sep in ['&', '?', '#']:
            candidate = candidate.split(sep)[0]
        return candidate or None

    return None

def get_smart_crop_x(video_path, start_sec, end_sec=None, duration_sec=5, target_width=608):
    """
    Fokus crop pada wajah pembicara utama dengan MediaPipe + motion detection.
    Strategi:
    - Sampling beberapa frame dalam rentang klip
    - Deteksi wajah dengan MediaPipe (robust untuk multi-person, pencahayaan bervariasi, gerakan)
    - Analisis gerakan frame-to-frame di area wajah untuk mendeteksi pembicara
    - Tracking wajah dengan IoU dan prioritas pada wajah yang bergerak (berbicara)
    - Pilih track wajah dominan dengan bobot: ukuran x kemunculan x gerakan
    - Hitung posisi crop_x sehingga wajah pembicara selalu di dalam crop
    - Fallback ke deteksi person (YOLO) jika tidak ada wajah yang terdeteksi
    """
    def iou(boxA, boxB):
        xA = max(boxA[0], boxB[0])
        yA = max(boxA[1], boxB[1])
        xB = min(boxA[2], boxB[2])
        yB = min(boxA[3], boxB[3])
        interW = max(0, xB - xA)
        interH = max(0, yB - yA)
        inter = interW * interH
        if inter == 0:
            return 0.0
        areaA = (boxA[2] - boxA[0]) * (boxA[3] - boxA[1])
        areaB = (boxB[2] - boxB[0]) * (boxB[3] - boxB[1])
        return inter / float(areaA + areaB - inter + 1e-6)

    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    video_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    video_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    clip_duration = (end_sec - start_sec) if end_sec is not None else duration_sec
    if clip_duration <= 0:
        clip_duration = duration_sec

    # Ambil hingga 16 sampel tersebar merata (lebih banyak untuk deteksi gerakan)
    samples = min(16, max(10, int(clip_duration * 2)))
    ts = np.linspace(start_sec, start_sec + clip_duration, num=samples)

    # Tracking wajah dengan motion score
    face_tracks = []  # list of dict: {"id":int,"bboxes":[],"areas":[],"centers":[],"motion_scores":[]}
    next_face_id = 1
    min_face_area = 0.003 * (video_w * video_h)  # threshold lebih rendah untuk menangkap wajah kecil

    # Fallback person tracking
    person_tracks = []
    next_person_id = 1
    min_person_area = 0.02 * (video_w * video_h)

    prev_gray = None  # untuk motion detection

    if fps and fps > 0:
        for t in ts:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
            ret, frame = cap.read()
            if not ret:
                continue

            # 1) Deteksi wajah dengan MediaPipe (jika tersedia)
            try:
                # MediaPipe memerlukan RGB
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            except Exception:
                gray = None
                prev_gray = None
                continue

            face_dets = []  # (x1,y1,x2,y2,area,motion_score)
            
            # MediaPipe Face Detection (opsional)
            results = None
            if face_detector is not None:
                try:
                    results = face_detector.process(frame_rgb)
                except Exception:
                    results = None
            
            if results and getattr(results, "detections", None):
                for detection in results.detections:
                    bbox = detection.location_data.relative_bounding_box
                    fx = int(bbox.xmin * video_w)
                    fy = int(bbox.ymin * video_h)
                    fw = int(bbox.width * video_w)
                    fh = int(bbox.height * video_h)
                    fx = max(0, fx)
                    fy = max(0, fy)
                    fw = min(fw, video_w - fx)
                    fh = min(fh, video_h - fy)
                    x1, y1, x2, y2 = float(fx), float(fy), float(fx + fw), float(fy + fh)
                    area = fw * fh
                    if area < min_face_area:
                        continue
                    motion_score = 0.0
                    if prev_gray is not None and gray is not None:
                        try:
                            margin = int(0.15 * fh)
                            roi_y1 = max(0, fy - margin)
                            roi_y2 = min(gray.shape[0], fy + fh + margin)
                            roi_x1 = max(0, fx)
                            roi_x2 = min(gray.shape[1], fx + fw)
                            if roi_y2 > roi_y1 and roi_x2 > roi_x1:
                                face_roi = gray[roi_y1:roi_y2, roi_x1:roi_x2]
                                prev_roi = prev_gray[roi_y1:roi_y2, roi_x1:roi_x2]
                                if face_roi.size > 0 and prev_roi.size > 0 and face_roi.shape == prev_roi.shape:
                                    diff = cv2.absdiff(face_roi, prev_roi)
                                    if diff.shape[0] > 2:
                                        mouth_region = diff[int(0.5*diff.shape[0]):, :]
                                        motion_score = float(np.mean(mouth_region))
                        except Exception:
                            motion_score = 0.0
                    face_dets.append((x1, y1, x2, y2, float(area), motion_score))

            prev_gray = gray.copy() if gray is not None else None

            # Tracking wajah via IoU
            assigned_faces = set()
            for di, d in enumerate(face_dets):
                best_iou, best_idx = 0.0, -1
                for ti, tr in enumerate(face_tracks):
                    last_box = tr["bboxes"][-1]
                    iou_val = iou(last_box, d[:4])
                    if iou_val > best_iou:
                        best_iou, best_idx = iou_val, ti
                if best_iou >= 0.3:  # threshold lebih rendah untuk tracking lebih stabil
                    tr = face_tracks[best_idx]
                    tr["bboxes"].append(d[:4])
                    tr["areas"].append(d[4])
                    cx = 0.5 * (d[0] + d[2])
                    tr["centers"].append(cx)
                    tr["motion_scores"].append(d[5])
                    assigned_faces.add(di)
            for di, d in enumerate(face_dets):
                if di in assigned_faces:
                    continue
                cx = 0.5 * (d[0] + d[2])
                face_tracks.append({
                    "id": next_face_id,
                    "bboxes": [d[:4]],
                    "areas": [d[4]],
                    "centers": [cx],
                    "motion_scores": [d[5]]
                })
                next_face_id += 1

            # 2) Fallback deteksi person (untuk kasus tanpa wajah yang konsisten)
            results = yolo_model(frame, verbose=False)
            person_dets = []
            for result in results:
                for box in result.boxes:
                    cls = int(box.cls[0])
                    conf = float(box.conf[0]) if box.conf is not None else 0.0
                    if cls != 0 or conf < 0.35:
                        continue
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    w = max(0, x2 - x1)
                    h = max(0, y2 - y1)
                    area = w * h
                    if area < min_person_area:
                        continue
                    person_dets.append((float(x1), float(y1), float(x2), float(y2), float(area)))

            assigned_persons = set()
            for di, d in enumerate(person_dets):
                best_iou, best_idx = 0.0, -1
                for ti, tr in enumerate(person_tracks):
                    last_box = tr["bboxes"][-1]
                    iou_val = iou(last_box, d[:4])
                    if iou_val > best_iou:
                        best_iou, best_idx = iou_val, ti
                if best_iou >= 0.5:
                    tr = person_tracks[best_idx]
                    tr["bboxes"].append(d[:4])
                    tr["areas"].append(d[4])
                    cx = 0.5 * (d[0] + d[2])
                    tr["centers"].append(cx)
                    assigned_persons.add(di)
            for di, d in enumerate(person_dets):
                if di in assigned_persons:
                    continue
                cx = 0.5 * (d[0] + d[2])
                person_tracks.append({
                    "id": next_person_id,
                    "bboxes": [d[:4]],
                    "areas": [d[4]],
                    "centers": [cx]
                })
                next_person_id += 1

    cap.release()

    # Util: pilih track dominan dengan bobot gerakan
    def pick_main_track(tracks_list, use_motion=False):
        if not tracks_list:
            return None
        def score(tr):
            base_score = len(tr["bboxes"]) * (sum(tr["areas"]) / max(1, len(tr["areas"])))
            if use_motion and "motion_scores" in tr and tr["motion_scores"]:
                # Berikan bobot besar pada wajah yang bergerak (berbicara)
                avg_motion = sum(tr["motion_scores"]) / len(tr["motion_scores"])
                motion_bonus = 1.0 + (avg_motion / 10.0)  # boost hingga 2-3x untuk wajah aktif
                return base_score * motion_bonus
            return base_score
        return max(tracks_list, key=lambda tr: score(tr))

    main_face = pick_main_track(face_tracks, use_motion=True)

    # Jika ada wajah dominan, fokuskan crop pada rentang wajah
    if main_face and video_w > 0:
        min_x1 = min(b[0] for b in main_face["bboxes"])
        max_x2 = max(b[2] for b in main_face["bboxes"])

        # Margin sekitar wajah untuk kenyamanan visual (lebih besar untuk kepala penuh)
        face_margin = max(30, int(0.15 * target_width))
        min_x1 = max(0, min_x1 - face_margin)
        max_x2 = min(video_w, max_x2 + face_margin)

        face_span = max_x2 - min_x1
        # Center wajah berbobot area agar stabil
        total_w = sum(main_face["areas"]) or 1.0
        weighted_center = int(sum(c * a for c, a in zip(main_face["centers"], main_face["areas"])) / total_w)

        if face_span >= target_width:
            # Jika rentang wajah lebih lebar dari crop, pusatkan di weighted_center
            crop_x = int(weighted_center - target_width // 2)
        else:
            # Jika wajah bisa muat, geser crop agar seluruh wajah selalu terlihat
            desired_left = int(min_x1)
            crop_x = desired_left
            # Blend dengan weighted center untuk stabilitas
            candidate = int(weighted_center - target_width // 2)
            crop_x = int(0.5 * crop_x + 0.5 * candidate)

        # Clamp ke batas frame
        crop_x = max(0, min(crop_x, video_w - target_width))
        
        # Debug log
        if "motion_scores" in main_face and main_face["motion_scores"]:
            avg_motion = sum(main_face["motion_scores"]) / len(main_face["motion_scores"])
            print(f"[*] Face detected - appearances: {len(main_face['bboxes'])}, avg motion: {avg_motion:.2f}, crop_x: {crop_x}")
        
        return crop_x

    # Fallback: gunakan person track jika wajah tidak konsisten
    main_person = pick_main_track(person_tracks, use_motion=False)
    if main_person and video_w > 0:
        print(f"[*] Fallback to person detection - appearances: {len(main_person['bboxes'])}")
        min_x1 = min(b[0] for b in main_person["bboxes"])
        max_x2 = max(b[2] for b in main_person["bboxes"])
        margin = 0.05 * video_w
        min_x1 = max(0, min_x1 - margin)
        max_x2 = min(video_w, max_x2 + margin)
        span = max_x2 - min_x1
        if span > target_width:
            center = min(video_w - target_width / 2, max(target_width / 2, 0.5 * (min_x1 + max_x2)))
            crop_x = int(center - target_width / 2)
        else:
            crop_x = int(min_x1)
        total_w = sum(main_person["areas"]) or 1.0
        weighted_center = int(sum(c * a for c, a in zip(main_person["centers"], main_person["areas"])) / total_w)
        blended = int(0.6 * crop_x + 0.4 * max(0, weighted_center - target_width // 2))
        crop_x = max(0, min(blended, video_w - target_width))
        return crop_x

    # Jika semua gagal, kembalikan crop tengah sebagai fallback aman
    print("[*] No face or person detected, using center crop")
    if video_w > 0:
        return max(0, (video_w - target_width) // 2)
    return 0

@app.route('/')
def index():
    return render_template('index.html')

def build_word_level_transcript(transcript_list):
    """
    Konversi transkrip chunk-level menjadi word-level dengan timestamp akurat.
    Kembalikan list of dicts: {"word": str, "start": float, "end": float, "sentence_index": int}
    """
    words_with_time = []
    sentence_idx = 0
    
    for entry in transcript_list:
        text = entry.get('text', '').strip()
        start_time = entry.get('start', 0)
        duration = entry.get('duration', 0)
        
        if not text or duration <= 0:
            continue
        
        # Split per kata
        words = text.split()
        if not words:
            continue
        
        # Estimasi waktu per kata berdasarkan durasi chunk
        time_per_word = duration / len(words)
        
        current_time = start_time
        for word in words:
            words_with_time.append({
                "word": word,
                "start": current_time,
                "end": current_time + time_per_word,
                "sentence_index": sentence_idx
            })
            current_time += time_per_word
        
        sentence_idx += 1
    
    return words_with_time

def find_sentence_boundaries(words_with_time, start_word_idx, end_word_idx):
    """
    Cari sentence boundary terdekat untuk start dan end word index.
    Kembalikan (adjusted_start_time, adjusted_end_time)
    """
    if not words_with_time or start_word_idx < 0 or end_word_idx >= len(words_with_time):
        return None, None
    
    # Cari awal sentence dari start_word_idx ke belakang
    start_sent_idx = words_with_time[start_word_idx]["sentence_index"]
    search_idx = start_word_idx
    while search_idx > 0 and words_with_time[search_idx - 1]["sentence_index"] == start_sent_idx:
        search_idx -= 1
    adjusted_start = words_with_time[search_idx]["start"]
    
    # Cari akhir sentence dari end_word_idx ke depan
    end_sent_idx = words_with_time[end_word_idx]["sentence_index"]
    search_idx = end_word_idx
    while search_idx < len(words_with_time) - 1 and words_with_time[search_idx + 1]["sentence_index"] == end_sent_idx:
        search_idx += 1
    adjusted_end = words_with_time[search_idx]["end"]
    
    return adjusted_start, adjusted_end

def call_groq_with_retry(api_key, prompt, max_retries=3, initial_wait=2):
    """
    Call Groq API dengan retry logic dan fallback models.
    
    Args:
        api_key: Groq API key
        prompt: Text prompt untuk Groq
        max_retries: Jumlah retry attempts
        initial_wait: Initial wait time before retry (seconds)
    
    Returns:
        Response text atau None jika semua gagal
    """
    if not api_key or api_key == "***REMOVED***":
        print("[ERROR] Groq API key belum diatur. Set GROQ_API_KEY di app.py")
        return None
    
    client = Groq(api_key=api_key)
    
    # Coba model utama + fallback models
    models_to_try = [GROQ_MODEL] + GROQ_FALLBACK_MODELS
    models_to_try = list(dict.fromkeys(models_to_try))  # Remove duplicates
    
    for model_name in models_to_try:
        print(f"[*] Trying Groq model: {model_name}")
        
        for attempt in range(max_retries):
            try:
                response = client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": "You are a helpful assistant that analyzes video transcripts and identifies the best moments for YouTube Shorts/TikTok clips. Always respond with valid JSON only."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=2000
                )
                print(f"[+] Successfully called Groq {model_name}")
                return response.choices[0].message.content
            
            except Exception as e:
                error_msg = str(e)
                
                # Check if it's a rate limit or overload error
                if "429" in error_msg or "overloaded" in error_msg or "rate_limit" in error_msg:
                    if attempt < max_retries - 1:
                        wait_time = initial_wait * (2 ** attempt)  # Exponential backoff
                        print(f"[!] Rate limited. Retrying in {wait_time}s... (Attempt {attempt + 1}/{max_retries})")
                        time.sleep(wait_time)
                        continue
                    else:
                        print(f"[WARN] Model {model_name} still rate limited after {max_retries} retries")
                        break
                
                # Auth errors
                elif "401" in error_msg or "UNAUTHENTICATED" in error_msg:
                    print(f"[ERROR] Authentication failed: {error_msg}")
                    return None
                
                # Invalid request
                elif "400" in error_msg:
                    print(f"[ERROR] Invalid request: {error_msg}")
                    return None
                
                else:
                    print(f"[WARN] Error with {model_name}: {error_msg[:100]}")
                    break
        
        print(f"[WARN] Model {model_name} failed, trying next fallback...")
    
    print("[ERROR] All Groq models failed. Please try again later.")
    return None

@app.route('/api/analyze', methods=['POST'])
def analyze_video():
    """
    Langkah 1: Ambil Transkrip dengan word-level timing & Tanya AI untuk klip terbaik.
    Jumlah klip dinamis berdasarkan kualitas momen, tidak fixed 10.
    """
    data = request.json
    video_url = data.get('url')
    
    # Gunakan API Key dari konfigurasi backend
    api_key = GROQ_API_KEY
    
    # Validasi API Key
    if not api_key or "MASUKKAN_GROQ_API_KEY" in api_key:
        return jsonify({"status": "error", "message": "Groq API Key belum disetting di file app.py. Dapatkan dari https://console.groq.com/keys"}), 400

    video_id = extract_video_id(video_url)
    if not video_id:
        return jsonify({"status": "error", "message": "URL YouTube tidak valid"}), 400

    try:
        # 1. Ambil Transkrip dengan Error Handling yang Kuat
        print(f"[*] Fetching transcript for {video_id}...")
        try:
            # Versi 1.2.3 menggunakan metode fetch/list, bukan get_transcript
            transcript_obj = YouTubeTranscriptApi().fetch(video_id, languages=['id', 'en'])
            transcript_list = transcript_obj.to_raw_data()
        except NoTranscriptFound:
            return jsonify({"status": "error", "message": "Video ini tidak memiliki subtitle/transkrip."}), 400
        except TranscriptsDisabled:
            return jsonify({"status": "error", "message": "Transkrip dimatikan oleh pemilik video."}), 400
        except Exception as e:
            return jsonify({"status": "error", "message": f"Gagal mengambil transkrip: {str(e)}"}), 500
        
        # 2. Build word-level transcript
        print("[*] Building word-level transcript...")
        words_with_time = build_word_level_transcript(transcript_list)
        if not words_with_time:
            return jsonify({"status": "error", "message": "Transkrip terlalu pendek atau tidak valid."}), 400
        
        # 3. Siapkan format transkrip untuk AI (word-by-word dengan waktu)
        transcript_formatted = ""
        for i, w in enumerate(words_with_time):
            if i % 5 == 0:  # Sampel untuk jaga panjang text
                transcript_formatted += f"[{w['start']:.1f}s] {w['word']} "
            if len(transcript_formatted) > 80000:  # Limit agar tidak terlalu panjang
                break
        
        # 4. Kirim ke Gemini dengan instruksi akurat
        prompt_v3 = f"""
Analisis transkrip video berikut. Temukan momen-momen TERBAIK yang layak dijadikan YouTube Shorts/TikTok.

PENTING:
- Klip harus berdurasi 30-60 detik OPTIMAL
- JANGAN potong di tengah-tengah kalimat atau kata
- Ambil momen yang memiliki nilai: informatif, menghibur, viral potential, atau penting
- Jumlah klip DINAMIS - bisa 3, 5, 8, 12, atau lebih tergantung kualitas momen
- Hanya return klip berkualitas tinggi, buang yang biasa saja
- Setiap klip harus punya alasan yang jelas

Transkrip (Waktu dalam detik):
{transcript_formatted}

Format response (JSON MURNI, TIDAK ADA MARKDOWN):
{{
    "total_duration": 123.5,
    "clips": [
        {{
            "title": "Judul Viral Ringkas",
            "start_word_index": 50,
            "end_word_index": 120,
            "reason": "Alasan memilih (informatif/menghibur/viral/penting)",
            "estimated_duration": 42
        }}
    ]
}}

CATATAN:
- start_word_index dan end_word_index merujuk ke posisi dalam daftar kata
- Pastikan index valid dan tidak overlap antar klip
- Prioritaskan kualitas daripada jumlah klip
"""

        print("[*] Sending to Groq for intelligent clip detection...")
        response_text = call_groq_with_retry(api_key, prompt_v3, max_retries=4, initial_wait=2)
        
        if response_text is None:
            return jsonify({
                "status": "error", 
                "message": "Groq API tidak tersedia. Kemungkinan: API key invalid atau rate limited. Dapatkan API key gratis dari https://console.groq.com/keys"
            }), 503

        cleaned_response = response_text.strip()
        # Hapus markdown code blocks jika ada
        if cleaned_response.startswith('```'):
            cleaned_response = cleaned_response.split('```')[1]
            if cleaned_response.startswith('json'):
                cleaned_response = cleaned_response[4:]
        if cleaned_response.endswith('```'):
            cleaned_response = cleaned_response[:-3]
        cleaned_response = cleaned_response.strip()
        
        try:
            ai_response = json.loads(cleaned_response)
        except json.JSONDecodeError as je:
            print(f"[WARN] Gagal parse JSON: {je}")
            print(f"[DEBUG] Response text: {cleaned_response[:500]}")
            return jsonify({"status": "error", "message": "Gagal memparsing respons AI. Coba lagi."}), 500
        
        # 5. Validasi dan adjust clip boundaries ke sentence boundaries
        clips_adjusted = []
        for clip in ai_response.get('clips', []):
            start_idx = clip.get('start_word_index', 0)
            end_idx = clip.get('end_word_index', 0)
            
            # Validasi index
            if start_idx < 0 or end_idx >= len(words_with_time) or start_idx >= end_idx:
                print(f"[WARN] Skipping invalid clip index range: {start_idx}-{end_idx}")
                continue
            
            # Adjust ke sentence boundary
            adjusted_start, adjusted_end = find_sentence_boundaries(words_with_time, start_idx, end_idx)
            
            if adjusted_start is None or adjusted_end is None:
                continue
            
            duration = adjusted_end - adjusted_start
            # Filter klip yang terlalu pendek atau terlalu panjang
            if duration < 25 or duration > 90:
                print(f"[WARN] Skipping clip with invalid duration: {duration:.1f}s")
                continue
            
            clips_adjusted.append({
                "title": clip.get('title', 'Untitled Clip'),
                "start_seconds": adjusted_start,
                "end_seconds": adjusted_end,
                "reason": clip.get('reason', 'Momen Penting'),
                "duration": duration
            })
        
        if not clips_adjusted:
            return jsonify({"status": "error", "message": "Tidak ada klip berkualitas yang ditemukan. Coba video lain."}), 400
        
        print(f"[*] Found {len(clips_adjusted)} high-quality clips (dynamically selected)")
        for i, c in enumerate(clips_adjusted):
            print(f"    Clip {i+1}: {c['title']} ({c['start_seconds']:.1f}s - {c['end_seconds']:.1f}s, {c['duration']:.1f}s)")
        
        return jsonify({"status": "success", "clips": clips_adjusted})

    except Exception as e:
        print(f"[ERROR] {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/process_batch', methods=['POST'])
def process_batch():
    """
    Langkah 2: Download Video Full & Potong Klip dengan Jumlah Dinamis.
    Setiap klip dijamin tidak memotong di tengah pembicaraan.
    """
    data = request.json
    video_url = data.get('url')
    clips = data.get('clips', [])
    
    if not clips:
        return jsonify({"status": "error", "message": "Tidak ada klip untuk diproses."}), 400
    
    video_id = extract_video_id(video_url)
    source_filename = os.path.join(SOURCE_FOLDER, f"source_{video_id}.mp4")
    
    try:
        # 1. Download Full Video (Sekali saja)
        if not os.path.exists(source_filename):
            print("[*] Downloading full source video...")
            cmd_download = [
                YTDLP_BIN,
                "-f", "bestvideo[ext=mp4][height<=1080]+bestaudio[ext=m4a]/best[ext=mp4]",
                "-o", source_filename,
                video_url
            ]
            try:
                subprocess.check_call(cmd_download)
            except FileNotFoundError:
                return jsonify({"status": "error", "message": "yt-dlp tidak ditemukan. Set YTDLP_BIN ke path yt-dlp.exe atau pastikan ada di PATH."}), 500
            except Exception as e:
                return jsonify({"status": "error", "message": f"Gagal download video: {str(e)}"}), 500
        
        processed_files = []
        total_clips = len(clips)

        # 2. Loop dan Proses Setiap Klip (dengan jumlah dinamis)
        for i, clip in enumerate(clips):
            start = float(clip.get('start_seconds', 0))
            end = float(clip.get('end_seconds', 0))
            duration = end - start
            
            # Validasi
            if duration <= 0:
                print(f"[WARN] Skipping clip {i+1}: duration invalid ({duration:.1f}s)")
                continue
            
            # Sanitize title untuk filename
            title_raw = clip.get('title', f'Clip_{i+1}')
            title_safe = "".join([c if c.isalnum() or c in '-_' else "_" for c in title_raw[:50]])
            
            output_filename = f"clip_{video_id}_{i+1:02d}_{title_safe}.mp4"
            output_path = os.path.join(UPLOAD_FOLDER, output_filename)
            thumb_filename = f"thumb_{video_id}_{i+1:02d}_{title_safe}.jpg"
            thumb_path = os.path.join(THUMB_FOLDER, thumb_filename)
            
            print(f"[*] Processing Clip {i+1}/{total_clips}: '{clip.get('title', 'Untitled')}' ({start:.1f}s - {end:.1f}s, {duration:.1f}s)")
            
            # Smart Crop Logic (sampling dalam rentang klip untuk fokus pembicara)
            crop_x = get_smart_crop_x(source_filename, start, end_sec=end)
            
            # FFmpeg Command: extract, crop, dan encode
            filter_complex = f"scale=-1:1080,crop=608:1080:{crop_x}:0"
            
            cmd_ffmpeg = [
                FFMPEG_BIN, "-y",
                "-ss", str(start),
                "-to", str(end),
                "-i", source_filename,
                "-vf", filter_complex,
                "-c:v", "libx264", "-preset", "fast",
                "-c:a", "aac",
                "-q:a", "5",
                output_path
            ]
            
            try:
                result = subprocess.call(cmd_ffmpeg, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if result != 0:
                    print(f"[WARN] FFmpeg returned non-zero exit code for clip {i+1}")
            except FileNotFoundError:
                return jsonify({"status": "error", "message": "ffmpeg tidak ditemukan. Set FFMPEG_BIN ke path ffmpeg.exe atau pastikan ada di PATH."}), 500
            except Exception as e:
                print(f"[WARN] Error processing clip {i+1}: {e}")
                continue

            # Generate thumbnail konsisten dengan crop video
            thumb_seek = start + min(2, duration / 2)  # 2 detik setelah start atau tengah klip
            cmd_thumb = [
                FFMPEG_BIN, "-y",
                "-ss", str(thumb_seek),
                "-i", source_filename,
                "-vframes", "1",
                "-vf", f"scale=-1:1080:force_original_aspect_ratio=decrease,crop=608:1080:{crop_x}:0",
                thumb_path
            ]
            
            try:
                subprocess.call(cmd_thumb, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception as e:
                print(f"[WARN] Failed to generate thumbnail for clip {i+1}: {e}")

            processed_files.append({
                "title": clip.get('title', 'Untitled Clip'),
                "file": output_filename,
                "url": f"/static/clips/{output_filename}",
                "thumbnail": f"/static/thumbnails/{thumb_filename}",
                "duration": duration,
                "reason": clip.get('reason', 'Momen Penting')
            })

        if not processed_files:
            return jsonify({"status": "error", "message": "Gagal memproses semua klip. Cek log untuk detail."}), 500

        print(f"[*] Successfully processed {len(processed_files)}/{total_clips} clips")
        return jsonify({
            "status": "success", 
            "results": processed_files,
            "total_clips": len(processed_files),
            "skipped": total_clips - len(processed_files)
        })

    except Exception as e:
        print(f"[ERROR] {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        # Hapus source video agar tidak menumpuk di storage
        if os.path.exists(source_filename):
            try:
                os.remove(source_filename)
                print("[*] Source video cleaned up")
            except Exception as cleanup_err:
                print(f"[WARN] Gagal menghapus source: {cleanup_err}")

if __name__ == '__main__':
    print("AI Auto-Clipper Running on http://localhost:5000")
    app.run(debug=True, port=5000)
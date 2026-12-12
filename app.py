import os
import sqlite3
import json
import re
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, session, abort
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "ganti-secret-key-ini-untuk-deployment"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
    PERMANENT_SESSION_LIFETIME=60 * 60 * 8,
)

DB_PATH = os.path.join(app.root_path, "skin_expert.db")
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")

CATEGORIES = [
    ("K01", "Gejala Sensasi Kulit", "Rasa yang dirasakan pada permukaan kulit"),
    ("K02", "Perubahan Warna Kulit", "Perubahan warna atau munculnya bercak"),
    ("K03", "Perubahan Tekstur Kulit", "Perubahan tekstur dan permukaan kulit"),
    ("K04", "Bintik dan Benjolan", "Bintik, komedo, jerawat, atau benjolan"),
    ("K05", "Kondisi Permukaan Kulit", "Kondisi minyak, kelembapan, dan peradangan"),
    ("K06", "Luka dan Infeksi", "Luka, kerak, atau tanda yang perlu diperiksa"),
    ("K07", "Rambut dan Kulit Kepala", "Keluhan pada kulit kepala"),
]

SYMPTOMS = [
    ("G01","K01","Kulit terasa gatal"),
    ("G02","K01","Kulit terasa perih"),
    ("G03","K01","Kulit terasa panas"),
    ("G04","K01","Kulit terasa nyeri"),
    ("G05","K01","Kulit terasa seperti terbakar"),
    ("G06","K01","Kulit terasa kesemutan"),
    ("G07","K02","Kulit tampak kemerahan"),
    ("G08","K02","Muncul bercak putih"),
    ("G09","K02","Muncul bercak kehitaman"),
    ("G10","K02","Warna kulit tampak tidak merata"),
    ("G11","K02","Muncul bercak kecokelatan"),
    ("G12","K03","Kulit terasa kering"),
    ("G13","K03","Kulit tampak bersisik"),
    ("G14","K03","Kulit terasa kasar"),
    ("G15","K03","Kulit tampak menebal"),
    ("G16","K03","Kulit mengelupas"),
    ("G17","K03","Kulit pecah-pecah"),
    ("G18","K04","Muncul jerawat"),
    ("G19","K04","Muncul komedo"),
    ("G20","K04","Muncul bintik merah"),
    ("G21","K04","Muncul benjolan kecil"),
    ("G22","K04","Muncul lepuhan kecil berisi cairan"),
    ("G23","K04","Muncul bentol pada kulit"),
    ("G24","K05","Kulit terasa berminyak"),
    ("G25","K05","Kulit sangat kering"),
    ("G26","K05","Kulit tampak terlalu lembap"),
    ("G27","K05","Kulit mengalami pembengkakan"),
    ("G28","K05","Kulit tampak mengalami peradangan"),
    ("G29","K06","Muncul luka terbuka"),
    ("G30","K06","Muncul kerak pada kulit"),
    ("G31","K06","Keluar cairan atau nanah dari luka"),
    ("G32","K06","Luka sulit sembuh"),
    ("G33","K06","Area kulit terasa nyeri saat disentuh"),
    ("G34","K07","Kulit kepala terasa gatal"),
    ("G35","K07","Kulit kepala tampak bersisik"),
    ("G36","K07","Muncul ketombe berlebihan"),
    ("G37","K07","Kulit kepala tampak kemerahan"),
    ("G38","K07","Muncul benjolan pada kulit kepala"),
]

# Aturan demonstrasi untuk pembelajaran; bukan kriteria diagnosis klinis tervalidasi.
RULES = [
    {"code":"R01","name":"Dugaan dermatitis/eksim","conditions":["G01","G07","G12"],
     "description":"Gatal, kemerahan, dan kulit kering dapat ditemukan pada beberapa bentuk dermatitis/eksim."},
    {"code":"R02","name":"Dugaan acne (jerawat)","conditions":["G18","G19","G24"],
     "description":"Jerawat, komedo, dan kulit berminyak dapat berkaitan dengan acne."},
    {"code":"R03","name":"Dugaan psoriasis","conditions":["G01","G13","G15"],
     "description":"Gatal, sisik, dan penebalan kulit dapat ditemukan pada psoriasis maupun kondisi lain."},
    {"code":"R04","name":"Dugaan reaksi alergi kulit/urtikaria","conditions":["G01","G20","G23"],
     "description":"Gatal, bintik, dan bentol dapat terjadi pada reaksi alergi atau kondisi lain."},
    {"code":"R05","name":"Dugaan infeksi jamur kulit (kurap)","conditions":["G01","G07","G13"],
     "description":"Gatal, kemerahan, dan sisik dapat ditemukan pada infeksi jamur maupun kondisi lain."},
    {"code":"R06","name":"Dugaan dermatitis seboroik","conditions":["G34","G35","G37"],
     "description":"Gatal, sisik, dan kemerahan pada kulit kepala dapat ditemukan pada dermatitis seboroik atau kondisi lain."},
    {"code":"R07","name":"Dugaan iritasi kulit","conditions":["G02","G03","G07"],
     "description":"Perih, panas, dan kemerahan dapat terjadi akibat iritasi, tetapi penyebab lain tetap mungkin."},
    {"code":"R08","name":"Dugaan gangguan kulit dengan lepuhan","conditions":["G01","G22","G07"],
     "description":"Gatal, lepuhan, dan kemerahan memerlukan penilaian lebih lanjut untuk mengetahui penyebabnya."},
]

# Sepuluh skenario misi edukasi. Gejala hanya petunjuk investigasi;
# aturan IF-THEN di basis pengetahuan tetap menjadi satu-satunya dasar inferensi.
MISSIONS = [
    {"level":1,"title":"Gatal di Area Lengan","patient":"“Sejak beberapa hari ini lengan saya sering terasa gatal. Kulitnya juga tampak kemerahan dan terasa kering. Bisa bantu periksa?”","clues":["G01","G07","G12"],"zones":[1,2,3]},
    {"level":2,"title":"Wajah Berminyak","patient":"“Wajah saya sering terlihat mengilap. Saya menemukan komedo dan beberapa jerawat yang muncul bergantian.”","clues":["G18","G19","G24"],"zones":[4,5]},
    {"level":3,"title":"Kulit Menebal dan Bersisik","patient":"“Ada bagian kulit yang terasa gatal, permukaannya bersisik, dan terlihat lebih tebal dari biasanya.”","clues":["G01","G13","G15"],"zones":[1,3]},
    {"level":4,"title":"Bentol Setelah Beraktivitas","patient":"“Kulit saya tiba-tiba gatal. Muncul bintik-bintik merah dan bentol di beberapa bagian.”","clues":["G01","G20","G23"],"zones":[1,2,4]},
    {"level":5,"title":"Bercak Bersisik","patient":"“Ada bercak kemerahan yang terasa gatal. Permukaannya juga terlihat bersisik.”","clues":["G01","G07","G13"],"zones":[1,2,3]},
    {"level":6,"title":"Keluhan Kulit Kepala","patient":"“Kulit kepala saya sering gatal, banyak sisik atau ketombe, dan beberapa bagian tampak kemerahan.”","clues":["G34","G35","G37"],"zones":[7]},
    {"level":7,"title":"Kulit Terasa Panas dan Perih","patient":"“Setelah menggunakan suatu produk, kulit saya terasa perih dan panas. Area tersebut juga terlihat kemerahan.”","clues":["G02","G03","G07"],"zones":[1,2]},
    {"level":8,"title":"Muncul Lepuhan Kecil","patient":"“Kulit saya terasa gatal. Ada lepuhan kecil berisi cairan dan area di sekitarnya tampak kemerahan.”","clues":["G01","G22","G07"],"zones":[1,2,4]},
    {"level":9,"title":"Jerawat dan Benjolan Kecil","patient":"“Di wajah saya muncul jerawat dan komedo. Selain itu, ada beberapa benjolan kecil dan kulit terasa berminyak.”","clues":["G18","G19","G21","G24"],"zones":[4,5]},
    {"level":10,"title":"Kulit Mengelupas dan Bersisik","patient":"“Ada area kulit yang gatal dan kemerahan. Bagian itu juga bersisik serta mulai mengelupas.”","clues":["G01","G07","G13","G16"],"zones":[1,2,3]},
]

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def column_exists(conn, table, column):
    return any(row["name"] == column for row in conn.execute(f"PRAGMA table_info({table})"))

def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL COLLATE NOCASE UNIQUE,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL COLLATE NOCASE UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            code TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS symptoms (
            code TEXT PRIMARY KEY,
            category_code TEXT NOT NULL,
            name TEXT NOT NULL,
            FOREIGN KEY(category_code) REFERENCES categories(code)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS rules (
            code TEXT PRIMARY KEY, name TEXT NOT NULL,
            conditions_json TEXT NOT NULL, description TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS consultations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            selected_codes TEXT NOT NULL,
            result TEXT NOT NULL,
            matched_rules TEXT NOT NULL
        )
    """)
    # Migrasi aman: data konsultasi versi lama tetap ada dan user_id = NULL
    # sehingga menjadi riwayat anonim, tidak dihapus atau dipindahkan ke akun baru.
    if not column_exists(conn, "consultations", "user_id"):
        conn.execute("ALTER TABLE consultations ADD COLUMN user_id INTEGER REFERENCES users(id)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS consultation_details (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            consultation_id INTEGER NOT NULL,
            detail_type TEXT NOT NULL,
            detail_json TEXT NOT NULL,
            FOREIGN KEY(consultation_id) REFERENCES consultations(id) ON DELETE CASCADE
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_consultations_user ON consultations(user_id)")
    for code, name, desc in CATEGORIES:
        conn.execute("INSERT OR IGNORE INTO categories(code,name,description) VALUES(?,?,?)", (code,name,desc))
    for code, category_code, name in SYMPTOMS:
        conn.execute("INSERT OR IGNORE INTO symptoms(code,category_code,name) VALUES(?,?,?)",
                     (code,category_code,name))
    for rule in RULES:
        conn.execute(
            "INSERT OR IGNORE INTO rules(code,name,conditions_json,description) VALUES(?,?,?,?)",
            (rule["code"],rule["name"],json.dumps(rule["conditions"]),rule["description"])
        )
    # Admin demo dibuat hanya jika username tersebut belum ada.
    existing = conn.execute("SELECT id FROM users WHERE username=?", (ADMIN_USERNAME,)).fetchone()
    if not existing:
        conn.execute(
            "INSERT INTO users(username,full_name,email,password_hash,role,created_at) VALUES(?,?,?,?,?,?)",
            (ADMIN_USERNAME, "Administrator", "admin@localhost",
             generate_password_hash(ADMIN_PASSWORD), "admin",
             datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
    conn.commit()
    conn.close()

def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    conn = get_db()
    user = conn.execute(
        "SELECT id,username,full_name,email,role FROM users WHERE id=?", (user_id,)
    ).fetchone()
    conn.close()
    if not user:
        session.clear()
        return None
    return user

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            flash("Silakan login terlebih dahulu untuk mengakses fitur tersebut.", "warning")
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user or user["role"] != "admin":
            flash("Halaman tersebut hanya dapat diakses administrator.", "danger")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def inject_user():
    return {"logged_user": current_user()}

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user():
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not all([full_name, username, email, password, confirm]):
            flash("Semua kolom wajib diisi.", "warning")
        elif len(full_name) < 2:
            flash("Nama lengkap minimal 2 karakter.", "warning")
        elif not re.fullmatch(r"[A-Za-z0-9_.-]{4,24}", username):
            flash("Username harus 4–24 karakter dan hanya boleh berisi huruf, angka, titik, garis bawah, atau tanda hubung.", "warning")
        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            flash("Format email tidak valid.", "warning")
        elif len(password) < 8:
            flash("Password minimal 8 karakter.", "warning")
        elif password != confirm:
            flash("Konfirmasi password tidak sama.", "warning")
        else:
            conn = get_db()
            try:
                conn.execute(
                    "INSERT INTO users(username,full_name,email,password_hash,role,created_at) VALUES(?,?,?,?,?,?)",
                    (username,full_name,email,generate_password_hash(password),"user",
                     datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                )
                conn.commit()
                flash("Registrasi berhasil. Silakan login menggunakan akun baru.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("Username atau email sudah digunakan.", "danger")
            finally:
                conn.close()
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        identity = request.form.get("identity", "").strip()
        password = request.form.get("password", "")
        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username=? OR email=?", (identity,identity.lower())
        ).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session.permanent = True
            flash("Login berhasil. Selamat datang, " + user["full_name"] + "!", "success")
            next_url = request.args.get("next", "")
            if next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            return redirect(url_for("dashboard"))
        flash("Username/email atau password tidak sesuai.", "danger")
    return render_template("login.html")

@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("Anda sudah logout.", "success")
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    conn = get_db()
    total = conn.execute("SELECT COUNT(*) FROM consultations WHERE user_id=?", (user["id"],)).fetchone()[0]
    recent = conn.execute(
        "SELECT id,created_at,result,matched_rules FROM consultations WHERE user_id=? ORDER BY id DESC LIMIT 5",
        (user["id"],)
    ).fetchall()
    conn.close()
    return render_template("dashboard.html", user=user, total=total, recent=recent)

@app.route("/konsultasi", methods=["GET", "POST"])
@login_required
def konsultasi():
    requested_level = request.args.get("level", type=int)
    if requested_level is not None:
        session["skinquest_level"] = max(1, min(10, requested_level))
    level = max(1, min(10, int(session.get("skinquest_level", 1))))
    mission = MISSIONS[level - 1]
    conn = get_db()
    categories = conn.execute("SELECT * FROM categories ORDER BY code").fetchall()
    symptoms = conn.execute("SELECT * FROM symptoms ORDER BY code").fetchall()
    rules_rows = conn.execute("SELECT * FROM rules ORDER BY code").fetchall()
    conn.close()
    grouped = []
    for cat in categories:
        grouped.append({
            "code":cat["code"], "name":cat["name"], "description":cat["description"],
            "symptoms":[dict(s) for s in symptoms if s["category_code"] == cat["code"]]
        })
    if request.method == "POST":
        selected = list(dict.fromkeys(request.form.getlist("symptoms")))
        valid_codes = {s["code"] for s in symptoms}
        selected = [code for code in selected if code in valid_codes]
        if not selected:
            flash("Pilih minimal satu gejala sebelum memproses identifikasi.", "warning")
            return render_template("consultation.html", categories=grouped, mission=mission)
        selected_set = set(selected)
        ranked = []
        symptom_lookup = {s["code"]:s["name"] for s in symptoms}
        for row in rules_rows:
            required = set(json.loads(row["conditions_json"]))
            overlap = required & selected_set
            if overlap:
                missing = required - selected_set
                ranked.append({
                    "code":row["code"], "name":row["name"], "description":row["description"],
                    "conditions":row_codes_order(required, required, symptoms),
                    "condition_items":[
                        {"code":s["code"], "name":s["name"], "matched":s["code"] in overlap}
                        for s in symptoms if s["code"] in required
                    ],
                    "matched_count":len(overlap),
                    "total_count":len(required), "score":round(len(overlap)/len(required)*100),
                    "matched_names":[symptom_lookup[c] for c in row_codes_order(required, overlap, symptoms)],
                    "missing_names":[symptom_lookup[c] for c in row_codes_order(required, missing, symptoms)],
                    "complete":not missing
                })
        ranked.sort(key=lambda x:(x["complete"],x["matched_count"],x["score"]), reverse=True)
        top = ranked[:3]
        exact = [r for r in top if r["complete"]]
        if exact:
            result_text = "Aturan lengkap terpenuhi"
        elif top:
            result_text = "Ditemukan kandidat aturan yang mendekati"
        else:
            result_text = "Belum ada aturan yang berkaitan dengan gejala terpilih"
        selected_names = [symptom_lookup[c] for c in selected]
        conn = get_db()
        cur = conn.execute(
            "INSERT INTO consultations(user_id,created_at,selected_codes,result,matched_rules) VALUES(?,?,?,?,?)",
            (session["user_id"],datetime.now().strftime("%d-%m-%Y %H:%M"),
             json.dumps(selected),result_text,json.dumps([r["code"] for r in top]))
        )
        consultation_id = cur.lastrowid
        conn.execute(
            "INSERT INTO consultation_details(consultation_id,detail_type,detail_json) VALUES(?,?,?)",
            (consultation_id,"inference",json.dumps({"selected_names":selected_names,"ranked_rules":top},ensure_ascii=False))
        )
        conn.commit()
        conn.close()
        return render_template("result.html", selected=selected_names, matched=top,
                               consultation_id=consultation_id, has_match=bool(top),
                               has_exact=bool(exact), mission=mission,
                               next_level=(level + 1 if level < 10 else 1),
                               campaign_complete=(level == 10))
    return render_template("consultation.html", categories=grouped, mission=mission)

def row_codes_order(required, subset, symptoms):
    return [s["code"] for s in symptoms if s["code"] in subset and s["code"] in required]

@app.route("/riwayat")
@login_required
def history():
    user = current_user()
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM consultations WHERE user_id=? ORDER BY id DESC LIMIT 100",
        (user["id"],)
    ).fetchall()
    conn.close()
    lookup = {code:name for code,_,name in SYMPTOMS}
    items = []
    for row in rows:
        codes = json.loads(row["selected_codes"])
        items.append({**dict(row),"symptoms":[lookup.get(c,c) for c in codes],
                      "rules":json.loads(row["matched_rules"])})
    return render_template("history.html", rows=items)

@app.route("/riwayat/<int:consultation_id>")
@login_required
def history_detail(consultation_id):
    user = current_user()
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM consultations WHERE id=? AND user_id=?",
        (consultation_id,user["id"])
    ).fetchone()
    detail = conn.execute(
        "SELECT detail_json FROM consultation_details WHERE consultation_id=? AND detail_type='inference' ORDER BY id DESC LIMIT 1",
        (consultation_id,)
    ).fetchone() if row else None
    conn.close()
    if not row:
        abort(404)
    lookup = {code:name for code,_,name in SYMPTOMS}
    selected_codes = json.loads(row["selected_codes"])
    data = json.loads(detail["detail_json"]) if detail else None
    if data:
        selected_names = data["selected_names"]
        matched = data["ranked_rules"]
    else:
        selected_names = [lookup.get(c,c) for c in selected_codes]
        matched = []
    return render_template("history_detail.html", row=row, selected=selected_names,
                           matched=matched, has_match=bool(matched),
                           has_exact=any(r.get("complete") for r in matched))

@app.route("/riwayat/<int:consultation_id>/hapus", methods=["POST"])
@login_required
def delete_history(consultation_id):
    user = current_user()
    conn = get_db()
    cur = conn.execute(
        "DELETE FROM consultations WHERE id=? AND user_id=?",
        (consultation_id,user["id"])
    )
    conn.commit()
    conn.close()
    if cur.rowcount:
        flash("Riwayat konsultasi berhasil dihapus.", "success")
    else:
        flash("Riwayat tidak ditemukan atau bukan milik akun Anda.", "warning")
    return redirect(url_for("history"))

@app.route("/tentang")
def about():
    conn = get_db()
    categories = conn.execute("SELECT * FROM categories ORDER BY code").fetchall()
    symptoms = conn.execute("SELECT * FROM symptoms ORDER BY code").fetchall()
    rules_rows = conn.execute("SELECT * FROM rules ORDER BY code").fetchall()
    conn.close()
    symptom_lookup = {s["code"]:s["name"] for s in symptoms}
    rules = []
    for r in rules_rows:
        codes = json.loads(r["conditions_json"])
        rules.append({**dict(r),"conditions":codes,
                      "condition_names":[symptom_lookup.get(c,c) for c in codes]})
    return render_template("about.html", rules=rules, categories=categories, symptom_count=len(symptoms))


# Alias kompatibilitas untuk template/tautan versi sebelumnya.
app.add_url_rule("/tentang", endpoint="tentang", view_func=about)

@app.route("/admin")
@admin_required
def admin():
    conn = get_db()
    users = conn.execute("SELECT id,username,full_name,email,role,created_at FROM users ORDER BY id DESC").fetchall()
    symptoms = conn.execute("SELECT * FROM symptoms ORDER BY category_code,code").fetchall()
    total_consultations = conn.execute("SELECT COUNT(*) FROM consultations").fetchone()[0]
    anonymous_count = conn.execute("SELECT COUNT(*) FROM consultations WHERE user_id IS NULL").fetchone()[0]
    rules = conn.execute("SELECT * FROM rules ORDER BY code").fetchall()
    conn.close()
    return render_template("admin.html", users=users, symptoms=symptoms, total=total_consultations,
                           anonymous_count=anonymous_count, rules=rules, categories=CATEGORIES)

@app.route("/admin/legacy")
@admin_required
def legacy_history():
    conn = get_db()
    rows = conn.execute(
        "SELECT id,created_at,selected_codes,result,matched_rules FROM consultations WHERE user_id IS NULL ORDER BY id DESC LIMIT 100"
    ).fetchall()
    conn.close()
    lookup = {code:name for code,_,name in SYMPTOMS}
    items = []
    for row in rows:
        items.append({**dict(row),"symptoms":[lookup.get(c,c) for c in json.loads(row["selected_codes"])]})
    return render_template("legacy_history.html", rows=items)

@app.route("/admin/gejala/tambah", methods=["POST"])
@admin_required
def add_symptom():
    code = request.form.get("code","").strip().upper()
    name = request.form.get("name","").strip()
    category_code = request.form.get("category_code","").strip()
    allowed = {c[0] for c in CATEGORIES}
    if not re.fullmatch(r"G\d{2,3}",code) or not name or category_code not in allowed:
        flash("Kode, nama, dan kategori gejala tidak valid.", "warning")
    else:
        conn = get_db()
        try:
            conn.execute("INSERT INTO symptoms(code,category_code,name) VALUES(?,?,?)",(code,category_code,name))
            conn.commit()
            flash("Gejala berhasil ditambahkan. Gejala baru belum otomatis menjadi kondisi aturan.", "success")
        except sqlite3.IntegrityError:
            flash("Kode gejala sudah digunakan.", "danger")
        finally:
            conn.close()
    return redirect(url_for("admin"))

@app.route("/admin/gejala/hapus/<code>", methods=["POST"])
@admin_required
def delete_symptom(code):
    conn = get_db()
    used = False
    for row in conn.execute("SELECT conditions_json FROM rules"):
        if code in json.loads(row["conditions_json"]):
            used = True
            break
    if used:
        conn.close()
        flash("Gejala ini digunakan oleh aturan aktif dan tidak dapat dihapus.", "warning")
    else:
        conn.execute("DELETE FROM symptoms WHERE code=?",(code,))
        conn.commit()
        conn.close()
        flash("Gejala berhasil dihapus.", "success")
    return redirect(url_for("admin"))

@app.errorhandler(404)
def not_found(_):
    return render_template("404.html"),404

init_db()

if __name__ == "__main__":
    app.run(debug=True)

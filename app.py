import os
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.utils import secure_filename
import oss2
from dotenv import load_dotenv
from datetime import datetime, timedelta
import json
import uuid
from functools import wraps
import logging

# تحميل ملف البيئة
load_dotenv("slim.env")

# إعدادات التطبيق
OSS_KEY = os.getenv("OSS_KEY")
OSS_SECRET = os.getenv("OSS_SECRET")
OSS_BUCKET = os.getenv("OSS_BUCKET", "cloudfileuploadeer-1")
OSS_ENDPOINT = os.getenv("OSS_ENDPOINT", "oss-me-central-1.aliyuncs.com")

ACCESS_USER = os.getenv("ACCESS_USER", "admin")
ACCESS_PASS = os.getenv("ACCESS_PASS", "12345")

# إعداد التسجيل
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

print("=" * 60)
print("🔍 فحص إعدادات OSS:")
print(f"📦 OSS_BUCKET: {OSS_BUCKET}")
print(f"📍 OSS_ENDPOINT: {OSS_ENDPOINT}")
print(f"🔑 OSS_KEY: {OSS_KEY[:15]}..." if OSS_KEY else "❌ OSS_KEY: Not found")
print(f"👤 ACCESS_USER: {ACCESS_USER}")
print("=" * 60)

# تهيئة الاتصال بـ OSS
bucket = None
try:
    auth = oss2.Auth(OSS_KEY, OSS_SECRET)
    bucket = oss2.Bucket(auth, OSS_ENDPOINT, OSS_BUCKET)
    
    # اختبار الاتصال
    bucket_info = bucket.get_bucket_info()
    print(f"✅ تم الاتصال بـ OSS بنجاح")
    print(f"📦 Bucket: {bucket_info.name}")
    print(f"📍 المنطقة: {bucket_info.location}")
    print(f"📅 تاريخ الإنشاء: {bucket_info.creation_date}")
    
except Exception as e:
    print(f"❌ فشل الاتصال بـ OSS: {e}")
    bucket = None

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "super-secret-key-2024")
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB حد الرفع

# تخزين البيانات (في بيئة حقيقية استخدم قاعدة بيانات)
file_metadata = {}
user_sessions = {}
file_access_log = []

# ديكورات التحقق
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user" not in session:
            flash("⚠️ يرجى تسجيل الدخول أولاً", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user" not in session or session.get("user") != "admin":
            flash("❌ غير مصرح بالوصول", "danger")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated_function

# دوال المساعدة
def generate_download_url(filename, expires=3600):
    try:
        if bucket:
            url = bucket.sign_url('GET', filename, expires)
            return url
        return None
    except Exception as e:
        logger.error(f"خطأ في إنشاء رابط التحميل: {e}")
        return None

def generate_share_url(filename, expires=24*3600):
    try:
        if bucket:
            url = bucket.sign_url('GET', filename, expires)
            return url
        return None
    except Exception as e:
        logger.error(f"خطأ في إنشاء رابط المشاركة: {e}")
        return None

def get_file_details(filename):
    try:
        if bucket:
            object_info = bucket.get_object_meta(filename)
            metadata = file_metadata.get(filename, {})
            
            return {
                'name': filename,
                'size': object_info.content_length,
                'last_modified': object_info.last_modified,
                'content_type': object_info.content_type,
                'etag': object_info.etag,
                'storage_class': 'Standard',
                'metadata': metadata
            }
        return None
    except Exception as e:
        logger.error(f"خطأ في جلب تفاصيل الملف: {e}")
        return None

def log_file_access(action, filename, user=None):
    log_entry = {
        'timestamp': datetime.now().isoformat(),
        'action': action,
        'filename': filename,
        'user': user or session.get('user', 'unknown'),
        'ip': request.remote_addr
    }
    file_access_log.append(log_entry)
    logger.info(f"File Access: {action} - {filename} by {user}")

# المسارات الرئيسية
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    lang = request.args.get("lang", session.get("lang", "ar"))
    
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        lang = request.form.get("lang", "ar")
        
        # التحقق من بيانات الدخول
        if username == ACCESS_USER and password == ACCESS_PASS:
            session["user"] = username
            session["lang"] = lang
            session["session_id"] = str(uuid.uuid4())
            session["is_admin"] = (username == "admin")  # إضافة صلاحية admin
            
            user_sessions[session["session_id"]] = {
                'username': username,
                'login_time': datetime.now(),
                'ip': request.remote_addr,
                'is_admin': (username == "admin")
            }
            
            log_file_access("login", "system", username)
            flash("✅ تم تسجيل الدخول بنجاح" if lang=="ar" else "✅ Login successful", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("❌ اسم المستخدم أو كلمة المرور غير صحيحة" if lang=="ar" else "❌ Wrong username or password", "danger")
            return redirect(url_for("login", lang=lang))
    
    return render_template("login.html", lang=lang)

@app.route("/dashboard")
@login_required
def dashboard():
    lang = session.get("lang", "ar")
    
    # إحصائيات
    total_files = 0
    total_size = 0
    file_types = {}
    
    if bucket:
        try:
            for obj in oss2.ObjectIterator(bucket):
                total_files += 1
                total_size += obj.size
                
                # تحليل أنواع الملفات
                ext = os.path.splitext(obj.key)[1].lower() or 'no-extension'
                file_types[ext] = file_types.get(ext, 0) + 1
                
        except Exception as e:
            logger.error(f"خطأ في حساب الإحصائيات: {e}")
    
    return render_template("dashboard.html", 
                         lang=lang,
                         total_files=total_files,
                         total_size=total_size,
                         file_types=file_types,
                         recent_activity=file_access_log[-10:][::-1])

@app.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    lang = session.get("lang", "ar")

    if request.method == "POST":
        if "file" not in request.files:
            flash("⚠️ لم يتم اختيار ملف" if lang == "ar" else "⚠️ No file selected", "warning")
            return redirect(request.url)

        file = request.files["file"]
        if file.filename == "":
            flash("⚠️ اختر ملف أولاً" if lang == "ar" else "⚠️ Choose a file first", "warning")
            return redirect(request.url)

        if file and bucket:
            try:
                filename = secure_filename(file.filename)
                logger.info(f"جاري رفع الملف: {filename} بواسطة {session['user']}")
                
                # التحقق من حجم الملف
                file.seek(0, os.SEEK_END)
                file_size = file.tell()
                file.seek(0)
                
                if file_size > 100 * 1024 * 1024:  # 100MB
                    flash("❌ حجم الملف كبير جداً (الحد الأقصى 100MB)" if lang == "ar" else "❌ File too large (max 100MB)", "danger")
                    return redirect(request.url)
                
                result = bucket.put_object(filename, file)
                logger.info(f"تم الرفع بنجاح - الملف: {filename} - الحالة: {result.status}")
                
                log_file_access("upload", filename)
                flash(f"✅ تم رفع الملف {filename} بنجاح إلى OSS" if lang == "ar" else f"✅ File {filename} uploaded successfully to OSS", "success")
                return redirect(url_for("files"))
                
            except Exception as e:
                error_msg = str(e)
                logger.error(f"خطأ في رفع الملف: {error_msg}")
                flash(f"❌ خطأ في رفع الملف: {error_msg}" if lang == "ar" else f"❌ Error uploading file: {error_msg}", "danger")
        else:
            if not bucket:
                flash("❌ فشل الاتصال بـ OSS" if lang == "ar" else "❌ OSS connection failed", "danger")
            else:
                flash("❌ خدمة OSS غير متاحة" if lang == "ar" else "❌ OSS service unavailable", "danger")
        
        return redirect(url_for("files"))

    return render_template("upload.html", lang=lang)

@app.route("/files")
@login_required
def files():
    lang = session.get("lang", "ar")
    
    files_list = []
    if bucket:
        try:
            file_count = 0
            for obj in oss2.ObjectIterator(bucket):
                try:
                    last_modified = datetime.strptime(obj.last_modified, "%a, %d %b %Y %H:%M:%S %Z").strftime("%Y-%m-%d %H:%M:%S")
                except:
                    last_modified = obj.last_modified
                
                download_url = generate_download_url(obj.key)
                files_list.append({
                    'name': obj.key, 
                    'size': obj.size, 
                    'last_modified': last_modified, 
                    'download_url': download_url,
                    'metadata': file_metadata.get(obj.key, {})
                })
                file_count += 1
            
            logger.info(f"تم جلب {file_count} ملف من OSS")
            
        except Exception as e:
            logger.error(f"خطأ في جلب الملفات: {str(e)}")
            flash(f"❌ خطأ في جلب الملفات: {str(e)}" if lang=="ar" else f"❌ Error fetching files: {str(e)}", "danger")
    else:
        flash("❌ فشل الاتصال بـ OSS" if lang=="ar" else "❌ OSS connection failed", "danger")
    
    return render_template("files.html", files=files_list, lang=lang)

@app.route("/download/<filename>")
@login_required
def download_file(filename):
    try:
        download_url = generate_download_url(filename)
        if download_url:
            log_file_access("download", filename)
            return redirect(download_url)
        else:
            flash("❌ تعذر إنشاء رابط التحميل", "danger")
    except Exception as e:
        logger.error(f"خطأ في التحميل: {str(e)}")
        flash(f"❌ خطأ في التحميل: {str(e)}", "danger")
    return redirect(url_for("files"))

@app.route("/delete/<filename>")
@login_required
def delete_file(filename):
    lang = session.get("lang", "ar")
    if bucket:
        try:
            bucket.delete_object(filename)
            if filename in file_metadata:
                del file_metadata[filename]
            
            log_file_access("delete", filename)
            flash(f"✅ تم حذف الملف {filename} بنجاح" if lang=="ar" else f"✅ File {filename} deleted successfully", "success")
        except Exception as e:
            logger.error(f"خطأ في حذف الملف: {str(e)}")
            flash(f"❌ خطأ في حذف الملف: {str(e)}" if lang=="ar" else f"❌ Error deleting file: {str(e)}", "danger")
    else:
        flash("❌ خدمة OSS غير متاحة", "danger")
    return redirect(url_for("files"))

# API endpoints
@app.route("/api/file/details/<filename>")
@login_required
def api_file_details(filename):
    try:
        details = get_file_details(filename)
        if details:
            return jsonify(details)
        else:
            return jsonify({"error": "File not found"}), 404
    except Exception as e:
        logger.error(f"API Error - File details: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/file/share/<filename>")
@login_required
def api_file_share(filename):
    try:
        share_url = generate_share_url(filename, expires=24*3600)
        if share_url:
            log_file_access("share", filename)
            return jsonify({"share_url": share_url})
        else:
            return jsonify({"error": "Failed to generate share link"}), 500
    except Exception as e:
        logger.error(f"API Error - Share link: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/file/metadata/<filename>", methods=["GET", "POST"])
@login_required
def api_file_metadata(filename):
    if request.method == "GET":
        metadata = file_metadata.get(filename, {})
        return jsonify({"metadata": metadata})
    
    elif request.method == "POST":
        try:
            new_metadata = request.json.get("metadata", {})
            file_metadata[filename] = new_metadata
            log_file_access("metadata_update", filename)
            return jsonify({"success": True, "metadata": new_metadata})
        except Exception as e:
            logger.error(f"API Error - Metadata: {e}")
            return jsonify({"error": str(e)}), 500

@app.route("/bulk_delete", methods=["POST"])
@login_required
def bulk_delete():
    lang = session.get("lang", "ar")
    filenames = request.json.get("files", [])
    
    if not filenames:
        return jsonify({"error": "No files selected"}), 400
    
    success_count = 0
    errors = []
    
    for filename in filenames:
        try:
            if bucket:
                bucket.delete_object(filename)
                if filename in file_metadata:
                    del file_metadata[filename]
                success_count += 1
                log_file_access("bulk_delete", filename)
        except Exception as e:
            errors.append(f"{filename}: {str(e)}")
    
    if errors:
        return jsonify({
            "success": False,
            "message": f"تم حذف {success_count} ملف، مع أخطاء في {len(errors)} ملفات" if lang=="ar" else f"Deleted {success_count} files, with errors in {len(errors)} files",
            "errors": errors
        }), 207
    else:
        return jsonify({
            "success": True,
            "message": f"✅ تم حذف {success_count} ملف بنجاح" if lang=="ar" else f"✅ Successfully deleted {success_count} files"
        })

@app.route("/change_language", methods=["POST"])
def change_language():
    new_lang = request.form.get("lang", "ar")
    current_page = request.form.get("current_page", "dashboard")
    
    session["lang"] = new_lang
    
    if current_page == "files":
        return redirect(url_for("files"))
    elif current_page == "upload":
        return redirect(url_for("upload"))
    elif current_page == "dashboard":
        return redirect(url_for("dashboard"))
    elif current_page == "admin":
        return redirect(url_for("admin_panel"))
    else:
        return redirect(url_for("dashboard"))

@app.route("/admin")
@admin_required
def admin_panel():
    lang = session.get("lang", "ar")
    
    # حساب الإحصائيات
    active_sessions = len([s for s in user_sessions.values() 
                          if datetime.now() - s['login_time'] < timedelta(hours=24)])
    
    stats = {
        'total_users': len(user_sessions),
        'active_sessions': active_sessions,
        'total_files': len([f for f in file_access_log if f['action'] == 'upload']),
        'total_downloads': len([f for f in file_access_log if f['action'] == 'download'])
    }
    
    return render_template("admin.html", 
                         lang=lang,
                         stats=stats,
                         user_sessions=user_sessions,
                         recent_activity=file_access_log[-20:][::-1])

@app.route("/logout")
def logout():
    lang = session.get("lang", "ar")
    user = session.get("user")
    
    if session.get("session_id") in user_sessions:
        del user_sessions[session["session_id"]]
    
    log_file_access("logout", "system", user)
    session.clear()
    flash("✔️ تم تسجيل الخروج" if lang=="ar" else "✔️ Logged out", "info")
    return redirect(url_for("login", lang=lang))

# معالجة الأخطاء
@app.errorhandler(404)
def not_found(error):
    lang = session.get('lang', 'ar')
    return render_template('404.html', lang=lang), 404

@app.errorhandler(500)
def internal_error(error):
    lang = session.get('lang', 'ar')
    logger.error(f"500 Error: {error}")
    return render_template('500.html', lang=lang), 500

@app.errorhandler(413)
def too_large(error):
    lang = session.get('lang', 'ar')
    flash("❌ حجم الملف كبير جداً" if lang == 'ar' else "❌ File too large", "danger")
    return redirect(request.url)

if __name__ == "__main__":
    print("🚀 بدء تشغيل التطبيق المتطور...")
    print("🌐 التطبيق يعمل على: http://localhost:5000")
    print("📊 لوحة التحكم: http://localhost:5000/dashboard")
    print("⚙️  لوحة الإدارة: http://localhost:5000/admin")
    print("🔐 سجل الدخول كـ admin للوصول للوحة الإدارة")
    app.run(debug=False, host="0.0.0.0", port=5000)
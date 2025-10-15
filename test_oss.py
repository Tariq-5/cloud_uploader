import os
from dotenv import load_dotenv
import oss2

# تحميل البيئة
load_dotenv("slim.env")

OSS_KEY = os.getenv("OSS_KEY")
OSS_SECRET = os.getenv("OSS_SECRET")
OSS_BUCKET = os.getenv("OSS_BUCKET")
OSS_ENDPOINT = os.getenv("OSS_ENDPOINT")

print("🔍 فحص البيانات:")
print(f"OSS_KEY: {OSS_KEY}")
print(f"OSS_BUCKET: {OSS_BUCKET}")
print(f"OSS_ENDPOINT: {OSS_ENDPOINT}")

try:
    # الاتصال بـ OSS
    auth = oss2.Auth(OSS_KEY, OSS_SECRET)
    bucket = oss2.Bucket(auth, OSS_ENDPOINT, OSS_BUCKET)
    
    print("✅ تم الاتصال بـ OSS")
    
    # اختبار الرفع
    print("📤 جاري رفع ملف اختبار...")
    result = bucket.put_object('test_file.txt', 'هذا ملف اختبار')
    print(f"✅ حالة الرفع: {result.status}")
    
    # عرض الملفات
    print("📁 الملفات الموجودة:")
    files_count = 0
    for obj in oss2.ObjectIterator(bucket):
        print(f"   - {obj.key} ({obj.size} bytes)")
        files_count += 1
    
    if files_count == 0:
        print("❌ لا توجد ملفات في الـ bucket")
    else:
        print(f"✅ عدد الملفات: {files_count}")
        
except Exception as e:
    print(f"❌ خطأ: {e}")
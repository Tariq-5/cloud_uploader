import os
from dotenv import load_dotenv
import oss2

load_dotenv("slim.env")

OSS_KEY = os.getenv("OSS_KEY")
OSS_SECRET = os.getenv("OSS_SECRET")
OSS_BUCKET = "cloudfileup"

print("🔍 اختبار الاتصال بـ OSS...")
print(f"OSS_BUCKET: {OSS_BUCKET}")

# جرب نقاط نهاية مختلفة
endpoints = [
    "oss-cn-beijing.aliyuncs.com",
    "oss-cn-beijing-internal.aliyuncs.com",
]

for endpoint in endpoints:
    try:
        print(f"\n🔧 جرب endpoint: {endpoint}")
        auth = oss2.Auth(OSS_KEY, OSS_SECRET)
        bucket = oss2.Bucket(auth, endpoint, OSS_BUCKET)
        
        # اختبار بسيط
        bucket_info = bucket.get_bucket_info()
        print(f"✅ {endpoint} - نجح")
        print(f"📦 Bucket: {bucket_info.name}")
        break
    except Exception as e:
        print(f"❌ {endpoint} - فشل: {e}")
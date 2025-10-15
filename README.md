# ☁️ Cloud File Uploader

مشروع متكامل لرفع وإدارة الملفات على سحابة Alibaba Cloud OSS

## 🌟 المميزات
- رفع الملفات إلى OSS
- إدارة الملفات (عرض، تحميل، حذف)
- واجهة مستخدم ثنائية اللغة (عربي/إنجليزي)
- لوحة تحكم متقدمة
- تكامل مع Docker

## 🚀 التشغيل السريع

### باستخدام Docker
\\\ash
docker build -t cloud-uploader .
docker run -d -p 5000:5000 cloud-uploader
\\\

### أو باستخدام Docker Compose
\\\ash
docker-compose up -d
\\\

## 📋 المتطلبات
- Docker
- حساب Alibaba Cloud OSS
- ملف slim.env مع بيانات الاتصال

## 🔧 البنية
- **Backend:** Flask (Python)
- **Frontend:** HTML/CSS/JavaScript
- **Storage:** Alibaba Cloud OSS
- **Container:** Docker

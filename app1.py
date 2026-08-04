from flask import Flask, render_template, request, jsonify, send_file, session, redirect
from flask import url_for
from flask_cors import CORS
import cv2
import numpy as np
from PIL import Image, ImageDraw
import os
import json
import hashlib
import urllib.parse
from datetime import datetime, timedelta
import base64
import qrcode
import re
import secrets
from functools import wraps
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
import matplotlib.pyplot as plt


app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
CORS(app)

# ==================== CONFIGURATION ====================
ORIGINAL_QR_PATH = "original_qr_codes"
FAKE_QR_PATH = "fake_qr_codes"

os.makedirs(ORIGINAL_QR_PATH, exist_ok=True)
os.makedirs(FAKE_QR_PATH, exist_ok=True)

UPLOAD_FOLDER = "uploads"
REPORTS_FOLDER = "reports"
LOG_FOLDER = "logs"


os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(REPORTS_FOLDER, exist_ok=True)
os.makedirs(LOG_FOLDER, exist_ok=True)

MEDICINE_DB = "medicines_database.json"
USERS_DB = "users.json"
ALERT_LOG = "alerts_log.json"

# ==================== MAIL ALERT ====================

from email.mime.text import MIMEText
import smtplib

def send_email_alert(medicine_name, batch_no, location):
    try:
        print("📧 Sending Email via Mailtrap...")

        sender_email = "test@mediscan.com"
        receiver_email = "test@mediscan.com"

        subject = "🚨 Fake Medicine Alert"

        body = f"""
Fake Medicine Detected!

Medicine: {medicine_name}
Batch No: {batch_no}
Location: {location}

Google Map:
https://www.google.com/maps?q={location}
"""

        msg = MIMEText(body)
        msg['Subject'] = subject
        msg['From'] = sender_email
        msg['To'] = receiver_email

        server = smtplib.SMTP("sandbox.smtp.mailtrap.io", 587)
        server.starttls()
        server.login("622ef64948636f", "a6e7aa2f6c038b")
        server.send_message(msg)
        server.quit()

        print("✅ Email sent successfully")

        return True   # 🔥 ADD THIS

    except Exception as e:
        print("❌ Email error:", e)
        return False  # 🔥 ADD THIS
    
# ==================== USER AUTHENTICATION ====================
class UserManager:
    def __init__(self):
        self.load_users()
    
    def load_users(self):
        if os.path.exists(USERS_DB):
            with open(USERS_DB, 'r') as f:
                self.users = json.load(f)
        else:
            # Create default admin user
            self.users = {
                "admin": {
                    "password": hashlib.sha256("admin123".encode()).hexdigest(),
                    "role": "admin",
                    "name": "Administrator"
                },
                "pharmacist1": {
                    "password": hashlib.sha256("pharma123".encode()).hexdigest(),
                    "role": "pharmacist",
                    "name": "John Pharmacist"
                }
            }
            self.save_users()
    
    def save_users(self):
        with open(USERS_DB, 'w') as f:
            json.dump(self.users, f, indent=2)
    
    def authenticate(self, username, password):
        if username in self.users:
            hashed = hashlib.sha256(password.encode()).hexdigest()
            return self.users[username]["password"] == hashed
        return False
    
    def get_user_role(self, username):
        return self.users.get(username, {}).get("role", "user")

user_manager = UserManager()

# ==================== LOGGING SYSTEM ====================
class AlertLogger:
    def __init__(self):
        self.load_logs()
    
    def load_logs(self):
        if os.path.exists(ALERT_LOG):
            with open(ALERT_LOG, 'r') as f:
                self.logs = json.load(f)
        else:
            self.logs = {"alerts": [], "scans": []}
            self.save_logs()
    
    def save_logs(self):
        with open(ALERT_LOG, 'w') as f:
            json.dump(self.logs, f, indent=2)
    
    def add_alert(self, medicine_name, batch_no, location=None):
        alert = {
            "id": len(self.logs["alerts"]) + 1,
            "medicine_name": medicine_name,
            "batch_no": batch_no,
            "timestamp": datetime.now().isoformat(),
            "location": location,
            "status": "fake_detected"
        }
        self.logs["alerts"].append(alert)
        self.save_logs()
        return alert
    
    def add_scan(self, medicine_name, batch_no, result):
        scan = {
            "id": len(self.logs["scans"]) + 1,
            "medicine_name": medicine_name,
            "batch_no": batch_no,
            "result": result,
            "timestamp": datetime.now().isoformat()
        }
        self.logs["scans"].append(scan)
        self.save_logs()
    
    def get_stats(self):
        today = datetime.now().date()
        today_alerts = sum(1 for a in self.logs["alerts"] 
                          if datetime.fromisoformat(a["timestamp"]).date() == today)
        
        return {
            "total_alerts": len(self.logs["alerts"]),
            "total_scans": len(self.logs["scans"]),
            "today_alerts": today_alerts,
            "fake_percentage": (len(self.logs["alerts"]) / max(len(self.logs["scans"]), 1)) * 100
        }

alert_logger = AlertLogger()

# ==================== DATABASE MANAGER ====================
class MedicineDatabase:
    def __init__(self):
        self.load_data()
    
    def load_data(self):
        if os.path.exists(MEDICINE_DB):
            with open(MEDICINE_DB, 'r') as f:
                self.data = json.load(f)
        else:
            self.data = {
                "original": {},
                "fake": {},
                "blockchain": []  # For verification chain
            }
            self.save_data()
    
    def save_data(self):
        with open(MEDICINE_DB, 'w') as f:
            json.dump(self.data, f, indent=2)
    
    def generate_hash(self, data):
        """Generate SHA-256 hash for blockchain verification"""
        hash_string = f"{data['name']}{data['batch_no']}{datetime.now()}{secrets.token_hex(8)}"
        return hashlib.sha256(hash_string.encode()).hexdigest()
    
    def add_medicine(self, qr_data, medicine_info, is_fake):
        category = "fake" if is_fake else "original"
        unique_id = hashlib.md5(qr_data.encode()).hexdigest()[:10]
        
# 🔒 SAFE blockchain handling
        previous_hash = "0" * 64

        if self.data.get("blockchain") and len(self.data["blockchain"]) > 0:
         previous_hash = self.data["blockchain"][-1]["hash"]

        block = {
        "id": unique_id,
        "medicine_name": medicine_info['name'],
        "batch_no": medicine_info['batch_no'],
        "type": category,
        "timestamp": datetime.now().isoformat(),
        "hash": self.generate_hash(medicine_info),
        "previous_hash": previous_hash
        }
        self.data["blockchain"].append(block)

        self.data[category][unique_id] = {
            **medicine_info,
            "qr_data": qr_data,
            "timestamp": datetime.now().isoformat(),
            "is_fake": is_fake,
            "blockchain_id": unique_id,
            "verification_count": 1,
            "last_verified": datetime.now().isoformat()
        }
        
        self.save_data()
        return block
    
    def verify_medicine(self, qr_data):
        for category in ["original", "fake"]:
            for uid, info in self.data[category].items():
                if info.get("qr_data") == qr_data:
                    # Update verification count
                    info["verification_count"] = info.get("verification_count", 0) + 1
                    info["last_verified"] = datetime.now().isoformat()
                    self.save_data()
                    return {"status": category, "info": info, "is_fake": (category == "fake")}
        return {"status": "unknown", "info": None, "is_fake": False}
    
    def get_blockchain(self):
        return self.data["blockchain"]
    
    def verify_blockchain(self):
        """Verify the integrity of the blockchain"""
        for i in range(1, len(self.data["blockchain"])):
            current = self.data["blockchain"][i]
            previous = self.data["blockchain"][i-1]
            if current["previous_hash"] != previous["hash"]:
                return False, i
        return True, -1

medicine_db = MedicineDatabase()

# ==================== PHONE NUMBER FORMATTING ====================
def format_phone_number(phone_number):
    if not phone_number or not phone_number.strip():
        return None
    
    phone_number = re.sub(r'\s+', '', phone_number)
    phone_number = re.sub(r'[^\d+]', '', phone_number)
    
    if phone_number.startswith('00'):
        phone_number = '+' + phone_number[2:]
    
    if not phone_number.startswith('+'):
        if phone_number.startswith('95'):
            phone_number = '+' + phone_number
        elif len(phone_number) == 10:
            phone_number = '+91' + phone_number
        else:
            phone_number = '+' + phone_number
    
    phone_number = re.sub(r'[^\d+]', '', phone_number)
    
    if len(phone_number) < 10:
        return None
    
    return phone_number

# ==================== QR CODE FUNCTIONS ====================
def detect_qr_from_image(image_path):
    try:
        image = cv2.imread(image_path)
        if image is None:
            return None
        qr_detector = cv2.QRCodeDetector()
        data, bbox, _ = qr_detector.detectAndDecode(image)
        return data if data else None
    except Exception as e:
        print(f"Error: {e}")
        return None

def generate_medicine_qr(medicine_data, is_fake=False):
    qr_content = {
        "medicine_name": medicine_data['name'],
        "batch_no": medicine_data['batch_no'],
        "manufacturer": medicine_data.get('manufacturer', 'Unknown'),
        "mfg_date": medicine_data.get('mfg_date', 'Unknown'),
        "exp_date": medicine_data.get('exp_date', 'Unknown'),
        "type": "FAKE" if is_fake else "ORIGINAL",
        "timestamp": datetime.now().isoformat(),
        "hash": hashlib.sha256(f"{medicine_data['name']}{medicine_data['batch_no']}{datetime.now()}".encode()).hexdigest()[:16]
    }
    
    qr_string = json.dumps(qr_content)
    
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(qr_string)
    qr.make(fit=True)
    
    qr_image = qr.make_image(fill_color="black", back_color="white")
    
    draw = ImageDraw.Draw(qr_image)
    color = "red" if is_fake else "green"
    draw.rectangle([0, 0, qr_image.size[0]-1, qr_image.size[1]-1], outline=color, width=8)
    
    filename = f"qr_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
    if is_fake:
     filepath = os.path.join(FAKE_QR_PATH, filename)
    else:
     filepath = os.path.join(ORIGINAL_QR_PATH, filename)

    qr_image.save(filepath)
    
    medicine_db.add_medicine(qr_string, medicine_data, is_fake)
    
    return {"filepath": filepath, "filename": filename, "qr_data": qr_string}

# ==================== WHATSAPP/SMS ALERTS ====================
def generate_whatsapp_alert(qr_data, medicine_info, phone_number=None, location=None):
    try:
        med_data = json.loads(qr_data)
        medicine_name = med_data.get('medicine_name', 'Unknown')
        batch_no = med_data.get('batch_no', 'Unknown')
        manufacturer = med_data.get('manufacturer', 'Unknown')
        hash_code = med_data.get('hash', 'N/A')
    except:
        medicine_name = "Unknown"
        batch_no = "Unknown"
        manufacturer = "Unknown"
        hash_code = "N/A"
    
    current_time = datetime.now().strftime('%Y-%m-%d %I:%M:%S %p')
    
    message = f"""🚨 *FAKE MEDICINE ALERT - ENGINEERING PROJECT* 🚨

========================================
📋 MEDICINE DETAILS
========================================

💊 Name: {medicine_name}
🔢 Batch No: {batch_no}
🏭 Manufacturer: {manufacturer}
🔐 Blockchain Hash: {hash_code}

========================================
⚠️ ALERT INFORMATION
========================================

❌ Status: COUNTERFEIT/FAKE
🕐 Detected: {current_time}
📍 Source: QR Scanner System
🌍 Location: {location if location else 'Unknown'}

========================================
🔗 BLOCKCHAIN VERIFICATION
========================================

This alert has been logged in the blockchain
Alert ID: {hashlib.md5(f"{medicine_name}{batch_no}{current_time}".encode()).hexdigest()[:16]}

========================================
📌 ACTION REQUIRED
========================================

1️⃣ DO NOT use this medicine
2️⃣ Report to Drug Control Department
3️⃣ File report with this QR code
4️⃣ Alert has been logged in system

========================================
📞 EMERGENCY CONTACTS
========================================

Drug Helpline: 1800-180-1100
Police: 100
Health Dept: 104
FDA Hotline: 1800-112-123

---
*Engineering Project - Fake Medicine Detection System*
*Blockchain Verified Alert | Real-time Monitoring*"""
    
    formatted_number = format_phone_number(phone_number) if phone_number else None
    encoded_message = urllib.parse.quote(message)
    
    if formatted_number:
        whatsapp_link = f"https://wa.me/{formatted_number}?text={encoded_message}"
    else:
        whatsapp_link = f"https://wa.me/?text={encoded_message}"
    
    # Log alert
    alert_logger.add_alert(medicine_name, batch_no, location)
    
    return whatsapp_link, message, formatted_number

# ==================== REPORT GENERATION ====================
def generate_analytics_chart():
    """Generate analytics chart"""
    alerts = alert_logger.logs["alerts"]
    
    if not alerts:
        return None
    
    # Group alerts by date
    dates = {}
    for alert in alerts[-30:]:  # Last 30 days
        date = datetime.fromisoformat(alert["timestamp"]).date()
        dates[date] = dates.get(date, 0) + 1
    
    plt.figure(figsize=(10, 6))
    plt.plot(list(dates.keys()), list(dates.values()), marker='o', color='red', linewidth=2)
    plt.title('Fake Medicine Alerts Trend (Last 30 Days)', fontsize=14, fontweight='bold')
    plt.xlabel('Date', fontsize=12)
    plt.ylabel('Number of Alerts', fontsize=12)
    plt.grid(True, alpha=0.3)
    plt.xticks(rotation=45)
    plt.tight_layout()
    
    img_path = os.path.join(REPORTS_FOLDER, 'analytics_chart.png')
    plt.savefig(img_path, dpi=100, bbox_inches='tight')
    plt.close()
    
    with open(img_path, 'rb') as f:
        img_base64 = base64.b64encode(f.read()).decode()
    
    return img_base64

def generate_pdf_report():
    """Generate PDF report"""
    report_path = os.path.join(REPORTS_FOLDER, f'report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.pdf')
    doc = SimpleDocTemplate(report_path, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []
    
    # Title
    title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=24, textColor=colors.HexColor('#667eea'))
    story.append(Paragraph("Fake Medicine Detection System - Report", title_style))
    story.append(Spacer(1, 12))
    
    # Statistics
    stats = alert_logger.get_stats()
    stats_data = [
        ['Metric', 'Value'],
        ['Total Alerts', str(stats['total_alerts'])],
        ['Total Scans', str(stats['total_scans'])],
        ['Today\'s Alerts', str(stats['today_alerts'])],
        ['Fake Percentage', f"{stats['fake_percentage']:.2f}%"],
        ['Report Generated', datetime.now().strftime('%Y-%m-%d %H:%M:%S')]
    ]
    
    table = Table(stats_data)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 14),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    story.append(table)
    story.append(Spacer(1, 20))
    
    # Recent Alerts
    story.append(Paragraph("Recent Alerts", styles['Heading2']))
    story.append(Spacer(1, 10))
    
    recent_alerts = alert_logger.logs["alerts"][-10:]
    if recent_alerts:
        alert_data = [['ID', 'Medicine', 'Batch No', 'Time']]
        for alert in reversed(recent_alerts):
            alert_data.append([
                str(alert['id']),
                alert['medicine_name'],
                alert['batch_no'],
                datetime.fromisoformat(alert['timestamp']).strftime('%Y-%m-%d %H:%M')
            ])
        
        alert_table = Table(alert_data)
        alert_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        story.append(alert_table)
    
    doc.build(story)
    return report_path

# ==================== AUTH DECORATOR ====================
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return jsonify({'error': 'Login required'}), 401
        return f(*args, **kwargs)
    return decorated_function

# ==================== FLASK ROUTES ====================

@app.route('/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    
    if user_manager.authenticate(username, password):
        session['username'] = username
        session['role'] = user_manager.get_user_role(username)
        return jsonify({'success': True, 'role': session['role'], 'username': username})
    return jsonify({'success': False, 'error': 'Invalid credentials'}), 401


@app.route('/check_auth')
def check_auth():
    if 'username' in session:
        return jsonify({'authenticated': True, 'username': session['username'], 'role': session['role']})
    return jsonify({'authenticated': False})

@app.route('/generate_qr', methods=['POST'])
def generate_qr():
    try:
        data = request.json
        medicine_data = {
            'name': data.get('medicine_name'),
            'batch_no': data.get('batch_no'),
            'manufacturer': data.get('manufacturer', 'Unknown'),
            'mfg_date': data.get('mfg_date', ''),
            'exp_date': data.get('exp_date', ''),
            'price': data.get('price', ''),
            'stock': data.get('stock', 0)
        }
        is_fake = data.get('is_fake', False)
        
        # 🔍 Duplicate name check (original vs fake)
        warning = None

        if is_fake:
           for med in medicine_db.data.get("original", {}).values():
               if med.get("name", "").lower() == medicine_data['name'].lower():
                warning = f"⚠️ WARNING: This medicine name already exists as ORIGINAL!"
                break
            
        # 🔒 SECURITY CHECK
        if session.get('role') != 'admin':
         is_fake = True
        
        if not medicine_data['name'] or not medicine_data['batch_no']:
            return jsonify({'success': False, 'error': 'Medicine name and batch number required'}), 400
        
        result = generate_medicine_qr(medicine_data, is_fake)
        
        with open(result['filepath'], 'rb') as img_file:
            img_base64 = base64.b64encode(img_file.read()).decode()
        
        return jsonify({
            'success': True,
            'qr_image': img_base64,
            'filename': result['filename'],
            'is_fake': is_fake,
            'medicine_name': medicine_data['name'],
            'blockchain_id': result['qr_data'][:50] + '...',
            'warning': warning   
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/detect_qr', methods=['POST'])
def detect_qr():
    try:
        if 'qr_image' not in request.files:
            return jsonify({'success': False, 'error': 'No image uploaded'}), 400
        
        file = request.files['qr_image']
        if file.filename == '':
            return jsonify({'success': False, 'error': 'No file selected'}), 400
        
        whatsapp_number = request.form.get('whatsapp_number', '')
        location = request.form.get('location', '')
        
        filepath = os.path.join(UPLOAD_FOLDER, f"upload_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        file.save(filepath)
        
        qr_data = detect_qr_from_image(filepath)
        os.remove(filepath)
        
        if qr_data:
            try:
                qr_info = json.loads(qr_data)
                medicine_name = qr_info.get('medicine_name', 'Unknown')
                batch_no = qr_info.get('batch_no', 'Unknown')
                qr_type = qr_info.get('type', 'Unknown')
            except:
                qr_info = {}
                medicine_name = "Unknown"
                batch_no = "Unknown"
                qr_type = "Unknown"
            
            verification = medicine_db.verify_medicine(qr_data)
            alert_logger.add_scan(medicine_name, batch_no, verification['status'])
            
            response = {
                'success': True,
                'medicine_name': medicine_name,
                'location': location,
                'batch_no': batch_no,
                'verification': verification,
                'blockchain_verified': medicine_db.verify_blockchain()[0]
            }
            
            if verification['is_fake'] or qr_type == "FAKE":
                whatsapp_link, alert_message, formatted_number = generate_whatsapp_alert(
                    qr_data, qr_info, whatsapp_number, location
                )
                email_status = send_email_alert(medicine_name, batch_no, location)
                response['whatsapp_link'] = whatsapp_link
                response['alert_message'] = alert_message
                response['is_fake_alert'] = True
                response['email_sent'] = email_status
                response['whatsapp_number'] = whatsapp_number if whatsapp_number else 'Not provided'
                response['formatted_number'] = formatted_number if formatted_number else 'Not provided'
            
            return jsonify(response)
        else:
            return jsonify({'success': False, 'error': 'No QR code detected in image'}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400



@app.route('/get_analytics_chart')
def get_analytics_chart():
    chart = generate_analytics_chart()
    return jsonify({'chart': chart})

@app.route('/generate_report')
@login_required
def generate_report():
    try:
        report_path = generate_pdf_report()
        return send_file(report_path, as_attachment=True)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/export_csv')
@login_required
def export_csv():
    alerts = alert_logger.logs["alerts"]
    df = pd.DataFrame(alerts)
    csv_path = os.path.join(REPORTS_FOLDER, f'alerts_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv')
    df.to_csv(csv_path, index=False)
    return send_file(csv_path, as_attachment=True)

@app.route('/download_qr/<filename>')
def download_qr(filename):
    filepath = os.path.join(ORIGINAL_QR_PATH, filename)
    if os.path.exists(filepath):
        return send_file(filepath, as_attachment=True)
    return jsonify({'error': 'File not found'}), 404

@app.route('/get_blockchain')
def get_blockchain():
    return jsonify({
        'blockchain': medicine_db.get_blockchain(),
        'valid': medicine_db.verify_blockchain()[0]
    })

@app.route('/verify_blockchain')
def verify_blockchain():
    valid, invalid_at = medicine_db.verify_blockchain()
    return jsonify({
        'valid': valid,
        'invalid_at': invalid_at if not valid else None,
        'total_blocks': len(medicine_db.data['blockchain'])
    })
    
@app.route('/')
def home():
    return render_template('login.html')

@app.route('/public_login')
def public_login():
    session['role'] = 'public'
    return redirect('/fake_page')

@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if username == "Durga Devi" and password == "2005":
            session['role'] = 'admin'
            return redirect('/original_page')
        else:
            return "Invalid Login"

    return render_template('admin_login.html')

@app.route('/fake_page')
def fake_page():
    if not session.get('role'):
        return redirect('/')
    return render_template('fake_page.html')

@app.route('/original_page')
def original_page():
    if session.get('role') != 'admin':
        return "Unauthorized Access"
    return render_template('original_page.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

@app.route('/verify_qr', methods=['POST'])
def verify_qr():
    data = request.get_json()
    qr_data = data.get("qr_data")

    #  STEP 1: JSON parse try
    try:
        qr_json = json.loads(qr_data)
    except:
        return jsonify({
            "status": "invalid",
            "message": "Invalid QR Code"
        })

    #  STEP 2: Check required fields
    if "medicine_name" not in qr_json or "batch_no" not in qr_json:
        return jsonify({
            "status": "invalid",
            "message": "Invalid QR Code"
        })

    #  STEP 3: DB verify
    result = medicine_db.verify_medicine(qr_data)

    if not result['info']:
        return jsonify({
            "status": "invalid",
            "message": "Invalid QR Code"
        })

    if result['is_fake']:
        return jsonify({
            "status": "fake",
            "medicine_name": result['info']['name']
        })

    return jsonify({
        "status": "original",
        "medicine_name": result['info']['name']
    })
    
@app.route('/scan_page')
def scan_page():
    return render_template('scan_page.html')

@app.route('/get_dashboard_data')
def get_dashboard_data():

    total_original = len(medicine_db.data['original'])
    total_fake = len(medicine_db.data['fake'])

    total = total_original + total_fake

    # Recent scans from logs
    recent = alert_logger.logs["scans"][-5:]

    return jsonify({
        "total": total,
        "fake": total_fake,
        "original": total_original,
        "recent": recent
    })
    
@app.route('/admin_dashboard')
def admin_dashboard():
    return render_template('admin_dashboard.html')

if __name__ == '__main__':
    print("=" * 70)
    print("🏥 FAKE MEDICINE DETECTION SYSTEM - ENGINEERING PROJECT")
    print("=" * 70)
    print(f"🌐 Server: http://127.0.0.1:5000")
    print(f"📊 Analytics Dashboard Available")
    print(f"🔗 Blockchain Verification Enabled")
    print(f"📱 WhatsApp & SMS Alerts Ready")
    print(f"📄 PDF Report Generation")
    print("=" * 70)
    print("Default Login Credentials:")
    print("  Admin: admin / admin123")
    print("  Pharmacist: pharmacist1 / pharma123")
    print("=" * 70)
    app.run(debug=True, port=5000)

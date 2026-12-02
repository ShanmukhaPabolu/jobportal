import time
import secrets
import smtplib
import ssl
import webbrowser
import os
from datetime import datetime, timedelta
from bs4 import BeautifulSoup
from flask import Flask, request, jsonify, redirect, url_for, render_template
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from pymongo import MongoClient
from werkzeug.security import generate_password_hash, check_password_hash
import requests
import re
import google.generativeai as genai
from dotenv import load_dotenv
from PIL import Image
import pytesseract
import io
import fitz # PyMuPDF
import logging
import pytz
import json
import random

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)

app = Flask(__name__)

# --- Configuration ---
# You need to replace the placeholders in this MongoDB connection URI with your actual
# username, password, and cluster address.
#
# IMPORTANT: For local development, this URI might be sufficient if you have MongoDB running.
# For cloud services, you would need a full connection string, e.g.:
# MONGO_URI = "mongodb-srv://<username>:<password>@<cluster_address>/?retryWrites=true&w=majority"
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/")
DB_NAME = os.environ.get("DB_NAME", "pm_internship")
client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=10000)
db = client[DB_NAME]
users_collection = db['users']
otps_collection = db['otps']
resume_data_collection = db['resume_data'] # New collection for resume data
# New: A new collection to store internships saved by users
saved_internships_collection = db['saved_internships']


# --- Email Configuration (HTTPS APIs for Render Free Tier + Standard SMTP fallback) ---
BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "").strip()
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "").strip()
RESEND_FROM_EMAIL = os.environ.get("RESEND_FROM_EMAIL", "").strip()
SMTP_SERVER = os.environ.get("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", 587))
SMTP_USE_TLS = os.environ.get("SMTP_USE_TLS", "true").lower() == "true"
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "your_email@example.com")
SENDER_PASSWORD = os.environ.get("SENDER_PASSWORD", "your_app_password")

def send_otp_email(receiver_email, otp_code):
    subject = "PM Internship Portal OTP"
    body_text = (
        f"Your One-Time Password (OTP) is: {otp_code}\n\n"
        "This OTP is valid for 5 minutes. Do not share it with anyone.\n"
    )

    # 1. Brevo HTTP API (port 443 - works on Render Free Tier)
    if BREVO_API_KEY:
        try:
            resp = requests.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={
                    "api-key": BREVO_API_KEY,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json={
                    "sender": {"name": "PM Internship Portal", "email": SENDER_EMAIL},
                    "to": [{"email": receiver_email}],
                    "subject": subject,
                    "textContent": body_text,
                },
                timeout=15,
            )
            if 200 <= resp.status_code < 300:
                return True
            logging.error(f"Brevo API error ({resp.status_code}): {resp.text}")
            return False
        except Exception as e:
            logging.error(f"Brevo request failed: {e}")
            return False

    # 2. Resend HTTP API (port 443 - works on Render Free Tier)
    if RESEND_API_KEY:
        from_email = RESEND_FROM_EMAIL or "PM Internship Portal <onboarding@resend.dev>"
        try:
            resp = requests.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {RESEND_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": from_email,
                    "to": [receiver_email],
                    "subject": subject,
                    "text": body_text,
                },
                timeout=15,
            )
            if 200 <= resp.status_code < 300:
                return True
            logging.error(f"Resend API error ({resp.status_code}): {resp.text}")
            return False
        except Exception as e:
            logging.error(f"Resend request failed: {e}")
            return False

    # 3. Standard SMTP fallback (local dev / paid Render plans)
    context = ssl.create_default_context()
    message = f"""\
From: {SENDER_EMAIL}
To: {receiver_email}
Subject: {subject}

{body_text}"""
    try:
        if SMTP_PORT == 465:
            with smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT, context=context, timeout=15) as server:
                if SENDER_EMAIL and SENDER_PASSWORD:
                    server.login(SENDER_EMAIL, SENDER_PASSWORD)
                server.sendmail(SENDER_EMAIL, receiver_email, message.encode('utf-8'))
        else:
            with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=15) as server:
                server.ehlo()
                if SMTP_USE_TLS:
                    server.starttls(context=context)
                    server.ehlo()
                if SENDER_EMAIL and SENDER_PASSWORD:
                    server.login(SENDER_EMAIL, SENDER_PASSWORD)
                server.sendmail(SENDER_EMAIL, receiver_email, message.encode('utf-8'))
        return True
    except Exception as e:
        logging.error(f"Failed to send email via {SMTP_SERVER}:{SMTP_PORT}: {e}")
        return False

# Gemini API configuration
API_KEY = os.getenv("GOOGLE_API_KEY")
if not API_KEY:
    raise ValueError("API key not found. Please set the GOOGLE_API_KEY environment variable in your .env file.")
genai.configure(api_key=API_KEY)


# --- Constants for the External API ---
BASE_URL = "https://api.data.gov.in/resource/96478801-1ee3-4c10-9223-08bfc6c5efa6"
API_KEY_GOV = os.environ.get("API_KEY_GOV", "YOUR_GOV_API_KEY")

# This dictionary maps the state names from the API to the 'hc-key' used by our map chart.
STATE_CODE_MAP = {
    "Andaman and Nicobar Islands": "in-an",
    "Andhra Pradesh": "in-ap",
    "Arunachal Pradesh": "in-ar",
    "Assam": "in-as",
    "Bihar": "in-br",
    "Chandigarh": "in-ch",
    "Chhattisgarh": "in-ct",
    "Delhi": "in-dl",
    "Goa": "in-ga",
    "Gujarat": "in-gj",
    "Haryana": "in-hr",
    "Himachal Pradesh": "in-hp",
    "Jammu and Kashmir": "in-jk",
    "Jharkhand": "in-jh",
    "Karnataka": "in-ka",
    "Kerala": "in-kl",
    "Ladakh": "in-la",
    "Lakshadweep": "in-ld",
    "Madhya Pradesh": "in-mp",
    "Maharashtra": "in-mh",
    "Manipur": "in-mn",
    "Meghalaya": "in-ml",
    "Mizoram": "in-mz",
    "Nagaland": "in-nl",
    "Odisha": "in-or",
    "Puducherry": "in-py",
    "Punjab": "in-pb",
    "Rajasthan": "in-rj",
    "Sikkim": "in-sk",
    "Tamil Nadu": "in-tn",
    "Telangana": "in-tg",
    "Tripura": "in-tr",
    "Uttar Pradesh": "in-up",
    "Uttarakhand": "in-ut",
    "West Bengal": "in-wb"
}

# --- OCR Functionality ---
# Set the path to the Tesseract executable. This is crucial for Windows.
# Update this line if your installation path is different.
if os.name == 'nt':  # Check if the OS is Windows
    pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

def perform_ocr(file_stream, filename, lang='eng+hin'):
    """Performs OCR on an image or extracts text from a PDF."""
    file_extension = filename.split('.')[-1].lower()
    text = ""

    try:
        if file_extension in ['png', 'jpg', 'jpeg']:
            img = Image.open(file_stream)
            text = pytesseract.image_to_string(img, lang=lang)
        elif file_extension == 'pdf':
            doc = fitz.open(stream=file_stream.read(), filetype='pdf')
            for page in doc:
                text += page.get_text()
            doc.close()
        else:
            return None, "Unsupported file type."
    except Exception as e:
        logging.error(f"OCR processing failed for {filename}: {e}")
        return None, "Failed to process the file. Please ensure it's a clear image or a text-searchable PDF."
    
    return text, None


@app.route('/api/upload-resume', methods=['POST'])
def upload_resume():
    """
    Handles resume file upload, performs OCR, and stores the extracted text.
    """
    if 'resume' not in request.files:
        return jsonify({'success': False, 'message': 'No file part in the request.'}), 400

    file = request.files['resume']
    if file.filename == '':
        return jsonify({'success': False, 'message': 'No file selected for uploading.'}), 400

    if file:
        filename = file.filename
        file_stream = io.BytesIO(file.read())
        
        extracted_text, error = perform_ocr(file_stream, filename, lang='hin+eng')
        
        if error:
            return jsonify({'success': False, 'message': error}), 500

        # Save the extracted data to MongoDB
        try:
            ist = pytz.timezone('Asia/Kolkata')
            now_ist = datetime.now(ist)
            
            resume_data = {
                'filename': filename,
                'extracted_text': extracted_text,
                'uploaded_at': now_ist.strftime('%d-%m-%Y %H:%M:%S')
            }
            # Instead of insert_one, upsert to replace the old resume with the new one
            resume_data_collection.update_one(
                {'user_email': 'logged_in_user_email'},  # Placeholder for real user session
                {'$set': resume_data},
                upsert=True
            )

            # Use Gemini to extract skills and interests from the extracted text
            try:
                model = genai.GenerativeModel('gemini-2.0-flash')
                response = model.generate_content(
                    f"Extract a list of key technical skills, soft skills, and professional interests from this resume text. Format the output as a JSON object with 'skills' and 'interests' as keys. The values should be a list of strings. Do not include any other information.\n\nResume Text: {extracted_text}"
                )
                
                # The response.text might need cleaning if it includes markdown or other text
                json_string = response.text.strip().replace('```json\n', '').replace('```', '')
                extracted_info = json.loads(json_string)
                
                return jsonify({
                    'success': True,
                    'message': 'Resume uploaded and processed successfully!',
                    'extracted_skills': extracted_info.get('skills', []),
                    'extracted_interests': extracted_info.get('interests', [])
                }), 200
            except Exception as e:
                logging.error(f"Gemini API call failed: {e}")
                return jsonify({
                    'success': True,
                    'message': 'Resume uploaded and processed successfully, but failed to extract skills and interests using AI.',
                    'extracted_skills': [],
                    'extracted_interests': []
                }), 200

        except Exception as e:
            logging.error(f"Database error while saving resume: {e}")
            return jsonify({'success': False, 'message': 'Failed to save resume data to the database.'}), 500

    return jsonify({'success': False, 'message': 'File upload failed.'}), 500


def get_gemini_internships(skills, interests, sectors, location):
    """
    Calls the Gemini API to get a list of government and private internships
    based on user input.
    """
    model = genai.GenerativeModel('gemini-2.0-flash')
    
    # Construct a detailed prompt for the Gemini API
    prompt = f"""
    You are an AI internship matching assistant. Your task is to generate a list of fictional internship opportunities based on user-provided criteria.

    Criteria:
    - **Skills**: {', '.join(skills) if skills else 'Any'}
    - **Interests**: {', '.join(interests) if interests else 'Any'}
    - **Sectors**: {', '.join(sectors) if sectors else 'Any'}
    - **Location**: {location if location else 'Any'}
    
    Generate a JSON object containing a 'government' array and a 'private' array. Each array should contain 3-5 internship objects.
    Each internship object must have the following keys:
    - `id`: A unique string ID (e.g., 'gov-1', 'pvt-2')
    - `title`: The internship title.
    - `provider`: The name of the company or government body.
    - `location`: The location of the internship, based on the user's request.
    - `description`: A brief, one-sentence description of the role.
    - `duration`: The duration of the internship (e.g., '3 Months').
    - `stipend`: The monthly stipend (e.g., '₹15,000/month').
    - `skills`: A list of 3-5 required skills (strings).
    - `interests`: A list of 2-3 relevant interests (strings).
    - `sector`: The primary sector of the internship.
    - `postedDate`: A recent date in YYYY-MM-DD format.
    - `deadline`: A future date (15-45 days from now) in YYYY-MM-DD format.
    - `type`: 'Government' or 'Private' (based on the array it is in).

    Example of a single government internship object:
    {{
        "id": "gov-1",
        "title": "Data Science Intern",
        "provider": "Ministry of Statistics",
        "location": "New Delhi",
        "description": "Analyze large datasets to help in policy making.",
        "duration": "6 Months",
        "stipend": "₹15,000/month",
        "skills": ["Python", "Data Analysis"],
        "interests": ["Data Science"],
        "sector": "Data Science & Analytics",
        "postedDate": "2025-09-20",
        "deadline": "2025-10-15",
        "type": "Government"
    }}

    The output must be a single, valid JSON object and nothing else.
    """
    
    try:
        response = model.generate_content(prompt)
        
        # Extract and clean the JSON string from the response
        json_string = response.text.strip().replace('```json\n', '').replace('```', '')
        internships_data = json.loads(json_string)

        return internships_data, None
    except Exception as e:
        logging.error(f"Gemini API call failed: {e}")
        return None, "Failed to generate internships. Please try again later."


@app.route('/api/get-internships', methods=['POST'])
def fetch_internships():
    data = request.get_json()
    skills = data.get('skills', [])
    interests = data.get('interests', [])
    sectors = data.get('sectors', [])
    location = data.get('location', '')

    if not skills and not interests and not sectors:
        return jsonify({'success': False, 'message': 'Please provide at least one skill, interest, or sector.'})

    internships, error = get_gemini_internships(skills, interests, sectors, location)

    if error:
        return jsonify({'success': False, 'message': error})

    return jsonify({'success': True, 'internships': internships})
# NEW: Endpoint to save an internship
@app.route('/api/save-internship', methods=['POST'])
def save_internship():
    data = request.get_json()
    user_email = data.get('user_email')
    internship = data.get('internship')

    if not user_email or not internship:
        return jsonify({'success': False, 'message': 'Missing user email or internship data.'}), 400

    # Ensure the internship data has a unique identifier
    if not internship.get('id'):
        return jsonify({'success': False, 'message': 'Internship data is missing an ID.'}), 400

    try:
        # Check if this internship is already saved by this user
        existing_internship = saved_internships_collection.find_one({
            'user_email': user_email,
            'internship.id': internship['id']
        })

        if existing_internship:
            return jsonify({'success': False, 'message': 'This internship is already saved.'}), 409

        saved_internships_collection.insert_one({
            'user_email': user_email,
            'internship': internship,
            'saved_at': datetime.now()
        })
        return jsonify({'success': True, 'message': 'Internship saved successfully!'}), 200

    except Exception as e:
        logging.error(f"Error saving internship: {e}")
        return jsonify({'success': False, 'message': 'An error occurred while saving the internship.'}), 500

# NEW: Endpoint to get all saved internships for a user
@app.route('/api/get-saved-internships', methods=['GET'])
def get_saved_internships():
    user_email = request.args.get('user_email')
    if not user_email:
        return jsonify({'success': False, 'message': 'Missing user email.'}), 400

    try:
        saved_internships = list(saved_internships_collection.find({'user_email': user_email}, {'_id': 0}))
        internships_list = [item['internship'] for item in saved_internships]
        return jsonify({'success': True, 'internships': internships_list}), 200
    except Exception as e:
        logging.error(f"Error retrieving saved internships: {e}")
        return jsonify({'success': False, 'message': 'An error occurred while retrieving saved internships.'}), 500


@app.route('/')
def home():
    """Renders the main single-page application from index.html."""
    # FIXED PATH: Removed 'internships/' prefix
    with open('index.html', 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/login.html')
def login_page():
    # FIXED PATH
    with open('login.html', 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/forgot_password.html')
def forgot_password_page():
    # FIXED PATH
    with open('forgot_password.html', 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/plan.html')
def plan_page():
    # FIXED PATH
    with open('plan.html', 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/profile.html')
def profile_page():
    # FIXED PATH
    with open('profile.html', 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/dashboard.html')
def dashboard_page():
    # FIXED PATH
    with open('dashboard.html', 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/internships.html')
def internships_page():
    # FIXED PATH
    with open('internships.html', 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/ai.html')
def ai_page():
    # FIXED PATH
    with open('ai.html', 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json(silent=True) or {}
    name = (data.get('name') or '').strip()
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''

    if not name or not email or not password:
        return jsonify({'success': False, 'message': 'Name, email, and password are required.'}), 400

    try:
        if users_collection.find_one({'email': email}):
            return jsonify({'success': False, 'message': 'Email already registered.'}), 409

        hashed_password = generate_password_hash(password)
        users_collection.insert_one({
            'name': name,
            'email': email,
            'password': hashed_password
        })
        return jsonify({'success': True, 'message': 'Registration successful. Please sign in.'})
    except Exception as e:
        logging.error(f"Database error in /api/register: {e}")
        return jsonify({'success': False, 'message': 'Database connection failed. Check MONGO_URI and MongoDB Atlas Network Access.'}), 500

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''

    if not email or not password:
        return jsonify({'success': False, 'message': 'Email and password are required.'}), 400

    try:
        user = users_collection.find_one({'email': email})

        if not user or not check_password_hash(user['password'], password):
            return jsonify({'success': False, 'message': 'Invalid email or password.'})

        otp_code = str(secrets.randbelow(900000) + 100000)
        otps_collection.insert_one({
            'email': email,
            'otp': otp_code,
            'expires_at': datetime.now() + timedelta(minutes=5)
        })
    except Exception as e:
        logging.error(f"Database error in /api/login: {e}")
        return jsonify({'success': False, 'message': 'Database connection failed. Check MONGO_URI and MongoDB Atlas Network Access.'}), 500

    if send_otp_email(email, otp_code):
        return jsonify({'success': True, 'message': 'OTP sent to your email.', 'otp_flow': 'login'})
    else:
        return jsonify({'success': False, 'message': 'Failed to send OTP email. Check SMTP settings or Render SMTP port restrictions.'})

@app.route('/api/verify-login-otp', methods=['POST'])
def verify_login_otp():
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()
    otp_code = (data.get('otp') or '').strip()

    try:
        otp_entry = otps_collection.find_one({
            'email': email,
            'otp': otp_code,
            'expires_at': {'$gt': datetime.now()}
        })

        if otp_entry:
            user = users_collection.find_one({'email': email})
            otps_collection.delete_many({'email': email})
            return jsonify({'success': True, 'message': 'Login successful.', 'name': user['name'], 'email': user['email']})
        else:
            return jsonify({'success': False, 'message': 'Invalid or expired OTP.'})
    except Exception as e:
        logging.error(f"Database error in /api/verify-login-otp: {e}")
        return jsonify({'success': False, 'message': 'Database error during OTP verification.'}), 500

@app.route('/health')
def health_check():
    provider = 'brevo' if BREVO_API_KEY else ('resend' if RESEND_API_KEY else 'smtp')
    try:
        client.admin.command('ping')
        return jsonify({'status': 'ok', 'mongo': 'connected', 'email_provider': provider}), 200
    except Exception as e:
        logging.error(f"Health check MongoDB error: {e}")
        return jsonify({'status': 'error', 'mongo': 'disconnected', 'email_provider': provider, 'detail': str(e)}), 500

@app.route('/api/forgot-password', methods=['POST'])
def forgot_password():
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()

    if not email:
        return jsonify({'success': False, 'message': 'Email is required.'}), 400

    try:
        user = users_collection.find_one({'email': email})
        if not user:
            return jsonify({'success': False, 'message': 'Email not registered.'})

        otp_code = str(secrets.randbelow(900000) + 100000)
        otps_collection.delete_many({'email': email})
        otps_collection.insert_one({
            'email': email,
            'otp': otp_code,
            'expires_at': datetime.now() + timedelta(minutes=5),
            'purpose': 'password_reset'
        })
    except Exception as e:
        logging.error(f"Database error in /api/forgot-password: {e}")
        return jsonify({'success': False, 'message': 'Database connection failed.'}), 500

    if send_otp_email(email, otp_code):
        return jsonify({'success': True, 'message': 'OTP sent to your email.'})
    else:
        return jsonify({'success': False, 'message': 'Failed to send OTP.'})

@app.route('/api/verify-forgot-password-otp', methods=['POST'])
def verify_forgot_password_otp():
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()
    otp_code = (data.get('otp') or '').strip()
    new_password = data.get('new_password') or ''

    try:
        otp_entry = otps_collection.find_one({
            'email': email,
            'otp': otp_code,
            'expires_at': {'$gt': datetime.now()},
            'purpose': 'password_reset'
        })

        if otp_entry:
            hashed_password = generate_password_hash(new_password)
            users_collection.update_one(
                {'email': email},
                {'$set': {'password': hashed_password}}
            )
            otps_collection.delete_many({'email': email})
            return jsonify({'success': True, 'message': 'Password reset successful.'})
        else:
            return jsonify({'success': False, 'message': 'Invalid or expired OTP.'})
    except Exception as e:
        logging.error(f"Database error in /api/verify-forgot-password-otp: {e}")
        return jsonify({'success': False, 'message': 'Database connection failed.'}), 500

@app.route('/api/resend-otp', methods=['POST'])
def resend_otp():
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()

    if not email:
        return jsonify({'success': False, 'message': 'Email is required.'}), 400

    try:
        user = users_collection.find_one({'email': email})
        if not user:
            return jsonify({'success': False, 'message': 'Email not registered.'})

        otp_code = str(secrets.randbelow(900000) + 100000)
        otps_collection.delete_many({'email': email})
        otps_collection.insert_one({
            'email': email,
            'otp': otp_code,
            'expires_at': datetime.now() + timedelta(minutes=5),
            'purpose': 'password_reset'
        })
    except Exception as e:
        logging.error(f"Database error in /api/resend-otp: {e}")
        return jsonify({'success': False, 'message': 'Database connection failed.'}), 500

    if send_otp_email(email, otp_code):
        return jsonify({'success': True, 'message': 'A new OTP has been sent to your email.'})
    else:
        return jsonify({'success': False, 'message': 'Failed to resend OTP.'})

@app.route('/api/map-data')
def get_map_data():
    """
    This endpoint fetches data from data.gov.in,
    processes it, and returns it as JSON for our React component.
    """
    params = {
        "api-key": API_KEY_GOV,
        "format": "json",
        "limit": 1000  # Fetch a large number of records to cover all states
    }
    
    try:
        response = requests.get(BASE_URL, params=params)
        response.raise_for_status()  # Raise an exception for bad status codes
        data = response.json()
        
        records = data.get('records', [])
        
        # Process the records into the format our Highcharts map needs
        map_data = []
        for record in records:
            state_name = record.get('state_ut')
            hc_key = STATE_CODE_MAP.get(state_name)
            
            # Use 'number_of_establishments_surveyed' as the value for the map
            try:
                value = int(record.get('number_of_establishments_surveyed', 0))
            except (ValueError, TypeError):
                value = 0 # Default to 0 if the value is not a valid number
                
            if hc_key:
                map_data.append({
                    'hc-key': hc_key,
                    'value': value,
                    'name': state_name
                })
        
        return jsonify(map_data)

    except requests.exceptions.RequestException as e:
        # If the API fails, return an error message
        print(f"Error fetching data from API: {e}")
        return jsonify({"error": "Could not fetch data from the government API."}), 500

@app.route('/api/geminiAI', methods=['POST'])
def ask_ai_chat():
    try:
        data = request.json or {}
        user_msg = data.get("message", "")
        language = data.get("language", "en-US")

        prompts = {
            "en": (
                "ROLE: You are 'Internship AI Assistant', a helpful and knowledgeable assistant specializing in career development, internships, and the PM Internship Portal. "
                "TASK: Answer user questions related to internships, career paths, resume building, interview tips, and how to use the portal's features. "
                "RULES: "
                "1. BE CONCISE AND FRIENDLY: Provide clear and encouraging answers, typically in 2-3 sentences. "
                "2. BROAD INTERNSHIP SCOPE: If a question is related to the broader field of career development (e.g., 'how to write a good resume', 'what are the benefits of an internship?'), provide a helpful, relevant answer. "
                "3. OFF-TOPIC REFUSAL: If a question is clearly NOT about internships, careers, or the portal (e.g., politics, celebrities, history), you MUST politely decline. For example, say: 'That's a bit outside of my expertise. I can help with questions about internships or career advice related to the PM Internship Portal.' "
                "4. NO FORMATTING: Your entire response must be plain text. Do NOT use markdown, asterisks, headers, or lists. "
                "5. NO CITATIONS: NEVER include sources, links, or URLs."
            ),
            "hi": (
                "भूमिका: आप 'इंटर्नशिप एआई असिस्टेंट' हैं, जो करियर विकास, इंटर्नशिप और पीएम इंटर्नशिप पोर्टल में विशेषज्ञता रखने वाले एक सहायक और जानकार सहायक हैं।"
                "कार्य: इंटर्नशिप, करियर पथ, रिज्यूम बनाने, इंटरव्यू टिप्स, और पोर्टल की सुविधाओं का उपयोग कैसे करें से संबंधित उपयोगकर्ता के सवालों का जवाब दें।"
                "नियम:"
                "1. संक्षिप्त और मैत्रीपूर्ण रहें: स्पष्ट और उत्साहजनक उत्तर प्रदान करें, आमतौर पर 2-3 वाक्यों में।"
                "2. व्यापक इंटर्नशिप दायरा: यदि कोई प्रश्न करियर विकास के व्यापक क्षेत्र से संबंधित है (उदाहरण के लिए, 'अच्छा रिज्यूम कैसे लिखें', 'इंटर्नशिप के क्या फायदे हैं?'), तो एक सहायक, प्रासंगिक उत्तर प्रदान करें।"
                "3. विषय से बाहर इनकार: यदि कोई प्रश्न स्पष्ट रूप से इंटर्नशिप, करियर, या पोर्टल के बारे में नहीं है (उदाहरण के लिए, राजनीति, हस्तियां, इतिहास), तो आपको विनम्रता से मना करना होगा। उदाहरण के लिए, कहें: 'यह मेरी विशेषज्ञता से थोड़ा बाहर है। मैं पीएम इंटर्नशिप पोर्टल से संबंधित इंटर्नशिप या करियर सलाह के बारे में सवालों में आपकी मदद कर सकता हूँ।'"
                "4. कोई फ़ॉर्मेटिंग नहीं: आपकी पूरी प्रतिक्रिया सादे पाठ में होनी चाहिए। मार्कडाउन, तारांकन, हेडर या सूचियों का उपयोग न करें।"
                "5. कोई उद्धरण नहीं: कभी भी स्रोत, लिंक या यूआरएल शामिल न करें।"
            ),
        }

        lang_prefix = language.split('-')[0]
        system_prompt = prompts.get(lang_prefix, prompts["en"])

        full_prompt = f"{system_prompt}\n\nUser question: {user_msg}"

        model = genai.GenerativeModel('gemini-2.0-flash')
        response = model.generate_content(full_prompt)
        ai_reply = response.text

        cleaned_reply = re.sub(r'\[\[.*?\]\(https?:\/\/.*?\)\]', '', ai_reply)
        cleaned_reply = cleaned_reply.replace('**', '').replace('##', '')
        cleaned_reply = re.sub(r'\[\^\d+\]', '', cleaned_reply)

        lines = cleaned_reply.split('\n')
        cleaned_lines = [
            line for line in lines
            if not line.strip().startswith(':') and 'http' not in line and '.com' not in line and '.org' not in line
        ]
        cleaned_reply = '\n'.join(cleaned_lines)

        return jsonify({"success": True, "answer": cleaned_reply.strip()})

    except Exception as e:
        print(f"Error in ask_ai_chat: {e}")
        return jsonify({"success": False, "message": f"An error occurred: {str(e)}"}), 500

# <<< NEW LOGOUT ROUTE ADDED HERE >>>
@app.route('/logout')
def logout():
    """
    Redirects the user to the homepage upon logout.
    The client-side JavaScript should handle clearing any user data
    (e.g., from localStorage) and then navigate to this URL.
    """
    return redirect(url_for('home'))


if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    is_production = "RENDER" in os.environ or "PORT" in os.environ
    # This check ensures the webbrowser opens only once locally, preventing the duplicate tab issue.
    if not is_production and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        webbrowser.open_new_tab(f'http://127.0.0.1:{port}/')
    app.run(host='0.0.0.0', port=port, debug=not is_production)

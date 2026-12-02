# Product Management (PM) Internship Portal

The PM Internship Portal is a Flask-based web application for discovering internships, analyzing resumes, tracking saved opportunities, and visualizing state-wise establishment data across India. It integrates **Google Gemini AI**, **MongoDB**, **data.gov.in Open Government Data**, and **standard SMTP** email OTP authentication.

---

## 🚀 Key Features

*   **AI Internship Matching & Chatbot**: Powered by Google Gemini (`gemini-2.0-flash`) to recommend government and private internships based on skills, interests, sectors, and location, plus an English/Hindi AI Internship Assistant (`/api/geminiAI`).
*   **Resume Parser & OCR**: Extracts text from uploaded resumes—supporting PDFs via PyMuPDF and images (`png`, `jpg`, `jpeg`) via PyTesseract OCR—and extracts skills and interests using Gemini AI.
*   **India Map Data Visualization**: Fetches state-wise establishment survey data from `api.data.gov.in` (`/api/map-data`).
*   **Saved Internships**: Save and retrieve bookmarked internships per user in MongoDB.
*   **Secure OTP Authentication**: User registration, password reset, and login with 6-digit email OTP verification over standard SMTP (STARTTLS on port `587` or SSL on port `465`).

---

## 🛠️ Tech Stack

*   **Backend**: Python, Flask, PyMongo, Requests, BeautifulSoup4, Selenium WebDriver, PyMuPDF (`fitz`), PyTesseract OCR, Pillow, `python-dotenv`, `pytz`
*   **Frontend**: HTML5, CSS3, JavaScript
*   **Database**: MongoDB (Local or MongoDB Atlas via PyMongo)
*   **AI Integration**: Google Gemini API (`google-generativeai`)

---

## 📋 Prerequisites

Before running the application, make sure you have:

1.  **Python 3.8+**
2.  **MongoDB** — either a local MongoDB instance (`mongodb://localhost:27017/`) or a free **MongoDB Atlas** cluster.
3.  **Tesseract OCR Engine** installed on your system (required for OCR on image resumes; on Windows `app.py` expects `C:\Program Files\Tesseract-OCR\tesseract.exe`).
4.  A **Google Gemini API Key** from [Google AI Studio](https://aistudio.google.com/).
5.  A **data.gov.in API Key** from your [data.gov.in](https://data.gov.in/) account (`My Account → API Key`).
6.  An **SMTP email account** (e.g., Gmail with 2-Step Verification enabled and a 16-character [App Password](https://myaccount.google.com/apppasswords), or any standard SMTP server).

---

## ⚙️ Installation & Setup

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/ShanmukhaPabolu/jobportal.git
    cd jobportal
    ```

2.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

3.  **Configure environment variables:**
    Create a `.env` file in the root directory (already ignored by `.gitignore`):
    ```env
    # Google Gemini AI API Key (required for app startup)
    GOOGLE_API_KEY=your_gemini_api_key_here

    # Standard SMTP Configuration (STARTTLS on port 587, or SSL on port 465)
    SMTP_SERVER=smtp.gmail.com
    SMTP_PORT=587
    SMTP_USE_TLS=true
    SENDER_EMAIL=your_email@example.com
    SENDER_PASSWORD=your_app_password

    # Government Open Data API Key (data.gov.in)
    API_KEY_GOV=your_data_gov_in_api_key_here

    # MongoDB Configuration (local URI or MongoDB Atlas mongodb+srv://... URI)
    MONGO_URI=mongodb://localhost:27017/
    DB_NAME=pm_internship
    ```

---

## 🏃 Running the Application

Launch the Flask server:
```bash
python app.py
```
Open `http://127.0.0.1:5000/` in your browser.

---

## ☁️ Deploying on Render

1. Push your code to GitHub (`https://github.com/ShanmukhaPabolu/jobportal`).
2. In the [Render Dashboard](https://dashboard.render.com/), click **New + → Web Service** and connect the `jobportal` repository.
3. Configure the service:
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120`
4. Add the environment variables from your `.env` file (`GOOGLE_API_KEY`, `API_KEY_GOV`, `MONGO_URI`, `DB_NAME`, and `SENDER_EMAIL`) under **Environment**.
   - **Email on Render Free Tier**: Render Free Web Services block outbound SMTP ports (`25`, `465`, `587`), so add either **`BREVO_API_KEY`** (recommended: free tier, uses `SENDER_EMAIL` as the verified sender) or **`RESEND_API_KEY`** (plus optional `RESEND_FROM_EMAIL`). Standard SMTP (`SMTP_SERVER`, `SMTP_PORT`, `SMTP_USE_TLS`, `SENDER_PASSWORD`) is used as a fallback locally or on paid Render plans.
5. In **MongoDB Atlas → Network Access**, allow `0.0.0.0/0` so Render can connect to your cluster.
6. Click **Create Web Service**.

---

## 📁 Project Structure

```text
jobportal/
├── app.py                  # Flask backend, auth/OTP, OCR, Gemini AI & API routes
├── requirements.txt        # Python dependencies
├── .gitignore              # Ignores .env, __pycache__/, .vscode/, etc.
├── index.html              # Home / landing page
├── login.html              # Login & registration with OTP verification
├── forgot_password.html    # Password reset via email OTP
├── dashboard.html          # User dashboard
├── internships.html        # Internship listings & filters
├── intern.html             # Internship view
├── ai.html                 # AI Internship Assistant chat interface
├── profile.html            # User profile & resume upload
├── plan.html               # Planning / roadmap view
└── 1.jpg                   # Static image asset
```

---

## 🔌 Main API Endpoints

| Endpoint | Method | Description |
| --- | --- | --- |
| `/api/register` | `POST` | Register a new user |
| `/api/login` | `POST` | Validate credentials and send login OTP |
| `/api/verify-login-otp` | `POST` | Verify login OTP |
| `/api/forgot-password` | `POST` | Send password-reset OTP |
| `/api/verify-forgot-password-otp` | `POST` | Verify OTP and reset password |
| `/api/resend-otp` | `POST` | Resend OTP email |
| `/api/upload-resume` | `POST` | Parse PDF/image resume and extract skills & interests |
| `/api/get-internships` | `POST` | Generate internship matches via Gemini AI |
| `/api/save-internship` | `POST` | Save an internship for a user |
| `/api/get-saved-internships` | `GET` | Fetch saved internships for a user |
| `/api/map-data` | `GET` | Fetch state-wise data from `api.data.gov.in` |
| `/api/geminiAI` | `POST` | AI Internship Assistant chat (English & Hindi) |

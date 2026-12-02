# Product Management (PM) Internship Portal

The PM Internship Portal is a specialized web application designed to scrape, aggregate, and display Product Management internships using government directories and web scraping tools. It also integrates Google Gemini AI to analyze user resumes (PDF and image format) and recommend the best fitting opportunities.

---

## 🚀 Key Features

*   **Internship Aggregation & Scraping**: Aggregates job postings using Selenium automation, BeautifulSoup, and government open data APIs.
*   **Resume Parser & OCR**: Extract text from uploaded resumes (supports PDF using PyMuPDF, and images/scans using PyTesseract OCR).
*   **AI Resume Analyzer**: Powered by Google Gemini to scan extracted resume text, match skills, and recommend targeted job/internship listings.
*   **Saved Internships**: Save and track job applications in a clean personalized dashboard.
*   **Secure OTP Login**: Email OTP authentication built over Zoho Mail SMTP using SSL.

---

## 🛠️ Tech Stack

*   **Backend**: Python, Flask, PyMongo, Selenium WebDriver, BeautifulSoup4, PyMuPDF, PyTesseract OCR
*   **Frontend**: HTML5, CSS3, JavaScript (Vanilla ES6), FontAwesome
*   **Database**: MongoDB (via PyMongo)
*   **AI Integration**: Google Gemini API (`google-generativeai`)

---

## 📋 Prerequisites

Before running the application, make sure you have:
1.  **Python 3.8+**
2.  **MongoDB** running on `localhost:27017`
3.  **Tesseract OCR Engine** installed on your system (if performing OCR on image resumes).
4.  A **Google Gemini API Key** (get one from [Google AI Studio](https://aistudio.google.com/)).
5.  A **Zoho Mail account** and Zoho App-Specific Password for sending OTP emails.

---

## ⚙️ Installation & Setup

1.  **Navigate to the project folder:**
    ```bash
    cd "C:\Users\rishi\Desktop\internships_zoho\internships"
    ```

2.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

3.  **Configure environment variables:**
    Create a `.env` file in the root of this folder:
    ```env
    # Google Gemini AI API Key
    GOOGLE_API_KEY=your_gemini_api_key_here

    # Zoho Mail SMTP Configuration (SSL on port 465)
    SENDER_EMAIL=your_zoho_email@zohomail.com
    SENDER_PASSWORD=your_zoho_app_password

    # Government Open Data API Key (data.gov.in)
    API_KEY_GOV=your_data_gov_in_api_key_here

    # Database Configuration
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

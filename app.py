import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from flask import Flask, render_template, request, redirect, url_for, session, send_file
import datetime
import os, json
from utils.resume_parser import parse_resume
from utils.jd_parser import parse_jd
from utils.matcher import match_resume_to_jd
import PyPDF2
from fpdf import FPDF



app = Flask(__name__)
app.secret_key = 'super_secret_key'  # ✅ Only once

UPLOAD_FOLDER = 'uploads'
USER_DB = 'submitted_users.json'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# 👇 Your new ZIP route yaha se start hoga
from flask import send_file
from io import BytesIO
import zipfile

@app.route('/hr/download-all')
def download_all_reports():
    if not session.get('hr_logged_in'):
        return redirect(url_for('hr_login'))

    from fpdf import FPDF

    with open(USER_DB, 'r') as f:
        users = json.load(f)

    jd_text = "We are hiring a candidate with experience in Java, Spring Boot, MySQL, and AWS."
    parsed_jd = parse_jd(jd_text)

    zip_buffer = BytesIO()

    with zipfile.ZipFile(zip_buffer, 'w') as zipf:
        for user in users:
            filepath = os.path.join(UPLOAD_FOLDER, user['file'])

            if user['file'].endswith('.txt'):
                with open(filepath, 'r', encoding='utf-8') as f:
                    resume_text = f.read()
            else:
                with open(filepath, 'rb') as f:
                    reader = PyPDF2.PdfReader(f)
                    resume_text = " ".join([p.extract_text() for p in reader.pages if p.extract_text()])

            parsed_resume = parse_resume(resume_text)
            score = match_resume_to_jd(parsed_resume, parsed_jd)

            # Generate PDF content
            pdf = FPDF()
            pdf.add_page()
            pdf.set_font("Arial", size=12)
            pdf.cell(200, 10, txt=f"Candidate: {user['name']}", ln=True)
            pdf.cell(200, 10, txt=f"Email: {user['email']}", ln=True)
            pdf.cell(200, 10, txt=f"Phone: {user['phone']}", ln=True)
            pdf.cell(200, 10, txt=f"Score: {score}%", ln=True)
            pdf.cell(200, 10, txt=f"Skills: {', '.join(parsed_resume['skills'])}", ln=True)
            pdf.cell(200, 10, txt=f"Experience: {parsed_resume['experience']} years", ln=True)
            pdf.cell(200, 10, txt=f"Education: {parsed_resume['education']}", ln=True)

            # ✅ Convert to byte content
            pdf_bytes = pdf.output(dest='S').encode('latin-1')
            zipf.writestr(f"{user['email']}_report.pdf", pdf_bytes)

    zip_buffer.seek(0)  # ✅ Move cursor to start

    # ✅ Return ZIP file to browser
    return send_file(zip_buffer, mimetype='application/zip',
                     as_attachment=True, download_name='all_resume_reports.zip')

# Create folder and JSON if not exist
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

if not os.path.exists(USER_DB):
    with open(USER_DB, 'w') as f:
        json.dump([], f)

@app.route('/')
def home():
    return render_template('submit.html')

@app.route('/submit', methods=['GET', 'POST'])
def submit():
    name = request.form['name']
    email = request.form['email']
    phone = request.form['phone']
    file = request.files['resume']

    # Check if user already submitted
    with open(USER_DB, 'r') as f:
        users = json.load(f)

    for user in users:
        if user['email'] == email or user['phone'] == phone:
            return render_template('submit.html', message="❌ Resume already submitted using this email or phone.")

    # Save resume
    filename = email.replace("@", "_at_") + os.path.splitext(file.filename)[1]
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    # Parse resume text
    if filename.endswith('.txt'):
        with open(filepath, 'r', encoding='utf-8') as f:
            resume_text = f.read()
    else:
        with open(filepath, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            resume_text = " ".join([page.extract_text() for page in reader.pages if page.extract_text()])

    parsed_resume = parse_resume(resume_text)

    jd_text = "We are hiring a candidate with experience in Java, Spring Boot, MySQL, and AWS."
    parsed_jd = parse_jd(jd_text)
    score = match_resume_to_jd(parsed_resume, parsed_jd)

    # ✅ Send email to HR after score is calculated
    send_hr_email(name, email, score)

    # ✅ Then update database
    users.append({"name": name, "email": email, "phone": phone, "file": filename})
    with open(USER_DB, 'w') as f:
        json.dump(users, f)

    # ✅ And finally render the response
    return render_template('submit.html', message="✅ Resume submitted successfully!", score=score, resume=parsed_resume)



# 📁 File: app.py (Phase 2: HR Side - Extend from Phase 1)


# Route: HR Login Page
@app.route('/hr/login', methods=['GET', 'POST'])
def hr_login():
    print("📥 HR login route hit")
    if request.method == 'POST':
        password = request.form['password']
        if password == 'admin123':
            session['hr_logged_in'] = True
            return redirect(url_for('hr_dashboard'))
        else:
            return render_template('hr_login.html', message="❌ Incorrect password.")
    return render_template('hr_login.html')


# Route: HR Dashboard
@app.route('/hr/dashboard')
def hr_dashboard():
    if not session.get('hr_logged_in'):
        return redirect(url_for('hr_login'))

    with open(USER_DB, 'r') as f:
        users = json.load(f)

    results = []
    jd_text = "We are hiring a candidate with experience in Java, Spring Boot, MySQL, and AWS."
    parsed_jd = parse_jd(jd_text)

    for user in users:
        filepath = os.path.join(UPLOAD_FOLDER, user['file'])
        if user['file'].endswith('.txt'):
            with open(filepath, 'r', encoding='utf-8') as f:
                resume_text = f.read()
        else:
            with open(filepath, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                resume_text = " ".join([page.extract_text() for page in reader.pages if page.extract_text()])

        parsed_resume = parse_resume(resume_text)
        score = match_resume_to_jd(parsed_resume, parsed_jd)

        results.append({
            "name": user['name'],
            "email": user['email'],
            "phone": user['phone'],
            "score": score,
            "skills": parsed_resume['skills'],
            "experience": parsed_resume['experience'],
            "education": parsed_resume['education']
        })

    results.sort(key=lambda x: x['score'], reverse=True)
    # 📊 Prepare stats
    total = len(results)
    average = round(sum([r['score'] for r in results]) / total, 2) if total else 0
    top = results[0] if results else {"name": "N/A", "score": 0}

    return render_template('hr_dashboard.html', candidates=results, stats={
        "total": total,
    "average": average,
    "top": top
})

@app.route('/hr/report/<email>')
def download_report(email):
    with open(USER_DB, 'r') as f:
        users = json.load(f)

    candidate = next((u for u in users if u['email'] == email), None)
    if not candidate:
        return "❌ Candidate not found", 404

    filepath = os.path.join(UPLOAD_FOLDER, candidate['file'])
    if candidate['file'].endswith('.txt'):
        with open(filepath, 'r', encoding='utf-8') as f:
            resume_text = f.read()
    else:
        with open(filepath, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            resume_text = " ".join([page.extract_text() for page in reader.pages if page.extract_text()])

    parsed_resume = parse_resume(resume_text)
    jd_text = "We are hiring a candidate with experience in Java, Spring Boot, MySQL, and AWS."
    parsed_jd = parse_jd(jd_text)
    score = match_resume_to_jd(parsed_resume, parsed_jd)

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", size=12)

    pdf.cell(200, 10, txt="Resume Match Report", ln=1, align='C')
    pdf.cell(200, 10, txt=f"Name: {candidate['name']}", ln=2)
    pdf.cell(200, 10, txt=f"Email: {candidate['email']}", ln=3)
    pdf.cell(200, 10, txt=f"Phone: {candidate['phone']}", ln=4)
    pdf.cell(200, 10, txt=f"Score: {score}%", ln=5)
    pdf.cell(200, 10, txt=f"Skills: {', '.join(parsed_resume['skills'])}", ln=6)
    pdf.cell(200, 10, txt=f"Experience: {parsed_resume['experience']} years", ln=7)
    pdf.cell(200, 10, txt=f"Education: {parsed_resume['education']}", ln=8)
    pdf.cell(200, 10, txt=f"Date: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", ln=9)

    report_path = f"report_{candidate['email'].replace('@', '_at_')}.pdf"
    pdf.output(report_path)

    return send_file(report_path, as_attachment=True)
# Route: HR Logout
@app.route('/hr/logout')
def hr_logout():
    session.pop('hr_logged_in', None)
    return redirect(url_for('hr_login'))


def send_hr_email(name, email, score):
    sender = "gsangam781@gmail.com"           # ✅ Apna Gmail ID daalo
    password = "jtdq scva gtrh znzx "       # ✅ Gmail App Password (16-digit)
    receiver = "sangamgupta457@gmail.com"           # ✅ HR ya same email par bhi bhej sakte ho

    subject = "📥 New Resume Submission Alert"
    body = f"""
    👤 A new resume has been submitted!

    Name: {name}
    Email: {email}
    Match Score: {score}%

    Visit your HR dashboard to view the full report.
    """

    msg = MIMEMultipart()
    msg['From'] = sender
    msg['To'] = receiver
    msg['Subject'] = subject

    msg.attach(MIMEText(body, 'plain'))

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(sender, password)
        server.send_message(msg)
        print("📤 Sending email to:", receiver)
        server.quit()
        print("✅ Email sent to HR!")
    except Exception as e:
        print("❌ Email failed:", e)


@app.route('/hr/email/<email>')
def manual_email_trigger(email):
    with open(USER_DB, 'r') as f:
        users = json.load(f)

    candidate = next((u for u in users if u['email'] == email), None)
    if not candidate:
        return "❌ Candidate not found", 404

    # Dummy resume parsing again
    filepath = os.path.join(UPLOAD_FOLDER, candidate['file'])
    if filepath.endswith('.txt'):
        with open(filepath, 'r', encoding='utf-8') as f:
            resume_text = f.read()
    else:
        with open(filepath, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            resume_text = " ".join([p.extract_text() for p in reader.pages if p.extract_text()])

    parsed_resume = parse_resume(resume_text)
    jd_text = "We are hiring a candidate with experience in Java, Spring Boot, MySQL, and AWS."
    parsed_jd = parse_jd(jd_text)
    score = match_resume_to_jd(parsed_resume, parsed_jd)

    send_hr_email(candidate['name'], candidate['email'], score)
    return redirect(url_for('hr_dashboard'))

if __name__ == '__main__':
    app.run(debug=True)
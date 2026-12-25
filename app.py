import sqlite3
import re
from flask import Flask, render_template, request, session, redirect, url_for
from PyPDF2 import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

app = Flask(__name__)
app.secret_key = "mysecretkey123"

conn = sqlite3.connect("database.db")
conn.execute("CREATE TABLE IF NOT EXISTS resumes (id INTEGER PRIMARY KEY, username TEXT, filename TEXT, skills TEXT, score INTEGER)")
conn.execute("CREATE TABLE IF NOT EXISTS applications (id INTEGER PRIMARY KEY, username TEXT, job_title TEXT)")
conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT, email TEXT, password TEXT)")
conn.execute("CREATE TABLE IF NOT EXISTS jobs (id INTEGER PRIMARY KEY, title TEXT, company TEXT, salary TEXT, skills TEXT)")
conn.close()

@app.route("/")
def home():
    if "user" not in session:
        return redirect(url_for("login"))
    conn = sqlite3.connect("database.db")
    total = conn.execute("SELECT COUNT(*) FROM resumes WHERE username = ?", (session["user"],)).fetchone()[0]
    total_applications = conn.execute("SELECT COUNT(*) FROM applications WHERE username = ?", (session["user"],)).fetchone()[0]
    maximum = conn.execute("SELECT MAX(score) FROM resumes WHERE username = ?", (session["user"],)).fetchone()[0]
    max_score = maximum if maximum else 0
    conn.close()
    return render_template("index.html", total=total, total_applications=total_applications, max_score=max_score)

@app.route("/jobs")
def jobs():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template("jobs.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/history")
def history():
    if "user" not in session:
        return redirect(url_for("login"))
    conn = sqlite3.connect("database.db")
    records = conn.execute("SELECT * FROM resumes WHERE username = ?", (session["user"],)).fetchall()
    conn.close()
    return render_template("history.html", records=records)

@app.route("/clear-history")
def clear_history():
    if "user" not in session:
        return redirect(url_for("login"))
    conn = sqlite3.connect("database.db")
    conn.execute("DELETE FROM resumes WHERE username = ?", (session["user"],))
    conn.commit()
    conn.close()
    return render_template("history.html", records=[])

@app.route("/apply/<job_title>")
def apply(job_title):
    if "user" not in session:
        return redirect(url_for("login"))
    conn = sqlite3.connect("database.db")
    conn.execute("INSERT INTO applications (username, job_title) VALUES (?, ?)", (session["user"], job_title))
    conn.commit()
    records = conn.execute("SELECT * FROM applications WHERE username = ?", (session["user"],)).fetchall()
    conn.close()
    return render_template("applications.html", applications=records)

@app.route("/applications")
def applications():
    if "user" not in session:
        return redirect(url_for("login"))
    conn = sqlite3.connect("database.db")
    records = conn.execute("SELECT * FROM applications WHERE username = ?", (session["user"],)).fetchall()
    conn.close()
    return render_template("applications.html", applications=records)

@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))
    if session["user"] != "admin":
        return redirect(url_for("home"))
    conn = sqlite3.connect("database.db")
    total_resumes = conn.execute("SELECT COUNT(*) FROM resumes").fetchone()[0]
    total_applications = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
    total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    avg = conn.execute("SELECT AVG(score) FROM resumes").fetchone()[0]
    avg_score = int(avg) if avg else 0
    maximum = conn.execute("SELECT MAX(score) FROM resumes").fetchone()[0]
    max_score = maximum if maximum else 0
    users = conn.execute("SELECT u.username, u.email, COUNT(DISTINCT r.id), COUNT(DISTINCT a.id) FROM users u LEFT JOIN resumes r ON r.username = u.username LEFT JOIN applications a ON a.username = u.username GROUP BY u.id").fetchall()
    conn.close()
    return render_template("dashboard.html", total_resumes=total_resumes, total_applications=total_applications, total_users=total_users, avg_score=avg_score, max_score=max_score, users=users)

@app.route("/add-job", methods=["GET", "POST"])
def add_job():
    if "user" not in session:
        return redirect(url_for("login"))
    message = ""
    conn = sqlite3.connect("database.db")
    if request.method == "POST":
        title = request.form["title"]
        company = request.form["company"]
        salary = request.form["salary"]
        skills = request.form["skills"]
        conn.execute("INSERT INTO jobs (title, company, salary, skills) VALUES (?, ?, ?, ?)", (title, company, salary, skills))
        conn.commit()
        message = "Job added successfully"
    jobs = conn.execute("SELECT * FROM jobs").fetchall()
    conn.close()
    return render_template("add_job.html", jobs=jobs, message=message)

@app.route("/compare", methods=["GET", "POST"])
def compare():
    if "user" not in session:
        return redirect(url_for("login"))
    if request.method == "POST":
        file1 = request.files["resume1"]
        file2 = request.files["resume2"]
        skills_list = ["python", "java", "html", "css", "javascript", "sql", "excel", "c++", "data science", "machine learning"]
        reader1 = PdfReader(file1)
        text1 = ""
        for page in reader1.pages:
            text1 = text1 + page.extract_text()
        text1 = text1.lower()
        found1 = [skill for skill in skills_list if skill in text1]
        score1 = int(len(found1) / len(skills_list) * 100)
        reader2 = PdfReader(file2)
        text2 = ""
        for page in reader2.pages:
            text2 = text2 + page.extract_text()
        text2 = text2.lower()
        found2 = [skill for skill in skills_list if skill in text2]
        score2 = int(len(found2) / len(skills_list) * 100)
        if score1 > score2:
            result = file1.filename + " is better"
        elif score2 > score1:
            result = file2.filename + " is better"
        else:
            result = "Both resumes are equal"
        return render_template("compare.html", result=result, name1=file1.filename, name2=file2.filename, score1=score1, score2=score2, skills1=", ".join(found1), skills2=", ".join(found2))
    return render_template("compare.html", result="")

@app.route("/profile")
def profile():
    if "user" not in session:
        return redirect(url_for("login"))
    conn = sqlite3.connect("database.db")
    user = conn.execute("SELECT * FROM users WHERE username = ?", (session["user"],)).fetchone()
    total_resumes = conn.execute("SELECT COUNT(*) FROM resumes WHERE username = ?", (session["user"],)).fetchone()[0]
    total_applications = conn.execute("SELECT COUNT(*) FROM applications WHERE username = ?", (session["user"],)).fetchone()[0]
    maximum = conn.execute("SELECT MAX(score) FROM resumes WHERE username = ?", (session["user"],)).fetchone()[0]
    max_score = maximum if maximum else 0
    conn.close()
    return render_template("profile.html", username=user[1], email=user[2], total_resumes=total_resumes, total_applications=total_applications, max_score=max_score)

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        password = request.form["password"]
        conn = sqlite3.connect("database.db")
        conn.execute("INSERT INTO users (username, email, password) VALUES (?, ?, ?)", (username, email, password))
        conn.commit()
        conn.close()
        return render_template("login.html", message="Account created successfully. Please login.")
    return render_template("signup.html", message="")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        conn = sqlite3.connect("database.db")
        user = conn.execute("SELECT * FROM users WHERE email = ? AND password = ?", (email, password)).fetchone()
        conn.close()
        if user:
            session["user"] = user[1]
            return redirect(url_for("home"))
        else:
            return render_template("login.html", message="Wrong email or password")
    return render_template("login.html", message="")

@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("login"))

@app.route("/upload", methods=["POST"])
def upload():
    if "user" not in session:
        return redirect(url_for("login"))
    file = request.files["resume"]
    if file.filename == "":
        return "No file selected"
    reader = PdfReader(file)
    text = ""
    for page in reader.pages:
        text = text + page.extract_text()
    original_text = text
    text = text.lower()
    email_match = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", original_text)
    email = email_match.group() if email_match else "Not Found"
    phone_match = re.search(r"(?:\+91)?([6-9][0-9]{9})", original_text.replace(" ", "").replace("-", ""))
    phone = phone_match.group(1) if phone_match else "Not Found"
    skills_list = ["python", "java", "html", "css", "javascript", "sql", "excel", "c++", "data science", "machine learning"]
    found_skills = []
    for skill in skills_list:
        if skill in text:
            found_skills.append(skill)
    jobs = [
        {"title": "Python Developer", "skills": ["python", "sql", "html"], "description": "python developer with sql database and html web development"},
        {"title": "Java Developer", "skills": ["java", "sql", "html"], "description": "java developer with sql database and html web development"},
        {"title": "Web Developer", "skills": ["html", "css", "javascript"], "description": "web developer with html css javascript frontend development"},
        {"title": "Data Analyst", "skills": ["python", "sql", "excel"], "description": "data analyst with python sql excel data analysis"},
        {"title": "Data Scientist", "skills": ["python", "machine learning", "data science", "sql"], "description": "data scientist with python machine learning data science sql"},
        {"title": "IT Support Executive", "skills": ["excel", "html", "sql"], "description": "it support executive with excel html sql computer support"},
    ]
    matching_jobs = []
    best_job = "No matching job found"
    best_percent = 0
    for job in jobs:
        matched = 0
        for skill in job["skills"]:
            if skill in found_skills:
                matched = matched + 1
        match_percent = int(matched / len(job["skills"]) * 100)
        if match_percent > 0:
            matching_jobs.append(job["title"] + " - " + str(match_percent) + "% Match")
        if match_percent > best_percent:
            best_percent = match_percent
            best_job = job["title"] + " - " + str(match_percent) + "% Match"
    job_descriptions = [job["description"] for job in jobs]
    vectorizer = TfidfVectorizer()
    vectors = vectorizer.fit_transform([text] + job_descriptions)
    similarity = cosine_similarity(vectors[0:1], vectors[1:])[0]
    ai_jobs = []
    for i in range(len(jobs)):
        ai_percent = int(similarity[i] * 100)
        ai_jobs.append(jobs[i]["title"] + " - AI Similarity: " + str(ai_percent) + "%")
    missing_skills = [skill for skill in skills_list if skill not in found_skills]
    score = int(len(found_skills) / len(skills_list) * 100)
    if score >= 80:
        level = "Advanced"
        salary = "Rs. 6,00,000 - Rs. 10,00,000 per year"
    elif score >= 50:
        level = "Intermediate"
        salary = "Rs. 3,50,000 - Rs. 6,00,000 per year"
    else:
        level = "Beginner"
        salary = "Rs. 2,00,000 - Rs. 3,50,000 per year"
    tips = []
    if "project" not in text:
        tips.append("Add projects section in your resume")
    if "education" not in text:
        tips.append("Add education section in your resume")
    if "experience" not in text and "intern" not in text:
        tips.append("Add internship or experience section")
    if "@" not in text:
        tips.append("Add your email address in resume")
    if score < 80:
        tips.append("Add more technical skills to improve your score")
    if len(tips) == 0:
        tips.append("Your resume looks good. Keep it updated")
    course_suggestions = []
    for skill in missing_skills:
        course_suggestions.append("Learn " + skill + " from YouTube and practice daily")
    questions_dict = {
        "python": ["What is Python?", "Difference between list and tuple?", "What is a function in Python?"],
        "java": ["What is Java?", "What is OOP?", "Difference between JDK, JRE and JVM?"],
        "html": ["What is HTML?", "Difference between HTML and HTML5?", "What are semantic tags?"],
        "css": ["What is CSS?", "Difference between class and id?", "What is Flexbox?"],
        "javascript": ["What is JavaScript?", "Difference between var, let and const?", "What is DOM?"],
        "sql": ["What is SQL?", "Difference between DELETE and DROP?", "What is a primary key?"],
        "excel": ["What is VLOOKUP?", "What is a pivot table?", "Difference between formula and function?"],
        "c++": ["What is C++?", "What is a class and object?", "What is inheritance?"],
        "data science": ["What is Data Science?", "Difference between data analysis and data science?"],
        "machine learning": ["What is Machine Learning?", "Difference between supervised and unsupervised learning?"],
    }
    interview_questions = []
    for skill in found_skills:
        for question in questions_dict[skill]:
            interview_questions.append(skill.upper() + ": " + question)
    conn = sqlite3.connect("database.db")
    conn.execute("INSERT INTO resumes (username, filename, skills, score) VALUES (?, ?, ?, ?)", (session["user"], file.filename, ", ".join(found_skills), score))
    conn.commit()
    conn.close()
    return render_template("result.html", skills=found_skills, jobs=matching_jobs, score=score, missing=missing_skills, courses=course_suggestions, tips=tips, best_job=best_job, ai_jobs=ai_jobs, email=email, phone=phone, level=level, salary=salary, questions=interview_questions)

if __name__ == "__main__":
    app.run(host="0.0.0.0", debug=True)
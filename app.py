from flask import Flask, render_template, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector

app = Flask(__name__)
app.secret_key = 'ddtrdrchjvkjniohiuyuftyertechjbhjihji'


# ---------- Database Connection ----------
def get_db_connection():
    connection = mysql.connector.connect(
        host='localhost',
        user='root',
        password='',
        database='exampro'
    )
    return connection


# ---------- HOME ----------
@app.route('/')
def home():
    return render_template('index.html')


# ---------- ABOUT ----------
@app.route('/about')
def about():
    return render_template('about.html')


# ---------- CONTACT ----------
@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        message = request.form['message']

        # Optional: Save contact message in database
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO contact_messages (name, email, message) VALUES (%s, %s, %s)',
            (name, email, message)
        )
        conn.commit()
        cursor.close()
        conn.close()

        msg = "Thank you for contacting us! We'll get back to you soon."
        return render_template('contact.html', message=msg)

    return render_template('contact.html')


# ---------- REGISTER ----------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'logged_in' in session:
        if session['role'] == 'student':
            return redirect('/student_dashboard')
        else:
            return redirect('/teacher_dashboard')

    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE email = %s', (email,))
        existing_user = cursor.fetchone()

        if existing_user:
            message = "Email already registered!"
            return render_template('register.html', message=message)

        # FIXED: Include role field in insert
        cursor.execute(
            'INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, %s)',
            (name, email, hashed_password, role)
        )
        conn.commit()
        cursor.close()
        conn.close()

        message = "Registration successful! Please login."
        return render_template('login.html', message=message)

    return render_template('register.html')


# ---------- LOGIN ----------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'logged_in' in session:
        if session['role'] == 'student':
            return redirect('/student_dashboard')
        else:
            return redirect('/teacher_dashboard')

    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT * FROM users WHERE email = %s', (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['logged_in'] = True
            session['user_id'] = user['user_id']
            session['name'] = user['name']
            session['role'] = user['role']

            if user['role'] == 'student':
                return redirect('/student_dashboard')
            elif user['role'] == 'teacher':
                return redirect('/teacher_dashboard')
        else:
            message = "Invalid email or password!"
            return render_template('login.html', message=message)

    return render_template('login.html')


# ---------- LOGOUT ----------
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')


# ---------- STUDENT DASHBOARD ----------
@app.route('/student_dashboard')
def student_dashboard():
    if 'logged_in' not in session or session['role'] != 'student':
        return redirect('/login')
    return render_template('student_dashboard.html', name=session['name'])


# ---------- TEACHER DASHBOARD ----------
@app.route('/teacher_dashboard')
def teacher_dashboard():
    if 'logged_in' not in session or session['role'] != 'teacher':
        return redirect('/login')
    return render_template('teacher_dashboard.html', name=session['name'])


# ---------- RESULT PAGE ----------
@app.route('/result/<int:attempt_id>')
def result(attempt_id):
    if 'logged_in' not in session:
        return redirect('/login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('''
        SELECT sa.score, sa.total_questions, e.title
        FROM student_attempts sa
        JOIN exams e ON sa.exam_id = e.exam_id
        WHERE sa.attempt_id = %s AND sa.student_id = %s
    ''', (attempt_id, session['user_id']))
    result = cursor.fetchone()
    cursor.close()
    conn.close()

    if not result:
        return redirect('/student_dashboard')

    return render_template(
        'result.html',
        score=result['score'],
        total=result['total_questions'],
        exam=result['title']
    )


# ---------- TEACHER: CREATE EXAM ----------
@app.route('/create_exam', methods=['GET', 'POST'])
def create_exam():
    if 'logged_in' not in session or session['role'] != 'teacher':
        return redirect('/login')

    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        duration = request.form['duration']

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO exams (teacher_id, title, description, duration_minutes, created_at) VALUES (%s, %s, %s, %s, NOW())',
            (session['user_id'], title, description, duration)
        )
        conn.commit()
        cursor.close()
        conn.close()

        message = "Exam created successfully!"
        return render_template('teacher_dashboard.html', name=session['name'], message=message)

    return render_template('create_exam.html')


# ---------- TEACHER: VIEW RESULTS ----------
@app.route('/view_results')
def view_results():
    if 'logged_in' not in session or session['role'] != 'teacher':
        return redirect('/login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('''
        SELECT sa.attempt_id, u.name AS student_name, e.title AS exam_title, 
               sa.score, sa.total_questions, sa.attempted_at
        FROM student_attempts sa
        JOIN users u ON sa.student_id = u.user_id
        JOIN exams e ON sa.exam_id = e.exam_id
        WHERE e.teacher_id = %s
        ORDER BY sa.attempted_at DESC
    ''', (session['user_id'],))
    results = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template('view_results.html', results=results, name=session['name'])


# ---------- HELPER FUNCTIONS ----------
def _get_latest_exam_with_title():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT exam_id, title FROM exams ORDER BY created_at DESC LIMIT 1')
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    return row


def _get_exam_by_id(exam_id: int):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT exam_id, title FROM exams WHERE exam_id = %s', (exam_id,))
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    return row


def _get_questions_for_exam(exam_id: int):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('''
        SELECT question_id, question_text, option_a, option_b, option_c, option_d, correct_option
        FROM questions
        WHERE exam_id = %s
        ORDER BY question_id ASC
    ''', (exam_id,))
    questions = cursor.fetchall()
    cursor.close()
    conn.close()
    return questions


# ---------- STUDENT: TAKE/SUBMIT EXAM ----------
@app.route('/exam', methods=['GET', 'POST'])
def take_exam():
    if 'logged_in' not in session or session['role'] != 'student':
        return redirect('/login')

    if request.method == 'POST':
        try:
            exam_id = int(request.form.get('exam_id', '0'))
        except ValueError:
            exam_id = 0

        exam = _get_exam_by_id(exam_id) if exam_id else _get_latest_exam_with_title()
        if not exam:
            session['flash_message'] = 'No exam is available right now. Please try later.'
            return redirect('/student_dashboard')

        questions = _get_questions_for_exam(exam['exam_id'])
        if not questions:
            session['flash_message'] = 'This exam has no questions yet.'
            return redirect('/student_dashboard')

        total_questions = len(questions)
        score = 0

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO student_attempts (student_id, exam_id, score, total_questions, attempted_at) VALUES (%s, %s, %s, %s, NOW())',
            (session['user_id'], exam['exam_id'], 0, total_questions)
        )
        attempt_id = cursor.lastrowid

        for q in questions:
            qid = q['question_id']
            chosen = request.form.get(str(qid))
            is_correct = 1 if chosen and chosen.upper() == q['correct_option'] else 0
            if is_correct:
                score += 1
            cursor.execute(
                'INSERT INTO student_answers (attempt_id, question_id, selected_option, is_correct) VALUES (%s, %s, %s, %s)',
                (attempt_id, qid, (chosen or 'A').upper(), is_correct)
            )

        cursor.execute(
            'UPDATE student_attempts SET score = %s WHERE attempt_id = %s',
            (score, attempt_id)
        )
        conn.commit()
        cursor.close()
        conn.close()

        return redirect(f'/result/{attempt_id}')

    exam_id_param = request.args.get('exam_id')
    exam = None
    if exam_id_param and exam_id_param.isdigit():
        exam = _get_exam_by_id(int(exam_id_param))
    if not exam:
        exam = _get_latest_exam_with_title()
    if not exam:
        session['flash_message'] = 'No exam is available right now. Please try later.'
        return redirect('/student_dashboard')

    questions = _get_questions_for_exam(exam['exam_id'])
    return render_template('exam.html', questions=questions, exam_id=exam['exam_id'], exam_title=exam['title'])


# ---------- RUN SERVER ----------
if __name__ == '__main__':
    app.run(debug=True, port=5050)

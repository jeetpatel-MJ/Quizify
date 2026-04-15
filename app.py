# app.py - Main Flask application file
from flask import Flask, render_template, request as flask_request, redirect, url_for, flash, jsonify, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_socketio import SocketIO, emit, join_room
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timezone
from collections import defaultdict
import secrets
import threading
import time
import logging

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'  # Change this in production
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///quiz.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'admin_login'
socketio = SocketIO(app, cors_allowed_origins="*")

# Models
class AdminUser(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)

class Quiz(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    admin_id = db.Column(db.Integer, db.ForeignKey('admin_user.id'), nullable=False)
    questions = db.relationship('Question', backref='quiz', lazy=True, cascade='all, delete-orphan')

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(500), nullable=False)
    time_limit = db.Column(db.Integer, nullable=False)  # seconds
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False)
    correct_option_id = db.Column(db.Integer, db.ForeignKey('option.id', use_alter=True))
    options = db.relationship(
        'Option',
        foreign_keys='Option.question_id',
        backref='question',
        lazy=True,
        cascade='all, delete-orphan'
    )
    correct_option = db.relationship(
        'Option',
        foreign_keys=[correct_option_id],
        uselist=False
    )

class Option(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(200), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)

class QuizSession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False)
    pin = db.Column(db.String(6), unique=True, nullable=False)
    is_active = db.Column(db.Boolean, default=False)
    current_question_index = db.Column(db.Integer, default=0)
    started_at = db.Column(db.DateTime)
    question_start_time = db.Column(db.DateTime)
    is_revealing = db.Column(db.Boolean, default=False)
    participants = db.relationship('Participant', backref='session', lazy=True, cascade='all, delete-orphan')
    answers = db.relationship(
        'SessionAnswer',
        foreign_keys='SessionAnswer.session_id',
        backref='session',
        lazy=True,
        cascade='all, delete-orphan'
    )
    quiz = db.relationship('Quiz', backref='sessions', foreign_keys=[quiz_id])

class Participant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nickname = db.Column(db.String(50), nullable=False)
    score = db.Column(db.Integer, default=0)
    session_id = db.Column(db.Integer, db.ForeignKey('quiz_session.id'), nullable=False)

class SessionAnswer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    participant_id = db.Column(db.Integer, db.ForeignKey('participant.id'), nullable=False)
    session_id = db.Column(db.Integer, db.ForeignKey('quiz_session.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)
    selected_option_id = db.Column(db.Integer, db.ForeignKey('option.id'))
    answered_at = db.Column(db.DateTime)

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(AdminUser, int(user_id))

# Create database - Only create_all, no drop_all to preserve data
with app.app_context():
    db.create_all()

# Routes
@app.route('/')
def index():
    logger.debug("Serving index page")
    return render_template('index.html')

# Admin Routes
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    logger.debug("Serving admin login page or processing login")
    if flask_request.method == 'POST':
        username = flask_request.form['username']
        password = flask_request.form['password']
        user = AdminUser.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            next_page = flask_request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('admin_dashboard'))
        flash('Invalid credentials')
    return render_template('admin_login.html')

@app.route('/admin/register', methods=['GET', 'POST'])
def admin_register():
    logger.debug("Serving admin register page or processing registration")
    if flask_request.method == 'POST':
        username = flask_request.form['username']
        password = flask_request.form['password']
        if AdminUser.query.filter_by(username=username).first():
            flash('Username taken')
        else:
            hashed_pw = generate_password_hash(password)
            new_user = AdminUser(username=username, password_hash=hashed_pw)
            db.session.add(new_user)
            db.session.commit()
            flash('Registered successfully')
            return redirect(url_for('admin_login'))
    return render_template('admin_register.html')

@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    logger.debug("Serving admin dashboard")
    quizzes = Quiz.query.filter_by(admin_id=current_user.id).all()
    return render_template('admin_dashboard.html', quizzes=quizzes)

@app.route('/admin/create_quiz', methods=['GET', 'POST'])
@login_required
def create_quiz():
    logger.debug("Serving create quiz page or processing quiz creation")
    if flask_request.method == 'POST':
        title = flask_request.form['title']
        num_questions = int(flask_request.form['num_questions'])
        quiz = Quiz(title=title, admin_id=current_user.id)
        db.session.add(quiz)
        db.session.commit()
        for i in range(num_questions):
            question_text = flask_request.form.get(f'question_{i}')
            time_limit = int(flask_request.form.get(f'time_{i}'))
            correct_option_str = flask_request.form.get(f'correct_{i}')
            correct_idx = int(correct_option_str) - 1 if correct_option_str else 0
            opt1 = flask_request.form.get(f'opt1_{i}')
            opt2 = flask_request.form.get(f'opt2_{i}')
            opt3 = flask_request.form.get(f'opt3_{i}')
            opt4 = flask_request.form.get(f'opt4_{i}')
            options = [opt1, opt2, opt3, opt4]
            question = Question(text=question_text, time_limit=time_limit, quiz_id=quiz.id)
            db.session.add(question)
            db.session.flush()  # Get question.id
            correct_id = None
            idx = 0
            for opt_text in options:
                if opt_text and opt_text.strip():
                    opt = Option(text=opt_text, question_id=question.id)
                    db.session.add(opt)
                    db.session.flush()
                    if idx == correct_idx:
                        correct_id = opt.id
                    idx += 1
            question.correct_option_id = correct_id
        db.session.commit()
        flash('Quiz created')
        return redirect(url_for('admin_dashboard'))
    return render_template('create_quiz.html')

@app.route('/admin/edit_quiz/<int:quiz_id>', methods=['GET', 'POST'])
@login_required
def edit_quiz(quiz_id):
    logger.debug(f"Serving edit quiz page or processing edit for quiz_id {quiz_id}")
    quiz = Quiz.query.get_or_404(quiz_id)
    if quiz.admin_id != current_user.id:
        flash('Unauthorized')
        return redirect(url_for('admin_dashboard'))

    if flask_request.method == 'POST':
        quiz.title = flask_request.form['title']
        # Step 1: Disable cascade and delete all Option objects
        with db.session.no_autoflush:
            option_ids = [opt.id for question in quiz.questions for opt in Option.query.filter_by(question_id=question.id).all()]
            for option_id in option_ids:
                option = Option.query.get(option_id)
                if option:
                    db.session.delete(option)
            db.session.commit()
            db.session.expire_all()  # Clear session state

        # Step 2: Delete all Question objects with cascade disabled
        with db.session.no_autoflush:
            for question in quiz.questions[:]:  # Create a copy to avoid runtime modification
                db.session.delete(question)
            db.session.commit()
            db.session.expire_all()  # Clear session state

        # Step 3: Add new data
        num_questions = int(flask_request.form['num_questions'])
        for i in range(num_questions):
            question_text = flask_request.form.get(f'question_{i}')
            time_limit = int(flask_request.form.get(f'time_{i}'))
            correct_option_str = flask_request.form.get(f'correct_{i}')
            correct_idx = int(correct_option_str) - 1 if correct_option_str else 0
            opt1 = flask_request.form.get(f'opt1_{i}')
            opt2 = flask_request.form.get(f'opt2_{i}')
            opt3 = flask_request.form.get(f'opt3_{i}')
            opt4 = flask_request.form.get(f'opt4_{i}')
            options = [opt1, opt2, opt3, opt4]
            if question_text and any(opt.strip() for opt in options):
                question = Question(text=question_text, time_limit=time_limit, quiz_id=quiz.id)
                db.session.add(question)
                db.session.flush()  # Get question.id
                correct_id = None
                idx = 0
                for opt_text in options:
                    if opt_text and opt_text.strip():
                        opt = Option(text=opt_text, question_id=question.id)
                        db.session.add(opt)
                        db.session.flush()
                        if idx == correct_idx:
                            correct_id = opt.id
                        idx += 1
                question.correct_option_id = correct_id
        db.session.commit()
        flash('Quiz updated')
        return redirect(url_for('admin_dashboard'))

    # Precompute correct option indices for the template
    correct_indices = {}
    for i, question in enumerate(quiz.questions):
        if question.correct_option_id:
            for j, option in enumerate(question.options):
                if option.id == question.correct_option_id:
                    correct_indices[i] = j + 1
                    break
        else:
            correct_indices[i] = 1

    return render_template('edit_quiz.html', quiz=quiz, correct_indices=correct_indices)

@app.route('/admin/launch/<int:quiz_id>')
@login_required
def launch_quiz(quiz_id):
    logger.debug(f"Launching quiz with id {quiz_id}")
    quiz = db.session.get(Quiz, quiz_id)
    if not quiz:
        abort(404)
    if quiz.admin_id != current_user.id:
        flash('Unauthorized')
        return redirect(url_for('admin_dashboard'))
    pin = secrets.token_hex(3).upper()
    session = QuizSession(quiz_id=quiz_id, pin=pin)
    db.session.add(session)
    db.session.commit()
    return render_template('host_room.html', session=session, quiz=quiz)

@app.route('/admin/logout')
@login_required
def admin_logout():
    logger.debug("Logging out admin")
    logout_user()
    return redirect(url_for('index'))

# User Routes
@app.route('/join')
def join_quiz():
    logger.debug("Serving join page")
    return render_template('join.html')

@app.route('/game/<pin>')
def game_lobby(pin):
    logger.debug(f"Serving game lobby for pin {pin}")
    session = QuizSession.query.filter_by(pin=pin.upper()).first()
    if not session:
        flash('Invalid PIN')
        return redirect(url_for('join_quiz'))
    return render_template('game_lobby.html', pin=pin, session=session)

@app.route('/submit_nickname/<pin>', methods=['POST'])
def submit_nickname(pin):
    logger.debug(f"Submitting nickname for pin {pin}")
    session = QuizSession.query.filter_by(pin=pin.upper()).first_or_404()
    nickname = flask_request.form['nickname']
    participant = Participant(nickname=nickname, session_id=session.id)
    db.session.add(participant)
    db.session.commit()
    socketio.emit('participant_joined', {
        'participant_id': participant.id,
        'nickname': nickname,
        'score': 0
    }, room=pin, namespace='/')
    return redirect(url_for('game_room', pin=pin, participant_id=participant.id))

@app.route('/game/<pin>/<int:participant_id>')
def game_room(pin, participant_id):
    logger.debug(f"Serving game room for pin {pin} and participant {participant_id}")
    participant = db.session.get(Participant, participant_id)
    if not participant or participant.session.pin != pin.upper():
        flash('Invalid access')
        return redirect(url_for('join_quiz'))
    return render_template('game_room.html', pin=pin, participant=participant, session=participant.session)

@app.route('/submit_answer/<int:participant_id>', methods=['POST'])
def submit_answer(participant_id):
    logger.debug(f"Submitting answer for participant {participant_id}")
    participant = db.session.get(Participant, participant_id)
    if not participant:
        abort(404)
    session = participant.session
    if not session.is_active:
        return jsonify({'error': 'Quiz not started'})
    if session.current_question_index >= len(session.quiz.questions):
        return jsonify({'error': 'Quiz ended'})
    question = session.quiz.questions[session.current_question_index]
    selected_option_id = int(flask_request.form['option_id'])
    answer = SessionAnswer(
        participant_id=participant_id,
        session_id=session.id,
        question_id=question.id,
        selected_option_id=selected_option_id,
        answered_at=datetime.now(timezone.utc)
    )
    db.session.add(answer)
    db.session.commit()
    # Check if correct - fixed scoring
    if selected_option_id == question.correct_option_id:
        participant.score += 1000
        db.session.commit()
        socketio.emit('score_update', {
            'participant_id': participant_id,
            'nickname': participant.nickname,
            'score': participant.score
        }, room=session.pin, namespace='/')
    socketio.emit('answer_submitted', {'participant_id': participant_id}, room=session.pin, namespace='/')
    return jsonify({'success': True})

# SocketIO Events
@socketio.on('join_game', namespace='/')
def on_join(data):
    logger.debug(f"Joining game with pin {data['pin']}")
    pin = data['pin'].upper()
    session = QuizSession.query.filter_by(pin=pin).first()
    if not session:
        return
    join_room(pin)
    socketio.emit('status', {'msg': 'Joined the game'}, to=flask_request.sid, namespace='/')
    if session.is_active:
        socketio.emit('quiz_started', {'quiz': session.quiz.title}, to=flask_request.sid, namespace='/')
        if session.current_question_index >= len(session.quiz.questions):
            leaderboard = sorted(session.participants, key=lambda p: p.score, reverse=True)
            socketio.emit('quiz_ended', {'leaderboard': [{'nickname': p.nickname, 'score': p.score} for p in leaderboard]}, to=flask_request.sid, namespace='/')
        elif session.is_revealing:
            prev_index = session.current_question_index - 1
            question = session.quiz.questions[prev_index]
            correct_text = question.correct_option.text if question.correct_option else 'No correct option'
            counts = defaultdict(int)
            for answer in session.answers:
                if answer.question_id == question.id:
                    counts[answer.selected_option_id] += 1
            options_data = [{'id': o.id, 'text': o.text} for o in question.options]
            socketio.emit('reveal_answers', {
                'correct': correct_text,
                'options': options_data,
                'answers_count': dict(counts)
            }, to=flask_request.sid, namespace='/')
        else:
            question = session.quiz.questions[session.current_question_index]
            remaining = question.time_limit
            if session.question_start_time:
                start_time = session.question_start_time.replace(tzinfo=timezone.utc) if session.question_start_time else datetime.now(timezone.utc)
                elapsed = (datetime.now(timezone.utc) - start_time).total_seconds()
                remaining = max(0, question.time_limit - elapsed)
            socketio.emit('next_question', {
                'question': question.text,
                'options': [{'id': o.id, 'text': o.text} for o in question.options],
                'time_limit': remaining
            }, to=flask_request.sid, namespace='/')

@socketio.on('start_quiz', namespace='/')
def start_quiz(data):
    logger.debug(f"Starting quiz with pin {data['pin']}")
    pin = data['pin'].upper()
    session = QuizSession.query.filter_by(pin=pin).first()
    if session:
        session.is_active = True
        session.started_at = datetime.now(timezone.utc)
        session.current_question_index = 0
        session.is_revealing = False
        db.session.commit()
        socketio.emit('quiz_started', {'quiz': session.quiz.title}, room=pin, namespace='/')
        next_question(pin)

@socketio.on('end_quiz', namespace='/')
def end_quiz_manual(data):
    logger.debug(f"Manually ending quiz with pin {data['pin']}")
    pin = data['pin'].upper()
    end_quiz(pin)

def next_question(pin):
    with app.app_context():
        logger.debug(f"Triggering next question for pin {pin}")
        session = QuizSession.query.filter_by(pin=pin).first()
        if not session:
            logger.error(f"No session found for pin {pin}")
            return
        if session.current_question_index < len(session.quiz.questions):
            try:
                session.is_revealing = False
                session.question_start_time = datetime.now(timezone.utc)
                db.session.commit()
                question = session.quiz.questions[session.current_question_index]
                socketio.emit('next_question', {
                    'question': question.text,
                    'options': [{'id': o.id, 'text': o.text} for o in question.options],
                    'time_limit': question.time_limit
                }, room=pin, namespace='/')
                threading.Timer(question.time_limit, lambda: reveal_answers(pin)).start()
            except Exception as e:
                logger.error(f"Error in next_question for pin {pin}: {str(e)}")
        else:
            end_quiz(pin)

def reveal_answers(pin):
    with app.app_context():
        logger.debug(f"Revealing answers for pin {pin}")
        session = QuizSession.query.filter_by(pin=pin).first()
        if not session:
            logger.error(f"No session found for pin {pin}")
            return
        try:
            question = session.quiz.questions[session.current_question_index]
            correct_text = question.correct_option.text if question.correct_option else 'No correct option'
            counts = defaultdict(int)
            for answer in session.answers:
                if answer.question_id == question.id:
                    counts[answer.selected_option_id] += 1
            options_data = [{'id': o.id, 'text': o.text} for o in question.options]
            socketio.emit('reveal_answers', {
                'correct': correct_text,
                'options': options_data,
                'answers_count': dict(counts)
            }, room=pin, namespace='/')
            session.current_question_index += 1
            session.is_revealing = True
            db.session.commit()
            if session.current_question_index < len(session.quiz.questions):
                threading.Timer(5, lambda: next_question(pin)).start()
            else:
                end_quiz(pin)
        except Exception as e:
            logger.error(f"Error in reveal_answers for pin {pin}: {str(e)}")

def end_quiz(pin):
    with app.app_context():
        logger.debug(f"Ending quiz for pin {pin}")
        session = QuizSession.query.filter_by(pin=pin).first()
        if not session:
            logger.error(f"No session found for pin {pin}")
            return
        try:
            session.is_active = False
            session.is_revealing = False
            db.session.commit()
            leaderboard = sorted(session.participants, key=lambda p: p.score, reverse=True)
            socketio.emit('quiz_ended', {'leaderboard': [{'nickname': p.nickname, 'score': p.score} for p in leaderboard]}, room=pin, namespace='/')
        except Exception as e:
            logger.error(f"Error in end_quiz for pin {pin}: {str(e)}")

@socketio.on('next_question_host', namespace='/')
def host_next(data):
    logger.debug(f"Host requesting next question for pin {data}")
    pin = data
    next_question(pin)

if __name__ == '__main__':
    logger.debug("Starting Flask-SocketIO server")
    socketio.run(app, debug=True)
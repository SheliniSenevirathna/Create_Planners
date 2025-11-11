import os
from datetime import datetime
from flask import Flask, render_template, redirect, url_for, request, flash, jsonify, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, UserMixin, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from cryptography.fernet import Fernet, InvalidToken

# --- Initialize app ---
app = Flask(__name__)
app.config['SECRET_KEY'] = 'thisissecretkey'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# --- Initialize database ---
db = SQLAlchemy(app)

# --- Initialize login manager ---
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# ---- User model ----
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)

# ---- Load user for login ----
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ---- PasswordEntry model ----
class PasswordEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    account_username = db.Column(db.String(200), nullable=True)
    password_encrypted = db.Column(db.LargeBinary, nullable=False)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship('User', backref='password_entries')

# ---- Encryption helpers ----
FERNET_KEY = os.getenv("FERNET_KEY")
if not FERNET_KEY:
    # Generate a key automatically if not set
    FERNET_KEY = Fernet.generate_key().decode()
    print(f"Generated new FERNET_KEY: {FERNET_KEY}")
    print("Consider setting this in your environment to keep encryption consistent.")

fernet = Fernet(FERNET_KEY.encode() if isinstance(FERNET_KEY, str) else FERNET_KEY)

def encrypt_password(plain_text: str) -> bytes:
    return fernet.encrypt(plain_text.encode())

def decrypt_password(token: bytes) -> str:
    try:
        return fernet.decrypt(token).decode()
    except InvalidToken:
        return "[decryption error]"

# ---- Routes ----
@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        # Check if user already exists
        user = User.query.filter_by(username=username).first()
        if user:
            flash('Username already exists.')
            return redirect(url_for('register'))

        # Create new user
        new_user = User(
            username=username,
            password=generate_password_hash(password, method='sha256')
        )
        db.session.add(new_user)
        db.session.commit()
        flash('Registration successful. Please log in.')
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        user = User.query.filter_by(username=username).first()
        if not user:
            flash('You need to register first.')
            return redirect(url_for('register'))

        if check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('home'))
        else:
            flash('Incorrect password.')
            return redirect(url_for('login'))

    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/home')
@login_required
def home():
    return render_template('home.html', username=current_user.username)

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')

# ---- Example planners ----
@app.route('/yearplan', methods=['GET','POST'])
@login_required
def yearplan():
    if request.method == 'POST':
        flash('YearPlan saved!')
    return render_template('yearplan.html')

@app.route('/dailyplan', methods=['GET','POST'])
@login_required
def dailyplan():
    return render_template('dailyplan.html')

@app.route('/monthlyplan', methods=['GET','POST'])
@login_required
def monthlyplan():
    return render_template('monthlyplan.html')

@app.route('/selfcare', methods=['GET','POST'])
@login_required
def selfcare():
    return render_template('selfcare.html')

@app.route('/youtube_ideas', methods=['GET','POST'])
@login_required
def youtube_ideas():
    return render_template('youtube_ideas.html')

# ---- Passwords routes ----
@app.route('/passwords', methods=['GET', 'POST'])
@login_required
def passwords():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        account_username = request.form.get('account_username', '').strip()
        password_text = request.form.get('password_text', '').strip()
        notes = request.form.get('notes', '').strip()

        if not title or not password_text:
            flash("Title and password are required.")
            return redirect(url_for('passwords'))

        encrypted = encrypt_password(password_text)
        entry = PasswordEntry(
            user_id=current_user.id,
            title=title,
            account_username=account_username,
            password_encrypted=encrypted,
            notes=notes
        )
        db.session.add(entry)
        db.session.commit()
        flash("Password saved (encrypted).")
        return redirect(url_for('passwords'))

    entries = PasswordEntry.query.filter_by(user_id=current_user.id).order_by(PasswordEntry.created_at.desc()).all()
    return render_template('passwords.html', entries=entries)

@app.route('/passwords/reveal/<int:entry_id>', methods=['GET'])
@login_required
def passwords_reveal(entry_id):
    entry = PasswordEntry.query.get_or_404(entry_id)
    if entry.user_id != current_user.id:
        abort(403)
    plain = decrypt_password(entry.password_encrypted)
    return jsonify({"password": plain})

# ---- Trackers ----
@app.route('/period_tracker')
@login_required
def period_tracker():
    return render_template('period_tracker.html')

@app.route('/bath_tracker')
@login_required
def bath_tracker():
    return render_template('bath_tracker.html')

@app.route('/budget_tracker')
@login_required
def budget_tracker():
    return render_template('budget_tracker.html')

# ---- Run app ----
if __name__ == '__main__':
    with app.app_context():
        db.create_all()  # Create tables if they don't exist
    app.run(debug=True)

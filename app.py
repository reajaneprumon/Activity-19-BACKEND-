from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from itsdangerous import URLSafeTimedSerializer
import os
from datetime import datetime
from functools import wraps

app = Flask(__name__)

# ============ BASIC CONFIGURATION ============
app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'

# ============ MySQL DATABASE CONFIGURATION ============
# Define MySQL settings FIRST
MYSQL_HOST = 'localhost'      # Usually 'localhost'
MYSQL_USER = 'root'           # Your MySQL username
MYSQL_PASSWORD = ''           # Your MySQL password (empty for default XAMPP/WAMP)
MYSQL_DB = 'flask_app_db'     # Database name you create in phpMyAdmin
MYSQL_PORT = 3306             # Default MySQL port

# Then use them in the database URI
app.config['SQLALCHEMY_DATABASE_URI'] = f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_size': 10,
    'pool_recycle': 3600,
    'pool_pre_ping': True,
}

# ============ EMAIL CONFIGURATION ============
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'prumonreajane@gmail.com'  # Change this
app.config['MAIL_PASSWORD'] = 'jiwbidxsvsrqvvyq'     # Change this
app.config['MAIL_DEFAULT_SENDER'] = 'your-email@gmail.com'

# ============ FILE UPLOAD CONFIGURATION ============
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

# Initialize extensions
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
mail = Mail(app)
serializer = URLSafeTimedSerializer(app.config['SECRET_KEY'])

# Create upload folder
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# ============ MODELS ============
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(100), unique=True, nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    profile_pic = db.Column(db.String(200), default='default.jpg')
    bio = db.Column(db.String(500), default='')
    verified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Item(db.Model):
    __tablename__ = 'items'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price = db.Column(db.Float, nullable=False, default=0.0)  # Added price field
    image = db.Column(db.String(200), default='default.jpg')
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    user = db.relationship('User', backref=db.backref('items', lazy=True))
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'price': self.price,
            'image': self.image
        }


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ============ HELPER FUNCTIONS ============
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_picture(file):
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        # Add timestamp to avoid duplicates
        name, ext = os.path.splitext(filename)
        filename = f"{datetime.now().timestamp()}_{name}{ext}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        return filename
    return 'default.jpg'

def send_email(to, subject, template):
    msg = Message(subject, recipients=[to])
    msg.html = template
    mail.send(msg)

def send_verification_email(user):
    token = serializer.dumps(user.email, salt='email-verify')
    link = url_for('verify_email', token=token, _external=True)
    html = f"""
    <h2>Welcome {user.username}!</h2>
    <p>Please verify your email by clicking: <a href="{link}">Verify Email</a></p>
    <p>Or copy this link: {link}</p>
    <p>This link expires in 24 hours.</p>
    """
    send_email(user.email, 'Verify Your Email', html)

def send_reset_email(user):
    token = serializer.dumps(user.email, salt='password-reset')
    link = url_for('reset_password', token=token, _external=True)
    html = f"""
    <h2>Password Reset Request</h2>
    <p>Click here to reset your password: <a href="{link}">Reset Password</a></p>
    <p>Or copy this link: {link}</p>
    <p>This link expires in 1 hour.</p>
    """
    send_email(user.email, 'Reset Your Password', html)

# ============ ROUTES ============
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        username = request.form['username']
        password = request.form['password']
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered')
            return redirect(url_for('register'))
        
        if User.query.filter_by(username=username).first():
            flash('Username taken')
            return redirect(url_for('register'))
        
        user = User(
            email=email,
            username=username,
            password=generate_password_hash(password)
        )
        db.session.add(user)
        db.session.commit()
        
        send_verification_email(user)
        flash('Registration successful! Check your email to verify your account.')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/verify/<token>')
def verify_email(token):
    try:
        email = serializer.loads(token, salt='email-verify', max_age=86400)
        user = User.query.filter_by(email=email).first()
        if user:
            user.verified = True
            db.session.commit()
            flash('Email verified! You can now login.')
        else:
            flash('Invalid verification link')
    except:
        flash('Verification link expired or invalid')
    
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email).first()
        
        if not user or not check_password_hash(user.password, password):
            flash('Invalid email or password')
        elif not user.verified:
            flash('Please verify your email first. Check your inbox!')
        else:
            login_user(user)
            flash(f'Welcome back, {user.username}!')
            return redirect(url_for('dashboard'))
        
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully')
    return redirect(url_for('index'))

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form['email']
        user = User.query.filter_by(email=email).first()
        if user:
            send_reset_email(user)
            flash('Password reset link sent to your email')
        else:
            flash('Email not found')
    return render_template('forgot_password.html')

@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    try:
        email = serializer.loads(token, salt='password-reset', max_age=3600)
        user = User.query.filter_by(email=email).first()
        if not user:
            flash('Invalid reset link')
            return redirect(url_for('login'))
    except:
        flash('Reset link expired or invalid')
        return redirect(url_for('forgot_password'))
    
    if request.method == 'POST':
        password = request.form['password']
        user.password = generate_password_hash(password)
        db.session.commit()
        flash('Password updated! You can now login.')
        return redirect(url_for('login'))
    
    return render_template('reset_password.html')

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        if 'profile_pic' in request.files:
            pic = save_picture(request.files['profile_pic'])
            if pic != 'default.jpg':
                # Delete old profile picture if not default
                if current_user.profile_pic != 'default.jpg':
                    old_pic_path = os.path.join(app.config['UPLOAD_FOLDER'], current_user.profile_pic)
                    if os.path.exists(old_pic_path):
                        os.remove(old_pic_path)
                current_user.profile_pic = pic
        
        current_user.username = request.form.get('username', current_user.username)
        current_user.bio = request.form.get('bio', current_user.bio)
        db.session.commit()
        flash('Profile updated successfully!')
        return redirect(url_for('profile'))
    
    return render_template('profile.html')

@app.route('/dashboard')
@login_required
def dashboard():
    items = Item.query.filter_by(user_id=current_user.id).order_by(Item.created_at.desc()).all()
    return render_template('dashboard.html', items=items)

# ============ CRUD API for Items ============
@app.route('/api/items', methods=['POST'])
@login_required
def create_item():
    title = request.form.get('title')
    description = request.form.get('description')
    price = request.form.get('price')
    
    if not title or not price or not description:
        flash('Title and description are required')
        return redirect(url_for('dashboard'))
    
    image = 'default.jpg'
    if 'image' in request.files and request.files['image'].filename:
        image = save_picture(request.files['image'])
    
    item = Item(
        title=title,
        price=price,
        description=description,
        image=image,
        user_id=current_user.id
    )
    db.session.add(item)
    db.session.commit()
    flash('Item created successfully!')
    return redirect(url_for('dashboard'))

@app.route('/api/items/<int:id>/edit', methods=['POST'])
@login_required
def edit_item(id):
    item = Item.query.get_or_404(id)
    if item.user_id != current_user.id:
        flash('Unauthorized access')
        return redirect(url_for('dashboard'))
    item.title = request.form.get('title', item.title)
    item.price = request.form.get('price', item.price)
    item.description = request.form.get('description', item.description)
    
    if 'image' in request.files and request.files['image'].filename:
        # Delete old image if not default
        if item.image != 'default.jpg':
            old_image_path = os.path.join(app.config['UPLOAD_FOLDER'], item.image)
            if os.path.exists(old_image_path):
                os.remove(old_image_path)
        item.image = save_picture(request.files['image'])
    
    db.session.commit()
    flash('Item updated successfully!')
    return redirect(url_for('dashboard'))

@app.route('/api/items/<int:id>/delete')
@login_required
def delete_item(id):
    item = Item.query.get_or_404(id)
    if item.user_id == current_user.id:
        # Delete image file if not default
        if item.image != 'default.jpg':
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], item.image)
            if os.path.exists(image_path):
                os.remove(image_path)
        db.session.delete(item)
        db.session.commit()
        flash('Item deleted successfully!')
    else:
        flash('Unauthorized access')
    return redirect(url_for('dashboard'))

# ============ DATABASE INITIALIZATION ============
def init_db():
    """Create database tables"""
    with app.app_context():
        # Create all tables
        db.create_all()
        print("Database tables created successfully!")
        print(f"Connected to database: {MYSQL_DB}")
        
        # Optional: Create a test admin user if none exists
        if not User.query.filter_by(email='admin@example.com').first():
            admin = User(
                email='admin@example.com',
                username='admin',
                password=generate_password_hash('admin123'),
                verified=True
            )
            db.session.add(admin)
            db.session.commit()
            print("Test admin user created: admin@example.com / admin123")

# ============ ERROR HANDLERS ============
@app.errorhandler(404)
def not_found(error):
    return render_template('index.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return "An error occurred", 500

if __name__ == '__main__':
    # Initialize database
    init_db()

    
    # Run the app
    app.run(debug=True, host='127.0.0.1', port=5000)
import os
import secrets
from PIL import Image
from flask import current_app
from flask_mail import Message
from extensions import mail
from flask import render_template

def save_picture(form_picture, folder='profile_pics', output_size=(300, 300)):
    """Save uploaded picture with optimization"""
    random_hex = secrets.token_hex(8)
    _, f_ext = os.path.splitext(form_picture.filename)
    picture_fn = random_hex + f_ext
    picture_path = os.path.join(current_app.root_path, current_app.config['UPLOAD_FOLDER'], folder, picture_fn)
    
    # Create directory if it doesn't exist
    os.makedirs(os.path.dirname(picture_path), exist_ok=True)
    
    # Resize and save image
    i = Image.open(form_picture)
    i.thumbnail(output_size)
    i.save(picture_path)
    
    return f'{folder}/{picture_fn}'

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']

def send_verification_email(user):
    """Send email verification link"""
    token = user.get_verify_token()
    verify_url = f"http://localhost:5000/verify-email/{token}"
    
    msg = Message('Verify Your Email',
                  recipients=[user.email])
    msg.html = render_template('verify_email.html', user=user, verify_url=verify_url)
    
    try:
        mail.send(msg)
        return True
    except Exception as e:
        print(f"Error sending email: {e}")
        return False

def send_reset_email(user):
    """Send password reset link"""
    token = user.get_reset_token()
    reset_url = f"http://localhost:5000/reset-password/{token}"
    
    msg = Message('Password Reset Request',
                  recipients=[user.email])
    msg.html = render_template('reset_password_email.html', user=user, reset_url=reset_url)
    
    try:
        mail.send(msg)
        return True
    except Exception as e:
        print(f"Error sending email: {e}")
        return False
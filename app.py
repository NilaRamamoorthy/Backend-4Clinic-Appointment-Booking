from flask import Flask, render_template, redirect, url_for, flash, session, request, jsonify
from config import Config
from models import db, User, Appointment, UnavailableDay
from forms import RegistrationForm, LoginForm, BookAppointmentForm
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import date, datetime

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
with app.app_context():
    db.create_all()

# ---------------- Context ----------------
@app.context_processor
def inject_user():
    user = None
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
    return dict(user=user)

# ---------------- HOME ----------------
@app.route('/')
def home():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user = User.query.get(session['user_id'])
    if user.role == 'patient':
        session['role'] = 'patient'
        return redirect(url_for('patient_dashboard'))

    session['role'] = 'doctor'
    return redirect(url_for('doctor_dashboard'))

# ---------------- REGISTER ----------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegistrationForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data).first():
            flash('Email already registered', 'warning')
            return redirect(url_for('register'))

        hashed = generate_password_hash(form.password.data)
        user = User(
            name=form.name.data,
            email=form.email.data,
            phone=form.phone.data,
            password=hashed,
            role=form.role.data
        )
        db.session.add(user)
        db.session.commit()
        flash('Registration successful!', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

# ---------------- LOGIN ----------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and check_password_hash(user.password, form.password.data):
            session['user_id'] = user.id
            session['role'] = user.role
            flash('Login successful!', 'success')
            return redirect(url_for('home'))
        flash('Invalid credentials', 'danger')
    return render_template('login.html', form=form)

# ---------------- LOGOUT ----------------
@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out.', 'success')
    return redirect(url_for('login'))

# ---------------- PATIENT DASHBOARD ----------------
@app.route('/available_slots')
def available_slots():
    doctor_id = request.args.get('doctor_id')
    date_str = request.args.get('date')
    if not doctor_id or not date_str:
        return jsonify({"slots": [], "unavailable": []})

    date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
    doctor_id = int(doctor_id)

    # All slots
    all_slots = [
        "09:00-09:30","09:30-10:00","10:00-10:30","10:30-11:00",
        "11:00-11:30","11:30-12:00","12:00-12:30","12:30-13:00",
        "14:00-14:30","14:30-15:00","15:00-15:30","15:30-16:00"
    ]

    # If doctor unavailable — all slots disabled
    if UnavailableDay.query.filter_by(doctor_id=doctor_id, date=date_obj).first():
        return jsonify({"slots": all_slots, "unavailable": all_slots})

    # Booked slots
    booked = [
        a.slot for a in Appointment.query.filter_by(doctor_id=doctor_id, date=date_obj).all()
    ]

    return jsonify({"slots": all_slots, "unavailable": booked})


from datetime import date, datetime

# ---------------- PATIENT DASHBOARD ----------------
from datetime import date

@app.route('/patient', methods=['GET', 'POST'])
def patient_dashboard():
    if 'user_id' not in session or session.get('role') != 'patient':
        flash("Login as patient", "danger")
        return redirect(url_for('login'))

    form = BookAppointmentForm()
    patient_id = session['user_id']

    # Fetch all doctors
    doctors = User.query.filter_by(role='doctor').all()
    form.doctor.choices = [(d.id, d.name) for d in doctors]

    # Disable past dates
    min_date = date.today().strftime("%Y-%m-%d")

    if form.validate_on_submit():
        doctor_id = form.doctor.data
        selected_date = form.date.data
        selected_slot = form.slot.data

        # Check doctor unavailable
        unavailable = UnavailableDay.query.filter_by(
            doctor_id=doctor_id, date=selected_date
        ).first()

        # Check slot booked
        booked = Appointment.query.filter_by(
            doctor_id=doctor_id, date=selected_date, slot=selected_slot
        ).first()

        if unavailable or booked:
            flash("Slot unavailable. Choose another.", "warning")
            return redirect(url_for('patient_dashboard'))

        # Book appointment
        appt = Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            date=selected_date,
            slot=selected_slot
        )
        db.session.add(appt)
        db.session.commit()
        flash("Appointment booked!", "success")
        return redirect(url_for('patient_dashboard'))

    # Fetch patient's appointments
    appointments = Appointment.query.filter_by(patient_id=patient_id).all()

    return render_template(
        "patient_dashboard.html",
        form=form,
        appointments=appointments,
        min_date=min_date  # pass min_date for the date input
    )


# ---------------- DOCTOR DASHBOARD ----------------
import smtplib
from email.mime.text import MIMEText

@app.route('/doctor', methods=['GET', 'POST'])
def doctor_dashboard():
    if 'user_id' not in session or session.get('role') != 'doctor':
        flash("Login as doctor", "danger")
        return redirect(url_for('login'))

    doctor_id = session['user_id']
    appointments = Appointment.query.filter_by(doctor_id=doctor_id).order_by(Appointment.date, Appointment.slot).all()
    unavailable_days = UnavailableDay.query.filter_by(doctor_id=doctor_id).all()

    if request.method == 'POST':
        action = request.form.get("action")
        appt_id = request.form.get("appointment_id")
        appt = Appointment.query.get(int(appt_id)) if appt_id else None

        if action == "cancel" and appt:
            db.session.delete(appt)
            db.session.commit()
            flash("Appointment canceled.", "success")
            return redirect(url_for('doctor_dashboard'))

        if action == "send_reminder" and appt:
            try:
                patient_email = appt.patient.email
                subject = f"Appointment Reminder with Dr. {appt.doctor.name}"
                body = f"Dear {appt.patient.name},\n\nThis is a reminder for your appointment on {appt.date} at {appt.slot}.\n\nThank you."

                msg = MIMEText(body)
                msg['Subject'] = subject
                msg['From'] = app.config['MAIL_USERNAME']
                msg['To'] = patient_email

                smtp_server = smtplib.SMTP(app.config['MAIL_SERVER'], app.config['MAIL_PORT'])
                smtp_server.starttls()
                smtp_server.login(app.config['MAIL_USERNAME'], app.config['MAIL_PASSWORD'])
                smtp_server.send_message(msg)
                smtp_server.quit()

                flash(f"Reminder sent to {appt.patient.name}.", "success")
            except Exception as e:
                flash(f"Failed to send reminder: {str(e)}", "danger")

            return redirect(url_for('doctor_dashboard'))

        if action == "disable_day":
            date_str = request.form.get("unavailable_date")
            date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
            if not UnavailableDay.query.filter_by(doctor_id=doctor_id, date=date_obj).first():
                db.session.add(UnavailableDay(doctor_id=doctor_id, date=date_obj))
                db.session.commit()
            flash("Day marked unavailable.", "success")
            return redirect(url_for('doctor_dashboard'))

    today = date.today()
    return render_template(
        "doctor_dashboard.html",
        appointments=appointments,
        unavailable_days=unavailable_days,
        min_date=today
    )



# ---------------- MAIN ----------------
if __name__ == '__main__':
    app.run(debug=False)

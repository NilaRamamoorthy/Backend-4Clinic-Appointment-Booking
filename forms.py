from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, SelectField, DateField
from wtforms.validators import DataRequired, Email, Length

class RegistrationForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    phone = StringField('Phone', validators=[DataRequired()])
    role = SelectField('Role', choices=[('patient','Patient'),('doctor','Doctor')], validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    submit = SubmitField('Register')

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class BookAppointmentForm(FlaskForm):
    doctor = SelectField('Select Doctor', coerce=int, validators=[DataRequired()])
    date = DateField('Select Date', validators=[DataRequired()])
    slot = SelectField('Select Slot', choices=[
        ('09:00-09:30','09:00-09:30'),('09:30-10:00','09:30-10:00'),
        ('10:00-10:30','10:00-10:30'),('10:30-11:00','10:30-11:00'),
        ('11:00-11:30','11:00-11:30'),('11:30-12:00','11:30-12:00'),
        ('12:00-12:30','12:00-12:30'),('12:30-13:00','12:30-13:00'),
        ('14:00-14:30','14:00-14:30'),('14:30-15:00','14:30-15:00'),
        ('15:00-15:30','15:00-15:30'),('15:30-16:00','15:30-16:00')
    ])
    submit = SubmitField('Book')

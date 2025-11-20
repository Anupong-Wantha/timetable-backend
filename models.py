from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Teacher(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100))
    subjects = db.Column(db.Text) # JSON string list of subjects
    max_hours_per_day = db.Column(db.Integer, default=6)
    
class Room(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    room_number = db.Column(db.String(50), nullable=False)
    building = db.Column(db.String(100))
    capacity = db.Column(db.Integer)
    room_type = db.Column(db.String(50)) # lecture, lab

class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    hours_per_week = db.Column(db.Integer, default=2)
    requires_lab = db.Column(db.Boolean, default=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teacher.id'))
    
    teacher = db.relationship('Teacher', backref=db.backref('courses', lazy=True))

class ScheduleResult(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    fitness_score = db.Column(db.Float)
    data = db.Column(db.Text) # JSON string of the generated schedule
    name = db.Column(db.String(100), default="New Schedule")
from flask import Flask, request, jsonify
from flask_restx import Api, Resource, fields
from flask_cors import CORS
from config import Config
from models import db, Teacher, Subject, Room, ScheduleResult
from core.ga_engine import GeneticScheduler
import json

app = Flask(__name__)
app.config.from_object(Config)
CORS(app) # เปิด CORS ให้ React เรียกได้

db.init_app(app)
api = Api(app, version='1.0', title='Timetable API', description='AI Schedule Generator')

# Create Tables automatically (For Dev)
with app.app_context():
    db.create_all()

# --- Namespaces ---
ns_teachers = api.namespace('teachers', description='Teacher operations')
ns_subjects = api.namespace('subjects', description='Subject operations')
ns_rooms = api.namespace('rooms', description='Room operations')
ns_schedule = api.namespace('schedule', description='Schedule generation')

# --- Models for Swagger ---
teacher_model = api.model('Teacher', {
    'name': fields.String(required=True),
    'email': fields.String(),
    'max_hours_per_day': fields.Integer(default=6)
})

# --- Endpoints: Teachers ---
@ns_teachers.route('/')
class TeacherList(Resource):
    def get(self):
        teachers = Teacher.query.all()
        return {'data': [{'id': t.id, 'name': t.name, 'subjects': t.subjects, 'max_hours_per_day': t.max_hours_per_day} for t in teachers]}

    @ns_teachers.expect(teacher_model)
    def post(self):
        data = request.json
        new_teacher = Teacher(
            name=data['name'],
            email=data.get('email'),
            subjects=data.get('subjects', "[]"), # Stored as JSON string
            max_hours_per_day=data.get('max_hours_per_day', 6)
        )
        db.session.add(new_teacher)
        db.session.commit()
        return {'success': True, 'id': new_teacher.id}

@ns_teachers.route('/<int:id>')
class TeacherItem(Resource):
    def delete(self, id):
        teacher = Teacher.query.get_or_404(id)
        db.session.delete(teacher)
        db.session.commit()
        return {'success': True}

# --- Endpoints: Subjects ---
@ns_subjects.route('/')
class SubjectList(Resource):
    def get(self):
        subjects = Subject.query.all()
        # Join teacher name manually for display
        result = []
        for s in subjects:
            teacher_name = s.teacher.name if s.teacher else "Unknown"
            result.append({
                'id': s.id, 'code': s.code, 'name': s.name, 
                'hours_per_week': s.hours_per_week,
                'requires_lab': s.requires_lab,
                'teacher_id': s.teacher_id,
                'teacher_name': teacher_name
            })
        return {'data': result}

    def post(self):
        data = request.json
        new_subject = Subject(
            code=data['code'],
            name=data['name'],
            hours_per_week=data['hours_per_week'],
            requires_lab=bool(data.get('requires_lab', 0)),
            teacher_id=data['teacher_id']
        )
        db.session.add(new_subject)
        db.session.commit()
        return {'success': True}
        
@ns_subjects.route('/<int:id>')
class SubjectItem(Resource):
    def delete(self, id):
        subject = Subject.query.get_or_404(id)
        db.session.delete(subject)
        db.session.commit()
        return {'success': True}

# --- Endpoints: Rooms ---
@ns_rooms.route('/')
class RoomList(Resource):
    def get(self):
        rooms = Room.query.all()
        return {'data': [{'id': r.id, 'room_number': r.room_number, 'building': r.building, 'capacity': r.capacity, 'room_type': r.room_type} for r in rooms]}

    def post(self):
        data = request.json
        new_room = Room(
            room_number=data['room_number'],
            building=data['building'],
            capacity=data['capacity'],
            room_type=data['room_type']
        )
        db.session.add(new_room)
        db.session.commit()
        return {'success': True}
        
@ns_rooms.route('/<int:id>')
class RoomItem(Resource):
    def delete(self, id):
        room = Room.query.get_or_404(id)
        db.session.delete(room)
        db.session.commit()
        return {'success': True}

# --- Endpoints: Schedule Generation (The Core) ---
@ns_schedule.route('/generate')
class ScheduleGenerate(Resource):
    def post(self):
        data = request.json
        # Note: React sends full arrays, but we should prefer fetching from DB to ensure consistency
        # However, if React sends parameters, we use them.
        
        # 1. Fetch fresh data from DB
        db_teachers = Teacher.query.all()
        db_subjects = Subject.query.all()
        db_rooms = Room.query.all()
        
        # Convert to dict format for GA
        teachers_list = [{'id': t.id, 'name': t.name} for t in db_teachers]
        rooms_list = [{'id': r.id, 'room_number': r.room_number, 'room_type': r.room_type} for r in db_rooms]
        subjects_list = []
        for s in db_subjects:
             teacher_name = s.teacher.name if s.teacher else "Unknown"
             subjects_list.append({
                 'id': s.id, 'code': s.code, 'name': s.name,
                 'hours_per_week': s.hours_per_week,
                 'teacher_id': s.teacher_id,
                 'teacher_name': teacher_name,
                 'requires_lab': s.requires_lab
             })
             
        # 2. Run Genetic Algorithm
        ga_params = data.get('parameters', {})
        engine = GeneticScheduler(teachers_list, subjects_list, rooms_list, ga_params)
        result = engine.run()
        
        # 3. Save Result to DB
        schedule_entry = ScheduleResult(
            fitness_score=result['fitness'],
            data=json.dumps(result['schedule']),
            name=f"Schedule {datetime.now().strftime('%H:%M')}"
        )
        db.session.add(schedule_entry)
        db.session.commit()
        
        return {'success': True, 'schedule_id': schedule_entry.id}

@ns_schedule.route('/')
class ScheduleHistory(Resource):
    def get(self):
        # Get all generated schedules
        results = ScheduleResult.query.order_by(ScheduleResult.created_at.desc()).all()
        return {'data': [{
            'id': r.id, 
            'created_at': r.created_at.isoformat(),
            'fitness_score': r.fitness_score,
            'name': r.name
        } for r in results]}

@ns_schedule.route('/<int:id>')
class ScheduleDetail(Resource):
    def get(self, id):
        result = ScheduleResult.query.get_or_404(id)
        return {'data': json.loads(result.data)}
        
    def delete(self, id):
        s = ScheduleResult.query.get_or_404(id)
        db.session.delete(s)
        db.session.commit()
        return {'success': True}

if __name__ == '__main__':
    app.run(debug=True, port=5000)
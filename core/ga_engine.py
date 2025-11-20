import random
import json
from deap import base, creator, tools, algorithms

# กำหนดค่าคงที่
DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri']
TIMESLOTS = ['08:30', '09:30', '10:30', '13:00', '14:00', '15:00']
SLOTS_PER_WEEK = len(DAYS) * len(TIMESLOTS)

# สร้าง Class สำหรับ GA (Minimize Penalty)
if not hasattr(creator, "FitnessMin"):
    creator.create("FitnessMin", base.Fitness, weights=(-1.0,))
if not hasattr(creator, "Individual"):
    creator.create("Individual", list, fitness=creator.FitnessMin)

class GeneticScheduler:
    def __init__(self, teachers, subjects, rooms, params):
        self.teachers = teachers
        self.subjects = subjects
        self.rooms = rooms
        self.params = params
        self.toolbox = base.Toolbox()
        self.setup_ga()

    def setup_ga(self):
        # Mapping Data
        self.subject_instances = []
        for subj in self.subjects:
            # สร้าง instance ตามจำนวนคาบ (เช่น เรียน 2 คาบ ก็มี 2 slots)
            for _ in range(subj['hours_per_week']):
                self.subject_instances.append(subj)

        # Gene Structure: [ (Timeslot_Index, Room_Index), ... ]
        self.toolbox.register("attr_time", random.randint, 0, SLOTS_PER_WEEK - 1)
        self.toolbox.register("attr_room", random.randint, 0, len(self.rooms) - 1)
        
        def create_individual():
            ind = []
            for _ in range(len(self.subject_instances)):
                ind.append((self.toolbox.attr_time(), self.toolbox.attr_room()))
            return creator.Individual(ind)

        self.toolbox.register("individual", create_individual)
        self.toolbox.register("population", tools.initRepeat, list, self.toolbox.individual)
        self.toolbox.register("evaluate", self.fitness_function)
        self.toolbox.register("mate", tools.cxTwoPoint)
        self.toolbox.register("mutate", tools.mutUniformInt, low=0, up=SLOTS_PER_WEEK-1, indpb=0.1)
        self.toolbox.register("select", tools.selTournament, tournsize=3)

    def fitness_function(self, individual):
        conflicts = 0
        
        # ตรวจสอบการชนกัน (Time & Room conflict)
        slot_room_map = {} # (time, room) -> count
        teacher_time_map = {} # (time, teacher_id) -> count
        
        for idx, (time_slot, room_idx) in enumerate(individual):
            subj = self.subject_instances[idx]
            room = self.rooms[room_idx]
            
            # 1. Room Conflict: ห้องเดียวกัน เวลาเดียวกัน มีมากกว่า 1 วิชา
            key_room = (time_slot, room['id'])
            if key_room in slot_room_map:
                conflicts += 1
            slot_room_map[key_room] = True
            
            # 2. Teacher Conflict: ครูคนเดิม สอน 2 วิชาในเวลาเดียวกัน
            key_teacher = (time_slot, subj['teacher_id'])
            if key_teacher in teacher_time_map:
                conflicts += 1
            teacher_time_map[key_teacher] = True
            
            # 3. Room Type/Capacity (Optional Check)
            if subj['requires_lab'] and room['room_type'] != 'lab':
                conflicts += 0.5 # Soft constraint
                
        return (conflicts,)

    def run(self):
        pop = self.toolbox.population(n=self.params.get('population_size', 50))
        hof = tools.HallOfFame(1)
        
        stats = tools.Statistics(lambda ind: ind.fitness.values)
        stats.register("min", min)
        
        algorithms.eaSimple(pop, self.toolbox, 
                            cxpb=0.5, 
                            mutpb=self.params.get('mutation_rate', 0.2), 
                            ngen=self.params.get('max_generations', 100), 
                            stats=stats, 
                            halloffame=hof, 
                            verbose=False)
        
        best_ind = hof[0]
        return self.decode_solution(best_ind, best_ind.fitness.values[0])

    def decode_solution(self, individual, fitness_score):
        schedule = []
        for idx, (time_val, room_idx) in enumerate(individual):
            day_idx = time_val // len(TIMESLOTS)
            time_idx = time_val % len(TIMESLOTS)
            
            subj = self.subject_instances[idx]
            
            # ป้องกัน Index Error กรณี Mutation หลุดขอบ (กันเหนียว)
            if room_idx >= len(self.rooms): room_idx = 0
            
            room = self.rooms[room_idx]
            
            schedule.append({
                "subject_code": subj['code'],
                "subject_name": subj['name'],
                "teacher_name": subj['teacher_name'], # ต้อง Join มาจาก DB ก่อนส่งเข้า
                "room_number": room['room_number'],
                "day": DAYS[day_idx],
                "time": TIMESLOTS[time_idx],
                "timeslot": f"{DAYS[day_idx]}-{TIMESLOTS[time_idx]}", # Key สำหรับ Frontend
                "room_id": room['id'],
                "teacher_id": subj['teacher_id']
            })
        return {"schedule": schedule, "fitness": fitness_score}
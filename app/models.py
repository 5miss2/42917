from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager

class Role(db.Model):
    __tablename__ = 'roles'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False)
    description = db.Column(db.String(256))
    users = db.relationship('User', backref='role', lazy='dynamic')
    
    def __repr__(self):
        return f'<Role {self.name}>'

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, index=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    email = db.Column(db.String(128))
    phone = db.Column(db.String(20))
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    member = db.relationship('Member', backref='user', uselist=False, lazy=True)
    registrations = db.relationship('Registration', backref='user', lazy='dynamic')
    checkins = db.relationship('Checkin', backref='user', lazy='dynamic')
    learnings = db.relationship('LearningRecord', backref='user', lazy='dynamic')
    reports = db.relationship('Report', backref='user', lazy='dynamic')
    scores = db.relationship('Score', backref='user', lazy='dynamic')
    
    @property
    def password(self):
        raise AttributeError('password is not a readable attribute')
    
    @password.setter
    def password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def has_role(self, role_name):
        return self.role is not None and self.role.name == role_name
    
    def __repr__(self):
        return f'<User {self.username}>'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class Member(db.Model):
    __tablename__ = 'members'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    name = db.Column(db.String(64), nullable=False)
    gender = db.Column(db.String(10))
    birth_date = db.Column(db.Date)
    id_card = db.Column(db.String(18), unique=True)
    party_branch = db.Column(db.String(128))
    join_date = db.Column(db.Date)
    member_type = db.Column(db.String(20))
    position = db.Column(db.String(128))
    address = db.Column(db.String(256))
    education = db.Column(db.String(64))
    occupation = db.Column(db.String(128))
    emergency_contact = db.Column(db.String(64))
    emergency_phone = db.Column(db.String(20))
    avatar = db.Column(db.String(256))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Member {self.name}>'

class Activity(db.Model):
    __tablename__ = 'activities'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(256), nullable=False)
    description = db.Column(db.Text)
    activity_type = db.Column(db.String(64))
    location = db.Column(db.String(256))
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    registration_deadline = db.Column(db.DateTime)
    max_participants = db.Column(db.Integer)
    organizer_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    is_active = db.Column(db.Boolean, default=True)
    status = db.Column(db.String(20), default='draft')
    
    checkin_code = db.Column(db.String(10))
    checkin_code_expires_at = db.Column(db.DateTime)
    checkin_early_minutes = db.Column(db.Integer, default=30)
    checkin_late_minutes = db.Column(db.Integer, default=0)
    
    location_latitude = db.Column(db.Float)
    location_longitude = db.Column(db.Float)
    checkin_radius = db.Column(db.Integer, default=200)
    
    require_checkin_code = db.Column(db.Boolean, default=False)
    require_location = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    registrations = db.relationship('Registration', backref='activity', lazy='dynamic')
    checkins = db.relationship('Checkin', backref='activity', lazy='dynamic')
    
    def get_current_registrations(self):
        return Registration.query.filter_by(activity_id=self.id, status='registered').count()
    
    def get_available_spots(self):
        if self.max_participants is None:
            return None
        return self.max_participants - self.get_current_registrations()
    
    def get_checked_in_count(self):
        return Checkin.query.filter_by(activity_id=self.id).count()
    
    def get_registration_open(self):
        if self.registration_deadline is None:
            return self.status == 'published'
        return self.status == 'published' and datetime.utcnow() < self.registration_deadline
    
    def is_checkin_time(self):
        now = datetime.utcnow()
        early_start = self.start_time - timedelta(minutes=self.checkin_early_minutes or 0)
        late_end = self.end_time + timedelta(minutes=self.checkin_late_minutes or 0)
        return early_start <= now <= late_end
    
    def is_checkin_code_valid(self, code):
        if not code or not self.checkin_code:
            return False
        if self.checkin_code_expires_at and datetime.utcnow() > self.checkin_code_expires_at:
            return False
        return code.strip() == self.checkin_code.strip()
    
    def generate_checkin_code(self, length=6, expires_minutes=60):
        import random
        import string
        code = ''.join(random.choices(string.digits, k=length))
        self.checkin_code = code
        self.checkin_code_expires_at = datetime.utcnow() + timedelta(minutes=expires_minutes)
        return code
    
    def is_location_valid(self, lat, lon):
        if not self.require_location:
            return True
        if not self.location_latitude or not self.location_longitude:
            return True
        if lat is None or lon is None:
            return False
        
        from math import radians, cos, sin, sqrt, atan2
        
        lat1, lon1 = radians(self.location_latitude), radians(self.location_longitude)
        lat2, lon2 = radians(lat), radians(lon)
        
        dlon = lon2 - lon1
        dlat = lat2 - lat1
        
        a = sin(dlat / 2)**2 + cos(lat1) * cos(lat2) * sin(dlon / 2)**2
        c = 2 * atan2(sqrt(a), sqrt(1 - a))
        distance = 6371 * c * 1000
        
        return distance <= (self.checkin_radius or 200)
    
    def __repr__(self):
        return f'<Activity {self.title}>'

class Registration(db.Model):
    __tablename__ = 'registrations'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    activity_id = db.Column(db.Integer, db.ForeignKey('activities.id'), nullable=False)
    status = db.Column(db.String(20), default='registered')
    registered_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'activity_id', name='_user_activity_uc'),)
    
    def __repr__(self):
        return f'<Registration {self.id}>'

class Checkin(db.Model):
    __tablename__ = 'checkins'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    activity_id = db.Column(db.Integer, db.ForeignKey('activities.id'), nullable=False)
    checkin_time = db.Column(db.DateTime, default=datetime.utcnow)
    checkout_time = db.Column(db.DateTime)
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    device_info = db.Column(db.String(256))
    status = db.Column(db.String(20), default='checked_in')
    
    checkin_method = db.Column(db.String(20), default='manual')
    checkin_code_used = db.Column(db.String(10))
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    remarks = db.Column(db.String(256))
    
    __table_args__ = (db.UniqueConstraint('user_id', 'activity_id', name='_user_activity_checkin_uc'),)
    
    def get_duration(self):
        if self.checkout_time is None:
            return None
        return (self.checkout_time - self.checkin_time).total_seconds() / 60
    
    def get_checkin_method_display(self):
        methods = {
            'manual': '手动签到',
            'code': '签到码',
            'location': '地理位置',
            'admin': '管理员代签',
            'auto': '自动签到'
        }
        return methods.get(self.checkin_method, self.checkin_method)
    
    def __repr__(self):
        return f'<Checkin {self.id}>'

class LearningRecord(db.Model):
    __tablename__ = 'learning_records'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(256), nullable=False)
    content = db.Column(db.Text)
    learning_type = db.Column(db.String(64))
    learning_date = db.Column(db.Date)
    duration_minutes = db.Column(db.Integer)
    attachment = db.Column(db.String(256))
    status = db.Column(db.String(20), default='pending')
    verified_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    verified_at = db.Column(db.DateTime)
    feedback = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<LearningRecord {self.title}>'

class Report(db.Model):
    __tablename__ = 'reports'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    report_type = db.Column(db.String(64), nullable=False)
    title = db.Column(db.String(256), nullable=False)
    content = db.Column(db.Text, nullable=False)
    attachment = db.Column(db.String(256))
    status = db.Column(db.String(20), default='submitted')
    reviewed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    reviewed_at = db.Column(db.DateTime)
    feedback = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Report {self.title}>'

class Score(db.Model):
    __tablename__ = 'scores'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    score_type = db.Column(db.String(64), nullable=False)
    points = db.Column(db.Integer, nullable=False)
    description = db.Column(db.String(256))
    reference_id = db.Column(db.Integer)
    reference_type = db.Column(db.String(64))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    @staticmethod
    def get_total_score(user_id):
        total = db.session.query(db.func.sum(Score.points)).filter_by(user_id=user_id).scalar()
        return total or 0
    
    def __repr__(self):
        return f'<Score {self.id}: {self.points} points>'

class Notification(db.Model):
    __tablename__ = 'notifications'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    title = db.Column(db.String(256), nullable=False)
    content = db.Column(db.Text)
    notification_type = db.Column(db.String(64))
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    read_at = db.Column(db.DateTime)
    
    def __repr__(self):
        return f'<Notification {self.title}>'

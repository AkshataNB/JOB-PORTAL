from flask import Flask, request, jsonify
from models import db, User, Job, Application
from flask_jwt_extended import (
    JWTManager, create_access_token,
    jwt_required, get_jwt_identity
)
from flask_cors import CORS
from datetime import timedelta   

app = Flask(__name__)

CORS(app)   

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///jobs.db'
app.config['JWT_SECRET_KEY'] = 'secret123'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=5)

db.init_app(app)
jwt = JWTManager(app)

with app.app_context():
    db.create_all()


@app.route('/')
def home():
    return "Job Portal API is running"


@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()

    if User.query.filter_by(username=data['username']).first():
        return jsonify({"msg": "User already exists"}), 400

    user = User(
        username=data['username'],
        password=data['password'],
        role=data['role']
    )

    db.session.add(user)
    db.session.commit()

    return jsonify({"msg": "User registered"}), 201


@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    user = User.query.filter_by(username=data['username']).first()

    if user and user.password == data['password']:
        token = create_access_token(identity=str(user.id))  
        return jsonify(access_token=token)

    return jsonify({"msg": "Invalid credentials"}), 401


@app.route('/jobs', methods=['POST'])
@jwt_required()
def post_job():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)

    if user.role != "recruiter":
        return jsonify({"msg": "Only recruiters can post jobs"}), 403

    data = request.get_json()

    job = Job(
        title=data['title'],
        description=data['description'],
        company=data['company'],
        posted_by=user_id
    )

    print(job)  

    db.session.add(job)
    db.session.commit()

    return jsonify({"msg": "Job posted"}), 201

@app.route('/jobs', methods=['GET'])
def get_jobs():
    jobs = Job.query.all()

    result = []
    for j in jobs:
        count = Application.query.filter_by(job_id=j.id).count()

        result.append({
            "id": j.id,
            "title": j.title,
            "company": j.company,
            "description": j.description,
            "applications": count  
        })

    return jsonify(result)


@app.route('/jobs/search', methods=['GET'])
def search_jobs():
    title = request.args.get('title')
    company = request.args.get('company')

    query = Job.query

    if title:
        query = query.filter(Job.title.ilike(f"%{title}%"))

    if company:
        query = query.filter(Job.company.ilike(f"%{company}%"))

    jobs = query.all()

    return jsonify([
        {
            "id": j.id,
            "title": j.title,
            "company": j.company,
            "description": j.description
        } for j in jobs
    ])


@app.route('/jobs/<int:id>', methods=['GET'])
def get_job(id):
    job = db.session.get(Job, id)

    if not job:
        return jsonify({"msg": "Job not found"}), 404

    return jsonify({
        "title": job.title,
        "company": job.company,
        "description": job.description
    })


@app.route('/apply/<int:job_id>', methods=['POST'])
@jwt_required()
def apply_job(job_id):
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)

    if user.role != "seeker":
        return jsonify({"msg": "Only job seekers can apply"}), 403

    job = db.session.get(Job, job_id)
    if not job:
        return jsonify({"msg": "Job not found"}), 404

    existing = Application.query.filter_by(user_id=user_id, job_id=job_id).first()
    if existing:
        return jsonify({"msg": "Already applied"}), 400

    application = Application(user_id=user_id, job_id=job_id)

    db.session.add(application)
    db.session.commit()

    return jsonify({"msg": "Applied successfully"})


@app.route('/applications/<int:job_id>', methods=['GET'])
@jwt_required()
def view_applications(job_id):
    user_id = int(get_jwt_identity())
    job = db.session.get(Job, job_id)

    if not job or job.posted_by != user_id:
        return jsonify({"msg": "Unauthorized"}), 403

    apps = Application.query.filter_by(job_id=job_id).all()

    return jsonify([
        {"application_id": a.id, "user_id": a.user_id}
        for a in apps
    ])


@app.route('/my-applications', methods=['GET'])
@jwt_required()
def my_applications():
    user_id = int(get_jwt_identity())

    apps = Application.query.filter_by(user_id=user_id).all()

    result = []
    for a in apps:
        job = db.session.get(Job, a.job_id)

        result.append({
            "application_id": a.id,
            "job_title": job.title,
            "company": job.company
        })

    return jsonify(result)


if __name__ == '__main__':
    app.run(debug=True)
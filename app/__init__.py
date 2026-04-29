from flask import Flask, render_template

# import database initializer function
from app.database.db import init_db, db

# import models so as they are registered in the app
from app.models.user import User
from app.models.agent import Agent
from app.models.payment import Payment, Subscription
from app.models.preregistration import PreRegistration
from app.models.sim_request import SIMRequest
from app.models.notification import Notification

# import blueprints(routes) so as to register them
from app.routes.admin_routes import admin_bp
from app.routes.agent_routes import agent_bp
from app.routes.user_routes import user_bp
from app.routes.auth_routes import auth_bp
from app.routes.payment_routes import payment_bp
from app.routes.export_routes import export_bp


def create_app():
    app = Flask(__name__)  # create the app
    app.config.from_object('app.config.Config')  # load the configurations from imported config.py
    init_db(app)  # initialize the db with the app

    # Create the database tables
    with app.app_context():
        db.create_all()

    # register the routes here
    app.register_blueprint(admin_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(agent_bp)
    app.register_blueprint(payment_bp)
    app.register_blueprint(export_bp)

    # FRONTEND PAGES (TEMPLATES)
    @app.route('/')
    def home():
        return render_template('home.html')

    @app.route('/login')
    def login_page():
        return render_template('login.html')

    @app.route('/register')
    def register_page():
        return render_template('register.html')

    @app.route('/user_dashboard')
    def user_dashboard():
        return render_template("user_dashboard.html")
    
    @app.route('/agent_dashboard')
    def agent_dashboard():
        return render_template('agent_dashboard.html')

    @app.route('/admin_dashboard')
    def admin_dashboard():
        return render_template('admin_dashboard.html')

    @app.route('/subscription_management')
    def subscription_management():
        return render_template('subscription_management.html')

    return app
from functools import wraps

from flask import request
from flask_login import current_user, login_user, logout_user
from flask_restx import Namespace, Resource, fields

from models import User, db

auth_ns = Namespace("auth", description="Authentication operations")

register_model = auth_ns.model(
    "Register",
    {
        "username": fields.String(
            required=True, min_length=3, max_length=80, description="Username"
        ),
        "email": fields.String(required=True, description="Email address"),
        "password": fields.String(
            required=True, min_length=8, description="Password (min 8 characters)"
        ),
    },
)

login_model = auth_ns.model(
    "Login",
    {
        "username": fields.String(required=True, description="Username"),
        "password": fields.String(required=True, description="Password"),
        "remember": fields.Boolean(default=False, description="Remember me"),
    },
)

user_model = auth_ns.model(
    "User",
    {
        "id": fields.Integer(readonly=True, description="User ID"),
        "username": fields.String(description="Username"),
        "email": fields.String(description="Email address"),
        "is_admin": fields.Boolean(description="Admin status"),
        "created_at": fields.DateTime(
            readonly=True, description="Account creation date"
        ),
    },
)


# wrappers


def login_required(f):
    """Require authentication"""

    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            auth_ns.abort(401, "Authentication required")
        return f(*args, **kwargs)

    return decorated


def admin_required(f):
    """Require admin privileges"""

    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            auth_ns.abort(401, "Authentication required")
        if not current_user.is_admin:
            auth_ns.abort(403, "Admin access required")
        return f(*args, **kwargs)

    return decorated


# Endpoints
@auth_ns.route("/register")
class Register(Resource):
    @auth_ns.expect(register_model, validate=True)
    @auth_ns.response(201, "User created successfully")
    @auth_ns.response(400, "Validation error")
    @auth_ns.response(409, "Username or email already exists")
    def post(self):
        """Register a new user"""
        data = request.get_json()

        if len(data["username"]) < 3:
            auth_ns.abort(400, "Username must be at least 3 characters")

        if User.query.filter_by(username=data["username"]).first():
            auth_ns.abort(409, "Username already exists")

        if User.query.filter_by(email=data["email"]).first():
            auth_ns.abort(409, "Email already exists")

        if len(data["password"]) < 8:
            auth_ns.abort(400, "Password must be at least 8 characters")

        user = User(username=data["username"], email=data["email"])
        user.set_password(data["password"])

        db.session.add(user)
        db.session.commit()

        return {"message": "User created successfully", "user": user.to_dict()}, 201


@auth_ns.route("/login")
class Login(Resource):
    @auth_ns.expect(login_model, validate=True)
    @auth_ns.response(200, "Login successful")
    @auth_ns.response(401, "Invalid credentials")
    def post(self):
        """Login and create session"""
        data = request.get_json()

        user = User.query.filter_by(username=data["username"]).first()

        if not user or not user.check_password(data["password"]):
            auth_ns.abort(401, "Invalid username or password")

        login_user(user, remember=data.get("remember", False))

        return {"message": "Login successful", "user": user.to_dict()}


@auth_ns.route("/logout")
class Logout(Resource):
    @login_required
    @auth_ns.response(200, "Logout successful")
    @auth_ns.response(401, "Not authenticated")
    def post(self):
        """Logout current user"""
        logout_user()
        return {"message": "Logout successful"}


@auth_ns.route("/me")
class Me(Resource):
    @login_required
    @auth_ns.marshal_with(user_model)
    @auth_ns.response(200, "Current user info")
    @auth_ns.response(401, "Not authenticated")
    def get(self):
        """Get current authenticated user"""
        return current_user

"""Store Credit API - Main Application"""

import os
from datetime import timedelta

import dotenv
from flask import Flask, request
from flask_login import LoginManager, current_user
from flask_restx import Api, Resource, fields

from auth import admin_required, auth_ns, login_required
from models import Activity, Cashback, Customer, User, db

app = Flask(__name__)

dotenv.load_dotenv()

# config
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///store.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")
# session
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

db.init_app(app)

# flask login
login_manager = LoginManager()
login_manager.init_app(app)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@login_manager.unauthorized_handler
def unauthorized():
    return {"error": "Authentication required"}, 401


api = Api(
    app,
    version="1.0",
    title="Store Credit API",
    description="API for managing customer store credits and cashback",
    doc="/docs",
)

# auth namespace
api.add_namespace(auth_ns, path="/api/auth")

ns_customers = api.namespace(
    "customers", description="Customer operations", path="/api/customers"
)
ns_cashback = api.namespace(
    "cashback", description="Cashback operations", path="/api/cashback"
)
ns_activities = api.namespace(
    "activities", description="Activity operations", path="/api/activities"
)


# swagger

customer_model = api.model(
    "Customer",
    {
        "id": fields.Integer(readonly=True, description="Customer ID"),
        "name": fields.String(
            required=True, description="Customer name", example="Sam Realman"
        ),
        "email": fields.String(
            required=True,
            description="Customer email",
            example="samrealman@closedai.com",
        ),
        "phone": fields.String(description="Phone number", example="676-7676"),
        "address": fields.String(description="Address", example="89 Bob. St"),
        "created_at": fields.DateTime(readonly=True, description="Creation timestamp"),
        "updated_at": fields.DateTime(
            readonly=True, description="Last update timestamp"
        ),
    },
)

customer_input = api.model(
    "CustomerInput",
    {
        "name": fields.String(
            required=True, min_length=1, max_length=100, description="Customer name"
        ),
        "email": fields.String(required=True, description="Customer email"),
        "phone": fields.String(max_length=20, description="Phone number"),
        "address": fields.String(description="Address"),
    },
)

cashback_model = api.model(
    "Cashback",
    {
        "id": fields.Integer(readonly=True, description="Cashback ID"),
        "customer_id": fields.Integer(required=True, description="Customer ID"),
        "amount": fields.Float(
            required=True, description="Cashback amount", example=50.00
        ),
        "description": fields.String(description="Cashback description"),
        "created_at": fields.DateTime(readonly=True, description="Creation timestamp"),
    },
)

cashback_input = api.model(
    "CashbackInput",
    {
        "customer_id": fields.Integer(required=True, description="Customer ID"),
        "amount": fields.Float(
            required=True, description="Cashback amount (must be positive)"
        ),
        "description": fields.String(description="Optional description"),
    },
)

activity_model = api.model(
    "Activity",
    {
        "id": fields.Integer(readonly=True, description="Activity ID"),
        "customer_id": fields.Integer(required=True, description="Customer ID"),
        "action": fields.String(required=True, description="Action performed"),
        "details": fields.String(description="Action details"),
        "timestamp": fields.DateTime(readonly=True, description="Activity timestamp"),
    },
)

activity_input = api.model(
    "ActivityInput",
    {
        "customer_id": fields.Integer(required=True, description="Customer ID"),
        "action": fields.String(required=True, description="Action type"),
        "details": fields.String(description="Optional details"),
    },
)

id_list_model = api.model(
    "IdList",
    {
        "ids": fields.List(
            fields.Integer, required=True, description="List of IDs", example=[1, 2, 3]
        )
    },
)


# endpoints

# customer


@ns_customers.route("/")
class CustomerList(Resource):
    @login_required
    @ns_customers.doc("list_customers")
    @ns_customers.marshal_list_with(customer_model)
    @ns_customers.response(200, "Success")
    @ns_customers.response(401, "Not authenticated")
    def get(self):
        """Read all customers"""
        customers = Customer.query.all()
        return customers

    @login_required
    @ns_customers.doc("create_customer")
    @ns_customers.expect(customer_input, validate=True)
    @ns_customers.marshal_with(customer_model, code=201)
    @ns_customers.response(201, "Customer created")
    @ns_customers.response(400, "Validation error")
    @ns_customers.response(401, "Not authenticated")
    @ns_customers.response(409, "Email already exists")
    def post(self):
        """Create a new customer"""
        data = request.get_json()

        # duplicate check
        if Customer.query.filter_by(email=data["email"]).first():
            api.abort(409, "Email already exists")

        customer = Customer(**data)
        db.session.add(customer)
        db.session.commit()

        # log
        activity = Activity(
            customer_id=customer.id,
            action="customer_created",
            details=f"Customer {customer.name} was created",
        )
        db.session.add(activity)
        db.session.commit()

        return customer, 201


@ns_customers.route("/<int:id>")
@ns_customers.param("id", "The customer identifier")
@ns_customers.response(404, "Customer not found")
class CustomerItem(Resource):
    @login_required
    @ns_customers.doc("get_customer")
    @ns_customers.marshal_with(customer_model)
    @ns_customers.response(200, "Success")
    @ns_customers.response(401, "Not authenticated")
    def get(self, id):
        """Get a customer by ID"""
        return Customer.query.get_or_404(id)

    @login_required
    @ns_customers.doc("update_customer")
    @ns_customers.expect(customer_input, validate=True)
    @ns_customers.marshal_with(customer_model)
    @ns_customers.response(200, "Customer updated")
    @ns_customers.response(400, "Validation error")
    @ns_customers.response(401, "Not authenticated")
    def put(self, id):
        """Update a customer"""
        customer = Customer.query.get_or_404(id)
        data = request.get_json()

        # Update fields
        for key, value in data.items():
            setattr(customer, key, value)

        db.session.commit()

        # Log activity
        activity = Activity(
            customer_id=customer.id,
            action="customer_updated",
            details=f"Customer {customer.name} was updated",
        )
        db.session.add(activity)
        db.session.commit()

        return customer

    @login_required
    @ns_customers.doc("delete_customer")
    @ns_customers.response(204, "Customer deleted")
    @ns_customers.response(401, "Not authenticated")
    def delete(self, id):
        """Delete a customer"""
        customer = Customer.query.get_or_404(id)

        db.session.delete(customer)
        db.session.commit()

        return "", 204


@ns_customers.route("/fetch")
class CustomerFetch(Resource):
    @login_required
    @ns_customers.doc("fetch_customers")
    @ns_customers.expect(id_list_model, validate=True)
    @ns_customers.marshal_list_with(customer_model)
    @ns_customers.response(200, "Success")
    @ns_customers.response(401, "Not authenticated")
    def post(self):
        """Fetch multiple customers by their IDs"""
        data = request.get_json()
        customer_ids = data.get("ids", [])

        customers = Customer.query.filter(Customer.id.in_(customer_ids)).all()
        return customers


# cashback


@ns_cashback.route("/")
class CashbackList(Resource):
    @login_required
    @ns_cashback.doc("list_cashback")
    @ns_cashback.marshal_list_with(cashback_model)
    @ns_cashback.response(200, "Success")
    @ns_cashback.response(401, "Not authenticated")
    def get(self):
        """Read all cashback records"""
        cashbacks = Cashback.query.all()
        return cashbacks

    @login_required
    @ns_cashback.doc("create_cashback")
    @ns_cashback.expect(cashback_input, validate=True)
    @ns_cashback.marshal_with(cashback_model, code=201)
    @ns_cashback.response(201, "Cashback created")
    @ns_cashback.response(400, "Validation error")
    @ns_cashback.response(401, "Not authenticated")
    @ns_cashback.response(404, "Customer not found")
    def post(self):
        """Create a new cashback record"""
        data = request.get_json()

        customer = Customer.query.get(data["customer_id"])
        if not customer:
            api.abort(404, "Customer not found")

        # non-neg amts
        if data["amount"] <= 0:
            api.abort(400, "Amount must be positive")

        cashback = Cashback(**data)
        db.session.add(cashback)
        db.session.commit()

        # log
        activity = Activity(
            customer_id=cashback.customer_id,
            action="cashback_added",
            details=f"Cashback of ${cashback.amount} added",
        )
        db.session.add(activity)
        db.session.commit()

        return cashback, 201


@ns_cashback.route("/<int:id>")
@ns_cashback.param("id", "The cashback identifier")
@ns_cashback.response(404, "Cashback not found")
class CashbackItem(Resource):
    @login_required
    @ns_cashback.doc("get_cashback")
    @ns_cashback.marshal_with(cashback_model)
    @ns_cashback.response(200, "Success")
    @ns_cashback.response(401, "Not authenticated")
    def get(self, id):
        """Read a cashback record by ID"""
        return Cashback.query.get_or_404(id)

    @login_required
    @ns_cashback.doc("update_cashback")
    @ns_cashback.expect(cashback_input, validate=True)
    @ns_cashback.marshal_with(cashback_model)
    @ns_cashback.response(200, "Cashback updated")
    @ns_cashback.response(400, "Validation error")
    @ns_cashback.response(401, "Not authenticated")
    def put(self, id):
        """Update a cashback record"""
        cashback = Cashback.query.get_or_404(id)
        data = request.get_json()

        if "amount" in data and data["amount"] <= 0:
            api.abort(400, "Amount must be positive")

        for key, value in data.items():
            setattr(cashback, key, value)

        db.session.commit()

        # Log activity
        activity = Activity(
            customer_id=cashback.customer_id,
            action="cashback_updated",
            details=f"Cashback record updated",
        )
        db.session.add(activity)
        db.session.commit()

        return cashback

    @login_required
    @ns_cashback.doc("delete_cashback")
    @ns_cashback.response(204, "Cashback deleted")
    @ns_cashback.response(401, "Not authenticated")
    def delete(self, id):
        """Delete a cashback record"""
        cashback = Cashback.query.get_or_404(id)
        customer_id = cashback.customer_id

        db.session.delete(cashback)
        db.session.commit()

        # Log activity
        activity = Activity(
            customer_id=customer_id,
            action="cashback_deleted",
            details=f"Cashback record deleted",
        )
        db.session.add(activity)
        db.session.commit()

        return "", 204


# activity logs


@ns_activities.route("/")
class ActivityList(Resource):
    @login_required
    @ns_activities.doc("list_activities")
    @ns_activities.marshal_list_with(activity_model)
    @ns_activities.response(200, "Success")
    @ns_activities.response(401, "Not authenticated")
    def get(self):
        """Read all activities"""
        activities = Activity.query.order_by(Activity.timestamp.desc()).all()
        return activities

    @login_required
    @ns_activities.doc("create_activity")
    @ns_activities.expect(activity_input, validate=True)
    @ns_activities.marshal_with(activity_model, code=201)
    @ns_activities.response(201, "Activity created")
    @ns_activities.response(400, "Validation error")
    @ns_activities.response(401, "Not authenticated")
    @ns_activities.response(404, "Customer not found")
    def post(self):
        """Create a new activity"""
        data = request.get_json()

        customer = Customer.query.get(data["customer_id"])
        if not customer:
            api.abort(404, "Customer not found")

        activity = Activity(**data)
        db.session.add(activity)
        db.session.commit()

        return activity, 201


@ns_activities.route("/read")
class ActivityRead(Resource):
    @login_required
    @ns_activities.doc("read_activities")
    @ns_activities.expect(id_list_model, validate=True)
    @ns_activities.marshal_list_with(activity_model)
    @ns_activities.response(200, "Success")
    @ns_activities.response(401, "Not authenticated")
    def post(self):
        """Read activities by activity IDs or customer IDs"""
        data = request.get_json()
        ids = data.get("ids", [])

        if not ids:
            return []

        # try activity
        activities = Activity.query.filter(Activity.id.in_(ids)).all()

        # try customer
        if not activities:
            activities = (
                Activity.query.filter(Activity.customer_id.in_(ids))
                .order_by(Activity.timestamp.desc())
                .all()
            )

        return activities


if __name__ == "__main__":
    with app.app_context():
        db.create_all()

    print("Swagger UI: http://localhost:5000/docs")

    app.run(debug=True, port=5000)

from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from flask_jwt_extended import JWTManager, create_access_token, jwt_required
import bcrypt
import os
from datetime import datetime

app = Flask(__name__)
CORS(app)

@app.route("/")
def home():
    return jsonify({"message": "Welcome to Smart Kirana Store API. The backend is running successfully!"}), 200

# ---------------- CONFIG ----------------
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///kirana.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config["JWT_SECRET_KEY"] = os.environ.get("JWT_SECRET_KEY", "super-secret-key-change-this-in-production")

db = SQLAlchemy(app)
jwt = JWTManager(app)

# ---------------- MODELS ----------------

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    phone_number = db.Column(db.String(15), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="customer")
    orders = db.relationship('Order', backref='user', lazy=True)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    cost_price = db.Column(db.Float, nullable=False)
    stock_quantity = db.Column(db.Integer, nullable=False)
    unit = db.Column(db.String(20), nullable=False)
    low_stock_threshold = db.Column(db.Integer, default=5)
    order_items = db.relationship('OrderItem', backref='product', lazy=True)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(20), default="pending")
    date_ordered = db.Column(db.DateTime, default=datetime.utcnow)
    items = db.relationship('OrderItem', backref='order', lazy=True)

class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)


# ---------------- AUTH ROUTES ----------------

@app.route("/register", methods=["POST"])
def register():
    data = request.json
    if not data or not data.get("phone_number") or not data.get("password"):
        return jsonify({"error": "Phone number and password required"}), 400

    if User.query.filter_by(phone_number=data["phone_number"]).first():
        return jsonify({"error": "User already exists"}), 400

    hashed = bcrypt.hashpw(data['password'].encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    new_user = User(phone_number=data['phone_number'], password=hashed, role=data.get('role', 'customer'))
    db.session.add(new_user)
    db.session.commit()
    return jsonify({"message": "User created successfully"}), 201

@app.route("/login", methods=["POST"])
def login():
    data = request.json
    if not data or not data.get("phone_number") or not data.get("password"):
        return jsonify({"error": "Phone number and password required"}), 400

    user = User.query.filter_by(phone_number=data['phone_number']).first()
    if not user or not bcrypt.checkpw(data['password'].encode('utf-8'), user.password.encode('utf-8')):
        return jsonify({"error": "Invalid credentials"}), 401

    token = create_access_token(identity=str(user.id))
    return jsonify({"access_token": token, "role": user.role}), 200


# ---------------- PRODUCT ROUTES ----------------

@app.route("/add_product", methods=["POST"])
@jwt_required()
def add_product():
    data = request.json

    required_fields = ["name", "category", "price", "cost_price", "stock_quantity", "unit"]

    for field in required_fields:
        if field not in data:
            return jsonify({"error": f"{field} is required"}), 400

    if data["price"] < 0 or data["cost_price"] < 0:
        return jsonify({"error": "Price cannot be negative"}), 400

    if data["stock_quantity"] < 0:
        return jsonify({"error": "Stock cannot be negative"}), 400

    new_product = Product(
        name=data['name'],
        category=data['category'],
        price=data['price'],
        cost_price=data['cost_price'],
        stock_quantity=data['stock_quantity'],
        unit=data['unit'],
        low_stock_threshold=data.get("low_stock_threshold", 5)
    )

    db.session.add(new_product)
    db.session.commit()

    return jsonify({"message": "Product added successfully"}), 201


@app.route("/products", methods=["GET"])
@jwt_required()
def get_products():
    products = Product.query.all()

    return jsonify({
        "products": [{
            "id": p.id,
            "name": p.name,
            "category": p.category,
            "price": p.price,
            "cost_price": p.cost_price,
            "stock_quantity": p.stock_quantity,
            "unit": p.unit,
            "low_stock_threshold": p.low_stock_threshold
        } for p in products]
    }), 200


@app.route("/update_stock/<int:id>", methods=["PUT"])
@jwt_required()
def update_stock(id):
    product = Product.query.get(id)

    if not product:
        return jsonify({"error": "Product not found"}), 404

    data = request.json

    if "price" in data and data["price"] < 0:
        return jsonify({"error": "Price cannot be negative"}), 400

    if "stock_quantity" in data and data["stock_quantity"] < 0:
        return jsonify({"error": "Stock cannot be negative"}), 400

    product.name = data.get("name", product.name)
    product.category = data.get("category", product.category)
    product.price = data.get("price", product.price)
    product.cost_price = data.get("cost_price", product.cost_price)
    product.stock_quantity = data.get("stock_quantity", product.stock_quantity)
    product.unit = data.get("unit", product.unit)
    product.low_stock_threshold = data.get("low_stock_threshold", product.low_stock_threshold)

    db.session.commit()

    return jsonify({"message": "Product updated successfully"}), 200


@app.route("/delete_product/<int:id>", methods=["DELETE"])
@jwt_required()
def delete_product(id):
    product = Product.query.get(id)

    if not product:
        return jsonify({"error": "Product not found"}), 404

    db.session.delete(product)
    db.session.commit()

    return jsonify({"message": "Product deleted successfully"}), 200


@app.route("/low_stock", methods=["GET"])
@jwt_required()
def low_stock():
    products = Product.query.filter(
        Product.stock_quantity <= Product.low_stock_threshold
    ).all()

    return jsonify({
        "low_stock_products": [{
            "id": p.id,
            "name": p.name,
            "stock_quantity": p.stock_quantity,
            "threshold": p.low_stock_threshold
        } for p in products]
    }), 200


# ---------------- ORDER ROUTES ----------------

@app.route("/create_order", methods=["POST"])
@jwt_required()
def create_order():
    from flask_jwt_extended import get_jwt_identity
    user_id = get_jwt_identity()
    data = request.json

    if not data or not data.get("items") or len(data["items"]) == 0:
        return jsonify({"error": "Order items required"}), 400

    new_order = Order(user_id=user_id, status="pending")
    db.session.add(new_order)
    
    for item in data["items"]:
        product = Product.query.get(item['product_id'])
        if not product or product.stock_quantity < item['quantity']:
            db.session.rollback()
            return jsonify({"error": f"Product {item['product_id']} is out of stock or not found"}), 400
            
        product.stock_quantity -= item['quantity']
        order_item = OrderItem(order=new_order, product_id=product.id, quantity=item['quantity'])
        db.session.add(order_item)

    db.session.commit()
    return jsonify({"message": "Order placed successfully"}), 201


# ---------------- ANALYTICS ----------------

@app.route("/analytics/profit", methods=["GET"])
@jwt_required()
def get_profit():
    order_items = OrderItem.query.all()

    revenue = sum(oi.product.price * oi.quantity for oi in order_items)
    profit = sum((oi.product.price - oi.product.cost_price) * oi.quantity for oi in order_items)

    return jsonify({
        "total_revenue": revenue,
        "net_profit": profit,
        "status": "Profit" if profit >= 0 else "Loss"
    }), 200


@app.route("/predict_demand/<int:product_id>", methods=["GET"])
@jwt_required()
def predict_demand(product_id):
    import pandas as pd
    from sklearn.linear_model import LinearRegression
    
    order_items = OrderItem.query.filter_by(product_id=product_id).all()

    if len(order_items) < 3:
        return jsonify({"prediction": "Insufficient data (Need at least 3 orders)"}), 200

    data = [[i, oi.quantity] for i, oi in enumerate(order_items)]
    df = pd.DataFrame(data, columns=['order_index', 'qty'])

    model = LinearRegression()
    model.fit(df[['order_index']], df['qty'])

    prediction = model.predict([[len(order_items)]])
    predicted_qty = round(float(prediction[0]), 2)

    return jsonify({
        "predicted_next_order_quantity": predicted_qty,
        "advice": "High Demand! Restock." if predicted_qty > 10 else "Steady sales."
    }), 200


# ---------------- RUN APP ----------------

if __name__ == "__main__":
    with app.app_context():
        db.create_all()

    app.run(debug=True)
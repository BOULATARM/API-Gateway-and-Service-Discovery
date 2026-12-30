import os
import threading
import uuid
from datetime import datetime, timezone

import psycopg2
import psycopg2.extras
import requests
from flask import Flask, g, jsonify, request
from flask_cors import CORS

# Lab 9 : verification des jetons JWT (fichier auth_jwt.py, a cote de app.py)
from auth_jwt import admin_required, jwt_required, owns
from psycopg2.pool import ThreadedConnectionPool

app = Flask(__name__)
CORS(app)

# Lab 8 : la base SQLite est remplacee par PostgreSQL.
# URL de connexion : variable DATABASE_URL (utile dans Docker / Kubernetes).
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://orders:orders_lab8_pwd@127.0.0.1:5432/ordersdb",
)
HERE = os.path.dirname(os.path.abspath(__file__))

# STANDALONE=1 : le service marche seul (prix = 0, pas d'appel aux autres services)
# STANDALONE=0 : appelle Catalog, Inventory et Shipping
STANDALONE = os.getenv("STANDALONE", "1") == "1"
# USE_GRPC=1 : verification du stock par gRPC (Lab 4). USE_GRPC=0 : sans gRPC
USE_GRPC = os.getenv("USE_GRPC", "1") == "1"

CATALOG_URL = os.getenv("CATALOG_URL", "http://localhost:8082")
INVENTORY_URL = os.getenv("INVENTORY_URL", "http://localhost:8083")
SHIPPING_URL = os.getenv("SHIPPING_URL", "http://localhost:8086")

TRANSITIONS = {
    "PENDING_PAYMENT": ["PAID", "CANCELLED"],
    "PAID": ["SHIPPED", "CANCELLED"],
    "SHIPPED": ["DELIVERED"],
    "DELIVERED": [],
    "CANCELLED": [],
}

# ---- Acces a PostgreSQL : un pool de connexions reutilisables ----
_pool = None
POOL_SIZE = 10
# Les requetes en trop attendent une connexion libre (au lieu d'echouer "pool exhausted")
_slots = threading.BoundedSemaphore(POOL_SIZE)


def get_pool():
    global _pool
    if _pool is None:
        _pool = ThreadedConnectionPool(1, POOL_SIZE, DATABASE_URL)
    return _pool


class Db:
    """Connexion prise dans le pool. `with db:` = une transaction (commit ou rollback)."""

    def __init__(self):
        if not _slots.acquire(timeout=10):
            raise psycopg2.OperationalError("connection pool timeout")
        try:
            self._connect()
        except BaseException:
            _slots.release()
            raise

    def _connect(self):
        pool = get_pool()
        # Apres un redemarrage de PostgreSQL, le pool peut contenir des connexions mortes :
        # on les teste (SELECT 1) et on les jette jusqu'a en trouver une valide.
        for attempt in range(pool.maxconn + 1):
            self.conn = pool.getconn()
            try:
                with self.conn.cursor() as c:
                    c.execute("SELECT 1")
                self.conn.rollback()
                break
            except psycopg2.Error:
                pool.putconn(self.conn, close=True)
                if attempt == pool.maxconn:
                    raise
        self.cur = self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    def execute(self, sql, params=()):
        self.cur.execute(sql, params)
        return self.cur

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.conn.commit()
        else:
            self.conn.rollback()
        return False

    def close(self):
        broken = False
        try:
            self.conn.rollback()  # termine toute transaction restee ouverte (lectures)
        except psycopg2.Error:
            broken = True
        finally:
            try:
                self.cur.close()
            except psycopg2.Error:
                pass
            get_pool().putconn(self.conn, close=broken or bool(self.conn.closed))
            _slots.release()


def get_db():
    return Db()


def init_db_if_missing():
    """Cree les tables a partir de schema_pg.sql si elles n'existent pas (CREATE IF NOT EXISTS)."""
    db = get_db()
    try:
        with db:
            with open(os.path.join(HERE, "schema_pg.sql"), encoding="utf-8") as f:
                db.execute(f.read())
    finally:
        db.close()


def error(message, status):
    return jsonify({"message": message, "error": message}), status


@app.errorhandler(psycopg2.OperationalError)
def database_unavailable(_e):
    # Choix CP (Lab 8, Q4) : sans base joignable, on refuse plutot que de repondre faux
    return error("Database unavailable.", 503)


def num(x):
    """NUMERIC (Decimal) -> nombre JSON, comme avec SQLite (le contrat d'API dit : number)."""
    return float(x)


def load_order(db, order_id, for_update=False):
    sql = "SELECT * FROM orders WHERE id = %s" + (" FOR UPDATE" if for_update else "")
    row = db.execute(sql, (order_id,)).fetchone()
    if row is None:
        return None
    items = db.execute(
        "SELECT product_id, name, price, quantity FROM order_items WHERE order_id = %s ORDER BY id",
        (order_id,),
    ).fetchall()
    return {
        "id": row["id"],
        "userId": row["user_id"],
        "customer": {
            "name": row["customer_name"],
            "address": row["customer_address"],
            "city": row["customer_city"],
        },
        "items": [
            {
                "productId": i["product_id"],
                "name": i["name"],
                "price": num(i["price"]),
                "quantity": i["quantity"],
            }
            for i in items
        ],
        "total": num(row["total"]),
        "status": row["status"],
        "createdAt": row["created_at"],
    }


# ---- Appels vers les autres services ----
def _error_message(r, default):
    try:
        return r.json().get("message", default)
    except ValueError:
        return default


def fetch_product(product_id):
    """Catalog : GET /products/{id}  (REST, sans /api)"""
    if STANDALONE:
        return {"name": f"Product {product_id}", "price": 0}
    r = requests.get(f"{CATALOG_URL}/products/{product_id}", timeout=5)
    if r.status_code == 404:
        raise ValueError(f"Product {product_id} not found.")
    r.raise_for_status()
    d = r.json()
    return {"name": d["name"], "price": d["price"]}


def check_stock(items):
    """Inventory : verification de disponibilite par gRPC (Lab 4)."""
    if STANDALONE or not USE_GRPC:
        return
    import inventory_grpc  # import ici : le mode autonome marche sans gRPC
    if not inventory_grpc.check_availability(items):
        raise ValueError("Insufficient stock.")


def reserve_stock(items):
    """Inventory : POST /api/inventory/reserve (REST)"""
    if STANDALONE:
        return
    r = requests.post(f"{INVENTORY_URL}/api/inventory/reserve", json={"items": items}, timeout=5)
    if 400 <= r.status_code < 500:
        raise ValueError(_error_message(r, "Insufficient stock."))
    r.raise_for_status()


def release_stock(items):
    """Inventory : POST /api/inventory/release (REST, compensation)"""
    if STANDALONE:
        return
    r = requests.post(f"{INVENTORY_URL}/api/inventory/release", json={"items": items}, timeout=5)
    r.raise_for_status()


def get_shipment_status(order_id):
    """Shipping : GET /api/shipments/order/{orderId} (REST)"""
    if STANDALONE:
        return None
    r = requests.get(f"{SHIPPING_URL}/api/shipments/order/{order_id}", timeout=5)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json().get("status")


# ---- Routes ----
@app.get("/health")
def health():
    return jsonify({
        "status": "UP",
        "service": "order",
        "standalone": STANDALONE,
        "grpc": USE_GRPC,
    })


@app.get("/api/orders")
@jwt_required
def list_orders():
    user_id = request.args.get("userId")
    if not user_id:
        return error("userId is required.", 400)
    # un client ne voit que SES commandes ; l'administrateur voit tout
    if user_id != g.user_id and not g.is_admin:
        return error("Forbidden: you can only list your own orders.", 403)
    db = get_db()
    try:
        ids = db.execute(
            "SELECT id FROM orders WHERE user_id = %s ORDER BY created_at DESC", (user_id,)
        ).fetchall()
        result = [load_order(db, r["id"]) for r in ids]
    finally:
        db.close()
    return jsonify(result)


@app.get("/api/orders/<order_id>")
@jwt_required
def get_order(order_id):
    db = get_db()
    try:
        order = load_order(db, order_id)
    finally:
        db.close()
    if order is None:
        return error("Order not found.", 404)
    if not owns(order["userId"]):
        return error("Forbidden: this order belongs to another user.", 403)
    return jsonify(order)


@app.post("/api/orders")
@jwt_required
def create_order():
    data = request.get_json(silent=True) or {}
    # l'identite vient du JETON, pas du corps de la requete
    body_user = data.get("userId")
    if body_user and body_user != g.user_id and not g.is_admin:
        return error("Forbidden: you can only create orders for yourself.", 403)
    user_id = body_user if (g.is_admin and body_user) else g.user_id
    customer = data.get("customer") or {}
    raw_items = data.get("items") or []

    if not raw_items:
        return error("Cannot create an empty order.", 400)
    name, address, city = customer.get("name"), customer.get("address"), customer.get("city")
    if not (name and address and city):
        return error("Customer name, address and city are required.", 400)

    # 1) Nom et prix de chaque produit (Catalog)
    items = []
    try:
        for it in raw_items:
            qty = int(it["quantity"])
            pid = int(it["productId"])
            if qty <= 0:
                return error("Quantity must be positive.", 400)
            p = fetch_product(pid)
            items.append({"productId": pid, "name": p["name"], "price": p["price"], "quantity": qty})
    except (KeyError, TypeError, ValueError) as e:
        return error(str(e) or "Invalid items.", 400)
    except requests.RequestException:
        return error("Catalog service unavailable.", 503)

    # 2) Disponibilite par gRPC, puis reservation du stock (Inventory)
    #    Si refus, aucune commande n'est creee
    stock_items = [{"productId": i["productId"], "quantity": i["quantity"]} for i in items]
    try:
        check_stock(stock_items)
        reserve_stock(stock_items)
    except ValueError as e:
        return error(str(e), 409)
    except (requests.RequestException, ConnectionError):
        return error("Inventory service unavailable.", 503)

    # 3) Enregistrement de la commande : une seule transaction PostgreSQL
    order_id = str(uuid.uuid4())
    total = round(sum(i["price"] * i["quantity"] for i in items), 2)
    created_at = datetime.now(timezone.utc).isoformat()
    try:
        db = get_db()
    except psycopg2.Error:
        _compensate(stock_items)
        return error("Could not save the order.", 500)
    try:
        with db:
            db.execute(
                """INSERT INTO orders (id, user_id, customer_name, customer_address,
                                       customer_city, total, status, created_at)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                (order_id, user_id, name, address, city, total, "PENDING_PAYMENT", created_at),
            )
            for i in items:
                db.execute(
                    """INSERT INTO order_items (order_id, product_id, name, price, quantity)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (order_id, i["productId"], i["name"], i["price"], i["quantity"]),
                )
        order = load_order(db, order_id)
    except psycopg2.Error:
        db.close()
        _compensate(stock_items)  # compensation : on rend le stock
        return error("Could not save the order.", 500)
    db.close()
    return jsonify(order), 201


def _compensate(stock_items):
    try:
        release_stock(stock_items)
    except requests.RequestException:
        pass


@app.patch("/api/orders/<order_id>/status")
@admin_required
def update_status(order_id):
    new_status = (request.get_json(silent=True) or {}).get("status")
    db = get_db()
    try:
        with db:
            # FOR UPDATE : verrouille la ligne, deux changements de statut simultanes
            # ne peuvent plus se marcher dessus (utile avec plusieurs replicas)
            order = load_order(db, order_id, for_update=True)
            if order is None:
                return error("Order not found.", 404)
            if new_status not in TRANSITIONS.get(order["status"], []):
                return error(f"Invalid transition: {order['status']} -> {new_status}", 400)
            db.execute("UPDATE orders SET status = %s WHERE id = %s", (new_status, order_id))
        order = load_order(db, order_id)
    finally:
        db.close()
    return jsonify(order)


@app.post("/api/orders/<order_id>/cancel")
@jwt_required
def cancel_order(order_id):
    db = get_db()
    try:
        with db:
            order = load_order(db, order_id, for_update=True)
            if order is None:
                return error("Order not found.", 404)
            if not owns(order["userId"]):
                return error("Forbidden: this order belongs to another user.", 403)
            if order["status"] not in ("PENDING_PAYMENT", "PAID"):
                return error("This order cannot be cancelled.", 400)
            try:
                shipment = get_shipment_status(order_id)
                if shipment and shipment not in ("PREPARING", "CANCELLED"):
                    return error("Cannot cancel an order that has already been shipped.", 400)
                release_stock([{"productId": i["productId"], "quantity": i["quantity"]}
                               for i in order["items"]])
            except requests.RequestException:
                return error("A dependent service is unavailable.", 503)
            db.execute("UPDATE orders SET status = 'CANCELLED' WHERE id = %s", (order_id,))
        order = load_order(db, order_id)
    finally:
        db.close()
    return jsonify(order)


if __name__ == "__main__":
    if not os.getenv("JWT_SECRET"):
        print("ATTENTION : JWT_SECRET n'est pas defini, toutes les routes protegees repondront 500.")
    init_db_if_missing()
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8084")),
        debug=os.getenv("FLASK_DEBUG", "1") == "1",
    )
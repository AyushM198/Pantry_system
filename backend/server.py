from fastapi import FastAPI, APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
import uuid
from datetime import datetime, timezone, timedelta
import jwt
import hashlib

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Security
security = HTTPBearer()
JWT_SECRET = os.environ.get('JWT_SECRET', 'your-secret-key-change-in-production')

# Helper functions
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def create_jwt_token(data: dict):
    return jwt.encode(data, JWT_SECRET, algorithm="HS256")

def verify_jwt_token(token: str):
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return payload
    except jwt.PyJWTError:
        return None

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    payload = verify_jwt_token(token)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    return payload

# Pydantic Models
class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    token: str
    user: dict
    role: str

class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: str
    role: str  # 'admin' or 'vendor'
    password_hash: str

class ConsumptionLog(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    item_name: str
    quantity: int
    logged_by: str
    consumed_by: Optional[str] = None
    department: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    notes: Optional[str] = None

class ConsumptionLogCreate(BaseModel):
    item_name: str
    quantity: int
    consumed_by: Optional[str] = None
    department: Optional[str] = None
    notes: Optional[str] = None

class StockItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    current_stock: int
    low_threshold: int = 10
    status: str = "good"  # good, low, empty
    last_updated: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class StockItemCreate(BaseModel):
    name: str
    current_stock: int
    low_threshold: int = 10

class PricingItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    item_name: str
    price_per_unit: float
    last_updated: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class PricingItemCreate(BaseModel):
    item_name: str
    price_per_unit: float

class Invoice(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    invoice_number: str
    billing_period: str
    items: List[Dict]
    subtotal: float
    tax_amount: float
    total_amount: float
    generated_date: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# Initialize sample data
async def init_sample_data():
    # Check if admin user exists
    admin_user = await db.users.find_one({"username": "admin"})
    if not admin_user:
        admin_user_data = User(
            username="admin",
            role="admin",
            password_hash=hash_password("admin123")
        )
        await db.users.insert_one(admin_user_data.dict())

    # Check if vendor user exists
    vendor_user = await db.users.find_one({"username": "vendor"})
    if not vendor_user:
        vendor_user_data = User(
            username="vendor",
            role="vendor", 
            password_hash=hash_password("vendor123")
        )
        await db.users.insert_one(vendor_user_data.dict())

    # Sample stock items
    stock_count = await db.stock_items.count_documents({})
    if stock_count == 0:
        sample_stock = [
            StockItem(name="Coffee Beans", current_stock=25, low_threshold=10, status="good"),
            StockItem(name="Tea Bags", current_stock=8, low_threshold=10, status="low"),
            StockItem(name="Sugar", current_stock=0, low_threshold=5, status="empty"),
            StockItem(name="Milk", current_stock=15, low_threshold=8, status="good"),
            StockItem(name="Biscuits", current_stock=20, low_threshold=12, status="good")
        ]
        for item in sample_stock:
            await db.stock_items.insert_one(item.dict())

    # Sample consumption logs
    logs_count = await db.consumption_logs.count_documents({})
    if logs_count == 0:
        sample_logs = [
            ConsumptionLog(item_name="Coffee Beans", quantity=2, logged_by="admin", consumed_by="John Doe", department="Engineering", notes="Morning coffee"),
            ConsumptionLog(item_name="Tea Bags", quantity=1, logged_by="admin", consumed_by="Jane Smith", department="Marketing", notes="Afternoon tea"),
            ConsumptionLog(item_name="Biscuits", quantity=5, logged_by="admin", consumed_by="Team", department="Sales", notes="Team meeting snacks")
        ]
        for log in sample_logs:
            log_dict = log.dict()
            log_dict['timestamp'] = log.timestamp.isoformat()
            await db.consumption_logs.insert_one(log_dict)

    # Sample pricing items
    pricing_count = await db.pricing_items.count_documents({})
    if pricing_count == 0:
        sample_pricing = [
            PricingItem(item_name="Coffee Beans", price_per_unit=12.50),
            PricingItem(item_name="Tea Bags", price_per_unit=8.00),
            PricingItem(item_name="Sugar", price_per_unit=3.50),
            PricingItem(item_name="Milk", price_per_unit=4.25),
            PricingItem(item_name="Biscuits", price_per_unit=6.75)
        ]
        for item in sample_pricing:
            await db.pricing_items.insert_one(item.dict())

# Authentication routes
@api_router.post("/auth/login", response_model=LoginResponse)
async def login(request: LoginRequest):
    user = await db.users.find_one({"username": request.username})
    if not user or user['password_hash'] != hash_password(request.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    token_data = {"user_id": user['id'], "username": user['username'], "role": user['role']}
    token = create_jwt_token(token_data)
    
    return LoginResponse(
        token=token,
        user={"id": user['id'], "username": user['username']},
        role=user['role']
    )

# Admin routes
@api_router.get("/admin/dashboard")
async def get_admin_dashboard(current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access required")
    
    # Today's consumption
    today = datetime.now(timezone.utc).date()
    today_logs = await db.consumption_logs.find({
        "timestamp": {
            "$gte": datetime.combine(today, datetime.min.time()).isoformat(),
            "$lt": datetime.combine(today, datetime.max.time()).isoformat()
        }
    }).to_list(None)
    
    today_consumption = sum(log['quantity'] for log in today_logs)
    
    # Recent logs (last 3)
    recent_logs = await db.consumption_logs.find({}, {"_id": 0}).sort("timestamp", -1).limit(3).to_list(3)
    
    # Stock status
    stock_items = await db.stock_items.find({}, {"_id": 0}).to_list(None)
    stock_summary = {"good": 0, "low": 0, "empty": 0}
    for item in stock_items:
        if item['current_stock'] == 0:
            stock_summary["empty"] += 1
        elif item['current_stock'] <= item['low_threshold']:
            stock_summary["low"] += 1
        else:
            stock_summary["good"] += 1
    
    return {
        "today_consumption": today_consumption,
        "recent_logs": recent_logs,
        "stock_summary": stock_summary,
        "stock_items": stock_items
    }

@api_router.get("/admin/consumption-logs", response_model=List[ConsumptionLog])
async def get_consumption_logs(current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access required")
    
    logs = await db.consumption_logs.find().sort("timestamp", -1).to_list(None)
    # Convert timestamp strings back to datetime objects
    for log in logs:
        if isinstance(log.get('timestamp'), str):
            log['timestamp'] = datetime.fromisoformat(log['timestamp'])
    return [ConsumptionLog(**log) for log in logs]

@api_router.post("/admin/consumption-logs", response_model=ConsumptionLog)
async def create_consumption_log(log_data: ConsumptionLogCreate, current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access required")
    
    log_dict = log_data.dict()
    log_obj = ConsumptionLog(**log_dict, logged_by=current_user['username'])
    
    # Convert datetime to ISO string for MongoDB storage
    log_dict = log_obj.dict()
    log_dict['timestamp'] = log_obj.timestamp.isoformat()
    log_dict['logged_by'] = current_user['username']
    
    await db.consumption_logs.insert_one(log_dict)
    return log_obj

@api_router.delete("/admin/consumption-logs/{log_id}")
async def delete_consumption_log(log_id: str, current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access required")
    
    result = await db.consumption_logs.delete_one({"id": log_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Log not found")
    return {"message": "Log deleted successfully"}

@api_router.get("/admin/reports")
async def get_admin_reports(current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Admin access required")
    
    # Top 5 consumed items this month
    logs = await db.consumption_logs.find().to_list(None)
    item_consumption = {}
    for log in logs:
        item_name = log['item_name']
        item_consumption[item_name] = item_consumption.get(item_name, 0) + log['quantity']
    
    top_items = sorted(item_consumption.items(), key=lambda x: x[1], reverse=True)[:5]
    
    # Daily coffee consumption (last 7 days)
    coffee_consumption = []
    for i in range(7):
        date = datetime.now(timezone.utc).date() - timedelta(days=i)
        day_logs = [log for log in logs if 'coffee' in log['item_name'].lower() and 
                   datetime.fromisoformat(log['timestamp']).date() == date]
        daily_total = sum(log['quantity'] for log in day_logs)
        coffee_consumption.append({"date": date.isoformat(), "quantity": daily_total})
    
    return {
        "top_items": [{"name": name, "quantity": qty} for name, qty in top_items],
        "coffee_consumption": list(reversed(coffee_consumption))
    }

# Vendor routes
@api_router.get("/vendor/dashboard")
async def get_vendor_dashboard(current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'vendor':
        raise HTTPException(status_code=403, detail="Vendor access required")
    
    # Mock data for vendor dashboard
    return {
        "total_revenue": 2450.75,
        "total_items_sold": 45,
        "pending_invoices": 3,
        "top_selling_items": [
            {"name": "Coffee Beans", "quantity": 15},
            {"name": "Biscuits", "quantity": 12},
            {"name": "Tea Bags", "quantity": 8},
            {"name": "Milk", "quantity": 6}
        ]
    }

@api_router.get("/vendor/pricing", response_model=List[PricingItem])
async def get_pricing_items(current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'vendor':
        raise HTTPException(status_code=403, detail="Vendor access required")
    
    items = await db.pricing_items.find().to_list(None)
    return [PricingItem(**item) for item in items]

@api_router.post("/vendor/pricing", response_model=PricingItem)
async def create_pricing_item(item_data: PricingItemCreate, current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'vendor':
        raise HTTPException(status_code=403, detail="Vendor access required")
    
    item_obj = PricingItem(**item_data.dict())
    await db.pricing_items.insert_one(item_obj.dict())
    return item_obj

@api_router.put("/vendor/pricing/{item_id}")
async def update_pricing_item(item_id: str, price: float, current_user: dict = Depends(get_current_user)):
    if current_user['role'] != 'vendor':
        raise HTTPException(status_code=403, detail="Vendor access required")
    
    result = await db.pricing_items.update_one(
        {"id": item_id},
        {"$set": {"price_per_unit": price, "last_updated": datetime.now(timezone.utc)}}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"message": "Pricing updated successfully"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def startup_event():
    await init_sample_data()

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
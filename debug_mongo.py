import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os
from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent / 'backend'
load_dotenv(ROOT_DIR / '.env')

async def check_database():
    mongo_url = os.environ['MONGO_URL']
    client = AsyncIOMotorClient(mongo_url)
    db = client[os.environ['DB_NAME']]
    
    print("Checking database collections...")
    
    # Check users collection
    users = await db.users.find().to_list(None)
    print(f"Users count: {len(users)}")
    if users:
        print(f"Sample user keys: {list(users[0].keys())}")
        print(f"User ID type: {type(users[0].get('_id'))}")
        print(f"User custom ID type: {type(users[0].get('id'))}")
    
    # Check stock_items collection
    stock_items = await db.stock_items.find().to_list(None)
    print(f"Stock items count: {len(stock_items)}")
    if stock_items:
        print(f"Sample stock item keys: {list(stock_items[0].keys())}")
        print(f"Stock item ID type: {type(stock_items[0].get('_id'))}")
        print(f"Stock item custom ID type: {type(stock_items[0].get('id'))}")
    
    # Check consumption_logs collection
    logs = await db.consumption_logs.find().to_list(None)
    print(f"Consumption logs count: {len(logs)}")
    if logs:
        print(f"Sample log keys: {list(logs[0].keys())}")
        print(f"Log ID type: {type(logs[0].get('_id'))}")
        print(f"Log custom ID type: {type(logs[0].get('id'))}")
    
    client.close()

if __name__ == "__main__":
    asyncio.run(check_database())
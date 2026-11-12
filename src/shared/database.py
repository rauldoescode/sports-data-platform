import os
import psycopg
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

def get_connection():
    """Connect to the database."""
    return psycopg.connect(os.environ['DATABASE_URL'])
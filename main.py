
import sys
import requests
import pandas as pd
import numpy as np
import sqlalchemy
import psycopg2
from dotenv import load_dotenv

load_dotenv()

print("=" * 55)
print("EV HIGHWAY INTELLIGENCE SYSTEM")
print("=" * 55)

print("Project: Dynamic EV Queue Re-Routing Engine")
print("Corridor: Pune - Mumbai Expressway")
print("-" * 55)

print("Python version:", sys.version.split()[0])
print("Pandas version:", pd.__version__)
print("NumPy version:", np.__version__)
print("Requests version:", requests.__version__)
print("SQLAlchemy version:", sqlalchemy.__version__)

print("-" * 55)
print("[SUCCESS] Python environment ready")
print("[SUCCESS] API libraries ready")
print("[SUCCESS] Database libraries ready")
print("[SUCCESS] Environment configuration loaded")

print("=" * 55)
print("PROJECT SETUP COMPLETED SUCCESSFULLY")
print("=" * 55)

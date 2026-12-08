import sys
sys.path.insert(0, r'C:\Users\praha\OneDrive\Documents\verifymed(my)\medverify-ai')
from scripts.import_unified_medicines import import_unified_medicines
from config import settings
import_unified_medicines(settings.data_dir / "unified_medicines.csv")
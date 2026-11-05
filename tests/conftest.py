import os
import tempfile

# Set before backend modules are imported:
# - empty AI keys so tests never call (or spend quota on) a real AI provider;
#   load_dotenv() does not override variables that are already set.
# - a throwaway cache so tests never read or write the real review cache.
os.environ["AI_PROVIDER"] = "gemini"
os.environ["GEMINI_API_KEY"] = ""
os.environ["GOOGLE_API_KEY"] = ""
os.environ["REVIEW_CACHE_PATH"] = os.path.join(tempfile.mkdtemp(prefix="asr_tests_"), "cache.sqlite")

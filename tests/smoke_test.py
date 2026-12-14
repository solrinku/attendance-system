import os, sys, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
for k in ("SUPABASE_URL", "SUPABASE_KEY"): os.environ.pop(k, None)
from streamlit.testing.v1 import AppTest
at = AppTest.from_file("../app.py", default_timeout=30).run()
assert not at.exception, at.exception
assert any("not configured" in e.value for e in at.error)
print("app boots; shows setup message when Supabase is missing")

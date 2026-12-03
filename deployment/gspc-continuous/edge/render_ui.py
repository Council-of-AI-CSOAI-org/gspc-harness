import json
from pathlib import Path
p=Path(__file__).resolve().parent
(p/"ui.mjs").write_text("// Generated from console.html and console.js; run render_ui.py.\nexport const HTML = "+json.dumps((p/"console.html").read_text(),ensure_ascii=False)+";\nexport const APP = "+json.dumps((p/"console.js").read_text(),ensure_ascii=False)+";\n")

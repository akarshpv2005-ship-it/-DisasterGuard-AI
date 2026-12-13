"""Run from the DisasterGuard_AI folder: python patch_app.py
Adds login protection to backend/app.py (makes backend/app.py.bak first)."""
from pathlib import Path
import shutil

p = Path("backend/app.py")
src = p.read_text(encoding="utf-8")
if "backend.auth" in src:
    print("Already patched. Nothing to do.")
    raise SystemExit

shutil.copy(p, "backend/app.py.bak")

def swap(old, new):
    global src
    if old not in src:
        raise SystemExit(f"Could not find this text in app.py, no changes made:\n{old}")
    src = src.replace(old, new, 1)

swap("from fastapi import FastAPI, Query", "from fastapi import FastAPI, Query, Request")
swap("from fastapi.responses import FileResponse", "from fastapi.responses import FileResponse, RedirectResponse")
swap("from backend.services.hazards import get_monitor",
     "from backend.services.hazards import get_monitor\nfrom backend.auth import router as auth_router, current_user")
swap('''@app.get("/", include_in_schema=False)
async def dashboard() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")''',
'''app.include_router(auth_router)


@app.get("/login", include_in_schema=False)
async def login_page(request: Request):
    if current_user(request):
        return RedirectResponse("/")
    return FileResponse(FRONTEND_DIR / "login.html")


@app.get("/", include_in_schema=False)
async def dashboard(request: Request):
    if not current_user(request):
        return RedirectResponse("/login")
    return FileResponse(FRONTEND_DIR / "index.html")''')

p.write_text(src, encoding="utf-8")
print("Patched backend/app.py (backup: backend/app.py.bak)")

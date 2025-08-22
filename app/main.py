from fastapi import FastAPI
from app.api.routes import router
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import os
from fastapi import Request
from fastapi.responses import HTMLResponse

app = FastAPI()
app.include_router(router, prefix="/api")
# Mount static and templates
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app.mount('/static', StaticFiles(directory=os.path.join(BASE_DIR, 'frontend/static')), name='static')
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, 'frontend/templates'))
# Example endpoint to render train_result.html

@app.get("/", response_class=HTMLResponse)
async def train_result(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})
@app.get("/workflow", response_class=HTMLResponse)
async def train_result(request: Request):
    return templates.TemplateResponse("workflow.html", {"request": request})
@app.get("/normalized", response_class=HTMLResponse)
async def normalized(request: Request):
    return templates.TemplateResponse("normalized.html", {"request": request})
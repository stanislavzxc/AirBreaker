# SPDX-License-Identifier: GPL-3.0-or-later
import logging
from contextlib import asynccontextmanager
from os import getenv

import fastapi_swagger_dark as fsd
from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from db.db import db_repo
from errors import CommandException, NetworkCardNotFoundError, ServiceException
from models.errors import CommandErrorResponse, ServiceErrorResponse
from routers import (
    current_network_router,
    dos_attack_router,
    handshake_router,
    monitor_router,
    network_card_router,
    pmkid_router,
    scanning_router,
)
from services import set_monitor_mode_service
from state import app_state
from utils.network import check_network_card_mode
from utils.system import run_command


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db_repo.open_connection(
        db_path= getenv("MONGO_DB_URL"),
        db_name=getenv("MONGO_DB_NAME")
    )
    yield

    try:
        await db_repo.close_connection()
        code,_,stderr = await run_command("docker", "compose", "down")
        if code != 0:
           raise CommandException(
                failed_cmd="sudo docker compose down",
                stderr=stderr
           ) 
    except Exception as e:
        logging.error("error on close db connection", exc_info=e)

    if app_state.current_card:
        try:
            current_mode = check_network_card_mode(app_state.current_card)
            if current_mode == "monitor":
                await set_monitor_mode_service()
                logging.info(
                    f"switch card {app_state.current_card} to managed type"
                )
        except Exception as e:
            logging.error(f"Error during shutdown cleanup: {e}")



app = FastAPI(lifespan=lifespan, docs_url=None)

app.mount("/images", StaticFiles(directory="images"), name="images")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

swagger_router = APIRouter()
fsd.install(swagger_router)


app.include_router(swagger_router)
app.include_router(network_card_router)
app.include_router(monitor_router)
app.include_router(scanning_router)
app.include_router(current_network_router)
app.include_router(handshake_router)
app.include_router(pmkid_router)
app.include_router(dos_attack_router)

@app.get('/')
def index():
    return "check /docs"

@app.exception_handler(CommandException)
def linux_command_error(_, exc: CommandException) -> JSONResponse:
    result = CommandErrorResponse(
        detail=exc.detail,
        code=exc.code,
        failed_cmd=exc.failed_cmd,
        stderr=exc.stderr
    )
    return JSONResponse(status_code=exc.code, content=result.model_dump())

@app.get('/favicon.ico', include_in_schema=False)
async def favicon():
    return FileResponse("images/favicon.png") 
    

@app.exception_handler(ServiceException)
async def service_exception(_, exc: ServiceException) -> JSONResponse:
    result = ServiceErrorResponse(
        code=exc.code,
        detail=exc.detail
    )
    return JSONResponse(status_code=exc.code, content=result.model_dump())

@app.exception_handler(NetworkCardNotFoundError)
async def not_found_exception(_, exc: NetworkCardNotFoundError) -> JSONResponse:
    result = NetworkCardNotFoundError()
    return JSONResponse(status_code=exc.code, content=result.model_dump()) 


from fastapi import APIRouter, HTTPException, status


router = APIRouter(
    prefix = "/api/deliveres",
    tags = ["delivery"]
)
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

app = FastAPI(title="Flight Manager API")

flights_db = [
    {
        "id": 1,
        "flight_number": "VN-213",
        "destination": "Da Nang",
        "available_seats": 45,
        "status": "scheduled",
        "created_at": "2026-07-01T06:00:00Z",
    },
    {
        "id": 2,
        "flight_number": "VJ-122",
        "destination": "Phu Quoc",
        "available_seats": 12,
        "status": "scheduled",
        "created_at": "2026-07-01T07:30:00Z",
    },
]

class FlightCreate(BaseModel):
    flight_number: str = Field(..., min_length=5, max_length=10)
    destination: str = Field(...)
    available_seats: int = Field(..., ge=1)

    @field_validator("flight_number")
    @classmethod
    def flight_number_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Bắt buộc, không được để trống.")
        return cleaned

    @field_validator("destination")
    @classmethod
    def destination_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Bắt buộc, không được để trống.")
        return cleaned

def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_response (status_code: int, message: str, data, error, path: str) -> dict:
    return {
        "statusCode": status_code,
        "message": message,
        "data": data,
        "error": error,
        "timestamp": now_iso(),
        "path": path,
    }


def next_id() -> int:
    if not flights_db:
        return 1
    return max(flight["id"] for flight in flights_db) + 1


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    first_error = exc.errors()[0]
    field_name = first_error["loc"][-1]
    reason = first_error["msg"]
    envelope = build_response (
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        message="Loi: Du lieu dau vao khong hop le!",
        data=None,
        error=f"ERR-AIR-00: Truong '{field_name}' không hợp lệ - {reason}",
        path=str(request.url.path),
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content=envelope
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    detail = exc.detail
    if isinstance(detail, dict):
        message = detail.get("message", "Đã có lỗi xảy ra")
        error = detail.get("error")
    else:
        message = str(detail)
        error = None
    envelope = build_response (
        status_code=exc.status_code,
        message=message,
        data=None,
        error=error,
        path=str(request.url.path),
    )
    return JSONResponse(status_code=exc.status_code, content=envelope)


@app.get("/flights")
async def get_flights(
    status_filter: Optional[str] = Query(default=None, alias="status")
):
    if status_filter:
        result = [f for f in flights_db if f["status"] == status_filter]
    else:
        result = flights_db

    return build_response (
        status_code=status.HTTP_200_OK,
        message="Lấy danh sách chuyến bay thành công!",
        data=result,
        error=None,
        path="/flights",
    )

@app.post("/flights", status_code=status.HTTP_201_CREATED)
async def create_flight(payload: FlightCreate):
    duplicate = any(f["flight_number"] == payload.flight_number for f in flights_db)
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Lỗi: Số hiệu chuyến bay này đã tồn tại trên hệ thống điều hành!",
                "error": "ERR-AIR-01: Flight number conflict in current active schedule database.",
            },
        )

    new_flight = {
        "id": next_id(),
        "flight_number": payload.flight_number,
        "destination": payload.destination,
        "available_seats": payload.available_seats,
        "status": "scheduled",
        "created_at": now_iso(),
    }
    flights_db.append(new_flight)

    return build_response (
        status_code=status.HTTP_201_CREATED,
        message="Khởi tạo chuyến bay mới thành công!",
        data=new_flight,
        error=None,
        path="/flights",
    )

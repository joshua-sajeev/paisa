from pydantic import BaseModel


class LoginRequest(BaseModel):
    pin: str


class SessionResponse(BaseModel):
    authenticated: bool

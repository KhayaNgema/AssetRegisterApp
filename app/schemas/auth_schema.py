from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=100
    )

    password: str = Field(
        min_length=8,
        max_length=128
    )


class UserResponse(BaseModel):
    user_id: int
    username: str
    firstname: str
    lastname: str
    email: str
    role_id: int     
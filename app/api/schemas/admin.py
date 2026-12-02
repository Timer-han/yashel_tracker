from pydantic import BaseModel


class AddAdminRequest(BaseModel):
    telegram_id: int
    role: str  # 'admin' | 'moderator'


class AdminItem(BaseModel):
    telegram_id: int
    role: str
    added_by: int
    is_active: bool

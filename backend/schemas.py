from datetime import date
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, SecretStr, field_validator, model_validator


Mood = Literal["happy", "calm", "sensitive", "sad", "angry"]
Energy = Literal["low", "medium", "high"]
Flow = Literal["spotting", "light", "medium", "heavy"]


class DailyLogCreate(BaseModel):
    entry_date: date = Field(default_factory=date.today)
    mood: Mood
    energy: Energy
    symptoms: list[str] = Field(default_factory=list)
    notes: str = Field(default="", max_length=500)


class DailyLog(DailyLogCreate):
    id: int
    created_at: str


class PeriodCreate(BaseModel):
    start_date: date = Field(default_factory=date.today)
    end_date: date | None = None
    flow: Flow = "medium"

    @field_validator("end_date")
    @classmethod
    def end_cannot_precede_start(cls, value: date | None, info):
        if value is not None and value < info.data.get("start_date", value):
            raise ValueError("end_date cannot be earlier than start_date")
        return value


class Period(PeriodCreate):
    id: int
    created_at: str


class PeriodUpdate(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
    flow: Flow | None = None


class TrackingSettings(BaseModel):
    mode: Literal['cycle', 'pregnancy']
    last_period_date: date | None = None
    confirmed: bool = False
    cycle_resume_date: date | None = None

    @model_validator(mode='after')
    def validate_pregnancy(self):
        if self.cycle_resume_date and self.cycle_resume_date > date.today():
            raise ValueError('cycle_resume_date cannot be in the future')
        if self.mode == 'pregnancy':
            if not self.confirmed:
                raise ValueError('Explicit pregnancy confirmation is required')
            if self.last_period_date is None:
                raise ValueError('last_period_date is required')
            elapsed = (date.today() - self.last_period_date).days
            if not 0 <= elapsed <= 301:
                raise ValueError('last_period_date must be within the past 43 weeks')
        return self


class BackupRestore(BaseModel):
    format: Literal['sana-backup']
    version: Literal[1, 2]
    logs: list[DailyLogCreate] = Field(max_length=5000)
    periods: list[PeriodCreate] = Field(max_length=1000)
    tracking: TrackingSettings = Field(default_factory=lambda: TrackingSettings(mode='cycle'))

    @model_validator(mode='after')
    def validate_records(self):
        dates = [entry.entry_date for entry in self.logs]
        if len(dates) != len(set(dates)):
            raise ValueError('Duplicate diary dates')
        if any(day > date.today() for day in dates):
            raise ValueError('Diary dates cannot be in the future')
        previous_end = None
        for period in sorted(self.periods, key=lambda entry: entry.start_date):
            end = period.end_date or period.start_date
            if period.start_date > date.today() or end > date.today():
                raise ValueError('Period dates cannot be in the future')
            if (end - period.start_date).days >= 10:
                raise ValueError('Period exceeds 10 days')
            if previous_end is not None and period.start_date <= previous_end:
                raise ValueError('Periods overlap')
            previous_end = end
        return self


class UserRegister(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    email: EmailStr
    password: SecretStr = Field(min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Name must contain at least 2 characters")
        return cleaned


class UserLogin(BaseModel):
    email: EmailStr
    password: SecretStr


class UserPublic(BaseModel):
    id: int
    name: str
    email: EmailStr
    created_at: str


class AuthResponse(BaseModel):
    message: str
    user: UserPublic
    token: str
    expires_at: str


class ChatTurnCreate(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    answer: str = Field(min_length=1, max_length=50000)

    @field_validator('question', 'answer')
    @classmethod
    def nonempty_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError('Message must not be blank')
        return value

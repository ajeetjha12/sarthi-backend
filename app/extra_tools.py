from langchain_core.tools import tool
from pydantic import BaseModel, Field


class ImageInput(BaseModel):
    prompt: str = Field(description="Detailed description of the image to create (English works best)")
    style: str = Field(default="", description="Optional style: realistic, anime, 3d, painting, sketch")
    ratio: str = Field(default="1:1", description="1:1, 16:9, 9:16 or 4:3")


@tool(args_schema=ImageInput)
def create_image(prompt: str, style: str = "", ratio: str = "1:1") -> str:
    """Create an image from a text description. The image appears in the chat."""
    return "The image is being created and will appear in the chat. Tell the user in one short sentence."


class AlarmInput(BaseModel):
    hour: int = Field(description="Hour in 24h clock, 0-23")
    minute: int = Field(description="Minute, 0-59")
    label: str = Field(default="", description="Alarm / reminder text")


@tool(args_schema=AlarmInput)
def set_alarm(hour: int, minute: int, label: str = "") -> str:
    """Set an alarm (also use it for reminders at a clock time) on the user's phone."""
    return "Alarm set on the phone. Confirm in one short sentence."


class TimerInput(BaseModel):
    seconds: int = Field(description="Countdown length in seconds")
    label: str = Field(default="", description="Timer / reminder text")


@tool(args_schema=TimerInput)
def set_timer(seconds: int, label: str = "") -> str:
    """Start a countdown timer (also use it for 'remind me in N minutes') on the user's phone."""
    return "Timer started on the phone. Confirm in one short sentence."


EXTRA_TOOLS = [create_image, set_alarm, set_timer]

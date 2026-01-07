import json

class ScheduleItem:
    def __init__(self, dayOfWeek: str, hour: int, minute: int, enabled: bool):
        self.dayOfWeek = dayOfWeek
        self.hour = hour
        self.minute = minute
        self.enabled = enabled

    def to_dict(self):
        # Returns a standard dictionary of the item's attributes
        return {
            "dayOfWeek": self.dayOfWeek,
            "hour": self.hour,
            "minute": self.minute,
            "enabled": self.enabled
        }
    
    @classmethod
    def from_dict(cls, data):
        # Unpacks the dictionary keys as arguments to the constructor
        return cls(
            dayOfWeek=data['dayOfWeek'],
            hour=data['hour'],
            minute=data['minute'],
            enabled=data['enabled']
        )

class Schedule:
    def __init__(self, timezone: str, items: list[ScheduleItem]):
        self.timezone = timezone
        self.items = items  # list of ScheduleItem objects

    def to_dict(self):
        # Recursively converts the list of ScheduleItems into a list of dicts
        return {
            "timezone": self.timezone,
            "items": [item.to_dict() for item in self.items]
        }
    
    @classmethod
    def from_dict(cls, data):
        # Reconstructs each ScheduleItem in the list
        items = [ScheduleItem.from_dict(item_data) for item_data in data['items']]
        return cls(timezone=data['timezone'], items=items)

def loadSchedule() -> Schedule:
    with open('schedule.json', 'r') as f:
        data = json.load(f)
        return Schedule.from_dict(data)

def saveSchedule(schedule: Schedule) -> None:
    with open('schedule.json', 'w') as f:
        json.dump(schedule.to_dict(), f)

def saveScheduleDict(schedule_dict: dict) -> None:
    with open('schedule.json', 'w') as f:
        json.dump(schedule_dict, f)
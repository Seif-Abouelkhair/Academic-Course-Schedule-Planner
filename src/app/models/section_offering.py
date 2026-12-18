from dataclasses import dataclass


@dataclass(frozen=True)
class SectionOffering:
    course_id: int
    term_id: int
    section_number: str
    instructor: str | None
    capacity: int
    available_seats: int | None
    is_active: bool
    delivery_mode: str | None

    def values(self):
        return (self.course_id, self.term_id, self.section_number, self.instructor,
                self.capacity, self.available_seats, self.is_active, self.delivery_mode)

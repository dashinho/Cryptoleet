from django.db import models


class EnumField(models.CharField):
    """A column of an existing PostgreSQL enum type.

    A plain text field works for single rows but not for bulk inserts, where Django casts the
    values to the column's type and has to know the real one.
    """

    def __init__(self, *args, enum: str = "", **kwargs):
        self.enum = enum
        kwargs.setdefault("max_length", 32)
        super().__init__(*args, **kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        return name, path, args, kwargs | {"enum": self.enum}

    def db_type(self, connection):
        return self.enum

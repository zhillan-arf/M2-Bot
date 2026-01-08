"""Nanoid generation utility."""
from nanoid import generate


def generate_id() -> str:
    """Generate a nanoid for use as primary key."""
    return generate()

